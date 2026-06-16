# spider_5.py
from other_sources.base_process import BaseProcess
import requests

class Spider(BaseProcess):
    spider_name = "ModelScope每日读论文"
    
    def __init__(self):
        super().__init__()
        self.target_url = "https://modelscope.cn/papers"
        self.headers.update({
            "Referer": "https://modelscope.cn/papers",
            "Content-Type": "application/json"
        })

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        # ModelScope 论文列表接口，请求方式为 PUT
        api_url = "https://modelscope.cn/api/v1/dolphin/papers"
        payload = {
            "sortBy": "hot",     # 获取热门论文
            "pageNumber": 1,
            "pageSize": 20
        }
        
        try:
            response = requests.put(api_url, headers=self.headers, json=payload, timeout=10)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            print(f"[{self.spider_name}] 请求API失败: {e}")
            return self.results
        except ValueError as e:
            print(f"[{self.spider_name}] 解析JSON失败: {e}")
            return self.results

        if data.get("Code") != 200:
            print(f"[{self.spider_name}] 接口返回状态异常: {data.get('Code')}")
            return self.results

        papers = data.get("Data", {}).get("Papers", [])
        for item in papers:
            title = item.get("Title", "").strip()
            arxiv_id = item.get("ArxivId", "").strip()
            
            # 提取中英文摘要
            abstract_cn = item.get("AbstractCn", "").strip()
            abstract_en = item.get("AbstractEn", "").strip()
            # 如果有中文优先用中文摘要，否则用英文摘要
            abstract = abstract_cn if abstract_cn else abstract_en

            if title and arxiv_id:
                # ModelScope 论文详情页的 URL 结构
                link = f"https://modelscope.cn/papers/{arxiv_id}"
                
                # 按照约定将数据存入 self.results 列表，将摘要直接存入 raw_content 字段
                self.results.append({
                    "title": title,
                    "link": link,
                    "raw_content": abstract
                })
                
        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results
