import time
from typing import Any, Dict, List, Tuple

from .llm_web_search import fetch_llm_search_ai_keywords


_CACHE: Dict[str, Any] = {"expires_at": 0.0, "data": None}


async def get_ai_hot_keywords(
    limit: int = 20,
    cache_ttl_s: int = 300,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    now = time.time()
    cache_key = f"llm_search|{int(cache_ttl_s)}"
    if _CACHE["data"] is not None and now < float(_CACHE["expires_at"]) and _CACHE["data"].get("cache_key") == cache_key:
        data = _CACHE["data"] or {}
        meta: Dict[str, Any] = dict(data.get("meta", {}))
        meta["cache"] = "hit"
        return data.get("items", [])[: max(1, limit)], meta

    items, meta = await fetch_llm_search_ai_keywords(limit=limit)

    meta["cache"] = "miss"
    payload = {"items": items, "meta": meta, "cache_key": cache_key}
    _CACHE["data"] = payload
    _CACHE["expires_at"] = now + max(1, int(cache_ttl_s))
    return items, meta
