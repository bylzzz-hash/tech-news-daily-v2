#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: llm_api.py
描述: 调用大模型的API，参数详见config.yaml
"""
import json

from llm.llm_MaaS import LLM_MAAS
from llm.llm_OpenAI import LLM_OpenAI
from utils import config_buss, private_key, CURRENT_ENV


def infra_model_update(model_obj):
    global API_KEY, BASE_URL, MODEL_TYPE
    API_KEY = model_obj.get('API_KEY')
    BASE_URL = model_obj.get('BASE_URL')
    MODEL_TYPE = model_obj.get('MODEL_TYPE')
    print("updated model_type is ", MODEL_TYPE)

# 获取大模型的参数配置
def get_llm_config(reasoning_flag=False):
    if reasoning_flag:
        model_name = config_buss.get('REASONING_LLM_SITU', "QWEN")
    else:
        model_name = config_buss.get('COMMON_LLM_SITU', "QWEN")
    api_key = private_key.get(f'{model_name.upper()}_API_KEY', "") if private_key.get(f'{model_name.upper()}_API_KEY', "") else private_key.get('KEY', "")
    base_url = config_buss.get('MODELS', "").get(model_name, "").get('BASE_URL', "")
    model_type = config_buss.get('MODELS', "").get(model_name, "").get('MODEL_TYPE', "")
    revoke_type =  config_buss.get('MODELS', "").get(model_name, "").get('REVOKE_TYPE', "")

    return api_key, base_url, model_type, revoke_type
def stream_out(response_message):
    res_trunk = json.dumps(response_message, ensure_ascii=False)
    return f"data: {res_trunk}\n\n"
def general_chat(query, task_id):
    llm_api = LLMAPIFactory.create_api()
    print(query)
    res = llm_api.stream_chat(query[1:])
    for re in res:
        content_item = {
            'content_type': 'text',
            'content': re,
            'id': f'{task_id}',
            'status': 'generating'  # if i < 4 else 'finished'
        }
        # contents_list.append(content_item)

        # 每个content单独发送，update_flag为False
        content = {
            'task_id': f'{task_id}',
            'update_flag': False,
            'contents': [content_item],
            'more_questions': [],
            'code': 200,
            'error': ''
        }
        yield stream_out(content)

class LLMAPIFactory:
    @staticmethod
    def create_OpenAI():
        API_KEY, BASE_URL, MODEL_TYPE, REVOKE_TYPE = get_llm_config()
        if REVOKE_TYPE:
            return LLM_MAAS(API_KEY, BASE_URL, MODEL_TYPE, str(REVOKE_TYPE))
        return LLM_OpenAI(API_KEY, BASE_URL, MODEL_TYPE)

    @staticmethod
    def create_MaaS():
        API_KEY, BASE_URL, MODEL_TYPE, REVOKE_TYPE = get_llm_config()
        if not REVOKE_TYPE:
            return LLM_OpenAI(API_KEY, BASE_URL, MODEL_TYPE)
        return LLM_MAAS(API_KEY, BASE_URL, MODEL_TYPE, str(REVOKE_TYPE))

    @staticmethod
    def create_api():
        if CURRENT_ENV == "local":
            return LLMAPIFactory.create_OpenAI()
        else:
            return LLMAPIFactory.create_MaaS()


if __name__ == "__main__":
    llm_api = LLMAPIFactory.create_api()
    res = llm_api.stream_chat("你好")
    for i in res:
        print(i)
