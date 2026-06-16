import os
import sys
import asyncio
import uuid
import logging
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from hot_keywords import get_ai_hot_keywords

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [OuterCollector] - %(levelname)s - %(message)s'
)
logger = logging.getLogger("outer_collector")

app = FastAPI(title="Outer Collector API")

# Store tasks in memory
tasks = {}

@app.post("/api/collect/start")
async def start_collection(m_domain_url: str = os.environ.get("M_DOMAIN_MANUAL_API_URL", "http://localhost:8001/api/upload_zip_manual")):
    task_id = str(uuid.uuid4())
    tasks[task_id] = {
        "status": "running",
        "logs": [],
        "zip_name": None
    }
    
    # Run the collector in background
    asyncio.create_task(run_collector_task(task_id, m_domain_url))
    return {"task_id": task_id}

@app.get("/api/collect/status/{task_id}")
async def get_collection_status(task_id: str, offset: int = 0):
    task = tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
        
    new_logs = task["logs"][offset:]
    return {
        "status": task["status"],
        "logs": new_logs,
        "next_offset": offset + len(new_logs),
        "zip_name": task.get("zip_name")
    }

async def run_collector_task(task_id: str, m_domain_url: str):
    try:
        # 强制设置子进程环境变量为 UTF-8
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        
        # 1. 运行 main_collector.py
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-u", "main_collector.py",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env
        )
        
        zip_path = None
        while True:
            line = await process.stdout.readline()
            if not line:
                break
            
            # 通用跨平台解码方案：根据系统默认编码灵活处理，并使用 replace 防止由于特殊字符导致崩溃
            try:
                # 首先尝试以 utf-8 解码，这在 Linux 和现代 Windows 下通常是正确的
                text = line.decode('utf-8').strip()
            except UnicodeDecodeError:
                try:
                    # 如果 utf-8 失败，尝试以系统默认编码 (通常在旧版 Windows 下为 gbk) 解码
                    import locale
                    sys_encoding = locale.getpreferredencoding()
                    text = line.decode(sys_encoding).strip()
                except Exception:
                    # 如果还失败，作为最后的兜底，强制使用带有 replace 的 utf-8 解码，忽略无法识别的字符
                    text = line.decode('utf-8', errors='replace').strip()
                
            if text:
                tasks[task_id]["logs"].append(text)
                if "ZIP 文件已保存至:" in text:
                    zip_path = text.split("ZIP 文件已保存至:")[1].strip()
        
        await process.wait()
        
        if zip_path and os.path.exists(zip_path):
            tasks[task_id]["logs"].append(f"正在上传到 M域服务器 ({m_domain_url})...")
            # 2. 运行 upload_client.py
            upload_process = await asyncio.create_subprocess_exec(
                sys.executable, "-u", "upload_client.py", zip_path, "--url", m_domain_url,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=env
            )
            while True:
                line = await upload_process.stdout.readline()
                if not line:
                    break
                
                try:
                    text = line.decode('utf-8').strip()
                except UnicodeDecodeError:
                    try:
                        import locale
                        sys_encoding = locale.getpreferredencoding()
                        text = line.decode(sys_encoding).strip()
                    except Exception:
                        text = line.decode('utf-8', errors='replace').strip()
                        
                if text:
                    tasks[task_id]["logs"].append(text)
            await upload_process.wait()
            
            # 返回上传成功的文件名
            tasks[task_id]["zip_name"] = os.path.basename(zip_path)
            tasks[task_id]["status"] = "completed"
        else:
            tasks[task_id]["logs"].append("未能生成 ZIP 文件或文件不存在，中止上传。")
            tasks[task_id]["status"] = "failed"
            
    except Exception as e:
        tasks[task_id]["logs"].append(f"执行异常: {str(e)}")
        tasks[task_id]["status"] = "failed"


@app.get("/api/hot-keywords")
async def get_hot_keywords(
    limit: int = Query(20, ge=1, le=100),
    cache_ttl_s: int = Query(300, ge=1, le=3600),
):
    """获取 AI 热词列表（供 m_domain_processor 远程调用）"""
    items, meta = await get_ai_hot_keywords(limit=limit, cache_ttl_s=cache_ttl_s)
    return {"success": True, "items": items, "meta": meta}


@app.get("/health")
async def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
