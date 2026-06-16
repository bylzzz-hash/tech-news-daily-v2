import asyncio
import inspect
import sys
import importlib

from fastapi import APIRouter, HTTPException, Body
import requests
from bs4 import BeautifulSoup
from openai import AsyncOpenAI
import os
import json
from dotenv import load_dotenv

# 确保引入当前目录下的 BaseProcess
from other_sources.base_process import BaseProcess


router = APIRouter(prefix="/generate_spider", tags=["代码生成"])

# 加载环境变量
# 从当前 outer_collector 目录下读取 .env.local
env_path = os.path.join(os.path.dirname(__file__), '.env.local')
load_dotenv(env_path)

client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
)
model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

print("API_KEY loaded:", "Yes" if os.getenv("OPENAI_API_KEY") else "No")
print("BASE_URL:", os.getenv("OPENAI_BASE_URL"))
print("MODEL:", model)

async def fetch_html(url: str) -> str:
    """获取网页的HTML源码"""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        }
        response = requests.get(url, headers=headers, timeout=30,allow_redirects=True)
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        response.encoding = "utf-8"
        return response.text
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"获取网页失败: {str(e)}")

baseProcess_code = '''
# BaseProcess.py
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
    @abstractmethod
    def crawl(self) -> list[dict]:
        """
        抽象爬取方法：子类必须实现具体网站的爬取逻辑
        要求：将爬取结果存入 self.results 列表，每个结果为字典（如{'title': 'xxx', 'link': 'xxx'}）
        """
        pass
'''

code_temp = """
# TencentCloudDeveloperColumnSpider.py
from other_sources.base_process import BaseProcess
import re
import requests

class TencentCloudDeveloperColumnSpider(BaseProcess):
    # 腾讯云开发者社区专栏爬虫，继承BaseProcess并实现抽象方法
    spider_name = "腾讯云开发者社区专栏"
    def __init__(self):
        super().__init__()
        self.target_url = "https://cloud.tencent.com/developer/column?categoryId=2&from=19154"

    def crawl(self) -> list[dict]:
        print(f"[{self.spider_name}] 开始爬取...")
        try:
            response = requests.get(self.target_url, timeout=10)
            response.raise_for_status()
            html = response.text
        except requests.RequestException as e:
            print(f"[{self.spider_name}] 请求失败: {e}")
            return self.results

        # 使用正则表达式提取所有文章ID和标题
        pattern_id = r'"articleId"\s*:\s*(\d+)'
        pattern_title = r'"title"\s*:\s*"([^"]*)"'
        
        ids = re.findall(pattern_id, html)
        titles = re.findall(pattern_title, html)
        
        # 配对ID和标题（确保数量一致）
        print(len(ids), len(titles))
        min_len = min(len(ids), len(titles))
        for i in range(min_len):
            title = titles[i].strip()
            article_id = ids[i]
            if title and article_id:
                link = f"https://cloud.tencent.com/developer/article/{article_id}"
                # 注意，腾讯云提取的ID，所以需要拼接，但是有些网站直接是link，不需要拼接
                self.results.append({"title": title, "link": link})
                
        print(f"[{self.spider_name}] 爬取完成，共获取{len(self.results)}条数据")
        return self.results
"""

async def generate_spider_code_with_llm(html: str, url: str, article_title: str, article_url:str, source_id:int, error_info="") -> dict:
    """
    调用大模型分析HTML，生成爬虫代码
    返回：{"code": "python代码", "explanation": "代码说明"}
    """
    prompt = f"""
请分析以下网页的HTML源码，生成一个Python爬虫函数，用于提取该网站的文章标题和对应的链接。
示例文章标题：{article_title}
示例文章的链接: {article_url}
**网页URL**: {url}

**HTML源码** (截取前15000字符):
```html
{html[:15000]}
```

核心要求
1. 必须严格遵循下方「示例输出格式」编写爬虫，包括类结构、继承关系、命名规范、日志打印格式等；
2. 仅需根据提供的「网页HTML源码」调整crawl方法中的爬虫代码；
3. 爬虫功能：从指定URL的HTML源码中提取文章标题（去空格）和对应的链接，存入self.results列表。
4. 代码的第一行必须是文件名，固定为spider_{source_id}.py
5. 在获取文章的标题和链接时一定注意一一对应的关系，每一个标题只对应一个链接，且一定要准确。
6. 类名为Spider固定
7. 建议使用正则表达式去获取所有文章ID和标题
8. 不要在文件末尾添加任何测试代码、if __name__ == '__main__' 块或调用示例


**示例输出格式**:
{code_temp}

基类BaseProcess的代码：{baseProcess_code}

请直接输出完整的Python代码（包含import和函数定义），不要包含markdown标记（如```python）。

{error_info}
"""

    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个Python爬虫开发专家，擅长分析HTML结构并生成BeautifulSoup爬虫代码。"},
                {"role": "user", "content": prompt}
            ],
            temperature=1,
            # 兼容不同模型的额外参数，如果某些模型不支持可移除
            extra_body={"chat_template_kwargs": {"enable_thinking": False}}
        )

        code = completion.choices[0].message.content.strip()
        print("====== LLM Generated Code ======")
        print(code)
        print("================================")
        
        # 清理可能的markdown标记
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        elif "```" in code:
            code = code.split("```")[1].split("```")[0].strip()

        # 强制截断 __main__ 块及其后的所有内容，防止模块级测试代码在 import 时执行报错
        if 'if __name__' in code:
            code = code[:code.index('if __name__')].rstrip()

        # 修正第一行：LLM 有时输出不带 # 的文件名（如 spider_1.py），
        # Python import 时会将其解析为变量属性访问导致 NameError，强制加上注释符
        lines = code.split("\n")
        if lines and lines[0].strip().endswith(".py") and not lines[0].strip().startswith("#"):
            lines[0] = "# " + lines[0].strip()
            code = "\n".join(lines)

        # 保存生成的文件到外网收集器目录
        for line in code.split("\n"):
            if ".py" in line:
                filename = line.replace("#", "").replace(" ", "").strip()
                # 确保写入到当前的 other_sources 目录
                target_path = os.path.join(os.path.dirname(__file__), "other_sources", filename)
                with open(target_path, 'w', encoding='utf-8') as f:
                    f.write(code)
                print(f"Code saved to: {target_path}")
                break
                
        return {
            "code": code,
            "explanation": f"已分析网站 {url} 的HTML结构，生成提取代码"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM分析失败: {str(e)}")


async def generate_spider(
    url,
    article_title,
    article_url,
    source_id
):
    """
    根据网站URL生成爬虫代码
    
    1. 获取目标网站的前端HTML源码
    2. 调用大模型分析HTML结构
    3. 生成用于提取文章标题和链接的Python代码
    
    **参数**:
    - url: 目标网站URL
    - article_title: 示例文章的标题，用于定位该文章的标题的位置，更精确的生成，如果获取的html中不包含keyword，那么将无法生成爬虫
    - article_url: 示例文章的url
    **返回**:
    - code: 生成的Python代码
    - explanation: 说明信息
    """

    print(f"开始生成爬虫代码，目标URL: {url}")
    # 1. 获取HTML
    html = await fetch_html(url)
    print(f"成功获取网页源码，长度: {len(html)} 字符")
    
    if article_title:
        if article_title not in html:
            print(f"警告：html 中未找到 sample_title，将使用完整 html 让 LLM 尝试生成（title 仅作参考）")
            # 不直接返回失败，交给 LLM 凭 html 结构生成
        else:
            index = html.index(article_title)
            html = html[max(0, index-10000): min(len(html), index+10000)]
            print("HTML truncated for prompt.")

    test_flag = False
    try_times = 1
    max_retries = 3
    error_info = ""
    while not test_flag and try_times <= max_retries:
        # 2. 调用LLM生成代码
        result = await generate_spider_code_with_llm(html, url, article_title, article_url, source_id, error_info=error_info)
        print(f"爬虫代码生成完成（第 {try_times}/{max_retries} 次）")
        test_flag = await test_code(source_id)
        if not test_flag:
            if try_times < max_retries:
                print(f"测试未通过，正在重新生成代码，当前第 {try_times} 次")
                error_info = f"之前生成的代码执行了，并无法获取文章列表和链接，请你重新生成，之前代码：{result['code']}"
            else:
                print(f"已达最大重试次数 {max_retries}，生成失败")
                return {"success": False, "url": url}
            try_times += 1

    return {
        "success": True,
        "url": url,
        "html_length": len(html),
        **result
    }

async def test_code(
    source_id
):
    try:
        module_name = f"spider_{source_id}"
        full_module_name = "other_sources." + module_name

        # 清除模块缓存，确保每次都重新加载刚写入的新文件
        sys.modules.pop(full_module_name, None)
        sys.modules.pop(module_name, None)

        module = importlib.import_module(full_module_name)
        # 遍历模块中的所有对象，筛选出继承BaseProcess的类
        for name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseProcess) and obj != BaseProcess:
                print(f"\n--- 启动 {obj.spider_name} ---")
                spider_instance = obj()
                results = spider_instance.crawl()
                print(f"\n--- 测试结果 {results} ---")
                if len(results) > 0:
                    print("测试通过")
                    return True
                else:
                    print("测试未通过，正在重新生成代码")
                    return False
    except Exception as e:
        print("测试代码过程出错：", e)
        return False

if __name__ == "__main__":
    # 测试代码生成
    pass
