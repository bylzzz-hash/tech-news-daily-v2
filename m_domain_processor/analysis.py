import os
from openai import AsyncOpenAI
from dotenv import load_dotenv
import json



# Load env from .env.local in root
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env.local'))

client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
)
model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

async def analyze_article(title: str, content: str = ""):
    """
    Analyzes the article content to extract summary, key points, tags, and publish time.
    """
    from llm_api_new import call_new_llm_api
    try:
        result_text = await call_new_llm_api(task_type=1, article_content=content)
        return json.loads(result_text)
    except Exception as e:
        print(f"分析文章出错 : {e}, 文章内容：{content[:200]}")
        return {
            "summary": "AI 分析失败",
            "key_points": [],
            "tags": "",
            "publish_time": "",
            "category_l1": "",
            "category_l2": ""
        }


async def wash_article(title: str, content: str = ""):
    """
    Analyzes the article content to extract summary, key points, tags, and publish time.
    """
    from llm_api_new import call_new_llm_api
    try:
        result_text = await call_new_llm_api(task_type=2, article_title=title, article_content=content)
        return result_text

    except Exception as e:
        print(f"清洗文章出错 {title}: {e}")
        return "清洗文章出错"
