import logging
import json
import hashlib
from typing import Dict, Any, List
from collections import defaultdict
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# 一级分类信息映射
CATEGORY_INFO: Dict[str, Dict[str, str]] = {
    "模型演进":          {"id": "L1-001", "desc": "涵盖大模型、多模态模型、强化学习、推荐算法等模型层面技术演进。"},
    "智能体与自动化":     {"id": "L1-002", "desc": "智能体开发框架、任务自动化、人机协同与多 Agent 协同编排。"},
    "硬件终端与具身智能": {"id": "L1-003", "desc": "机器人、智能驾驶、智能穿戴等具身智能与硬件终端。"},
    "行业应用解决方案":   {"id": "L1-004", "desc": "AI 在智慧城市、智慧医疗、智慧金融等行业的落地应用。"},
    "AI 安全":          {"id": "L1-005", "desc": "AI 法律法规、伦理安全、数据隐私与内容合规。"},
    "数据要素":          {"id": "L1-006", "desc": "高质量数据集、数据治理、数据流通与数据可视化。"},
    "自智网络":          {"id": "L1-007", "desc": "通信网络智能化、运维自动化与通信 AI。"},
    "智算资源":          {"id": "L1-008", "desc": "GPU/NPU/算力集群、云计算、边缘计算与算力调度。"},
}


def fetch_reports_for_tag_heat(db_session_factory, start_dt: datetime, end_dt: datetime) -> List[Dict[str, Any]]:
    """
    从数据库拉取指定时间区间内的报告
    返回字典列表：[{category_l1, category_l2, generated_time}, ...]
    """
    from database import Report

    db = db_session_factory()
    try:
        rows = db.query(Report.category_l1, Report.category_l2, Report.generated_time).filter(
            Report.status.in_(["pending", "approved"]),
            Report.llm_review_result == "pass",
            Report.generated_time >= start_dt,
            Report.generated_time < end_dt
        ).all()

        result = []
        for r in rows:
            result.append({
                "category_l1": (r[0] or "").strip(),
                "category_l2": (r[1] or "").strip(),
                "generated_time": r[2],
            })
        return result
    finally:
        db.close()


def aggregate_tag_heat(current_rows: List[Dict[str, Any]], prev_rows: List[Dict[str, Any]], top_n_l2: int = 4) -> List[Dict[str, Any]]:
    """
    聚合一级分类的热度，并对比上一周期算趋势。
    返回格式：[{firstCateName, firstCateId, firstCateDesc, hotValue, hotTrend, secondCateList}, ...]
    """
    # 当前窗口：一级 -> 二级 -> count
    cur_l1_count: Dict[str, int] = defaultdict(int)
    cur_l2_count: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in current_rows:
        l1 = r["category_l1"]
        l2 = r["category_l2"]
        if not l1 or l1 in ("其他", "无关信息"):
            continue
        cur_l1_count[l1] += 1
        if l2:
            cur_l2_count[l1][l2] += 1

    # 上一窗口：只统计 L1 数量，用来对比趋势
    prev_l1_count: Dict[str, int] = defaultdict(int)
    for r in prev_rows:
        l1 = r["category_l1"]
        if l1 and l1 not in ("其他", "无关信息"):
            prev_l1_count[l1] += 1

    # 组装结果
    result = []
    for l1, hot in sorted(cur_l1_count.items(), key=lambda x: x[1], reverse=True):
        info = CATEGORY_INFO.get(l1, {"id": "L1-" + hashlib.md5(l1.encode("utf-8")).hexdigest()[:6], "desc": ""})

        prev = prev_l1_count.get(l1, 0)
        if hot > prev:
            trend = "上升"
        elif hot < prev:
            trend = "下降"
        else:
            trend = "平稳"

        # 取 Top N 二级分类
        l2_items = sorted(cur_l2_count.get(l1, {}).items(), key=lambda x: x[1], reverse=True)[:top_n_l2]
        second_list = []
        for idx, (l2_name, l2_count) in enumerate(l2_items, 1):
            second_list.append({
                "secondCateName": l2_name,
                "secondCateDesc": f"近 7 天内该二级分类共生成 {l2_count} 篇推文。",
                "sort": idx,
            })

        result.append({
            "firstCateName": l1,
            "firstCateId": info["id"],
            "firstCateDesc": info["desc"],
            "hotValue": str(hot),
            "hotTrend": trend,
            "secondCateList": second_list,
        })
    return result


def build_tag_heat_oa_payload(payload_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """构建标签热度推送的 OA payload（待接口确定后完善）"""
    # TODO: 待 OA 标签热度推送接口确定后，完善 payload 结构
    return {
        "callType": "tagAndHeat",
        "dataJson": json.dumps(payload_data, ensure_ascii=False)
    }


async def push_tag_heat_to_oa(payload_data: List[Dict[str, Any]]) -> bool:
    """将标签热度推送到 OA 平台（待接口确定后完善）"""
    if not payload_data:
        logger.warning("No tag heat data to push to OA.")
        return False

    logger.info(f"Pushing {len(payload_data)} tag heat entries to OA platform...")

    payload = build_tag_heat_oa_payload(payload_data)

    # TODO: 待 OA 标签热度推送接口确定后，完善实际推送逻辑
    logger.info(f"Tag heat OA push payload prepared: {json.dumps(payload, ensure_ascii=False)[:200]}...")
    logger.warning("Tag heat OA push is not implemented yet. Payload prepared but not sent.")
    return True


async def fetch_and_push_tag_heat(db_session_factory, window_days: int = 7) -> bool:
    """获取标签热度并推送到 OA（完整流程）"""
    logger.info("Starting tag heat fetch and push flow...")

    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=window_days)
    prev_end_dt = start_dt
    prev_start_dt = prev_end_dt - timedelta(days=window_days)

    try:
        cur_rows = fetch_reports_for_tag_heat(db_session_factory, start_dt, end_dt)
        prev_rows = fetch_reports_for_tag_heat(db_session_factory, prev_start_dt, prev_end_dt)
    except Exception as e:
        logger.error(f"Failed to fetch reports for tag heat: {e}")
        return False

    logger.info(f"Current window: {len(cur_rows)} reports, previous window: {len(prev_rows)} reports")

    if not cur_rows:
        logger.warning("No reports in current window, skipping tag heat push.")
        return False

    payload = aggregate_tag_heat(cur_rows, prev_rows)
    logger.info(f"Aggregated to {len(payload)} L1 categories")

    return await push_tag_heat_to_oa(payload)


async def get_tag_heat_data(db_session_factory, window_days: int = 7) -> List[Dict[str, Any]]:
    """获取标签热度数据（供 API 调用）"""
    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=window_days)
    prev_end_dt = start_dt
    prev_start_dt = prev_end_dt - timedelta(days=window_days)

    try:
        cur_rows = fetch_reports_for_tag_heat(db_session_factory, start_dt, end_dt)
        prev_rows = fetch_reports_for_tag_heat(db_session_factory, prev_start_dt, prev_end_dt)
    except Exception as e:
        logger.error(f"Failed to fetch reports for tag heat: {e}")
        return []

    if not cur_rows:
        return []

    return aggregate_tag_heat(cur_rows, prev_rows)


def save_tag_heat_to_db(payload_data: List[Dict[str, Any]], db_session_factory, window_days: int = 7) -> int:
    """将标签热度数据保存到数据库，返回保存条数"""
    from database import TagHeat

    if not payload_data:
        return 0

    db = db_session_factory()
    try:
        now = datetime.now()
        saved_count = 0
        for item in payload_data:
            record = TagHeat(
                category_l1_name=item.get("firstCateName", ""),
                category_l1_id=item.get("firstCateId", ""),
                category_l1_desc=item.get("firstCateDesc", ""),
                hot_value=item.get("hotValue", "0"),
                hot_trend=item.get("hotTrend", "平稳"),
                second_cate_list=item.get("secondCateList", []),
                window_days=window_days,
                snapshot_time=now,
                is_pushed_to_oa=False,
            )
            db.add(record)
            saved_count += 1
        db.commit()
        logger.info(f"Saved {saved_count} tag heat entries to database.")
        return saved_count
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to save tag heat to database: {e}")
        return 0
    finally:
        db.close()


async def fetch_and_save_tag_heat(db_session_factory, window_days: int = 7) -> int:
    """获取标签热度并保存到数据库（供定时任务调用）"""
    logger.info("Fetching tag heat and saving to database...")

    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=window_days)
    prev_end_dt = start_dt
    prev_start_dt = prev_end_dt - timedelta(days=window_days)

    try:
        cur_rows = fetch_reports_for_tag_heat(db_session_factory, start_dt, end_dt)
        prev_rows = fetch_reports_for_tag_heat(db_session_factory, prev_start_dt, prev_end_dt)
    except Exception as e:
        logger.error(f"Failed to fetch reports for tag heat: {e}")
        return 0

    if not cur_rows:
        logger.warning("No reports in current window for tag heat.")
        return 0

    payload = aggregate_tag_heat(cur_rows, prev_rows)
    logger.info(f"Aggregated to {len(payload)} L1 categories.")
    return save_tag_heat_to_db(payload, db_session_factory, window_days)


def get_unpushed_tag_heat(db_session_factory) -> List[Dict[str, Any]]:
    """从数据库获取最新一批未推送的标签热度"""
    from database import TagHeat

    db = db_session_factory()
    try:
        latest_snapshot = db.query(TagHeat.snapshot_time).filter(
            TagHeat.is_pushed_to_oa == False
        ).order_by(TagHeat.snapshot_time.desc()).first()

        if not latest_snapshot:
            return []

        rows = db.query(TagHeat).filter(
            TagHeat.snapshot_time == latest_snapshot[0],
            TagHeat.is_pushed_to_oa == False
        ).all()

        return [
            {
                "firstCateName": r.category_l1_name,
                "firstCateId": r.category_l1_id,
                "firstCateDesc": r.category_l1_desc,
                "hotValue": r.hot_value,
                "hotTrend": r.hot_trend,
                "secondCateList": r.second_cate_list or [],
            }
            for r in rows
        ]
    finally:
        db.close()


def mark_tag_heat_pushed(db_session_factory) -> None:
    """将未推送的标签热度标记为已推送"""
    from database import TagHeat

    db = db_session_factory()
    try:
        db.query(TagHeat).filter(
            TagHeat.is_pushed_to_oa == False
        ).update({TagHeat.is_pushed_to_oa: True})
        db.commit()
        logger.info("Marked tag heat as pushed.")
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to mark tag heat as pushed: {e}")
    finally:
        db.close()
