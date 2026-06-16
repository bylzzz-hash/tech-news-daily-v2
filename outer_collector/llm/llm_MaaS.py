import time
from llm.llm_base import LLM_BASE, retry_empty_generator
from llm.maas_revoke import revoke_llm_type1, revoke_llm_type2, revoke_llm_type3, revoke_llm_type4, \
    revoke_llm_type5, revoke_llm_type55, revoke_llm_type6, revoke_llm_example, revoke_llm_type56


class LLM_MAAS(LLM_BASE):
    def __init__(self, api_key='', base_url='', model_type='', revoke_type=None, temperature=0.3, max_token=2048,
                 top_p=0.8, max_history=20):
        super().__init__(api_key=api_key, base_url=base_url, model_type=model_type, revoke_type=revoke_type,
                         temperature=temperature, max_token=max_token, top_p=top_p, max_history=max_history)


    def _generate_response(self, stream=False,incremental=True):
        if isinstance(self.revoke_type, str):
            if self.revoke_type == "1":
                return revoke_llm_type1(message=self.conversation_history,
                                        base_url=self.base_url,
                                        incremental=incremental)

            elif self.revoke_type == "2":
                return revoke_llm_type2(message=self.conversation_history,
                                        base_url=self.base_url,
                                        model_path=self.model_type,
                                        incremental=incremental)
            elif self.revoke_type == "3":
                return revoke_llm_type3(message=self.conversation_history,
                                        base_url=self.base_url,
                                        model_path=self.model_type,
                                        incremental=incremental)

            elif self.revoke_type == "4":
                return revoke_llm_type4(message=self.conversation_history,
                                        base_url=self.base_url,
                                        model_path=self.model_type,
                                        incremental=incremental)
            elif self.revoke_type == "5":
                return revoke_llm_type5(message=self.conversation_history,
                                        base_url=self.base_url,
                                        model_path=self.model_type,
                                        api_key=self.api_key,
                                        incremental=incremental)
            elif self.revoke_type == "55":
                return revoke_llm_type55(message=self.conversation_history,
                                         base_url=self.base_url,
                                         model_path=self.model_type,
                                         api_key=self.api_key,
                                         incremental=incremental)
            elif self.revoke_type == "6":
                return revoke_llm_type6(message=self.conversation_history,
                                        base_url=self.base_url,
                                        api_key=self.api_key,
                                        incremental=incremental)
            elif self.revoke_type == "56":
                return revoke_llm_type56(message=self.conversation_history,
                                         base_url=self.base_url,
                                         model_path=self.model_type,
                                         api_key=self.api_key,
                                         incremental=incremental)

            else:
                raise Exception("未注册的大模型")
        elif callable(self.revoke_type):
            return self.revoke_type(message=self.conversation_history,
                                    base_url=self.base_url,
                                    api_key=self.api_key,
                                    incremental=incremental)
        else:
            raise Exception("未注册的大模型")

    @retry_empty_generator(
        max_attempts=3,
        backoff_factor=1.0,
        log_callback=lambda msg: print(f"[{time.ctime()}]  {msg}")
    )
    def stream_chat(self, prompt, incremental = True):
        ##默认每次对话都是一次全新的对话。
        print(f'model:{self.model_type}\n>>>>>>>>>>>>>>>>>>>stream_chat  prompt>>>>>>>>>>>>>>>>>>>>\n')
        self.clear_history()
        self._add_to_history('user', prompt)
        completion = self._generate_response()
        # print("准备接收大模型的输出")
        compete_content = ""
        for chunk in completion:
            content = chunk
            if content:
                if incremental:
                    yield content
                else:
                    compete_content += content
                    yield compete_content

    @retry_empty_generator(
        max_attempts=3,
        backoff_factor=1.0,
        log_callback=lambda msg: print(f"[{time.ctime()}]  {msg}")
    )
    def block_chat(self, prompt):
        print(f'model:{self.model_type}\n>>>>>>>>>>>>>>>>>>>stream_chat  prompt>>>>>>>>>>>>>>>>>>>>\n')
        self.clear_history()
        self._add_to_history('user', prompt)
        completion = self._generate_response()
        # print("准备接收大模型的输出")
        compete_content = ""
        for chunk in completion:
            content = chunk
            if content:
               compete_content += content
        return compete_content


if __name__ == "__main__":
    api_key, base_url, model_type = "", "", ""
    llm_api = LLM_MAAS(api_key=api_key, base_url=base_url, model_type=model_type, revoke_type=revoke_llm_example)
    res = llm_api.stream_chat(prompt="你好你是谁")
    # print(res)
    for i in res:
        print(i)

