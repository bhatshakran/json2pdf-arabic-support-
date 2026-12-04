"""A single reusable Chromium worker; Playwright sync objects stay on their own thread."""
from concurrent.futures import ThreadPoolExecutor
import os
import shutil

from playwright.sync_api import sync_playwright

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pdf-chromium")
_playwright = None
_browser = None


def _start():
    global _playwright, _browser
    if _browser is not None and _browser.is_connected():
        return _browser
    if _playwright is None:
        _playwright = sync_playwright().start()
    executable = os.environ.get("CHROMIUM_EXECUTABLE") or shutil.which("chromium") or None
    _browser = _playwright.chromium.launch(executable_path=executable, headless=True,
                                            args=["--disable-dev-shm-usage"])
    return _browser


def _render(html: str) -> bytes:
    browser = _start()
    context = browser.new_context(java_script_enabled=False, offline=True)
    try:
        page = context.new_page()
        page.set_default_timeout(30_000)
        page.route("**/*", lambda route: route.abort())
        page.set_content(html, wait_until="load", timeout=30_000)
        page.emulate_media(media="print")
        page.evaluate("document.fonts.ready")
        return page.pdf(print_background=True, prefer_css_page_size=True)
    finally:
        context.close()


def render_pdf(html: str) -> bytes:
    return _executor.submit(_render, html).result()


def warm_up() -> None:
    _executor.submit(_start).result()


def _close() -> None:
    global _browser, _playwright
    if _browser is not None:
        _browser.close()
        _browser = None
    if _playwright is not None:
        _playwright.stop()
        _playwright = None


def close_renderer() -> None:
    _executor.submit(_close).result()
