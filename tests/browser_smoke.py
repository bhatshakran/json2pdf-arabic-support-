"""Optional end-to-end smoke test against a running local web server."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

APP_URL = os.environ.get("APP_URL", "http://localhost:8080")

with sync_playwright() as p, TemporaryDirectory() as folder:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None)
    for mobile, size in [(False, {"width": 1440, "height": 1000}), (True, {"width": 430, "height": 932})]:
        context = browser.new_context(viewport=size, is_mobile=mobile, has_touch=mobile, accept_downloads=True)
        page = context.new_page()
        requests, errors = [], []
        page.on("request", lambda req: requests.append(req.url))
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(APP_URL)
        page.locator("#tableSampleButton").click()
        assert page.locator("#input-section").is_visible()
        assert not page.locator("#settings-section").is_visible()
        assert page.locator("#jsonInput").evaluate("e => e.clientHeight < 550 && e.scrollHeight > e.clientHeight")
        page.locator("#toDesign").click()
        assert not page.locator("#input-section").is_visible()
        page.locator("#toPreview").click()
        page.frame_locator("#quickPreview").locator(".spreadsheet").wait_for()
        assert page.frame_locator("#quickPreview").locator("tbody tr").count() == 23
        assert page.frame_locator("#quickPreview").locator("th").count() == 11
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1")
        page.locator("#exactPreviewTab").click()
        page.wait_for_function("document.querySelector('#pdfPageImage').naturalWidth > 0")
        with page.expect_download() as download:
            page.locator("#mobileExportButton" if mobile else "#exportButton").click()
        dest = Path(folder) / "smoke.pdf"
        download.value.save_as(dest)
        assert dest.read_bytes().startswith(b"%PDF-")
        assert sum("/api/pdf/export" in url for url in requests) == 1
        page.locator('.step-chip[data-scroll-target="settings-section"]').click()
        page.locator("#documentDetails summary").click()
        page.locator("#documentTitle").fill("Updated matrix")
        page.locator("#toPreview").click()
        page.frame_locator("#quickPreview").get_by_role("heading", name="Updated matrix").wait_for()
        page.locator("#exactPreviewTab").click()
        page.wait_for_function("document.querySelector('#previewStatus').textContent.includes('ready to download')")
        assert sum("/api/pdf/export" in url for url in requests) == 2
        assert not errors, errors
        context.close()
        print(f"{'Mobile' if mobile else 'Desktop'} smoke test passed")
    browser.close()
