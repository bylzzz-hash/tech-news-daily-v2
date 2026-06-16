import os
import json
import logging
import random
import time
from typing import Dict, Any
from jinja2 import Environment, FileSystemLoader
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates", "infographics")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "static", "images", "infographics")

# 确保输出目录存在
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 配置 Jinja2
env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))

# 定义图表类型和其预期的数据结构
CHART_TYPES = {
    "checklist": {
        "description": "对比清单型 (Pros & Cons / VS Checklist) - 适用于展示两种路线的优劣对比，或某个产品的优势与隐患分析。",
        "json_schema": {
            "type": "checklist",
            "title": "大标题",
            "subtitle": "副标题/摘要",
            "pros_title": "优势标题(可选)",
            "pros": ["优势点1", "优势点2"],
            "cons_title": "劣势标题(可选)",
            "cons": ["劣势点1", "劣势点2"]
        }
    },
    "timeline": {
        "description": "时间线/发展脉络型 (Timeline & Milestones) - 适用于回顾技术历史发展，或大公司的投资/决策步骤。",
        "json_schema": {
            "type": "timeline",
            "title": "大标题",
            "subtitle": "副标题/摘要",
            "events": [
                {"time": "时间/阶段", "title": "事件标题", "description": "详细描述"}
            ]
        }
    },
    "concept": {
        "description": "核心概念拆解型 (Concept Breakdown) - 适用于定义复杂新技术、拆解核心模块或架构。",
        "json_schema": {
            "type": "concept",
            "title": "大标题",
            "subtitle": "副标题/摘要",
            "concepts": [
                {"name": "概念/模块名", "description": "详细描述", "tags": ["标签1", "标签2"]}
            ]
        }
    },
    "data_card": {
        "description": "数据洞察卡片型 (Data Insights) - 适用于包含较多关键数据指标的文章。",
        "json_schema": {
            "type": "data_card",
            "title": "大标题",
            "subtitle": "副标题/摘要",
            "data_points": [
                {"label": "指标名称", "value": "指标数值", "description": "说明", "trend": "up 或 down 或 none"}
            ]
        }
    },
    "process": {
        "description": "流程步骤型 (Process Flow) - 适用于描述自动化工作流、生产步骤或框架执行逻辑。",
        "json_schema": {
            "type": "process",
            "title": "大标题",
            "subtitle": "副标题/摘要",
            "steps": [
                {"name": "步骤名称", "description": "简短描述"}
            ]
        }
    }
}

TEMPLATE_VARIANTS = {
    "checklist": ["checklist.html", "checklist_v2.html", "checklist_v3.html"],
    "timeline": ["timeline.html", "timeline_v2.html", "timeline_v3.html"],
    "concept": ["concept.html", "concept_v2.html", "concept_v3.html"],
    "data_card": ["data_card.html", "data_card_v2.html", "data_card_v3.html"],
    "process": ["process.html", "process_v2.html", "process_v3.html"],
}



async def generate_infographic(title: str, content: str) -> str:
    """
    根据文章内容生成对应的结构化信息图，保存并返回图片路径。
    返回的路径格式为: /static/images/infographics/xxx.png
    """
    logger.info(f"开始生成结构化配图: {title[:20]}...")
    
    # 局部导入路由相关方法，防止循环导入
    from llm_router import get_current_env, _local_extract_infographic_data, _prod_extract_infographic_data
    
    # 1. 根据环境调用大模型获取结构化数据
    if get_current_env() == "prod":
        data = await _prod_extract_infographic_data(title, content)
    else:
        data = await _local_extract_infographic_data(title, content)
        
    # 2. 调用渲染引擎进行截图并返回图片 URL
    return await render_infographic_from_data(data)

async def render_infographic_from_data(data: Dict[str, Any]) -> str:
    """
    根据提供的结构化数据渲染 HTML 并截图
    """
    if not data or "type" not in data:
        logger.error("大模型未能返回有效的图表数据结构")
        return ""
    
    chart_type = data["type"]
    if chart_type not in CHART_TYPES:
        logger.warning(f"大模型返回了不支持的图表类型: {chart_type}，默认降级为 checklist")
        chart_type = "checklist"
        
    template_candidates = TEMPLATE_VARIANTS.get(chart_type, [f"{chart_type}.html"])
    template_file = random.choice(template_candidates)
    template_variant = os.path.splitext(template_file)[0]
    
    # 2. Jinja2 渲染 HTML
    try:
        template = env.get_template(template_file)
        html_content = template.render(**data)
    except Exception as e:
        logger.error(f"HTML 模板渲染失败 ({template_file}): {e}")
        return ""
    
    # 3. Playwright 截图
    timestamp = int(time.time())
    filename = f"chart_{template_variant}_{timestamp}.png"
    filepath = os.path.join(OUTPUT_DIR, filename)
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            # 设置足够大的视口宽度和高度来容纳横排宽屏卡片，防止截断
            page = await browser.new_page(viewport={"width": 1920, "height": 1080})
            
            # 加载生成的 HTML
            await page.set_content(html_content, wait_until="networkidle")
            
            # 为了让 Tailwind CDN 完全加载，可能需要稍微等待一下
            await page.wait_for_timeout(1000) 
            
            # 精确找到截图区域，这样截图出来的图片就没有多余的留白
            element = await page.query_selector('#capture-area')
            if element:
                await element.screenshot(path=filepath)
            else:
                # 降级全屏截图
                await page.screenshot(path=filepath, full_page=True)
                
            await browser.close()
            
        logger.info(f"成功生成结构化配图: {filepath}")
        return f"/static/images/infographics/{filename}"
    except Exception as e:
        logger.error(f"Playwright 截图失败: {e}")
        return ""
