import sys
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
import asyncio
import time
import httpx
import uuid
from pathlib import Path

_project_root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if os.path.isdir(os.path.join(_project_root, "hot_keywords")) and _project_root not in sys.path:
    sys.path.append(_project_root)

from auth import auth_router
from api_routes import api_router
from main import process_batch
from scheduler import start_scheduler, run_initial_fetch

from fastapi.staticfiles import StaticFiles

app = FastAPI(title="M-Domain Processor API")

# 挂载 static 目录，用于提供生成的配图访问
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有源（开发环境）
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(api_router, prefix="/api", tags=["api"])


@app.on_event("startup")
async def startup_event():
    """启动时初始化定时任务并立即获取一次数据"""
    start_scheduler()
    run_initial_fetch()

INPUT_DIR = "./input_zip"

@app.post("/api/upload_zip")
async def upload_zip(file: UploadFile = File(...)):
    """
    接收外网收集器传来的 ZIP 文件并保存到 input_zip 目录。
    保存后，watcher.py 会自动检测并触发后续的大模型处理流程。
    """
    if not file.filename.endswith('.zip'):
        raise HTTPException(status_code=400, detail="Only .zip files are allowed")

    os.makedirs(INPUT_DIR, exist_ok=True)
    
    file_path = os.path.join(INPUT_DIR, file.filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return {"success": True, "message": f"File {file.filename} uploaded successfully to {INPUT_DIR}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")

MANUAL_INPUT_DIR = "./input_zip_manual"

@app.post("/api/upload_zip_manual")
async def upload_zip_manual(file: UploadFile = File(...)):
    """
    接收手动触发产生的 ZIP，保存在 input_zip_manual。
    不被 watcher.py 监听，而是由 stream 接口统一编排。
    """
    if not file.filename.endswith('.zip'):
        raise HTTPException(status_code=400, detail="Only .zip files are allowed")

    os.makedirs(MANUAL_INPUT_DIR, exist_ok=True)
    file_path = os.path.join(MANUAL_INPUT_DIR, file.filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return {"success": True, "message": f"Manual file {file.filename} uploaded successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")

pipeline_tasks = {}

@app.post("/api/trigger-pipeline-stream")
async def trigger_pipeline_stream():
    """
    一键触发完整流程并返回任务 ID。
    不再使用 SSE，改用轮询模式防止超时断开和进程阻塞导致的卡死。
    """
    task_id = str(uuid.uuid4())
    pipeline_tasks[task_id] = {
        "status": "running",
        "current_step": 0, # 0: 准备, 1: 采集, 2: 一轮分析, 3: 二轮分析, 4: AI审核, 5: 完成
        "progress": 0,    # 0-100
        "step_info": "初始化任务...",
        "logs": ["[Orchestrator] 开始连接外网收集器..."],
    }
    
    asyncio.create_task(run_pipeline_orchestrator(task_id))
    return {"task_id": task_id}

@app.get("/api/pipeline-status/{task_id}")
async def get_pipeline_status(task_id: str, offset: int = 0):
    """
    获取任务状态和新日志
    """
    task = pipeline_tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
        
    new_logs = task["logs"][offset:]
    return {
        "status": task["status"],
        "current_step": task.get("current_step", 0),
        "progress": task.get("progress", 0),
        "step_info": task.get("step_info", ""),
        "logs": new_logs,
        "next_offset": offset + len(new_logs)
    }

async def run_pipeline_orchestrator(task_id: str):
    task = pipeline_tasks[task_id]
    collector_url = os.getenv("OUTER_COLLECTOR_URL", "http://localhost:8002")
    upload_target = os.getenv("M_DOMAIN_MANUAL_API_URL", "http://localhost:8001/api/upload_zip_manual")
    
    zip_filename = None
    c_task_id = None
    
    try:
        # 1. 触发外网采集
        task["current_step"] = 1
        task["step_info"] = "正在唤醒爬虫节点..."
        task["progress"] = 5
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(f"{collector_url}/api/collect/start", params={"m_domain_url": upload_target})
            resp.raise_for_status()
            c_task_id = resp.json()["task_id"]
            
        # 2. 轮询外网采集状态
        c_offset = 0
        while True:
            await asyncio.sleep(2)
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(f"{collector_url}/api/collect/status/{c_task_id}", params={"offset": c_offset})
                if resp.status_code == 200:
                    data = resp.json()
                    for log in data["logs"]:
                        task["logs"].append(f"[Collector] {log}")
                        # 简单通过日志推断进度
                        if "抓取内容" in log:
                            task["step_info"] = "正在抓取最新资讯..."
                            task["progress"] = min(90, task["progress"] + 15)
                        elif "保存至" in log:
                            task["step_info"] = "正在打包采集结果..."
                            task["progress"] = 95
                        elif "正在上传" in log:
                            task["step_info"] = "正在回传数据至处理中心..."
                            task["progress"] = 98
                    c_offset = data["next_offset"]
                    if data["status"] in ["completed", "failed"]:
                        zip_filename = data.get("zip_name")
                        break
    except Exception as e:
        task["step_info"] = "连接收集器失败"
        task["logs"].append(f"[Orchestrator] 连接收集器失败或发生异常: {str(e)}")
        task["status"] = "failed"
        return
        
    if not zip_filename:
        task["step_info"] = "未获取到数据包"
        task["logs"].append("[Orchestrator] 流程中止：未获取到 ZIP 文件名")
        task["status"] = "failed"
        return
        
    # 确保文件已经写入完成
    zip_path = os.path.join(MANUAL_INPUT_DIR, zip_filename)
    wait_count = 0
    while not os.path.exists(zip_path) and wait_count < 10:
        await asyncio.sleep(1)
        wait_count += 1
        
    if not os.path.exists(zip_path):
        task["step_info"] = "文件回传丢失"
        task["logs"].append(f"[Orchestrator] 流程中止：未在服务器找到对应的上传文件 {zip_filename}")
        task["status"] = "failed"
        return
        
    task["logs"].append(f"[Orchestrator] 收到文件 {zip_filename}，开始执行大模型分析与审核流程...")
    
    log_queue = asyncio.Queue()
    
    # 在后台 Task 中运行 process_batch
    process_task = asyncio.create_task(process_batch(zip_path, log_queue=log_queue))
    
    task["current_step"] = 2
    task["progress"] = 0
    task["step_info"] = "开始解析数据包..."
    
    while not process_task.done():
        try:
            # 每隔 0.5 秒从队列读取日志
            msg = await asyncio.wait_for(log_queue.get(), timeout=0.5)
            task["logs"].append(f"[Processor] {msg}")
            
            # 解析 m_domain_processor 的日志更新进度
            if "Step 1.5" in msg and "Extracting content" in msg:
                task["current_step"] = 2
                task["step_info"] = "大模型过滤杂音提取正文中..."
                try:
                    parts = msg.split("Extracting content ")[1].split(":")
                    idx_str = parts[0].strip()
                    curr, total = map(int, idx_str.split("/"))
                    task["progress"] = int((curr / total) * 100)
                except:
                    pass
            elif "Step 1" in msg and "Analyzing article" in msg:
                task["current_step"] = 3
                task["step_info"] = "大模型逐篇分类打标中..."
                try:
                    parts = msg.split("Analyzing article ")[1].split(":")
                    idx_str = parts[0].strip()
                    curr, total = map(int, idx_str.split("/"))
                    task["progress"] = int((curr / total) * 100)
                except:
                    pass
            elif "Articles grouped" in msg:
                task["current_step"] = 4
                task["progress"] = 10
                task["step_info"] = "内容聚合与分发中..."
            elif "Step 2 -" in msg and "Generating report" in msg:
                task["current_step"] = 4
                task["step_info"] = "大模型研报深度生成中..."
                task["progress"] = min(90, task["progress"] + 15)
            elif "Step 2.5" in msg and "Generating cover image" in msg:
                task["current_step"] = 5
                task["step_info"] = "大模型智能配图生成中..."
                try:
                    parts = msg.split("Generating cover image ")[1].split(" ")[0]
                    curr, total = map(int, parts.split("/"))
                    task["progress"] = int((curr / total) * 100)
                except:
                    task["progress"] = min(95, task["progress"] + 10)
            elif "Report rejected" in msg or "Report saved" in msg:
                task["current_step"] = 6
                task["step_info"] = "大模型价值观与内容风控审核中..."
                task["progress"] = min(99, task["progress"] + 10)
                
        except asyncio.TimeoutError:
            # yield control to event loop
            await asyncio.sleep(0.1)
            continue
        except Exception as e:
            task["logs"].append(f"[Orchestrator] 读取日志发生异常: {str(e)}")
            
    # 任务完成后，清空队列里剩余的日志
    while not log_queue.empty():
        msg = log_queue.get_nowait()
        task["logs"].append(f"[Processor] {msg}")
        
    # 将文件移动到 archive
    archive_dir = "./archive_zip"
    os.makedirs(archive_dir, exist_ok=True)
    try:
        shutil.move(zip_path, os.path.join(archive_dir, f"manual_{int(time.time())}_{zip_filename}"))
    except Exception as e:
        task["logs"].append(f"[Orchestrator] 归档文件失败: {str(e)}")
    
    task["logs"].append("[Orchestrator] 所有流程执行完毕！")
    task["current_step"] = 7
    task["progress"] = 100
    task["step_info"] = "流程执行完毕"
    task["status"] = "completed"

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
