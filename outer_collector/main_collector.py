import asyncio
import os
import json
import inspect
import importlib
import subprocess
import sys
from datetime import datetime
import uuid
import feedparser
from manage_spider import generate_from_config

# 确保能引入 outer_collector 内部的模块
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from other_sources.base_process import BaseProcess

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "collected_data")
os.makedirs(DATA_DIR, exist_ok=True)

# 如果需要保存快照
SNAPSHOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshots")
os.makedirs(SNAPSHOT_DIR, exist_ok=True)

def run_browser_scraper_process(url: str) -> tuple[str, str]:
    script_path = os.path.join(os.path.dirname(__file__), "snapshot_cli.py")

    try:
        # 我们现在只传递 url，不传递 filepath 也不生成 PDF
        result = subprocess.run(
            [sys.executable, script_path, url],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=230
        )

        if result.returncode == 0 and "SUCCESS" in result.stdout:
            extracted_text = ""
            if "---TEXT_START---" in result.stdout and "---TEXT_END---" in result.stdout:
                try:
                    start = result.stdout.find("---TEXT_START---") + len("---TEXT_START---")
                    end = result.stdout.find("---TEXT_END---")
                    extracted_text = result.stdout[start:end].strip()
                except Exception as e:
                    print(f"解析网页输出文本出错: {e}")

            return None, extracted_text
        else:
            print(f"网页内容抓取失败 {url}。")
            return None, None
    except Exception as e:
        print(f"抓取进程出错 {url}: {e}")
        return None, None

async def fetch_content(url: str):
    loop = asyncio.get_event_loop()
    _, content_text = await loop.run_in_executor(None, run_browser_scraper_process, url)
    return {
        "pdf_filename": None,
        "content_text": content_text
    }

async def collect_from_spiders():
    results = []
    sources_dir = os.path.join(os.path.dirname(__file__), "other_sources")
    
    # 动态加载所有爬虫
    for filename in os.listdir(sources_dir):
        if filename.startswith("spider_") and filename.endswith(".py"):
            module_name = filename[:-3]
            try:
                module = importlib.import_module(f"other_sources.{module_name}")
                spider_classes = [
                    obj for name, obj in inspect.getmembers(module, inspect.isclass)
                    if issubclass(obj, BaseProcess) and obj != BaseProcess
                ]
                
                for spider_cls in spider_classes:
                    spider_instance = spider_cls()
                    spider_name = getattr(spider_cls, "spider_name", module_name)
                    print(f"启动爬虫: {spider_name}")
                    
                    items = spider_instance.crawl()
                    if not items:
                        print(f"爬虫 {spider_name} 未获取到文章")
                        continue
                    
                    # 为了快速验证全流程，全局限制爬虫总共只抓取 10 篇文章
                    spider_count = 0
                    for item in items:
                        if spider_count >= 4:
                            print(f"【测试模式】爬虫 {spider_name} 已达到单脚本 4 条数据限制，停止该爬虫抓取。")
                            break

                        if len(results) >= 20:
                            print("【测试模式】已达到全局 20 篇文章限制，停止抓取后续文章。")
                            return results

                        link = item.get("link")
                        title = item.get("title", "无标题")
                        spider_content = item.get("raw_content", None)
                        if not link:
                            continue
                        
                        print(f"正在抓取内容: {title} ({link})")
                        content_data = await fetch_content(link)
                        
                        # 如果爬虫自带了正文，则优先使用爬虫的正文（防止快照被反爬拦截）
                        final_content = spider_content if spider_content else content_data["content_text"]
                        
                        results.append({
                            "source_type": "spider",
                            "source_name": spider_name,
                            "title": title,
                            "url": link,
                            "raw_content": final_content,
                            "pdf_filename": content_data["pdf_filename"],
                            "collected_at": datetime.now().isoformat()
                        })
                        spider_count += 1
                        
            except Exception as e:
                print(f"加载爬虫模块 {module_name} 失败: {e}")

    return results

async def collect_from_rss(rss_urls):
    results = []
    for feed_url in rss_urls:
        print(f"解析RSS源: {feed_url}")
        try:
            parsed = feedparser.parse(
                feed_url,
                agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            for item in parsed.entries[:2]: # 限制每个源抓取前2条（测试模式）
                if len(results) >= 2:
                    print("【测试模式】已达到 RSS 全局 2 篇文章限制，停止抓取后续文章。")
                    return results
                    
                title = item.get("title", "无标题")
                link = item.get("link")
                if not link:
                    continue
                
                print(f"正在抓取RSS内容: {title} ({link})")
                content_data = await fetch_content(link)
                
                results.append({
                    "source_type": "rss",
                    "source_name": getattr(parsed.feed, "title", "未知RSS源"),
                    "title": title,
                    "url": link,
                    "raw_content": content_data["content_text"],
                    "pdf_filename": content_data["pdf_filename"],
                    "collected_at": datetime.now().isoformat()
                })
        except Exception as e:
            print(f"RSS源 {feed_url} 处理失败: {e}")
            
    return results

async def main():
    print("开始外网数据采集流程...")
    
    # 0. 自动扫描配置并生成缺失的爬虫脚本
    print("检查是否有需要生成的新爬虫...")
    await generate_from_config()
    print("爬虫检查完成。")
    
    all_data = []
    
    # 1. 运行所有自定义爬虫
    spider_data = await collect_from_spiders()
    all_data.extend(spider_data)
    
    # 2. 运行RSS抓取 (可以从一个本地配置文件读取列表)
    # 假设有个 rss_sources.json
    rss_config_path = os.path.join(os.path.dirname(__file__), "rss_sources.json")
    if os.path.exists(rss_config_path):
        with open(rss_config_path, "r", encoding="utf-8") as f:
            rss_urls = json.load(f)
            rss_data = await collect_from_rss(rss_urls)
            all_data.extend(rss_data)
            
    # 3. 保存到本地文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_filename = f"raw_news_data_{timestamp}.json"
    output_path = os.path.join(DATA_DIR, output_filename)
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)
        
    print(f"采集完成！共收集 {len(all_data)} 条数据，已保存至: {output_path}")

    # 将 JSON 和 Snapshots 打包为 ZIP 
    zip_filename = f"raw_news_data_{timestamp}.zip"
    zip_path = os.path.join(DATA_DIR, zip_filename)
    
    import zipfile
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(output_path, arcname=output_filename)
                    
    print(f"打包完成！ZIP 文件已保存至: {zip_path}")
    return zip_path

if __name__ == "__main__":
    asyncio.run(main())
