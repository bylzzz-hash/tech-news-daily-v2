# spider_1.py
from other_sources.base_process import BaseProcess
import re
import requests

class Spider(BaseProcess):
    spider_name = "量子位资讯"
    def __init__(self):
        super().__init__()
        self.target_url = "https://www.qbitai.com/category/%e8%b5%84%e8%ae%af"

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        try:
            response = requests.get(self.target_url, headers=self.headers, timeout=10)
            response.raise_for_status()
            html = response.text
        except requests.RequestException as e:
            print(f"[{self.spider_name}] 请求失败: {e}")
            return self.results

        # 使用正则表达式提取所有文章链接和标题
        pattern = r'<h4><a href="(https?://www\.qbitai\.com/[^\"]+)"[^>]*>([^<]+)</a></h4>'
        matches = re.findall(pattern, html)
        
        for link, title in matches:
            title = title.strip()
            if title and link:
                self.results.append({"title": title, "link": link})
                
        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results