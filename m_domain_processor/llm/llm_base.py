import json
import os
from abc import abstractmethod

import dotenv



import time
import random
from functools import wraps
from typing import Generator, Any, Optional, Callable


def retry_empty_generator(
    max_attempts: int = 2,
    backoff_factor: float = 0.5,
    jitter_range: float = 0.2,
    log_callback: Optional[Callable[[str], None]] = None
) -> Callable:
    """
    生成器函数重试装饰器：当生成器不产生任何值时自动重试
    参数:
        max_attempts: 最大尝试次数 (默认3)
        backoff_factor: 指数退避因子 (默认0.5秒)
        jitter_range: 随机抖动范围比例 (默认±20%)
        log_callback: 自定义日志回调函数
    """
    def decorator(func: Callable[..., Generator]) -> Callable[..., Generator]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Generator:
            attempt = 0
            has_data = False
            while attempt < max_attempts:
                # 创建新的生成器
                gen = func(*args, **kwargs)
                # 标记是否有数据
                has_data = False
                try:
                    # 尝试获取第一个值
                    first_value = next(gen)
                    has_data = True
                    # 返回第一个值
                    yield first_value
                    # 继续返回后续值
                    for value in gen:
                        yield value
                    # 正常结束，跳出循环
                    break
                except StopIteration:
                    # 生成器结束
                    if has_data:
                        # 已经产生过数据，正常结束
                        break
                    # 没有数据，需要重试
                    pass
                # 如果生成器没有产生数据，则进入重试逻辑
                attempt += 1
                if attempt >= max_attempts:
                    # 达到最大重试次数，跳出循环
                    break
                # 计算退避时间（指数退避 + 随机抖动）
                sleep_time = backoff_factor * (2 ** (attempt - 1))
                jitter = sleep_time * jitter_range * (2 * random.random()  - 1)
                total_wait = max(0, sleep_time + jitter)

                if log_callback:
                    log_callback(f"第 {attempt} 次调用生成器未产生数据，{total_wait:.2f}秒后重试")
                time.sleep(total_wait)
            # 如果重试多次后仍然没有数据，可以返回一个空生成器，或者抛出异常
            if not has_data:
                # 最后一次尝试
                if log_callback:
                    log_callback(f"连续 {max_attempts} 次调用生成器均未产生数据")
                # 返回空生成器
                raise Exception("生成器无数据")
        return wrapper
    return decorator

class LLM_BASE:
    def __init__(self, api_key='', base_url='', model_type='',revoke_type="", temperature=0.3, max_token=2048, top_p=0.8, max_history=20):
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        dotenv.load_dotenv()
        self.api_key = api_key
        self.base_url = base_url
        self.model_type = model_type
        self.temperature = float(temperature)
        self.max_token = int(max_token)
        self.top_p = float(top_p)
        self.max_history = int(max_history)
        self.conversation_history = [
            {'role': 'system', 'content': 'You are a helpful assistant. answer the question with chinese'}
        ]
        self.revoke_type = revoke_type  #大模型的调用方式，有openai规范的，还有非openai规范的，如果非openai规范的，则需要自己写
        self.client = None


    def _add_to_history(self, role, content):
        """将对话加入历史并确保历史记录不超出最大长度"""
        self.conversation_history.append({"role": role, "content": content})
        if len(self.conversation_history) > self.max_history:
            self.conversation_history = self.conversation_history[-self.max_history:]

    def clear_history(self):
        self.conversation_history = [
            {'role': 'system', 'content': 'You are a helpful assistant. answer the question with chinese'}
        ]
    @abstractmethod
    def _generate_response(self, stream):
        """统一生成对话的逻辑，支持流式和块式生成"""
        pass

    @abstractmethod
    def block_chat(self, prompt):
        """块式生成"""
        pass

    @abstractmethod
    def stream_chat(self, prompt, incremental=True):
        """流式生成"""
        pass






