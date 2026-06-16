import asyncio
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def _run_async(coro_fn, *args, **kwargs):
    """在同步调度器中运行异步任务"""
    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(coro_fn(*args, **kwargs))
    finally:
        loop.close()


def _fetch_and_save_hot_words_job():
    """定时任务：获取热词并保存到数据库"""
    from database import SessionLocal
    from hot_words_service import fetch_save_hot_words

    logger.info("[Scheduler] Starting hot keywords fetch and save job...")
    try:
        count = _run_async(fetch_save_hot_words, SessionLocal)
        logger.info(f"[Scheduler] Hot keywords job completed, saved {count} entries.")
    except Exception as e:
        logger.error(f"[Scheduler] Hot keywords job failed: {e}")


def _fetch_and_save_tag_heat_job():
    """定时任务：获取标签热度并保存到数据库"""
    from database import SessionLocal
    from tag_heat_service import fetch_and_save_tag_heat

    logger.info("[Scheduler] Starting tag heat fetch and save job...")
    try:
        count = _run_async(fetch_and_save_tag_heat, SessionLocal)
        logger.info(f"[Scheduler] Tag heat job completed, saved {count} entries.")
    except Exception as e:
        logger.error(f"[Scheduler] Tag heat job failed: {e}")


def _daily_fetch_all_job():
    """每日任务：获取热词 + 标签热度并保存"""
    _fetch_and_save_hot_words_job()
    _fetch_and_save_tag_heat_job()


def start_scheduler():
    """启动定时调度器"""
    scheduler.add_job(
        _daily_fetch_all_job,
        trigger=IntervalTrigger(days=7),
        id="daily_fetch_all",
        name="每7天获取热词和标签热度",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("[Scheduler] Background scheduler started. Jobs will run every 7 days.")


def run_initial_fetch():
    """启动时立即执行一次数据获取（异步）"""
    from database import SessionLocal
    from hot_words_service import fetch_save_hot_words
    from tag_heat_service import fetch_and_save_tag_heat

    async def _initial():
        logger.info("[Scheduler] Running initial data fetch...")
        hw_count = await fetch_save_hot_words(SessionLocal)
        th_count = await fetch_and_save_tag_heat(SessionLocal)
        logger.info(f"[Scheduler] Initial fetch done: {hw_count} hot keywords, {th_count} tag heat entries.")

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.ensure_future(_initial())
        else:
            loop.run_until_complete(_initial())
    except RuntimeError:
        asyncio.run(_initial())
