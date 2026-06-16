import time
import random
import json
import re
import httpx

async def call_new_llm_api(task_type: int, **kwargs):
    url = "http://10.142.135.57:8000/sxzypt/scene_gateway/810c916fd22845418b85fb2ce50fb891"
    
    timestamp = str(int(time.time() * 1000))
    random_suffix = str(random.randint(100000, 999999))
    request_id = f"{timestamp}{random_suffix}"
    
    headers = {
        "AuthToken": "5a0506aee0df4dbe8375a76f1fe420ee"
    }
    
    data = {
        "keyword": "1",
        "requestId": request_id,
        "task_type": task_type
    }
    
    # Add kwargs to data
    for k, v in kwargs.items():
        if v is not None:
            data[k] = v  # 保持原类型，不再强制转为 str，以支持数字或数组等 JSON 类型
            
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            # 修改为 json=data，发送 application/json 格式的请求体
            response = await client.post(url, headers=headers, json=data)
            response.raise_for_status()
            
            resp_json = response.json()
            if resp_json.get('errCode') == 0 and 'data' in resp_json:
                business_data = resp_json['data']
                if business_data.get('code') == 200 and 'data' in business_data:
                    raw_content = business_data['data']
                    clean_content = raw_content.strip()
                    clean_content = re.sub(r'^```(json|python|html)?\s*', '', clean_content, flags=re.IGNORECASE)
                    clean_content = re.sub(r'\s*```$', '', clean_content)
                    return clean_content
                else:
                    print(f"API Business Error: {business_data}")
                    raise Exception(f"API Business Error: {business_data}")
            else:
                print(f"API Gateway Error: {resp_json}")
                raise Exception(f"API Gateway Error: {resp_json}")
        except Exception as e:
            print(f"Failed to call new LLM API: {e}")
            raise e
