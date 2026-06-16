# spider_3.py
from other_sources.base_process import BaseProcess
import requests
import time
from bs4 import BeautifulSoup

class Spider(BaseProcess):
    spider_name = "机器之心文章列表"
    
    def __init__(self):
        super().__init__()
        self.target_url = "https://www.jiqizhixin.com/articles"
        self.headers.update({
            "Referer": "https://www.jiqizhixin.com/articles",
            "Origin": "https://www.jiqizhixin.com"
        })

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        api_url = "https://www.jiqizhixin.com/api/article_library/articles.json?page=1&per=20"
        
        try:
            response = requests.get(api_url, headers=self.headers, timeout=10)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            print(f"[{self.spider_name}] 请求API失败: {e}")
            return self.results
        except ValueError as e:
            print(f"[{self.spider_name}] 解析JSON失败: {e}")
            return self.results

        if not data.get("success"):
            print(f"[{self.spider_name}] 接口返回状态异常: {data}")
            return self.results

        articles = data.get("articles", [])
        for item in articles:
            title = item.get("title", "").strip()
            # 机器之心文章链接通常使用 slug（如 2026-04-08-8），若无则使用 id
            slug = item.get("slug")
            article_id = item.get("id")
            
            identifier = slug if slug else article_id
            if title and identifier:
                link = f"https://www.jiqizhixin.com/articles/{identifier}"
                
                # 获取正文内容，绕过前端的反爬虫限制
                detail_api = f"https://www.jiqizhixin.com/api/article_library/articles/{identifier}.json"
                raw_content = ""
                try:
                    detail_res = requests.get(detail_api, headers=self.headers, timeout=10)
                    if detail_res.status_code == 200:
                        detail_data = detail_res.json()
                        html_content = detail_data.get("content", "")
                        # 使用 BeautifulSoup 去除 HTML 标签
                        if html_content:
                            soup = BeautifulSoup(html_content, "html.parser")
                            raw_content = soup.get_text(separator="\n", strip=True)
                    time.sleep(0.2) # 防止请求过快
                except Exception as e:
                    print(f"[{self.spider_name}] 获取详情 {identifier} 失败: {e}")

                self.results.append({
                    "title": title, 
                    "link": link,
                    "raw_content": raw_content
                })
                
        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results
