from abc import ABC, abstractmethod
import requests
from bs4 import BeautifulSoup
from typing import List, Dict


class BaseProcess(ABC):
    """
    爬虫抽象基类，所有网站爬虫必须继承此类并实现抽象方法
    """

    spider_name = "基类"

    def __init__(self):
        self.results: List[Dict] = []  # 统一存储爬取结果，格式为列表嵌套字典
        # 通用请求头（子类可根据需求重写）
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9"
        }

    def get_response(self, url: str, timeout: int = 10) -> BeautifulSoup | None:
        """
        通用HTTP请求工具：发送GET请求，解析HTML并返回BeautifulSoup对象
        :param url: 目标请求地址
        :param timeout: 请求超时时间
        :return: 解析后的Soup对象，失败返回None
        """
        try:
            response = requests.get(url, headers=self.headers, timeout=timeout)
            response.raise_for_status()  # 检查请求是否成功
            response.encoding = response.apparent_encoding  # 自动识别编码，避免乱码
            return BeautifulSoup(response.text, "html.parser")
        except requests.exceptions.RequestException as e:
            print(f"[{self.spider_name}] 请求失败：{str(e)}")
            return None

    @abstractmethod
    def crawl(self) -> list[dict]:
        """
        抽象爬取方法：子类必须实现具体网站的爬取逻辑
        要求：将爬取结果存入 self.results 列表，每个结果为字典（如{'title': 'xxx', 'link': 'xxx'}）
        """
        pass
