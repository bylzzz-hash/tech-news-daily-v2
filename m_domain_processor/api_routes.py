from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from pydantic import BaseModel
from typing import List, Optional, Any
from auth import get_current_user
from database import SessionLocal, Article, Report
from llm_router import get_current_env
from oa_pusher import push_to_oa, build_oa_payload_data
from hot_words_service import (
    fetch_and_push_hot_words, fetch_hot_keywords_from_service,
    get_unpushed_hot_keywords, mark_hot_keywords_pushed, save_hot_keywords_to_db,
    fetch_save_hot_words,
)
from tag_heat_service import (
    get_tag_heat_data, fetch_and_push_tag_heat,
    get_unpushed_tag_heat, mark_tag_heat_pushed, save_tag_heat_to_db,
    fetch_and_save_tag_heat,
)
import json
import datetime
from collections import Counter

api_router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# DTOs
class ReviewRequest(BaseModel):
    action: str  # "approve" or "reject"



@api_router.get("/stats")
def get_stats(db: Session = Depends(get_db), user: str = Depends(get_current_user)):
    total_articles = db.query(Article).count()
    analyzed_articles = db.query(Article).filter(Article.tags != None).count()
    
    total_reports = db.query(Report).count()
    pending_reports = db.query(Report).filter(Report.status == "pending").count()
    approved_reports = db.query(Report).filter(Report.status == "approved").count()
    rejected_reports = db.query(Report).filter(Report.status == "rejected").count()
    pushed_reports = db.query(Report).filter(Report.is_pushed_to_oa == True).count()
    
    # 维度统计
    # 1. 报告一级标签统计
    category_stats_db = db.query(Report.category_l1, func.count(Report.id)).group_by(Report.category_l1).all()
    category_stats = [{"name": cat or "未分类", "value": count} for cat, count in category_stats_db]
    
    # 2. 报告来源统计
    source_stats_db = db.query(Report.contact_name, func.count(Report.id)).group_by(Report.contact_name).all()
    source_stats = [{"name": src or "未知来源", "value": count} for src, count in source_stats_db]
    
    # 3. 报告二级标签统计
    all_reports = db.query(Report.tags).filter(Report.tags != None).all()
    tag_counter = Counter()
    for (tags_str,) in all_reports:
        if tags_str:
            # 假设tags是逗号分隔的字符串，或者JSON数组，根据现有代码结构如果是字符串
            try:
                # 尝试当作 JSON 解析，如果失败则作为逗号分隔字符串
                import json
                tags_list = json.loads(tags_str)
                if not isinstance(tags_list, list):
                    tags_list = [tags_str]
            except Exception:
                tags_list = [t.strip() for t in tags_str.split(",") if t.strip()]
            tag_counter.update(tags_list)
    tag_stats = [{"name": tag, "value": count} for tag, count in tag_counter.most_common(10)]
    
    # 4. 报告状态统计
    status_stats = [
        {"name": "待审批", "value": pending_reports},
        {"name": "已通过", "value": approved_reports},
        {"name": "已拦截", "value": rejected_reports}
    ]
    
    return {
        "raw_data_count": total_articles,
        "first_round_count": analyzed_articles,
        "second_round_count": total_reports,
        "pending_review": pending_reports,
        "approved": approved_reports,
        "rejected": rejected_reports,
        "pushed_to_oa": pushed_reports,
        "category_stats": category_stats,
        "source_stats": source_stats,
        "tag_stats": tag_stats,
        "status_stats": status_stats
    }

@api_router.get("/articles")
def get_articles(
    skip: int = 0, 
    limit: int = 10, 
    db: Session = Depends(get_db), 
    user: str = Depends(get_current_user)
):
    total = db.query(Article).count()
    articles = db.query(Article).order_by(Article.created_at.desc()).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": a.id,
                "title": a.title,
                "source_name": a.source_name,
                "category_l1": a.category_l1,
                "tags": a.tags,
                "summary": a.summary,
                "created_at": a.created_at
            } for a in articles
        ]
    }

@api_router.get("/reports")
def get_reports(
    skip: int = 0, 
    limit: int = 10, 
    status: Optional[str] = None,
    keyword: Optional[str] = None,
    db: Session = Depends(get_db), 
    user: str = Depends(get_current_user)
):
    query = db.query(Report)
    if status:
        if status == "pushed":
            query = query.filter(
                Report.status == "approved",
                Report.is_pushed_to_oa == True
            )
        else:
            query = query.filter(Report.status == status)

    if keyword and keyword.strip():
        kw = keyword.strip()
        pattern = f"%{kw}%"
        query = query.filter(
            or_(
                Report.title.ilike(pattern),
                Report.content.ilike(pattern),
                Report.tags.ilike(pattern),
                Report.category_l1.ilike(pattern)
            )
        )
        
    total = query.count()
    reports = query.order_by(Report.generated_time.desc()).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "title": r.title,
                "category_l1": r.category_l1,
                "content": r.content,
                "tags": r.tags,
                "status": r.status,
                "is_pushed_to_oa": r.is_pushed_to_oa,
                "generated_time": r.generated_time,
                "source_meta": r.source_meta,
                "contact_name": r.contact_name,
                "llm_review_result": r.llm_review_result,
                "llm_review_reason": r.llm_review_reason,
                "image_path": r.image_path,
                "infographic_path": r.infographic_path
            } for r in reports
        ]
    }

@api_router.put("/reports/{report_id}/review")
async def review_report(
    report_id: int,
    request: ReviewRequest,
    db: Session = Depends(get_db),
    user: str = Depends(get_current_user)
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if request.action == "approve":
        report.status = "approved"
    elif request.action == "reject":
        report.status = "rejected"
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

    db.commit()
    return {"success": True, "status": report.status, "is_pushed_to_oa": report.is_pushed_to_oa}

@api_router.post("/reports/push-oa")
async def push_approved_to_oa(
    db: Session = Depends(get_db),
    user: str = Depends(get_current_user)
):
    """将所有已审核通过但未推送的报告批量推送到 OA（prod模式）或生成 JSON 文件（local模式）
    同时从数据库获取最新一批未推送的热词和标签热度，统一推送。"""
    reports = db.query(Report).filter(
        Report.status == "approved",
        Report.is_pushed_to_oa == False
    ).all()

    if not reports:
        return {"success": True, "pushed_count": 0, "message": "没有待推送的报告"}

    current_publish_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    push_data = [{
        "typeName": r.category_l1,
        "title": r.title,
        "content": r.content,
        "contactName": r.contact_name,
        "tag": r.tags,
        "publishTime": current_publish_time,
        "image": r.infographic_path
    } for r in reports]

    # 从数据库获取最新未推送的热词和标签热度
    hot_words_items = get_unpushed_hot_keywords(SessionLocal)
    tag_heat_items = get_unpushed_tag_heat(SessionLocal)

    if get_current_env() == "local":
        # 本地模式：生成 JSON 文件
        final_payload = build_oa_payload_data(push_data)
        test_output_path = "oa_payload_test.json"
        with open(test_output_path, "w", encoding="utf-8") as f:
            json.dump(final_payload, f, ensure_ascii=False, indent=4)
        for r in reports:
            r.is_pushed_to_oa = True
        db.commit()

        # 标记热词和标签热度为已推送
        if hot_words_items:
            mark_hot_keywords_pushed(SessionLocal)
        if tag_heat_items:
            mark_tag_heat_pushed(SessionLocal)

        return {
            "success": True,
            "pushed_count": len(reports),
            "mode": "local",
            "output_file": test_output_path,
            "hot_words_count": len(hot_words_items),
            "tag_heat_count": len(tag_heat_items),
        }
    else:
        # 生产模式：推送到 OA
        success = await push_to_oa(push_data)
        if success:
            for r in reports:
                r.is_pushed_to_oa = True
            db.commit()

            # 推送文章成功后，推送热词和标签热度
            hot_words_success = False
            if hot_words_items:
                from hot_words_service import push_hot_words_to_oa
                hot_words_success = await push_hot_words_to_oa(hot_words_items)
                if hot_words_success:
                    mark_hot_keywords_pushed(SessionLocal)

            tag_heat_success = False
            if tag_heat_items:
                from tag_heat_service import push_tag_heat_to_oa
                tag_heat_success = await push_tag_heat_to_oa(tag_heat_items)
                if tag_heat_success:
                    mark_tag_heat_pushed(SessionLocal)

            return {
                "success": True,
                "pushed_count": len(reports),
                "mode": "prod",
                "hot_words_pushed": hot_words_success,
                "hot_words_count": len(hot_words_items),
                "tag_heat_pushed": tag_heat_success,
                "tag_heat_count": len(tag_heat_items),
            }
        else:
            raise HTTPException(status_code=500, detail="推送 OA 失败")


@api_router.get("/hot-keywords/ai")
async def ai_hot_keywords(
    limit: int = Query(20, ge=1, le=100),
    user: str = Depends(get_current_user)
):
    items, meta = await fetch_hot_keywords_from_service(limit=limit)
    return {"success": True, "items": items, "meta": meta}


@api_router.get("/tag-heat")
async def tag_heat_data(
    window_days: int = Query(7, ge=1, le=30),
    user: str = Depends(get_current_user)
):
    """获取一二级标签热度数据（实时计算）"""
    data = await get_tag_heat_data(SessionLocal, window_days=window_days)
    return {"success": True, "data": data}


@api_router.get("/hot-keywords/db")
async def hot_keywords_from_db(
    limit: int = Query(50, ge=1, le=200),
    user: str = Depends(get_current_user)
):
    """从数据库获取最新一批热词"""
    from database import HotKeyword

    db = SessionLocal()
    try:
        latest_snapshot = db.query(HotKeyword.snapshot_time).order_by(
            HotKeyword.snapshot_time.desc()
        ).first()

        if not latest_snapshot:
            return {"success": True, "items": [], "snapshot_time": None}

        rows = db.query(HotKeyword).filter(
            HotKeyword.snapshot_time == latest_snapshot[0]
        ).order_by(HotKeyword.rank).limit(limit).all()

        return {
            "success": True,
            "snapshot_time": latest_snapshot[0],
            "items": [
                {"keyword": r.keyword, "heat": r.heat, "rank": r.rank, "source": r.source}
                for r in rows
            ],
        }
    finally:
        db.close()


@api_router.get("/tag-heat/db")
async def tag_heat_from_db(
    user: str = Depends(get_current_user)
):
    """从数据库获取最新一批标签热度"""
    from database import TagHeat

    db = SessionLocal()
    try:
        latest_snapshot = db.query(TagHeat.snapshot_time).order_by(
            TagHeat.snapshot_time.desc()
        ).first()

        if not latest_snapshot:
            return {"success": True, "data": [], "snapshot_time": None}

        rows = db.query(TagHeat).filter(
            TagHeat.snapshot_time == latest_snapshot[0]
        ).all()

        return {
            "success": True,
            "snapshot_time": latest_snapshot[0],
            "data": [
                {
                    "firstCateName": r.category_l1_name,
                    "firstCateId": r.category_l1_id,
                    "firstCateDesc": r.category_l1_desc,
                    "hotValue": r.hot_value,
                    "hotTrend": r.hot_trend,
                    "secondCateList": r.second_cate_list or [],
                }
                for r in rows
            ],
        }
    finally:
        db.close()


@api_router.post("/hot-keywords/fetch")
async def trigger_fetch_hot_keywords(
    user: str = Depends(get_current_user)
):
    """手动触发获取热词并保存到数据库"""
    count = await fetch_save_hot_words(SessionLocal)
    return {"success": True, "saved_count": count}


@api_router.post("/tag-heat/fetch")
async def trigger_fetch_tag_heat(
    user: str = Depends(get_current_user)
):
    """手动触发获取标签热度并保存到数据库"""
    count = await fetch_and_save_tag_heat(SessionLocal)
    return {"success": True, "saved_count": count}


