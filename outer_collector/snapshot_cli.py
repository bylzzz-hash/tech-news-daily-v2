import sys
import io

# 强制 stdout 和 stderr 使用 UTF-8 编码，解决 Windows 下打印特殊字符报错的问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
import sys
import asyncio
from playwright.async_api import async_playwright


def hide_interfering_elements(page):
    """隐藏/移除干扰快照的元素（弹窗、广告、导航栏等）"""
    interfering_selectors = [
        # 通用弹窗类
        ".modal", ".popup", ".dialog", ".alert", ".overlay", ".mask",
        "div[role='dialog']", "div[class*='popup']", "div[class*='modal']",
        # 广告类
        ".ad", ".advertisement", ".banner", ".promotion", "div[class*='ad']",
        # 互动类弹窗
        ".login-popup", ".register-modal", ".cookie-consent", ".privacy-notice"
    ]

    # 执行JS隐藏所有干扰元素
    async def hide_elements():
        for selector in interfering_selectors:
            await page.evaluate(f"""
                (selector) => {{
                    const elements = document.querySelectorAll(selector);
                    elements.forEach(el => {{
                        el.style.display = 'none';
                        el.style.visibility = 'hidden';
                    }});
                }}
            """, selector)

    return hide_elements()  # 修正：直接返回协程对象


async def take_snapshot(url):
    """生成网页快照，自动拦截弹窗、隐藏干扰元素"""
    async with async_playwright() as p:
        # 启动浏览器（无头模式）
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-popup-blocking=false",  # 启用弹窗拦截
                "--disable-notifications",  # 禁用通知弹窗
                "--disable-geolocation",  # 禁用位置请求弹窗
                "--disable-media-autoplay",  # 禁用媒体自动播放
                "--disable-extensions",  # 禁用扩展
                "--no-sandbox",  # 兼容Linux环境
                "--disable-dev-shm-usage"  # 解决内存不足问题
            ]
        )

        # 修正1：移除错误的dialog_handler参数，创建上下文
        context = await browser.new_context(
            # 配置权限
            permissions=["geolocation", "notifications"],
            java_script_enabled=True,
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        )

        page = await context.new_page()

        # 修正2：正确绑定弹窗拦截事件（page层面）
        async def handle_dialog(dialog):
            """自动关闭所有弹窗"""
            await dialog.dismiss()

        page.on("dialog", handle_dialog)  # 核心：绑定弹窗处理函数

        # 拦截网络请求（过滤广告/弹窗相关资源）
        async def route_handler(route):
            """过滤广告/弹窗相关请求"""
            if any(keyword in route.request.url for keyword in ["ad", "popup", "track", "analytics"]):
                await route.abort()
            else:
                await route.continue_()

        await page.route("**/*", route_handler)

        try:
            # 访问网页
            await page.goto(
                url,
                wait_until="networkidle",
                timeout=20000
            )

            # 等待页面加载完成
            await page.wait_for_load_state("domcontentloaded")
            await asyncio.sleep(2)

            # 隐藏干扰元素
            await hide_interfering_elements(page)

            # 我们不再需要生成 PDF
            # await page.pdf(...)

            # 提取页面文本
            extracted_text = await page.evaluate("""
                () => {
                    const mainContent = document.querySelector('main') || 
                                        document.querySelector('.article-content') || 
                                        document.querySelector('#content') || 
                                        document.body;
                    return mainContent ? mainContent.textContent.trim() : document.body.textContent.trim();
                }
            """)

            print("SUCCESS")
            print(f"---TEXT_START---{extracted_text}---TEXT_END---")

        except Exception as e:
            print(f"ERROR: {str(e)}", file=sys.stderr)
            sys.exit(1)
        finally:
            await browser.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python snapshot_cli.py <url>")
        sys.exit(1)

    url = sys.argv[1]
    asyncio.run(take_snapshot(url))
