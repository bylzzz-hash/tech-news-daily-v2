import os
import asyncio
import argparse
import logging
import json
import datetime
import re
import httpx
import uuid
from extractor import extract_and_load_data
from llm_router import analyze_single_article, generate_group_report, review_report_content, extract_core_content, generate_report_image
from database import SessionLocal, Article, Report

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("m_domain_main")

async def process_batch(zip_file_path: str, extract_dir: str = "./temp_extract", log_queue: asyncio.Queue = None):
    """
    处理外网传来的 ZIP 数据包的主流程
    """
    def log(msg, level="INFO"):
        if level == "INFO":
            logger.info(msg)
        elif level == "ERROR":
            logger.error(msg)
        elif level == "WARNING":
            logger.warning(msg)
        if log_queue:
            try:
                log_queue.put_nowait(f"[{level}] {msg}")
            except Exception:
                pass

    log(f"Starting batch processing for: {zip_file_path}")
    
    # 1. 解压并读取原始数据
    raw_articles = extract_and_load_data(zip_file_path, extract_dir)
    if not raw_articles:
        log("No valid data found in the ZIP file. Aborting.", level="ERROR")
        return

    log(f"Found {len(raw_articles)} articles to process.")
    
    db = SessionLocal()
    
    # 2. 预处理：提取核心内容
    cleaned_articles = []
    try:
        for i, article in enumerate(raw_articles):
            title = article.get("title", "未知标题")
            raw_content = article.get("raw_content", "")
            url = article.get("url", "")
            
            existing_art = db.query(Article).filter(Article.url == url).first()
            if existing_art:
                article["cleaned_content"] = existing_art.content_text
                article["existing_art"] = existing_art
                cleaned_articles.append(article)
                continue
                
            log(f"Step 1.5 - Extracting content {i+1}/{len(raw_articles)}: {title}")
            try:
                cleaned_content = await extract_core_content(title, raw_content)
            except Exception as extract_e:
                log(f"Error during extraction for '{title}': {extract_e}", level="ERROR")
                cleaned_content = raw_content if raw_content else ""
                
            article["cleaned_content"] = cleaned_content
            cleaned_articles.append(article)
            await asyncio.sleep(1)
    except Exception as e:
        log(f"Fatal error in Step 1.5 loop: {e}", level="ERROR")

    # 3. 第一轮分析：打标签与分类
    analyzed_articles = []
    try:
        for i, article in enumerate(cleaned_articles):
            if "existing_art" in article:
                existing_art = article["existing_art"]
                log(f"Step 1 - Skipping already processed article: {article.get('title')}")
                article_dict = {
                    "db_id": existing_art.id,
                    "title": existing_art.title,
                    "raw_content": existing_art.content_text,
                    "category_l1": existing_art.category_l1,
                    "category_l2": existing_art.category_l2,
                    "tags": existing_art.tags
                }
                if not existing_art.is_used_for_report:
                    analyzed_articles.append(article_dict)
                continue
                
            title = article.get("title", "未知标题")
            cleaned_content = article.get("cleaned_content", "")
            url = article.get("url", "")
            source_name = article.get("source_name", "外网采集")
            
            log(f"Step 1 - Analyzing article {i+1}/{len(cleaned_articles)}: {title}")
            
            try:
                # 调用环境路由的大模型进行单篇分析
                analysis_result = await analyze_single_article(title, cleaned_content)
                
                # 防御性编程：确保 analysis_result 一定是字典
                if not isinstance(analysis_result, dict):
                    log(f"Step 1 - Unexpected analysis result type: {type(analysis_result)}", level="WARNING")
                    if isinstance(analysis_result, list) and len(analysis_result) > 0 and isinstance(analysis_result[0], dict):
                        analysis_result = analysis_result[0]
                    else:
                        analysis_result = {}
            except Exception as analyze_e:
                log(f"Error during analyzing '{title}': {analyze_e}", level="ERROR")
                analysis_result = {}

            try:
                # 将结果存入数据库
                new_article = Article(
                    title=title,
                    url=url,
                    source_name=source_name,
                    content_text=cleaned_content,
                    summary=analysis_result.get("summary", ""),
                    key_points=analysis_result.get("key_points", []),
                    tags=analysis_result.get("tags", ""),
                    category_l1=analysis_result.get("category_l1", "其他"),
                    category_l2=analysis_result.get("category_l2", "其他"),
                    publish_time=analysis_result.get("publish_time", ""),
                    is_used_for_report=False
                )
                db.add(new_article)
                db.commit()
                db.refresh(new_article)
                
                # 将分析结果合并回供下一步使用的字典中
                article["db_id"] = new_article.id
                article["raw_content"] = cleaned_content  # 更新为清洗后的内容，供后续生成报告使用
                article["category_l1"] = new_article.category_l1
                article["category_l2"] = new_article.category_l2
                article["tags"] = new_article.tags
                analyzed_articles.append(article)
            except Exception as db_e:
                log(f"Error saving analyzed article to DB '{title}': {db_e}", level="ERROR")
                db.rollback()
            
            await asyncio.sleep(1) # 控制频率
    except Exception as e:
        log(f"Error during Step 1: {e}", level="ERROR")
        db.rollback()

    # 3. 分组：按 一级分类+二级分类 组合聚合
    groups = {}
    for art in analyzed_articles:
        # 排除“无关信息”类的文章
        if art.get("category_l1") == "无关信息" or art.get("category_l2") == "无关信息":
            continue
            
        # 清洗掉分类名称前面可能带有的数字序号，例如 "1. 模型演进" -> "模型演进"
        raw_l1 = art.get("category_l1", "其他")
        # 确保 raw_l1 和 raw_l2 是字符串，防止大模型返回意外的非字符串类型导致正则或 strip 报错
        if not isinstance(raw_l1, str):
            raw_l1 = str(raw_l1)
        l1 = re.sub(r'^\d+\.\s*', '', raw_l1).strip()
        
        raw_l2 = art.get("category_l2", "其他")
        if not isinstance(raw_l2, str):
            raw_l2 = str(raw_l2)
        l2 = re.sub(r'^\d+\.\s*', '', raw_l2).strip()
        
        # 使用元组作为 key 进行精细化聚合
        key = (l1, l2)
        if key not in groups:
            groups[key] = []
        groups[key].append(art)
        
    log(f"Articles grouped into {len(groups)} specific categories.")

    new_report_ids = []
    try:
        for (l1_name, l2_name), art_list in groups.items():
            if l1_name == "其他":
                continue # 跳过"其他"类的报告生成

            # 按照每 3 篇一组进行切分生成报告
            chunk_size = 3
            for i in range(0, len(art_list), chunk_size):
                chunk = art_list[i:i + chunk_size]

                log(f"Step 2 - Generating report for '{l1_name} - {l2_name}' ({len(chunk)} articles)...")

                # 修改了这里：把 l1 和 l2 都传给大模型，让大模型知道具体的细分领域
                report_content = await generate_group_report(chunk, f"{l1_name}-{l2_name}")

                if report_content:
                    extracted_title = "最新资讯精选"
                    cleaned_report_content = str(report_content)

                    try:
                        # 尝试解析大模型返回的 JSON 格式
                        report_dict = json.loads(report_content)
                        
                        _t = report_dict.get("title", extracted_title)
                        extracted_title = str(_t).strip() if _t is not None else extracted_title
                        
                        _c = report_dict.get("content", cleaned_report_content)
                        cleaned_report_content = str(_c).strip() if _c is not None else cleaned_report_content
                    except Exception as parse_e:
                        log(f"Failed to parse report content as JSON for {l1_name}-{l2_name}. Error: {parse_e}. Falling back to regex extraction.", level="WARNING")
                        # 降级处理：如果解析失败，使用原来的正则提取逻辑
                        all_lines = str(report_content).split('\n')
                        title_line_index = -1
                        for idx, line in enumerate(all_lines):
                            if line.strip():
                                title_line_index = idx
                                break
                        if title_line_index != -1:
                            raw_title_line = all_lines[title_line_index].strip()
                            extracted_title = re.sub(r'^#+\s*', '', raw_title_line)
                            extracted_title = re.sub(r'^\*\*|^\*|\*\*$|\*$', '', extracted_title)
                            extracted_title = re.sub(r'^(标题|Title|推文标题)[:：]\s*', '', extracted_title, flags=re.IGNORECASE).strip()

                            remaining_lines = all_lines[title_line_index + 1:]
                            content_start_index = 0
                            while content_start_index < len(remaining_lines) and not remaining_lines[content_start_index].strip():
                                content_start_index += 1
                            cleaned_report_content = '\n'.join(remaining_lines[content_start_index:]).strip()

                    # 获取这组文章的 ID
                    source_ids = [a.get("db_id") for a in chunk if a.get("db_id")]

                    # 内容审核
                    review_result = await review_report_content(extracted_title, cleaned_report_content)
                    report_status = "pending"
                    report_llm_review_result = "pass"
                    report_llm_review_reason = review_result.get("reason", "")

                    if not review_result.get("pass", True):
                        report_status = "rejected"
                        report_llm_review_result = "fail"
                        log(
                            f"Report rejected by content review: {extracted_title} "
                            f"| Reason: {report_llm_review_reason}",
                            level="WARNING"
                        )

                    # 收集来源名称（去重）
                    source_names = list(dict.fromkeys(
                        a.get("source_name", "") for a in chunk if a.get("source_name")
                    ))
                    contact_name = "、".join(source_names) if source_names else ""

                    # 生成 tag：直接使用二级目录
                    combined_tags = l2_name

                    try:
                        # 存入数据库
                        new_report = Report(
                            category_l1=l1_name,
                            title=extracted_title,
                            content=cleaned_report_content,
                            source_meta=source_ids,
                            contact_name=contact_name,
                            tags=combined_tags,
                            is_pushed_to_oa=False,
                            status=report_status,
                            llm_review_result=report_llm_review_result,
                            llm_review_reason=report_llm_review_reason
                        )
                        db.add(new_report)

                        # 更新这些文章为"已生成报告"
                        if source_ids:
                            db.query(Article).filter(Article.id.in_(source_ids)).update(
                                {"is_used_for_report": True}, synchronize_session=False
                            )
                        db.commit()
                        db.refresh(new_report)
                        new_report_ids.append(new_report.id)
                        log(f"Report saved: {extracted_title}")
                    except Exception as db_e:
                        log(f"Error saving report to DB for category '{l1_name}': {db_e}", level="ERROR")
                        db.rollback()
    except Exception as e:
        log(f"Fatal error in Step 2 loop: {e}", level="ERROR")
        db.rollback()

    # 5. 智能配图生成
    try:
        if new_report_ids:
            import httpx
            import uuid
            static_img_dir = os.path.join(os.path.dirname(__file__), "static", "images")
            os.makedirs(static_img_dir, exist_ok=True)
            
            for idx, r_id in enumerate(new_report_ids):
                report = db.query(Report).filter(Report.id == r_id).first()
                if not report:
                    continue
                log(f"Step 2.5 - Generating cover image {idx+1}/{len(new_report_ids)} for report: {report.title}")
                image_url = await generate_report_image(report.title, report.content)
                
                if image_url:
                    # 下载图片存到本地
                    try:
                        async with httpx.AsyncClient(timeout=30.0) as client:
                            resp = await client.get(image_url)
                            if resp.status_code == 200:
                                ext = image_url.split("?")[0].split(".")[-1]
                                if len(ext) > 5 or not ext.isalnum():
                                    ext = "png"
                                filename = f"{uuid.uuid4().hex}.{ext}"
                                file_path = os.path.join(static_img_dir, filename)
                                with open(file_path, "wb") as f:
                                    f.write(resp.content)
                                
                                # 保存相对路径或可通过 API 访问的路径
                                report.image_path = f"/static/images/{filename}"
                                db.commit()
                                log(f"Cover image downloaded and saved: {report.image_path}")
                            else:
                                log(f"Failed to download image: HTTP {resp.status_code}", level="WARNING")
                    except Exception as img_err:
                        log(f"Error downloading image for report {report.id}: {img_err}", level="ERROR")
                else:
                    log(f"No image generated for report {report.id}", level="WARNING")
                    
                log(f"Step 2.6 - Generating infographic image {idx+1}/{len(new_report_ids)} for report: {report.title}")
                from llm_router import generate_infographic_image
                infographic_path = await generate_infographic_image(report.title, report.content)
                if infographic_path:
                    report.infographic_path = infographic_path
                    try:
                        db.commit()
                        log(f"Infographic image generated and saved: {report.infographic_path}")
                    except Exception as commit_err:
                        log(f"Failed to save infographic_path to DB: {commit_err}", level="ERROR")
                        db.rollback()
                else:
                    log(f"No infographic image generated for report {report.id}", level="WARNING")
                
                await asyncio.sleep(1)
    except Exception as e:
        log(f"Error during Step 2.5 (Image Generation): {e}", level="ERROR")
        db.rollback()

    log("Batch processing complete. Reports generated and saved to database, pending review.")
    db.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="M域服务器：批量处理外网数据")
    parser.add_argument("zip_path", type=str, help="外网传来的数据压缩包路径 (例如: data.zip)")

    args = parser.parse_args()

    # 运行异步主流程
    asyncio.run(process_batch(args.zip_path))
