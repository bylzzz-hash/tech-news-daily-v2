# spider_4.py
from other_sources.base_process import BaseProcess
import re
import requests

class Spider(BaseProcess):
    spider_name = "腾讯云开发者社区"
    def __init__(self):
        super().__init__()
        self.target_url = "https://cloud.tencent.com/developer"

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        try:
            response = requests.get(self.target_url, headers=self.headers, timeout=10)
            response.raise_for_status()
            html = response.text
        except requests.RequestException as e:
            print(f"[{self.spider_name}] 请求失败: {e}")
            return self.results

        # 从HTML中提取文章标题和链接
        # 根据提供的HTML结构，文章标题在 class="cdc-article-panel-response2__title" 的a标签内
        # 链接在同一个a标签的href属性中
        pattern = r'<a\s+class="cdc-article-panel-response2__title"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>'
        matches = re.findall(pattern, html, re.DOTALL)
        
        for href, title in matches:
            title = title.strip()
            if not title:
                continue
            # 处理相对链接
            if href.startswith('/'):
                link = 'https://cloud.tencent.com' + href
            else:
                link = href
            self.results.append({"title": title, "link": link})
                
        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results