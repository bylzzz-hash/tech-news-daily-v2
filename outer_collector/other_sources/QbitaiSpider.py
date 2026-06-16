# QbitaiSpider.py
from other_sources.base_process import BaseProcess

class QbitaiSpider(BaseProcess):
    """量子位资讯爬虫，继承BaseProcess并实现抽象方法"""
    spider_name = "量子位资讯"
    def __init__(self):
        super().__init__()
        self.target_url = "https://www.qbitai.com/category/%e8%b5%84%e8%ae%af"

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        soup = self.get_response(self.target_url)
        if not soup:
            []
            # 提取目标数据（匹配<h4>下的<a>标签）
        h4_list = soup.find_all("h4")
        for h4 in h4_list:
            a_tag = h4.find("a")
            if a_tag:
                self.results.append({
                    "title": a_tag.get_text(strip=True),
                    "link": a_tag.get("href")
                })
        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results

if __name__ == "__main__":
    a = QbitaiSpider()
    print(a.crawl())
