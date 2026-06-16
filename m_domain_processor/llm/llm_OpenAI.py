import time

from llm.llm_base import LLM_BASE, retry_empty_generator
from openai import OpenAI

class LLM_OpenAI(LLM_BASE):
    def __init__(self, api_key='', base_url='', model_type='',revoke_type="", temperature=0.3, max_token=2048, top_p=0.8, max_history=20):
        super().__init__(api_key=api_key, base_url=base_url, model_type=model_type, revoke_type="openai", temperature=temperature, max_token=max_token, top_p=top_p, max_history=max_history)
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def _generate_response(self, stream=False, enable_thinking=False):
        """统一生成对话的逻辑，支持流式和块式生成"""
        return self.client.chat.completions.create(
            model=self.model_type,
            messages=self.conversation_history,
            temperature=self.temperature,
            max_tokens=self.max_token,
            top_p=self.top_p,
            stream=stream,
            extra_body={"chat_template_kwargs":{"enable_thinking":enable_thinking}}
        )


    def block_chat(self, prompt,enable_thinking=False):
        print(f'model:{self.model_type}\n>>>>>>>>>>>>>>>>>>>block_chat  prompt>>>>>>>>>>>>>>>>>>>>\n{prompt}')
        self._add_to_history('user', prompt)
        completion = self._generate_response(stream=False,enable_thinking=enable_thinking)
        assistant_reply = completion.choices[0].message.content.strip()
        self._add_to_history('assistant', assistant_reply)
        print(f"<<<<<<<<<<<<<<<<response<<<<<<<<<<<<<<<<\n{assistant_reply}")
        return assistant_reply


    @retry_empty_generator(
        max_attempts=3,
        backoff_factor=1.0,
        log_callback=lambda msg: print(f"[{time.ctime()}]  {msg}")
    )
    def stream_chat(self, prompt, incremental = True, enable_thinking=False):
        # api_key, base_url, model_type = get_llm_config(reasoning_flag)
        # if self.model_type != model_type:
        #     print("切换llm模型")
        #     self.client = OpenAI(api_key=api_key, base_url=base_url)
        #     self.model_type = model_type
        print(f'model:{self.model_type}\n>>>>>>>>>>>>>>>>>>>stream_chat  prompt>>>>>>>>>>>>>>>>>>>>\n')
        self.clear_history()
        self._add_to_history('user', prompt)
        completion = self._generate_response(stream=True,enable_thinking=enable_thinking)
        # print("准备接收大模型的输出")
        cont = ""
        for chunk in completion:
            if chunk.choices:
                content = chunk.choices[0].delta.content
                if content:
                    if incremental:
                        yield content
                    else:
                        cont += content
                        yield cont



