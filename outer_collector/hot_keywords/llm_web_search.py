import json
import os
import re
import time
import datetime
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from openai import AsyncOpenAI

_env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env.local")
load_dotenv(_env_path)


def _build_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_BASE_URL"),
    )


def _parse_keywords(raw: str) -> List[Dict[str, Any]]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []

    if isinstance(data, dict):
        for key in ("data", "items", "keywords", "hot_words", "result"):
            if key in data and isinstance(data[key], list):
                data = data[key]
                break
        else:
            data = [data]

    if not isinstance(data, list):
        return []

    items: List[Dict[str, Any]] = []
    for i, entry in enumerate(data):
        if isinstance(entry, str):
            items.append({"keyword": entry.strip(), "rank": i + 1})
            continue
        if not isinstance(entry, dict):
            continue
        keyword = (
            entry.get("keyword")
            or entry.get("hotWord")
            or entry.get("word")
            or entry.get("title")
            or entry.get("name")
            or ""
        ).strip()
        if not keyword:
            continue
        heat = entry.get("heat") or entry.get("score") or entry.get("rank")
        item: Dict[str, Any] = {"keyword": keyword, "rank": i + 1}
        if isinstance(heat, (int, float)):
            item["heat"] = int(heat)
        items.append(item)

    return items


def _build_prompts() -> tuple[str, str]:
    today = datetime.date.today()
    week_ago = today - datetime.timedelta(days=7)
    date_range = f"{week_ago.strftime('%Y年%m月%d日')}至{today.strftime('%Y年%m月%d日')}"

    system_prompt = (
        f"你是一个专业的AI行业资讯分析师。"
        f"当前日期是{today.strftime('%Y年%m月%d日')}。"
        f"你的任务是搜索并整理{date_range}内互联网上最受关注的AI相关热词和热点话题。"
        f"请使用联网搜索能力获取最新的信息，只关注这个时间范围内发布或爆发的话题。"
    )

    user_prompt = f"""请搜索并整理{date_range}（AI领域）最受关注的热词和热点话题，包括但不限于：
- AI大模型（如GPT、Claude、Gemini、DeepSeek、Qwen等）的最新动态
- AI应用落地（智能体、文生图/视频、代码助手、AI搜索等）
- AI芯片与算力（NVIDIA、华为昇腾等）
- AI安全与监管政策
- AI行业投融资与企业动态
- 机器人与具身智能
- 其他AI领域的热门话题

请返回一个JSON数组，每个元素包含：
- keyword: 热词或热点话题名称（简短精炼，适合展示）
- heat: 热度值（整数，1-100，越高表示越热门）

要求：
1. 返回至少15个、最多30个热词
2. 按热度从高到低排序
3. 仅返回JSON数组，不要其他文字
4. 确保关键词覆盖不同AI子领域，不要全部集中在单一领域
5. 只包含{date_range}期间内出现或爆发的话题，不要包含更早的内容"""

    return system_prompt, user_prompt


async def fetch_llm_search_ai_keywords(
    limit: int = 20,
    model: str | None = None,
    timeout_s: float = 60.0,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    client = _build_client()
    resolved_model = model or os.getenv("OPENAI_MODEL", "qwen-plus")

    started = time.time()

    system_prompt, user_prompt = _build_prompts()
    completion = await client.chat.completions.create(
        model=resolved_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.7,
        max_tokens=2048,
        extra_body={"enable_search": True},
    )

    elapsed_ms = int((time.time() - started) * 1000)

    raw_text = ""
    if completion.choices and completion.choices[0].message:
        raw_text = completion.choices[0].message.content or ""

    items = _parse_keywords(raw_text)
    items = items[: max(1, limit)]

    if not items:
        items = [{"keyword": "AI", "rank": 1, "heat": 100}]

    meta: Dict[str, Any] = {
        "provider": "llm_search",
        "model": resolved_model,
        "elapsed_ms": elapsed_ms,
        "total_fetched": len(items),
        "ai_matched": len(items),
    }
    return items, meta
