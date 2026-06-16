from other_sources.base_process import BaseProcess
import requests
from urllib.parse import urljoin
import json


class MobileAISpider(BaseProcess):
    """移动通信开放数据平台新闻爬虫，适配BaseProcess基类"""
    spider_name = "移动通信开放数据平台"
    def __init__(self):
        super().__init__()
        self.base_domain = "https://www.mobileai-dataset.cn"
        self.target_api = "https://www.mobileai-dataset.cn/home/getnews.do"
        # 严格对齐Apifox的请求头
        self.headers = {
            "User-Agent": "Apifox/1.0.0 (https://apifox.com)",
            "Content-Type": "application/json",
            "Accept": "*/*",
            "Host": "www.mobileai-dataset.cn",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive"
        }
        # 严格对齐Apifox的请求体参数
        self.request_body = {
            "id": "1498191157289119746",
            "style": "template/5/default"
        }

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始发送POST请求（完全匹配Apifox参数）...")
        try:
            # 发送POST请求，用json参数自动处理JSON序列化，无需手动转字符串
            response = requests.post(
                self.target_api,
                headers=self.headers,
                json=self.request_body,  # 关键：用json参数传递请求体，requests会自动设置Content-Type
                timeout=15
            )
            print(f"[{self.spider_name}] 响应状态码：{response.status_code}")

            # 检查请求是否成功
            if response.status_code != 200:
                print(f"[{self.spider_name}] 服务器返回原始内容：{response.text[:1000]}")
                response.raise_for_status()

                # 解析JSON响应
            data = response.json()
            if not data.get("result"):
                print(f"[{self.spider_name}] 接口业务返回失败：{data.get('msg')}")
                return []

                # 处理新闻数据，转换相对路径为绝对路径
            news_list = data.get("list", [])
            processed_data = []
            for news in news_list:
                processed_data.append({
                    "title": news.get("title"),
                    "link": urljoin(self.base_domain, news.get("url", "")) if news.get("url") else None,
                })

            print(f"[{self.spider_name}] 爬取完成，共获取{len(processed_data)}条新闻")
            print(processed_data)
            self.results = processed_data
            return processed_data

        except requests.exceptions.RequestException as e:
            print(f"[{self.spider_name}] 请求异常：{str(e)}")
            return []
        except json.JSONDecodeError as e:
            print(f"[{self.spider_name}] JSON解析失败，原始响应：{response.text[:1000]}")
            return []

if __name__ == "__main__":
    spider = MobileAISpider()
    spider.crawl()
