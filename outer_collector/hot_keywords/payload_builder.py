import json
from typing import Any, Dict, List


def _to_heat_value(item: Dict[str, Any], index: int) -> int:
    score = item.get("score")
    if isinstance(score, (int, float)):
        return int(score)

    heat = item.get("heat")
    if isinstance(heat, (int, float)):
        return int(heat)

    hot_tag = item.get("hot_tag")
    if isinstance(hot_tag, str) and hot_tag.isdigit():
        return int(hot_tag)

    rank = item.get("rank")
    if isinstance(rank, int) and rank > 0:
        return max(1, 100 - rank)

    return max(1, 100 - index)


def build_hot_words_data(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    data: List[Dict[str, Any]] = []
    for index, item in enumerate(items, start=1):
        keyword = str(item.get("keyword", "")).strip()
        if not keyword:
            continue
        data.append(
            {
                "hotWord": keyword,
                "heat": _to_heat_value(item, index)
            }
        )
    return data


def build_hot_words_push_payload(secret_key: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    hot_words = build_hot_words_data(items)
    return {
        "callType": "hotWords",
        "secretKey": secret_key,
        "dataJson": json.dumps(hot_words, ensure_ascii=False)
    }

