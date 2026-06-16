#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
描述: 通用函数调用
"""
import base64
import io
import json
import uuid
from datetime import datetime

import yaml
from PIL import Image
import os

import requests
import xml.etree.ElementTree as ET
from requests.exceptions import RequestException

# 生成任务id，默认是task_20250101111122_39nf
def create_task_id(toggle="task") -> str:
    return toggle+"_" + get_timestamp() + "_" + str(uuid.uuid4())[:4]

# 获取当前的时间戳：202512120111
def get_timestamp():
    now = datetime.now()
    timestamp_str = now.strftime("%Y%m%d%H%M%S")
    return timestamp_str

# 通用方法, 根据环境加载配置
def load_global_config(config_path):
    with open(config_path, 'r', encoding='utf-8') as file:
        config = yaml.safe_load(file)
    return config

def parse_model_output(json_data):
    """
    解析大模型输出的 JSON 数据，并提供一些基本的解析功能。

    :param json_data: 大模型输出的 JSON 字符串或已解析的 JSON 对象
    :return: 解析后的数据结构（列表）
    """
    # 如果输入是 JSON 字符串，先将其解析为 Python 对象
    if "```" in json_data:
        json_data = json_data.replace("```json", "").replace("```", "")
    if isinstance(json_data, str):
        try:
            parsed_data = json.loads(json_data)
        except json.JSONDecodeError as e:
            raise ValueError(f"无效的 JSON 数据: {e}")
    elif isinstance(json_data, list):
        parsed_data = json_data
    else:
        raise TypeError("输入数据必须是 JSON 字符串或已解析的 JSON 列表")

    # 检查解析后的数据是否符合预期格式
    if not all(isinstance(item, dict) for item in parsed_data):
        raise ValueError("JSON 数据格式不正确，每个任务应为字典对象")

    required_keys = {"schedule_id", "target_agent", "task_content"}
    for task in parsed_data:
        if not required_keys.issubset(task.keys()):
            raise ValueError(f"任务缺少必要字段: {required_keys - set(task.keys())}")

    return parsed_data


import re


def stream_incremental_parser(full_text):
    """
    流式增量解析器：支持同时解析多个已存在或正在生成的 <task> 块
    """
    # 1. 寻找所有的 <task> 块内容
    # 使用 split 将文本按 <task> 切分，第一个元素通常是空字符串或前置废话，舍弃
    blocks = full_text.split("<task>")[1:]

    model_output = []

    for block in blocks:
        # 为当前块创建一个任务对象
        current_task = {
            "schedule_id": None,
            "target_agent": None,
            "task_content": ""
        }

        # 2. 在当前 block 内部进行局部搜索 (非全局 full_text)
        # 提取 id：匹配 <id> 到 </id> 之间，或到字符串末尾
        id_match = re.search(r'<id>(.*?)(?:</id>|$)', block, re.S)
        if id_match:
            current_task["schedule_id"] = id_match.group(1).strip().split("<")[0]

        # 提取 agent
        agent_match = re.search(r'<agent>(.*?)(?:</agent>|$)', block, re.S)
        if agent_match:
            current_task["target_agent"] = agent_match.group(1).strip().split("<")[0]

        # 提取 content
        content_match = re.search(r'<content>(.*?)(?:</content>|$)', block, re.S)
        if content_match:
            # 这里的 .split("</content>")[0] 确保了即使 content 已闭合，
            # 后面跟着的 </task> 等杂质也不会被计入内容
            content_text = content_match.group(1).split("</content>")[0]
            current_task["task_content"] = content_text.strip().split("<")[0]
        if current_task["task_content"]:
            model_output.append(current_task)

    return model_output

def filter_tasks(parsed_data, schedule_id=None, target_agent=None):
    """
    根据 `schedule_id` 或 `target_agent` 筛选任务。

    :param parsed_data: 已解析的 JSON 数据（列表）
    :param schedule_id: 要筛选的任务 ID（可选）
    :param target_agent: 要筛选的目标代理（可选）
    :return: 符合条件的任务列表
    """
    filtered_tasks = []
    for task in parsed_data:
        if (schedule_id is None or int(task["schedule_id"]) == schedule_id) and \
           (target_agent is None or task["target_agent"] == target_agent):
            filtered_tasks.append(task)
    return filtered_tasks



def image_to_base64(image_path):
    """
    将指定路径的图片转换为Base64编码
    """
    with open(image_path, "rb") as image_file:
        image_data = Image.open(image_file)
        buffer = io.BytesIO()
        image_data.save(buffer, format='PNG')  # 这里假设保存为PNG格式，你也可以根据图片原格式调整
        img_bytes = buffer.getvalue()
    base64_data = base64.b64encode(img_bytes).decode('utf-8')
    if os.path.exists(image_path):
        os.remove(image_path)
    return base64_data

# 读取 config.yaml 文件
config = load_global_config('configs/config.yaml')
config_buss = None  # redis，pgsql，llm等参数 都通过该属性
private_key = None
CURRENT_ENV = config.get("CURRENT_ENV", "local")
PROVINCE_DEV = config.get("PROVINCE_DEV", "")
if CURRENT_ENV == "local":
    config_buss = load_global_config('configs/config.yaml')
    private_key = load_global_config('configs/private_key.yaml')
else :
    config_buss = load_global_config(f'src/businesses/{str(PROVINCE_DEV).lower()}/config.yaml')
    private_key = load_global_config(f'src/businesses/{str(PROVINCE_DEV).lower()}/private_key.yaml')

def get_key():
    return private_key.get("KEY", "") if private_key.get("KEY", "") else private_key.get(f"{config_buss.get('COMMON_LLM_TYPE', 'QWEN')}_API_KEY", "")


def is_rss_feed(url: str) -> tuple[bool, str]:
    """
    判断一个网址是否是 RSS 源

    Args:
        url: 待检测的网址

    Returns:
        tuple: (是否是RSS源, 判定原因/错误信息)
    """
    # 设置请求头，模拟浏览器访问，避免被部分网站拒绝
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    try:
        # 发送GET请求，设置超时时间，避免长时间等待
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()  # 抛出HTTP错误（如404、500等）

        # 第一步：检查Content-Type响应头
        content_type = response.headers.get('Content-Type', '').lower()
        if 'xml' in content_type or 'rss' in content_type or 'atom' in content_type:
            # 第二步：解析XML内容，检查RSS特征标签
            try:
                # 解析XML
                root = ET.fromstring(response.content)

                # RSS 2.0 特征: <rss> 根标签，包含 <channel>
                if root.tag == 'rss' and root.find('.//channel') is not None:
                    return True, "符合RSS 2.0格式规范"

                # Atom 格式特征: <feed> 根标签（可能带命名空间）
                # 处理带命名空间的Atom格式
                ns = {'atom': 'http://www.w3.org/2005/Atom'}
                if root.tag.endswith('}feed') or root.find('.//atom:entry', ns) is not None:
                    return True, "符合Atom格式规范（RSS的一种）"

                # 检查是否包含RSS核心标签
                if root.find('.//item') is not None or root.find('.//title') is not None:
                    return True, "包含RSS核心标签，判定为RSS源"

            except ET.ParseError:
                # XML解析失败，说明不是标准RSS格式
                return False, "内容无法解析为XML格式，不是RSS源"

        # Content-Type不包含XML/RSS标识
        return False, f"响应类型为{content_type}，不包含RSS/XML特征"

    except RequestException as e:
        # 请求失败（网络错误、超时、404等）
        return False, f"请求失败: {str(e)}"


if __name__ == "__main__":
    # 测试用的RSS源地址
    test_urls = [
        "https://plink.anyfeeder.com/zaobao/realtime/world",  # 知乎RSS源（有效）
        "https://www.v2ex.com/index.xml",  # Python官方博客RSS（有效）
        "https://www.ithome.com/rss/",  # 普通网站（无效）
    ]

    for url in test_urls:
        print(f"\n检测网址: {url}")
        is_rss, reason = is_rss_feed(url)
        print(f"是否为RSS源: {is_rss}")
        print(f"判定原因: {reason}")
