# spider_999.py
from other_sources.base_process import BaseProcess
import re
import requests


class Spider(BaseProcess):
    # 示例新闻网站爬虫，继承BaseProcess并实现抽象方法
    spider_name = "示例新闻网站"

    def __init__(self):
        super().__init__()
        self.target_url = "http://mock-news-site.com/article/1"

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        try:
            response = requests.get(self.target_url, timeout=10)
            response.raise_for_status()
            html = response.text
        except requests.RequestException as e:
            print(f"[{self.spider_name}] 请求失败: {e}")
            return self.results

        # 使用正则表达式提取文章标题和链接
        pattern_title = r'<h1>\s*([^<]+)\s*</h1>'
        pattern_link = r'href="([^"]+)"\s+class="[^"]*article'

        titles = re.findall(pattern_title, html)
        links = re.findall(pattern_link, html)

        # 配对标题和链接（确保数量一致）
        min_len = min(len(titles), len(links))
        for i in range(min_len):
            title = titles[i].strip()
            link = links[i].strip()
            
            if title and link:
                # 确保链接完整
                if not link.startswith("http"):
                    link = "http://mock-news-site.com" + link
                
                self.results.append({"title": title, "link": link})

        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results
