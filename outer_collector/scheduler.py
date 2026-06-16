import asyncio
import schedule
import time
import datetime
from main_collector import main as collect_main
from upload_client import upload_to_m_domain
import logging
import os

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [Scheduler] - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 配置 M 域的上传接口地址
M_DOMAIN_API_URL = os.environ.get("M_DOMAIN_API_URL", "http://localhost:8001/api/upload_zip")

def run_task():
    """
    定时任务主流程：
    1. 触发 main_collector 抓取数据并打包成 zip。
    2. 将生成的 zip 通过 API 上传到 M 域。
    """
    logger.info("=== 启动定时数据收集任务 ===")
    try:
        # 1. 运行收集器并获取生成的 ZIP 路径
        # 由于 main_collector 的 main 是 async 的，需要用 asyncio 运行
        zip_path = asyncio.run(collect_main())
        
        if not zip_path or not os.path.exists(zip_path):
            logger.error("收集器未返回有效的 ZIP 文件路径，任务中止。")
            return
            
        logger.info(f"数据收集完毕，准备上传 ZIP 文件: {zip_path}")
        
        # 2. 上传到 M 域服务器
        upload_to_m_domain(zip_path, M_DOMAIN_API_URL)
        logger.info("=== 定时数据收集任务圆满完成 ===")
        
    except Exception as e:
        logger.error(f"定时任务执行过程中发生错误: {e}")

def start_scheduler():
    """
    启动调度器。这里配置每天定时执行的频率。
    """
    # 每天早上 8:00 触发一次
    schedule.every().day.at("08:00").do(run_task)
    
    # 你也可以配置其他频率，例如每隔 2 小时：
    # schedule.every(2).hours.do(run_task)
    
    logger.info("外网收集器定时任务调度已启动...")
    logger.info("当前调度计划: 每天 08:00 执行一次。")
    
    while True:
        schedule.run_pending()
        time.sleep(1)

if __name__ == "__main__":
    # 可以通过传递参数立即执行一次测试
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--now":
        run_task()
    else:
        start_scheduler()