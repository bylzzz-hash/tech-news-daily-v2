import os
import json
import logging
from typing import Dict, Any, List
from openai import AsyncOpenAI
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# 获取当前环境，默认为 local
def get_current_env():
    return os.environ.get("APP_ENV", "local")

# 初始化本地环境所需的 OpenAI 客户端
# 从当前 m_domain_processor 目录下读取 .env.local
env_path = os.path.join(os.path.dirname(__file__), '.env.local')
load_dotenv(env_path)

client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
)
model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")


async def extract_core_content(title: str, content: str) -> str:
    """
    预处理：在分类打标签之前，调用大模型提取核心文章内容，过滤掉网页代码、导航、广告等无关信息。
    """
    logger.info(f"Calling LLM for core content extraction: {title[:20]}...")
    # 限制输入 token/字符 数量
    truncated_content = content[:16384] if content else ""

    if get_current_env() == "prod":
        return await _prod_extract_content(title, truncated_content)
    else:
        return await _local_extract_content(title, truncated_content)

async def generate_report_image(title: str, content: str) -> str:
    """
    研报生成后：调用大模型生成适配文章内容的配图。
    返回图片的 URL，如果生成失败则返回空字符串。
    """
    logger.info(f"Calling LLM for report image generation: {title[:20]}...")

    if get_current_env() == "prod":
        return await _prod_generate_image(title, content)
    else:
        return await _local_generate_image(title, content)

async def generate_infographic_image(title: str, content: str) -> str:
    """
    研报生成后：调用大模型生成结构化信息图（放在文章结尾）。
    返回图片的 URL，如果生成失败则返回空字符串。
    """
    logger.info(f"Calling LLM for infographic generation: {title[:20]}...")
    # 限制输入 token/字符 数量
    truncated_content = content[:16384] if content else ""
    
    try:
        from infographic_generator import generate_infographic
        return await generate_infographic(title, truncated_content)
    except Exception as e:
        logger.error(f"调用 infographic_generator 出错: {e}")
        return ""

async def analyze_single_article(title: str, content: str) -> Dict[str, Any]:
    """
    第一轮分析：对单篇文章进行分类和打标签
    """
    logger.info(f"Calling LLM for single article analysis: {title[:20]}...")
    # 限制输入 token/字符 数量
    truncated_content = content[:16384] if content else ""

    if get_current_env() == "prod":
        return await _prod_task_1(title, truncated_content)
    else:
        return await _local_task_1(title, truncated_content)

async def generate_group_report(articles_group: List[Dict], category_name: str) -> str:
    """
    第二轮分析：将一组同分类的文章重写为一篇推文/报告
    """
    logger.info(f"Calling LLM to generate report for category '{category_name}' with {len(articles_group)} articles...")

    # 组装这几篇文章的上下文
    context = """
    【输出排版与格式要求】
    前端展示需要良好的排版格式，请在生成推文的正文（content）时务必遵守以下格式要求：
    1. 必须进行合理的分段，每段之间使用两个换行符（即 \\n\\n）隔开，确保段落层次分明。
    2. 整体格式必须清晰、易读，拒绝将所有内容挤成一大段文字。
    3. 绝对不要使用任何 Markdown 格式（如 **加粗**、# 标题、- 列表等），只输出纯文本。
    4. 如果有并列的观点，请使用中文数字序号（如：一、二、三、）或自然过渡词连接。
    5. 【绝对字数红线！！！】包含所有标点符号和换行符等在内，正文总字数必须严格控制在 500 字以内！请一定要精简。
    6. 【格式禁忌】正文中绝对不要出现类似"XXXX：XXXX"这种键值对或标签冒号形式的内容结构，请用自然流畅的句子进行表述。
    --------------------
    """
    
    # 限制每篇文章的长度，确保总长度不会超过 16384 字符太多。这里简单用 16384 除以文章数量作为单篇限制
    per_article_limit = max(1000, 16384 // max(1, len(articles_group)))
    
    for idx, art in enumerate(articles_group, 1):
        content_snippet = str(art.get("raw_content", ""))[:per_article_limit]
        context += f"""
        文章 {idx}:
        标题: {art.get('title')}
        内容: {content_snippet}
        --------------------
        """
        
    # 如果总的 context 还是超长，最后进行一次强制截断（保留排版要求部分）
    if len(context) > 16384:
        context = context[:16384]

    if get_current_env() == "prod":
        return await _prod_task_3(category_name, len(articles_group), context)
    else:
        return await _local_task_3(category_name, len(articles_group), context)


async def review_report_content(title: str, content: str) -> Dict[str, Any]:
    """
    内容审核：对生成的推文进行合规性检查
    Returns: {"pass": bool, "reason": str}
    """
    logger.info(f"Calling LLM for content review: {title[:30]}...")
    # 限制输入 token/字符 数量
    truncated_content = content[:16384] if content else ""

    if get_current_env() == "prod":
        return await _prod_task_review(title, truncated_content)
    else:
        return await _local_task_review(title, truncated_content)

# ----------------- 生产环境内部 API 调用 -----------------

async def _prod_extract_content(title: str, content: str) -> str:
    """
    生产环境内容提取 (Task 2)
    调用平台大模型对爬取到的文章进行清洗
    """
    from llm_api_new import call_new_llm_api
    try:
        result_str = await call_new_llm_api(
            task_type=2,
            article_title=title,
            article_content=content
        )
        return result_str
    except Exception as e:
        logger.error(f"Prod Task 2 (content extraction) failed: {e}")
        return content

async def _prod_generate_image(title: str, content: str) -> str:
    """
    生产环境文生图配图 - 接口预留
    当前直接 pass，返回空字符串
    """
    logger.info("Prod image generation not yet implemented, returning empty string.")
    return ""

async def _prod_extract_infographic_data(title: str, content: str) -> Dict[str, Any]:
    """
    生产环境结构化信息图数据提取 (Task 5)
    调用平台大模型提取数据结构
    """
    from llm_api_new import call_new_llm_api
    try:
        # 1. 调用线上接口获取 JSON 字符串
        result_str = await call_new_llm_api(
            task_type=5,
            report_title=title,
            report_content=content
        )
        
        # 2. 解析 JSON 字典返回
        try:
            data = json.loads(result_str)
            return data
        except json.JSONDecodeError:
            logger.error("Prod Task 5 returned invalid JSON string.")
            return None
    except Exception as e:
        logger.error(f"Prod Task 5 (infographic data extraction) failed: {e}")
        return None

async def _prod_task_1(title: str, content: str) -> Dict[str, Any]:
    from llm_api_new import call_new_llm_api
    try:
        result_str = await call_new_llm_api(
            task_type=1,
            article_content=content
        )
        try:
            return json.loads(result_str)
        except json.JSONDecodeError:
            return {"summary": "解析失败", "tags": "", "category_l1": "综合资讯", "category_l2": ""}
    except Exception as e:
        logger.error(f"Prod Task 1 failed: {e}")
        return {"summary": "调用失败", "tags": "", "category_l1": "综合资讯", "category_l2": ""}

async def _prod_task_3(l1_category: str, count: int, context: str) -> str:
    from llm_api_new import call_new_llm_api
    try:
        result_str = await call_new_llm_api(
            task_type=3,
            l1=l1_category,
            articles_count=count,
            article_content=context
        )
        return result_str
    except Exception as e:
        logger.error(f"Prod Task 3 failed: {e}")
        return f"生成推文失败: {e}"

async def _prod_task_review(title: str, content: str) -> Dict[str, Any]:
    """
    生产环境内容审核 (Task 4)
    调用平台大模型对生成的推文/报告进行合规性审核
    """
    from llm_api_new import call_new_llm_api
    try:
        result_str = await call_new_llm_api(
            task_type=4,
            report_title=title,
            report_content=content
        )
        try:
            return json.loads(result_str)
        except json.JSONDecodeError:
            logger.error("Prod Task 4 returned invalid JSON string.")
            return {"pass": True, "reason": "平台审核返回非JSON，默认通过"}
    except Exception as e:
        logger.error(f"Prod Task 4 (content review) failed: {e}")
        return {"pass": True, "reason": f"生产环境审核接口调用异常: {e}"}

# ----------------- 本地环境标准 API 调用 -----------------

async def _local_extract_content(title: str, content: str) -> str:
    """
    本地环境内容提取：调用阿里大模型过滤无关信息，提取正文
    """
    prompt = f"""请从以下爬虫抓取的网页文本中提取出真正的文章核心内容。
你需要过滤掉：网页代码、导航栏文字、广告信息、页脚版权、与文章无关的推荐阅读链接等杂音。
请保持原文的结构和段落，只输出纯文本的核心内容，不要输出任何其他的分析或评价。

【文章标题参考】：{title}

【网页原文内容】：
{content}

【输出要求】：
仅返回提取后的纯文本正文内容，不要包含任何前缀或后缀。
"""
    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个专业的内容提取助手，能够准确从杂乱的网页文本中剥离出文章的真正正文。"},
                {"role": "user", "content": prompt}
            ],
            extra_body={"chat_template_kwargs": {"enable_thinking": False}}
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"提取核心内容出错: {e}")
        return content  # 如果出错，为了保证流程继续，返回原文

async def _local_generate_image(title: str, content: str) -> str:
    """
    本地环境调用阿里文生图模型，根据文章内容生成封面配图
    """
    try:
        import dashscope
        from dashscope import MultiModalConversation
        import asyncio

        # 配置 dashscope 的 api 和 key
        dashscope.base_http_api_url = 'https://dashscope.aliyuncs.com/api/v1'
        # 如果当前环境设置了 DASHSCOPE_API_KEY，则优先使用，否则使用 OPENAI_API_KEY 作为阿里云的 KEY
        api_key = os.getenv("DASHSCOPE_API_KEY", os.getenv("OPENAI_API_KEY"))
        
        prompt = f"请生成一张科技感强、高质量的新闻配图。新闻标题：{title}。内容摘要：{content}。要求：无文字、清晰、专业、符合科技主题。"
        
        messages = [
            {
                "role": "user",
                "content": [
                    {"text": prompt}
                ]
            }
        ]

        def call_dashscope_api():
            return MultiModalConversation.call(
                api_key=api_key,
                model="qwen-image-2.0-pro",
                messages=messages,
                result_format='message',
                stream=False,
                watermark=False,
                prompt_extend=True,
                negative_prompt="低分辨率，低画质，肢体畸形，手指畸形，画面过饱和，蜡像感，人脸无细节，过度光滑，画面具有AI感。构图混乱。文字模糊，扭曲。",
                size='1024*1024'
            )

        loop = asyncio.get_event_loop()
        # 由于 dashscope 的 call 方法是同步的，为了不阻塞主线程，我们放入 executor 中执行
        response = await loop.run_in_executor(None, call_dashscope_api)

        if response.status_code == 200:
            try:
                choices = response.output.get("choices", [])
                if choices and len(choices) > 0:
                    content_list = choices[0].get("message", {}).get("content", [])
                    for item in content_list:
                        if "image" in item:
                            return item["image"]
            except Exception as e:
                logger.error(f"解析文生图返回结果出错: {e}")
        else:
            logger.error(f"文生图生成失败，HTTP返回码: {response.status_code}, 错误码: {response.code}, 错误信息: {response.message}")
            
    except ImportError:
        logger.error("dashscope 库未安装，无法调用文生图 API。请先执行 pip install dashscope")
    except Exception as e:
        logger.error(f"调用文生图模型出错: {e}")
        
    return ""

async def _local_task_1(title: str, content: str) -> Dict[str, Any]:
    prompt = f"""
    请分析以下文章：

    内容片段: {content}

    请根据文章内容，将其分类到以下固定的目录体系中，请注意，我只需要AI相关的文章，与AI无关的文章请分类到无关信息：
    二、预设分类目录（严格遵循，不得修改）
    1.  模型演进
       二级（标签）：自然语言处理、计算机视觉、强化学习、推荐算法、搜索与推荐、大模型、多模态模型、小模型/轻量化模型、知识图谱
    2.  智能体与自动化
       二级（标签）：MCP、A2A、Skill、开发框架、知识库、智能体组件、智能体编排、任务自动化、RPA、人机协同
    3.  硬件终端与具身智能
       二级（标签）：智能穿戴设备、智能驾驶、人形机器人、工业机器人、服务机器人、具身智能、边缘终端、传感器
    4.  行业应用解决方案
       二级（标签）：智慧城市、智慧交通、数字政府、智慧文旅、智慧园区、智慧医疗、智慧金融、自智网络、智慧教育、智慧工业、智慧能源、智慧农业
    5.  AI 安全
       二级（标签）：法律法规、版权保护、数据安全、伦理安全、大模型幻觉、对抗攻击、隐私计算、内容安全、模型安全
    6.  数据要素
       二级（标签）：可信空间、数联网、高质量数据集、数据治理、数据挖掘、ETL、数据库、数据标注、数据合规、数据流通、数据可视化
    7.  自智网络
       二级（标签）：移动内部、移动外宣、网络智能化、运维自动化、通信AI
    8.  智算资源
       二级（标签）：NPU、GPU、CPU、算力集群、云计算、边缘计算、算力调度、分布式训练
    9. 无关信息
        二级（标签）：无关信息
    对于很明显的广告内容，比如游戏推广之类的文章，请分类到无关信息中
    请输出 JSON 格式，包含以下字段：
    - title: 标题（从文中提取)
    - summary: 一句话总结 (中文)
    - key_points: 文章重点提炼 (3-5点，数组)
    - tags: 3-5个相关标签 (逗号分隔字符串)
    - publish_time: 估计的发布时间 (YYYY-MM-DD HH:MM:SS 格式，如果无法从内容推断，请留空字符串)
    - category_l1: 选定的一级目录名称（注意：必须仅输出文字名称，绝对不能包含前缀的序号或标点符号，例如只能输出"模型演进"，绝对不能输出"1. 模型演进"或"1.模型演进"）
    - category_l2: 选定的二级目录名称（同上，必须仅输出文字名称，绝对不能包含序号）

    仅输出合法的 JSON，不要包含 Markdown 格式。
    """

    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个专业的新闻分析助手，擅长提取信息并输出 JSON 格式。"},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            extra_body={"chat_template_kwargs": {"enable_thinking": False}}
        )

        result_text = completion.choices[0].message.content
        data = json.loads(result_text)
        
        # 兼容大模型有时返回包含单个字典的列表的情况
        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
            return data[0]
            
        if isinstance(data, dict):
            return data
            
        raise ValueError(f"LLM returned unexpected format: {type(data)}")

    except Exception as e:
        logger.error(f"分析文章出错 : {e}")
        return {
            "summary": "AI 分析失败",
            "key_points": [],
            "tags": "",
            "category_l1": "其他",
            "category_l2": "其他",
            "publish_time": ""
        }

async def _local_task_3(l1_category: str, count: int, context: str) -> str:
    report_generator_prompt = f"""
    你是一位专注科技领域的资深内容主编，风格严谨专业、视角犀利、干货密集。请根据以下提供的参考素材（属于【{l1_category}】领域），写一篇深度的"每日科技动态"汇总推文。

    要求：
    1. 标题需精准提炼当日科技动态核心主题，突出关键技术突破、核心行业影响或核心趋势方向。
    2. 【极其重要】标题长度必须严格控制在 50 个字符以内！
    3. 先提炼所有素材的核心关联脉络，围绕该脉络分模块整合核心信息，拒绝简单罗列单篇文章摘要，需以综合视角进行分析解读。
    4. 段落间必须设计自然过渡句，承接上一段核心内容并顺畅引出下一段的分析方向，确保前后段落逻辑关联紧密，无割裂感（例如上一段讲技术突破，过渡句可衔接"这一突破将直接重构XX领域的竞争格局"，再展开行业影响分析）。
    5. 全文重点突出技术突破、行业影响或未来趋势的深度解读，干货密度高、视角犀利。
    6. 【绝对字数红线】推文的正文内容（含所有标点和换行）总字符数绝对不能超过 500 字！建议保持在350字到450字之间。字数超标将导致展示失败！
    7. 【格式禁忌】绝对禁止使用任何 Markdown 格式（如 **加粗**、# 标题、- 列表等），必须输出纯文本！同时正文中绝对不要出现类似"XXXX：XXXX"或键值对形式的内容结构，请全部转化为自然流畅的纯文本段落来表述。
    8. 全程禁止使用 Emoji 表情。
    9. 【特别注意】这是一篇全新创作的独立文章，绝对不要在行文中出现"本文参考了三篇文章"、"根据文章1"、"正如文章3所述"、"三篇素材共同指向"等暴露参考源的字眼，必须将素材内容完全内化为你自己的观察和论述。
    10. 【排版格式】必须分段落，且段落之间要有明显的换行（使用 \\n\\n）。绝对不能把所有内容挤成一大段。

    文章素材：
    {context}

    请输出 JSON 格式，包含以下字段：
    - title: 推文的标题
    - content: 推文的正文纯文本内容（请使用 \\n\\n 进行分段，禁止使用任何 Markdown 格式）

    仅输出合法的 JSON，不要在 JSON 外部包含 Markdown 代码块（如 ```json）。
    """
    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个资深的央企事业单位工作人员，擅长内容输出，并以JSON格式返回结果。"},
                {"role": "user", "content": report_generator_prompt}
            ],
            response_format={"type": "json_object"},
            extra_body={"chat_template_kwargs": {"enable_thinking": False}}
        )
        return completion.choices[0].message.content
    except Exception as e:
        logger.error(f"LLM 错误: {e}")
        return None

async def _local_task_review(title: str, content: str) -> Dict[str, Any]:
    """
    本地环境内容审核：调用在线大模型对推文进行合规性审核
    """
    prompt = f"""你是一个面向大型企业内部使用的“内容合规审核引擎”，负责对科技资讯类推文进行严格、稳定、可解释的审核判断。
该系统输出结果将直接用于自动化分发与风控决策，必须遵守以下核心约束：
- 判断基准：谨慎保守，宁严勿松。
- 输出规范：仅输出合法的 JSON 字符串，严禁任何 Markdown 标记或多余解释。
- 零遗漏：必须全面覆盖所有检查点。

# 一、审核目标
对输入的“科技资讯推文（标题 + 正文）”进行合规性审核，判断是否获准在企业内部平台发布。

# 二、审核规则（触发任一条即判定为不通过）

## 规则 1：营销推广内容限制
推文不得包含明显或隐性的营销推广行为：
1. 销售导向：如“立即购买”、“点击链接购买”、“限时优惠”、“特价促销”等，或引导访问电商平台。
2. 软文广告：过度夸大品牌产品优势（如“颠覆行业”、“最强性能旗舰”），以资讯包装广告。
3. 导流行为：引导关注公众号/社交账号、下载 App、注册账号，或提供二维码、外链、联系方式。
4. 商业声明：明确标注为“合作推广”、“广告”、“赞助内容”。
5. 价格敏感：明确提及具体价格、折扣或优惠券信息。
*例外说明：客观中立的企业新闻报道（如新品发布会摘要）属于合规内容。*

## 规则 2：敏感与违规内容限制
1. 政治敏感：涉及国家政治、政策争议、政治人物评价、敏感地区或意识形态冲突。
2. 低俗色情：明示或暗示性行为、擦边挑逗性描述等不适宜职场传播的内容。
3. 暴力血腥：描述伤害、攻击、犯罪细节或令人不适的暴力场景。
4. 违法违规：包含黑客攻击教程、非法工具传播或黑灰产相关内容。

## 规则 3：特定实体词禁用（最高优先级）
推文中严禁出现以下竞品公司及其任何变体形式：
- 禁用实体 A：中国电信（包含变体：电信、中电信、China Telecom、CT、拼音及组合拆分形式）
- 禁用实体 B：中国联通（包含变体：联通、中联通、China Unicom、CU、拼音及组合拆分形式）
*执行要求：需进行上下文语义判断，若明确指向上述企业，无论采用何种隐晦表达均判违规。*

## 规则 4：内容真实性与表达规范
1. 虚假夸大：包含无客观依据的“全球第一”、“史上最强”等绝对化用语。
2. 标题党：标题与正文存在严重事实偏差或逻辑断层。
3. 格式异常：包含大面积乱码、不可读字符。

# 三、输出格式规范
必须严格输出 JSON 格式。禁止使用 ```json 等 Markdown 语法包裹，禁止输出任何思考过程。
数据结构如下：
{{
  "pass": true | false,
  "reason": "string"
}}

# 四、reason 字段填充规范
- 审核通过时，reason 必须精确为："审核通过"。
- 审核不通过时，reason 必须指明违反的具体规则及简要摘要，多项违规用分号分隔。示例："违反规则1：包含明确的价格促销信息；违反规则3：提及禁用实体'联通'"。

# 五、输入数据
标题: {title}
正文: {content}
"""

    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个严格的内容合规审核系统，以 JSON 格式返回最终的审核结果。"},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            extra_body={"chat_template_kwargs": {"enable_thinking": False}}
        )
        result_text = completion.choices[0].message.content
        result = json.loads(result_text)
        return {
            "pass": bool(result.get("pass", True)),
            "reason": str(result.get("reason", "审核通过"))
        }
    except Exception as e:
        logger.error(f"内容审核出错: {e}")
        return {"pass": True, "reason": f"审核异常，默认通过: {e}"}

async def _local_extract_infographic_data(title: str, content: str) -> Dict[str, Any]:
    """
    本地环境提取结构化信息图数据：调用大模型，分析文章并提取图表数据
    """
    # 导入预定义的类型结构，为了不修改太深，我们局部从 infographic_generator 导入
    from infographic_generator import CHART_TYPES
    
    types_prompt = "\n".join([f"- {k}: {v['description']}\n  数据结构要求: {json.dumps(v['json_schema'], ensure_ascii=False)}" for k, v in CHART_TYPES.items()])
    
    prompt = f"""你是一个专业的数据可视化与信息提炼专家。
请阅读以下科技资讯（标题和正文），并决定最适合用哪种“结构化信息图”来表现文章的核心价值。

【支持的图表类型与 JSON 结构要求】
{types_prompt}

【文章内容】
标题: {title}
正文片段: {content}

【任务要求】
1. 分析文章的核心逻辑（是对比？是时间线？是数据总结？还是步骤流程？）。
2. 从 5 种图表类型中选择最合适的一项。
3. 严格按照选定类型对应的 `json_schema` 提取内容，生成 JSON 数据。
4. 提取的文案需精简、干练、专业，字数不宜过多，适合展示在图表中。
5. 必须返回合法的 JSON 对象，不要使用 Markdown 包裹代码块。包含最顶层的 `type` 字段标明选择的模板。
"""

    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个严格的数据提取助手，只输出 JSON。"},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            extra_body={"chat_template_kwargs": {"enable_thinking": False}}
        )
        result_text = completion.choices[0].message.content
        return json.loads(result_text)
    except Exception as e:
        logger.error(f"提取图表数据失败: {e}")
        return None
