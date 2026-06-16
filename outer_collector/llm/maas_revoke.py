import json
import os
import time

import requests



def generate_token(base_url):
    """
    调试用，发送固定信息的 POST 请求以生成 Token。
    返回生成的 Token 或 None。
    """
    url = base_url+"/api/user/register"
    payload = {
        "user_id": "87660",
        "user_name": "jichen",
        "province_code": "HQ",
        "business_unit": "WX"
    }
    headers = {
        "Content-Type": "application/json"
    }

    response = requests.post(url, json=payload, headers=headers)
    response_data = response.json()
    if response_data["code"] == "000000":
        return response_data.get("data", {}).get("token")
    return None

def generate_chat_id(base_url):
    """
    调试用，发送 POST 请求，使用生成的 Token 替换 Cookie 中的 auth 值。
    返回响应数据或 None。
    """
    # 用 generate_token 获取 Token
    token = generate_token(base_url)
    if not token:
        return None

    url = base_url+"/api/chat_service/create"
    headers = {
        "Cookie": f"auth={token}:87660;provinceCode=HQ;userSource=1",
        "Content-Type": "application/json"
    }

    payload = {}

    response = requests.post(url, json=payload, headers=headers)
    response_data = response.json()
    if response_data.get("code") == "000000":
        return response_data.get("data", {}).get("chat_id")
    return None


# 1 研究院 -- 九天
def revoke_llm_type1(message, base_url, incremental=True):
    cookie = generate_token(base_url)
    headers = {
        "Cookie": f"auth={cookie}:87660;provinceCode=HQ;userSource=1",
        "Content-Type": "application/json"
    }
    prompt = f"""
            <|im_start|>system
            You are a helpful assistant.<|im_end|>
            <|im_start|>user
            {message}
            <|im_end|>
            <|im_start|>assistant
            """
    payload = json.dumps({
        "model": "",
        "prompt": prompt,
        "max_tokens": 8192,
        "repetition_penalty": 1.02,
        "temperature": 0.001,
        "top_p": 0.7,
        "top_k": 10,
        "stream": True
    })
    url = base_url + "/api/v1/completions"
    response = requests.post(url, headers=headers, data=payload, timeout=900, stream=True)
    context = ""
    msg_old = ""
    for chunk in response.iter_content(chunk_size=1024):
        if chunk:
            chunk = chunk.decode("utf-8").strip().split("\n\n")
            # print(chunk)
            for msg in chunk:
                if msg == "data: [DONE]":
                    break
                msg = msg_old+msg
                try:
                    msg = msg.replace("data: ", "")
                    js = json.loads(f"{msg}")
                    message_chunk = js.get("content", {}).get("text", "")
                    if message_chunk:
                        # print("message_chunk: ", message_chunk)
                        if incremental:
                            yield message_chunk
                        else:
                            context+= message_chunk
                            yield context
                    msg_old = ""
                except Exception as e:
                    msg_old = msg

    # response_data = response.json()
    # answer = response_data.get("choices", {})[0].get("text", {})
    #
    # return answer

    # 2 maas部署的指令模型，如Qwen2.5-72B


def revoke_llm_type2(message, base_url, model_path, incremental=True):
    # prompt = f"""
    #         <|im_start|>system
    #         You are a helpful assistant.<|im_end|>
    #         <|im_start|>user
    #         {message}
    #         <|im_end|>
    #         <|im_start|>assistant
    #         """
    header = {"Content-Type": "application/json"}
    payload = json.dumps({
        "model": model_path,
        "messages": message,
        "max_tokens": 8000,
        "repetition_penalty": 1.02,
        "temperature": 0.5,
        "stream": "True"
    })
    context = ""

    response = requests.request("POST", base_url, headers=header, data=payload, stream=True, verify=False)
    for chunk in response.iter_content(chunk_size=1024):
        if chunk:
            chunk = chunk.decode("utf-8").strip().split("\n\n")
            # print(chunk)
            for msg in chunk:
                if msg == "data: [DONE]":
                    break
                msg = msg.replace("data: ", "")
                js = json.loads(f"{msg}")
                message_chunk = js.get("choices", {})[0].get("delta", {}).get("content", {})
                if message_chunk:
                    # print("message_chunk: ", message_chunk)
                    if incremental:
                        yield message_chunk
                    else:
                        context+= message_chunk
                        yield  context

    # 3 maas部署的推理模型，如DEEPSEEK_R1_DISTILL_QWEN_32B


def revoke_llm_type3(message, base_url, model_path, incremental=True):
    prompt = f"""
            <|im_start|>system
            You are a helpful assistant.<|im_end|>
            <|im_start|>user
            {message}
            <|im_end|>
            <|im_start|>assistant
            """
    # api_key = private_key.get(f"{}")
    header = {"Content-Type": "application/json"}
    payload = json.dumps({
        "model": model_path,
        "messages":message,
        "max_tokens": 8192,
        "repetition_penalty": 1.02,
        "temperature": 0.5,
        "stream": "True",
        "chat_template_kwargs":{"enable_thinking":False}
    })
    context = ""
    response = requests.request("POST", base_url, headers=header, data=payload, stream=True, verify=False)
    for chunk in response.iter_content(chunk_size=1024):
        if chunk:
            chunk = chunk.decode("utf-8").strip().split("\n\n")
            # print(chunk)
            for msg in chunk:
                if msg == "data: [DONE]":
                    break
                msg = msg.replace("data: ", "")
                js = json.loads(f"{msg}")
                message_chunk = js.get("choices", {})[0].get("delta", {}).get("content", {})
                if message_chunk:
                    if incremental:
                        yield message_chunk
                    else:
                        context+=message_chunk
                        yield context


# 4 使用vllm部署的推理模型，即返回的部分包括reasoning_content和content。
def revoke_llm_type4(message, base_url, model_path, incremental=True):
    header = {"Content-Type": "application/json"}
    payload = json.dumps({
        "model": model_path,
        "messages": message,
        "max_tokens": 8000,
        "repetition_penalty": 1.02,
        "temperature": 0.5,
        "stream": "True"
    })

    response = requests.request("POST", base_url, headers=header, data=payload, stream=True, verify=False)
    think_flag = False
    context = ""

    for chunk in response.iter_content(chunk_size=1024):
        if chunk:
            chunk = chunk.decode("utf-8").strip().split("\n\n")
            # print(chunk)
            for msg in chunk:
                if msg == "data: [DONE]":
                    break
                msg = msg.replace("data: ", "")
                js = json.loads(f"{msg}")
                think_chunk = js.get("choices", {})[0].get("delta", {}).get("reasoning_content", "")
                content_chunk = js.get("choices", {})[0].get("delta", {}).get("content", "")
                message_chunk = think_chunk + content_chunk
                if incremental:
                    if think_chunk and not think_flag:
                        think_flag = True
                        yield "<think>"
                    if content_chunk and think_flag:
                        think_flag = False
                        yield "</think>"
                    if message_chunk:
                        yield message_chunk
                else:
                    if think_chunk and not think_flag:
                        think_flag = True
                        context += "<think>"
                        yield context

                    if content_chunk and think_flag:
                        think_flag = False
                        context += "</think>"
                        yield context
                    if message_chunk:
                        context += message_chunk
                        yield context


# 江苏部署的大模型
def revoke_llm_type5(message, base_url, model_path,api_key="", incremental=True):
    header = {"Content-Type": "application/json",
              "Authorization": api_key}
    payload = json.dumps({
        "model": model_path,
        "messages": message,
        "max_tokens": 8192,
        "repetition_penalty": 1.02,
        "temperature": 0.5,
        "stream": True
    })

    response = requests.request("POST", base_url, headers=header, data=payload, stream=True, verify=False)
    time_start  = time.time()
    nums = 0
    context = ""
    for chunk in response.iter_content(chunk_size=1024):
        if chunk:
            try:
                chunk = chunk.decode("utf-8").strip().split("\n\n")
                for msg in chunk:
                    nums += 1
                    if msg == "data: [DONE]":
                        break
                    msg = msg.replace("data: ", "")
                    js = json.loads(f"{msg}")
                    message_chunk = js.get("choices", [])[0].get("delta", {}).get("content", {})
                    if message_chunk:
                        if incremental:
                            yield message_chunk
                        else:
                            context+=message_chunk
                            yield context
            except Exception as e:
                continue
    time_used = time.time()-time_start
    #speed = float(time_used)/nums*1000
    #time_used = "%.2f"%(time_used)
    #speed = "%.2f"%(speed)
    #print(f"大模型共返回{nums}个tokens，耗时{time_used}秒，即{speed}秒/千个tokens")
    if nums > 0:
        speed = float(time_used)/nums*1000
        time_used = "%.2f"%(time_used)
        speed = "%.2f"%(speed)
        print(f"大模型共返回{nums}个tokens，耗时{time_used}秒，即{speed}秒/千个tokens")
    else:
        print(f"警告: 未收到任何响应数据，耗时{time_used:.2f}秒")


# 测试MAAS部署的大模型的调用过程，支持阿里云 DashScope API
def revoke_llm_type55(message, base_url, model_path,api_key="", incremental=True):
    # 阿里云 DashScope API 需要 Bearer 前缀
    auth_header = f"Bearer {api_key}" if api_key and not api_key.startswith("Bearer ") else api_key
    header = {"Content-Type": "application/json",
              "Authorization": auth_header}
    payload = json.dumps({
        "model": model_path,
        "messages": message,
        "max_tokens": 8192,
        "repetition_penalty": 1.02,
        "temperature": 0.5,
        "stream": True
    })
    
    # 确保 base_url 包含完整的端点路径
    if not base_url.endswith("/chat/completions"):
        if base_url.endswith("/"):
            api_url = base_url + "chat/completions"
        else:
            api_url = base_url + "/chat/completions"
    else:
        api_url = base_url
    
    # 调试信息
    print(f"[DEBUG] API URL: {api_url}")
    print(f"[DEBUG] Authorization: {auth_header[:20]}..." if len(auth_header) > 20 else f"[DEBUG] Authorization: {auth_header}")
    print(f"[DEBUG] Model: {model_path}")
    
    try:
        response = requests.request("POST", api_url, headers=header, data=payload, stream=True, verify=False, timeout=60)
    except requests.exceptions.ConnectionError as e:
        error_msg = f"连接错误: 无法连接到API服务器 {api_url}, 错误: {str(e)}"
        print(f"错误: {error_msg}")
        raise Exception(error_msg)
    except Exception as e:
        error_msg = f"请求发送失败: {str(e)}"
        print(f"错误: {error_msg}")
        raise Exception(error_msg)
    
    # 检查响应状态码
    if response.status_code != 200:
        error_msg = f"API请求失败，状态码: {response.status_code}"
        try:
            error_detail = response.text[:500]  # 只取前500字符
            error_msg += f", 错误信息: {error_detail}"
        except:
            pass
        print(f"错误: {error_msg}")
        raise Exception(error_msg)
    
    time_start  = time.time()
    nums = 0
    context = ""
    for chunk in response.iter_content(chunk_size=1024):
        if chunk:
            try:
                chunk = chunk.decode("utf-8").strip().split("\n\n")
                for msg in chunk:
                    if msg.strip() == "":
                        continue
                    nums += 1
                    if msg == "data: [DONE]":
                        break
                    msg = msg.replace("data: ", "")
                    if not msg.strip():
                        continue
                    js = json.loads(f"{msg}")
                    message_chunk = js.get("choices", [])[0].get("delta", {}).get("content", "")
                    if message_chunk:
                        if incremental:
                            yield message_chunk
                        else:
                            context+=message_chunk
                            yield context
            except Exception as e:
                # 打印解析错误但不中断流程
                print(f"解析chunk时出错: {str(e)}")
                continue
    
    time_used = time.time()-time_start
    if nums > 0:
        speed = float(time_used)/nums*1000
        time_used = "%.2f"%(time_used)
        speed = "%.2f"%(speed)
        print(f"大模型共返回{nums}个tokens，耗时{time_used}秒，即{speed}秒/千个tokens")
    else:
        print(f"警告: 未收到任何响应数据，耗时{time_used:.2f}秒")


def revoke_llm_type56(message, base_url, model_path, api_key="", incremental=True):
    auth_header = f"Bearer {api_key}" if api_key and not api_key.startswith("Bearer ") else api_key
    header = {
        "Content-Type": "application/json",
              "Authorization": auth_header  #hunan内网deepseek无验证则把这个注释 
              }
    payload = json.dumps({
        "model": model_path,
        "messages": message,
        "stream": True
    })

    if not base_url.endswith("/chat/completions"):
        if base_url.endswith("/"):
            api_url = base_url + "chat/completions"
        else:
            api_url = base_url + "/chat/completions"
    else:
        api_url = base_url

    try:
        response = requests.request("POST", api_url, headers=header, data=payload, stream=True, verify=False, timeout=60)
    except requests.exceptions.ConnectionError as e:
        raise Exception(f"连接错误: 无法连接到API服务器 {api_url}, 错误: {str(e)}")
    except Exception as e:
        raise Exception(f"请求发送失败: {str(e)}")

    if response.status_code != 200:
        try:
            error_detail = response.text[:500]
        except Exception:
            error_detail = ""
        raise Exception(f"API请求失败，状态码: {response.status_code}, 错误信息: {error_detail}")

    nums = 0
    context = ""
    for chunk in response.iter_content(chunk_size=1024):
        if chunk:
            try:
                chunk = chunk.decode("utf-8").strip().split("\n\n")
                for msg in chunk:
                    if not msg.strip():
                        continue
                    nums += 1
                    if msg == "data: [DONE]":
                        break
                    msg = msg.replace("data: ", "")
                    if not msg.strip():
                        continue
                    js = json.loads(f"{msg}")
                    message_chunk = js.get("choices", [])[0].get("delta", {}).get("content", "")
                    if message_chunk:
                        if incremental:
                            yield message_chunk
                        else:
                            context += message_chunk
                            yield context
            except Exception:
                continue




# 设计院部署的dify调用
def revoke_llm_type6(message, base_url,api_key="",  incremental=True):
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json"
    }

    data = {
        "inputs": {
            "query": str(message)
        },
        "response_mode": "streaming",
        "user": "chengzhang"
    }
    msg_old = ""
    context = ""
    try:
        print("运行工作流...")
        response = requests.post(base_url, headers=headers, json=data, stream=True)
        if response.status_code == 200:
            print("工作流执行成功")
            for chunk in response.iter_content(chunk_size=100000):
                if chunk:
                    chunk = chunk.decode("utf-8").strip().split("\n\n")
                    for msg in chunk:
                        if msg == "data: [DONE]":
                            break
                        msg = msg.replace("data: ", "")
                        # print(msg)
                        if msg == "event: ping":
                            continue
                        msg = msg_old+msg
                        try:
                            js = json.loads(f"{msg}")
                            if js.get("event", "")  == "text_chunk":
                                # print(msg)
                                text = js.get("data", {}).get("text", "")
                                if incremental:
                                    yield text
                                else:
                                    context+=text
                                    yield context
                            msg_old = ""
                        except Exception as e:
                            msg_old = msg
        else:
            print(f"工作流执行失败，状态码: {response.status_code}")
            return {"status": "error", "message": f"Failed to execute workflow, status code: {response.status_code}"}
    except Exception as e:
        print(f"发生错误: {str(e)}")
        return {"status": "error", "message": str(e)}


def revoke_llm_example(message, base_url='', model_path='',api_key="", incremental=True):
    for i in range(5):
        yield str(i)
