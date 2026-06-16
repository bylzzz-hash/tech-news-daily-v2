import httpx
import logging
import json
import time
import random
import base64
import os
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# 使用低代码平台网关地址
OA_API_URL = "http://10.142.135.57:8000/sxzypt/scene_gateway/4f21540f828f4921b55382c3ce214d2d"

def _resolve_image_path(image_value: str) -> str | None:
    if not image_value:
        return None
    if os.path.isabs(image_value) and os.path.exists(image_value):
        return image_value
    if image_value.startswith("/static/"):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        local_path = os.path.normpath(os.path.join(base_dir, image_value.lstrip("/")))
        if os.path.exists(local_path):
            return local_path
    if os.path.exists(image_value):
        return image_value
    return None

def _image_file_to_base64(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")

def _resolve_image_to_base64(image_value: str) -> str:
    """把单个图片值（路径或 base64）统一转为 base64 字符串"""
    if not image_value:
        return ""
    resolved_path = _resolve_image_path(str(image_value))
    if resolved_path:
        try:
            return _image_file_to_base64(resolved_path)
        except Exception as e:
            logger.error(f"Failed to base64 encode image: {resolved_path}, error={e}")
            return ""
    return str(image_value)


def build_oa_payload_data(articles: List[Dict[str, Any]]) -> Dict[str, Any]:
    payload_data: Dict[str, Any] = {"aiNewsList": []}
    for art in articles:
        # 兼容两种字段名：images(数组) 优先，其次 image(单字符串)
        raw_images = art.get("images", [])
        if not raw_images and art.get("image"):
            raw_images = [art["image"]]
        images = [_resolve_image_to_base64(img) for img in raw_images if img]

        safe_art = {
            "typeName": str(art.get("typeName", "默认分类"))[:50],
            "title": str(art.get("title", "无标题"))[:50],
            "content": str(art.get("content", "")),
            "contactName": str(art.get("contactName", "未知来源"))[:20],
            "tag": str(art.get("tag", "")),
            "publishTime": str(art.get("publishTime", "")),
            "images": images
        }
        payload_data["aiNewsList"].append(safe_art)
    return payload_data

async def push_to_oa(articles: List[Dict[str, Any]]) -> bool:
    """
    将处理后的文章列表批量推送到 OA 平台
    
    通过低代码平台网关接口调用，使用 keyword 传递 JSON 字符串
    
    期望的 articles 单个元素格式：
    {
        "typeName": "分类名称", # String, 50
        "title": "标题",       # String, 50
        "content": "内容",     # String, 不定长
        "contactName": "来源", # String, 20
        "tag": "标签",         # String, 不定长
        "publishTime": "发布时间",
        "image": "结构图Base64(PNG/JPG)"
    }
    """
    if not articles:
        logger.warning("No articles to push to OA.")
        return False
        
    logger.info(f"Pushing {len(articles)} articles to OA platform via Gateway...")
    
    timestamp = str(int(time.time() * 1000))
    random_suffix = str(random.randint(100000, 999999))
    request_id = f"{timestamp}{random_suffix}"
    
    headers = {
        "AuthToken": "5a0506aee0df4dbe8375a76f1fe420ee",
        "Content-Type": "application/json"
    }
    
    payload_data = build_oa_payload_data(articles)
    
    # 将完整的字典结构序列化为 JSON 字符串，并塞入外层 keyword 字段
    keyword_str = json.dumps(payload_data, ensure_ascii=False)
    
    gateway_data = {
        "keyword": keyword_str,
        "requestId": request_id
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(OA_API_URL, json=gateway_data, headers=headers)
            response.raise_for_status()
            
            resp_json = response.json()
            print(resp_json)
            
            # 1. 解析低代码平台网关外层格式 (code: 200)
            if resp_json.get('code') == 200 and 'data' in resp_json:
                business_data = resp_json['data']
                
                # 2. 解析工作流插件层 (workflow_node_plugin) 返回的状态
                if business_data.get('status') == 'success' and business_data.get('http_code') == 200:
                    
                    # 3. 解析最终目标业务系统(能力中心)的真实返回结果
                    api_response = business_data.get('api_response', {})
                    resp_code = api_response.get('respCode')
                    
                    # 通常 respCode 为 "00000" 表示业务处理成功
                    if resp_code == "00000":
                        logger.info("Successfully pushed to OA platform via Gateway.")
                        return True
                    else:
                        resp_desc = api_response.get('respDesc', '未知业务错误')
                        logger.error(f"OA target API returned error: respCode={resp_code}, respDesc={resp_desc}")
                        return False
                else:
                    logger.error(f"OA Gateway plugin execution failed: {business_data}")
                    return False
            else:
                logger.error(f"OA Gateway API returned error: {resp_json}")
                return False
                
    except Exception as e:
        logger.error(f"Failed to push to OA API: {e}")
        return False
