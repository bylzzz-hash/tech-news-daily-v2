import httpx
import logging
import json
import os
import datetime
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)

# 外网收集器地址（热词服务已合并到 outer_collector），部署时通过环境变量配置
OUTER_COLLECTOR_URL = os.getenv("OUTER_COLLECTOR_URL", "http://localhost:8002")


def save_hot_keywords_to_db(items: List[Dict[str, Any]], db_session_factory) -> int:
    """将热词数据保存到数据库，返回保存条数"""
    from database import HotKeyword

    if not items:
        return 0

    db = db_session_factory()
    try:
        now = datetime.datetime.utcnow()
        saved_count = 0
        for index, item in enumerate(items, start=1):
            keyword = str(item.get("keyword", "")).strip()
            if not keyword:
                continue
            heat = item.get("heat") or item.get("score") or max(1, 100 - index)
            record = HotKeyword(
                keyword=keyword,
                heat=int(heat),
                rank=index,
                source=item.get("source", "llm_web_search"),
                snapshot_time=now,
                is_pushed_to_oa=False,
            )
            db.add(record)
            saved_count += 1
        db.commit()
        logger.info(f"Saved {saved_count} hot keywords to database.")
        return saved_count
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to save hot keywords to database: {e}")
        return 0
    finally:
        db.close()


async def fetch_hot_keywords_from_service(limit: int = 20) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """从独立部署的 hot_keywords 服务获取热词数据"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{OUTER_COLLECTOR_URL}/api/hot-keywords",
                params={"limit": limit}
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("items", []), data.get("meta", {})
    except Exception as e:
        logger.error(f"Failed to fetch hot keywords from service: {e}")
        return [], {}


def build_hot_words_data(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """将原始热词条目构建为 OA 格式"""
    data: List[Dict[str, Any]] = []
    for index, item in enumerate(items, start=1):
        keyword = str(item.get("keyword", "")).strip()
        if not keyword:
            continue
        heat = item.get("heat") or item.get("score") or max(1, 100 - index)
        data.append({"hotWord": keyword, "heat": int(heat)})
    return data


def build_hot_words_push_payload(secret_key: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """构建热词推送预览 payload"""
    hot_words = build_hot_words_data(items)
    return {
        "callType": "hotWords",
        "secretKey": secret_key,
        "dataJson": json.dumps(hot_words, ensure_ascii=False)
    }


def build_hot_words_oa_payload(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """构建热词推送的 OA payload（待接口确定后完善）"""
    # TODO: 待 OA 热词推送接口确定后，完善 payload 结构
    hot_words = []
    for index, item in enumerate(items, start=1):
        keyword = str(item.get("keyword", "")).strip()
        if not keyword:
            continue
        heat = item.get("heat") or item.get("score") or max(1, 100 - index)
        hot_words.append({"hotWord": keyword, "heat": int(heat)})

    return {
        "hotWords": hot_words
    }


async def push_hot_words_to_oa(items: List[Dict[str, Any]]) -> bool:
    """将热词推送到 OA 平台（待接口确定后完善）"""
    if not items:
        logger.warning("No hot keywords to push to OA.")
        return False

    logger.info(f"Pushing {len(items)} hot keywords to OA platform...")

    payload = build_hot_words_oa_payload(items)

    # TODO: 待 OA 热词推送接口确定后，完善实际推送逻辑
    # 1. 确定 OA 热词推送接口地址
    # 2. 确定请求格式和认证方式
    # 3. 实现实际的 HTTP 请求
    logger.info(f"Hot words OA push payload prepared: {json.dumps(payload, ensure_ascii=False)[:200]}...")
    logger.warning("Hot words OA push is not implemented yet. Payload prepared but not sent.")
    return True


async def fetch_and_push_hot_words(limit: int = 20) -> bool:
    """获取热词并推送到 OA（完整流程）"""
    logger.info("Starting hot keywords fetch and push flow...")
    items, meta = await fetch_hot_keywords_from_service(limit=limit)
    if not items:
        logger.warning("No hot keywords fetched, skipping push.")
        return False
    logger.info(f"Fetched {len(items)} hot keywords, provider={meta.get('provider', 'unknown')}")
    return await push_hot_words_to_oa(items)


async def fetch_save_hot_words(db_session_factory, limit: int = 20) -> int:
    """获取热词并保存到数据库（供定时任务调用）"""
    logger.info("Fetching hot keywords and saving to database...")
    items, meta = await fetch_hot_keywords_from_service(limit=limit)
    if not items:
        logger.warning("No hot keywords fetched.")
        return 0
    logger.info(f"Fetched {len(items)} hot keywords, provider={meta.get('provider', 'unknown')}")
    return save_hot_keywords_to_db(items, db_session_factory)


def get_unpushed_hot_keywords(db_session_factory) -> List[Dict[str, Any]]:
    """从数据库获取最新一批未推送的热词"""
    from database import HotKeyword

    db = db_session_factory()
    try:
        latest_snapshot = db.query(HotKeyword.snapshot_time).filter(
            HotKeyword.is_pushed_to_oa == False
        ).order_by(HotKeyword.snapshot_time.desc()).first()

        if not latest_snapshot:
            return []

        rows = db.query(HotKeyword).filter(
            HotKeyword.snapshot_time == latest_snapshot[0],
            HotKeyword.is_pushed_to_oa == False
        ).order_by(HotKeyword.rank).all()

        return [
            {"keyword": r.keyword, "heat": r.heat, "rank": r.rank, "source": r.source}
            for r in rows
        ]
    finally:
        db.close()


def mark_hot_keywords_pushed(db_session_factory) -> None:
    """将未推送的热词标记为已推送"""
    from database import HotKeyword

    db = db_session_factory()
    try:
        db.query(HotKeyword).filter(
            HotKeyword.is_pushed_to_oa == False
        ).update({HotKeyword.is_pushed_to_oa: True})
        db.commit()
        logger.info("Marked hot keywords as pushed.")
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to mark hot keywords as pushed: {e}")
    finally:
        db.close()
