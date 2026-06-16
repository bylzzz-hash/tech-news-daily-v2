import os
import time
import shutil
import asyncio
import logging
from dotenv import load_dotenv
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ================= 配置区域 =================
INPUT_DIR = "./input_zip"      # 监控的新压缩包接收目录
ARCHIVE_DIR = "./archive_zip"  # 处理完成后的归档备份目录

# 从 .env.local 读取 APP_ENV
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env.local')
load_dotenv(env_path)

# 导入现有的处理主函数
from main import process_batch
# ============================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [Watcher] - %(levelname)s - %(message)s'
)
logger = logging.getLogger("zip_watcher")

def wait_for_file_ready(file_path, timeout=60):
    """
    等待文件写入完成。
    原理：每秒检查一次文件大小，如果连续两次大小一致且大于0，说明文件已复制完毕。
    """
    historical_size = -1
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            current_size = os.path.getsize(file_path)
            if current_size == historical_size and current_size > 0:
                return True
            historical_size = current_size
            time.sleep(1)  # 等待1秒后再次检查
        except Exception:
            # 文件可能正在被系统独占锁定，继续等待
            time.sleep(1)
            
    return False

class ZipHandler(FileSystemEventHandler):
    def process_file(self, file_path):
        # 只处理 .zip 文件
        if not file_path.lower().endswith('.zip'):
            return
            
        logger.info(f"检测到新的 ZIP 文件: {file_path}")
        
        # 1. 防冲突：等待文件完全复制进目录
        if not wait_for_file_ready(file_path):
            logger.error(f"等待文件就绪超时，跳过处理: {file_path}")
            return
            
        logger.info(f"文件已就绪，开始执行分析推送流程: {file_path}")
        
        # 2. 调用原有核心业务逻辑
        try:
            # 运行异步的 process_batch
            asyncio.run(process_batch(file_path))
            logger.info(f"文件处理完成: {file_path}")
            
            # 3. 处理完成后归档文件
            filename = os.path.basename(file_path)
            # 加上时间戳前缀，防止重名覆盖
            archive_path = os.path.join(ARCHIVE_DIR, f"{int(time.time())}_{filename}")
            shutil.move(file_path, archive_path)
            logger.info(f"文件已归档至: {archive_path}")
            
        except Exception as e:
            logger.error(f"处理文件 {file_path} 时发生异常: {e}")

    def on_created(self, event):
        # 当有新文件创建时触发
        if not event.is_directory:
            self.process_file(event.src_path)
            
    def on_moved(self, event):
        # 当有文件被移动/重命名到该目录时触发
        if not event.is_directory:
            self.process_file(event.dest_path)

def start_watching():
    # 确保目录存在
    os.makedirs(INPUT_DIR, exist_ok=True)
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    
    event_handler = ZipHandler()
    observer = Observer()
    # 设置监控的目录，不递归子目录
    observer.schedule(event_handler, path=INPUT_DIR, recursive=False)
    
    logger.info(f"已启动目录监控，正在监听: {os.path.abspath(INPUT_DIR)}")
    observer.start()
    
    try:
        # 保持主线程运行
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在停止监控...")
        observer.stop()
    observer.join()

if __name__ == "__main__":
    start_watching()
