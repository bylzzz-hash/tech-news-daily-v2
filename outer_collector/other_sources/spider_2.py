# spider_2.py
from other_sources.base_process import BaseProcess
import re
import requests

class Spider(BaseProcess):
    spider_name = "腾讯新闻作者页"
    
    def __init__(self):
        super().__init__()
        self.target_url = "https://news.qq.com/omn/author/8QMd3HxY74UfsDzY"
        self.headers.update({
            "Referer": "https://news.qq.com/",
            "Origin": "https://news.qq.com"
        })

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        
        # 从 target_url 中提取 guestSuid
        match = re.search(r'author/([^/?]+)', self.target_url)
        if not match:
            print(f"[{self.spider_name}] 无法从URL中提取作者ID")
            return self.results
            
        guest_suid = match.group(1)
        api_url = f"https://i.news.qq.com/getSubNewsMixedList?guestSuid={guest_suid}&offset_info=&tabId=om_index&caller=1&from_scene=103"
        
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

        news_list = data.get("newslist", [])
        for item in news_list:
            title = item.get("title", "").strip()
            article_id = item.get("id", "")
            
            if title and article_id:
                # 根据配置文件的 sample_url 格式组装链接
                link = f"https://news.qq.com/rain/a/{article_id}"
                self.results.append({"title": title, "link": link})
                
        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results
