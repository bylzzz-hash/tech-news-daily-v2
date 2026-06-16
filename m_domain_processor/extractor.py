import os
import zipfile
import json
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

def extract_and_load_data(zip_file_path: str, extract_to_dir: str) -> List[Dict[str, Any]]:
    """
    解压外部传入的 ZIP 文件，并读取其中的 JSON 数据
    """
    if not os.path.exists(zip_file_path):
        logger.error(f"ZIP file not found: {zip_file_path}")
        return []

    os.makedirs(extract_to_dir, exist_ok=True)
    
    json_data = []
    
    try:
        with zipfile.ZipFile(zip_file_path, 'r') as zip_ref:
            # 解压所有文件
            zip_ref.extractall(extract_to_dir)
            logger.info(f"Extracted {zip_file_path} to {extract_to_dir}")
            
            # 寻找 JSON 数据文件
            for filename in zip_ref.namelist():
                if filename.endswith(".json") and "raw_news_data" in filename:
                    json_file_path = os.path.join(extract_to_dir, filename)
                    with open(json_file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        if isinstance(data, list):
                            json_data.extend(data)
                            logger.info(f"Loaded {len(data)} articles from {filename}")
                            
    except Exception as e:
        logger.error(f"Error processing ZIP file {zip_file_path}: {e}")
        
    return json_data
