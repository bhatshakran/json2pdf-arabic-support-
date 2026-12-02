"""Offline Chromium harness for the bundled UI, with a mocked Android bridge.
This does not test WebViewAssetLoader, Android APIs, or PDF rendering. The test
inlines assets and mocks the storage/preview URL so it needs no network.
Run: python tests/test_frontend.py (requires Python Playwright + Chromium).
"""
from pathlib import Path
import os
import re
from playwright.sync_api import sync_playwright

ASSETS = Path(__file__).resolve().parents[1] / 'app/src/main/assets'
MOCK = r'''
window.nativeCalls = [];
const store = new Map();
Object.defineProperty(window,'localStorage',{value:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,String(v)),removeItem:k=>store.delete(k)}});
window.AndroidPdf = {
  openJson() { window.onNativeJson(JSON.stringify({text:'{"name":"\u0633\u0644\u0627\u0645","large":90071992547409931234567}',name:'sample.json'})); },
  setDarkMode(dark) { nativeCalls.push(['theme',dark]); },
  generate(id, payload, save) { nativeCalls.push(['generate',JSON.parse(payload),save]); setTimeout(() => window.onNativePdfResult(JSON.stringify({id,status:save?'saved':'preview',message:'OK',token:'mock-token',pages:2,name:'sample.pdf'})),20); },
  share(token) { nativeCalls.push(['share',token]); }
};
const src = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype,'src');
Object.defineProperty(HTMLImageElement.prototype,'src',{get:src.get,set(value){
  if (String(value).startsWith('/preview/')) {
    nativeCalls.push(['preview-url',value]);
    src.set.call(this,'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="100" height="140"%3E%3Crect width="100" height="140" fill="white"/%3E%3C/svg%3E');
  } else src.set.call(this,value);
}});
'''

def harness():
    html = (ASSETS / 'index.html').read_text(encoding='utf-8')
    html = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', '', html)
    html = html.replace('<link rel="stylesheet" href="/assets/app.css">', '<style>' + (ASSETS / 'app.css').read_text(encoding='utf-8') + '</style>')
    html = re.sub(r'<link rel="icon"[^>]*>', '', html)
    html = html.replace('<script src="/assets/app.js" defer></script>', '<script>' + MOCK + '</script><script>' + (ASSETS / 'app.js').read_text(encoding='utf-8') + '</script>')
    return html

if __name__ == '__main__':
    with sync_playwright() as p:
        path = os.getenv('CHROMIUM_PATH', '/usr/bin/chromium')
        browser = p.chromium.launch(executable_path=path if Path(path).exists() else None, args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 430, 'height': 932}, is_mobile=True, has_touch=True, device_scale_factor=1, color_scheme='light')
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.set_content(harness())
        page.wait_for_function("document.getElementById('validationText').textContent === 'Valid JSON'")
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        page.locator('#uploadButton').click()
        assert '90071992547409931234567' in page.locator('#jsonInput').input_value()
        assert page.locator('#fileName').input_value() == 'sample.pdf'
        page.locator('#formatButton').click()
        formatted = page.locator('#jsonInput').input_value()
        assert '\n' in formatted and '90071992547409931234567' in formatted
        page.locator('#minifyButton').click()
        assert '90071992547409931234567' in page.locator('#jsonInput').input_value()
        page.locator('#jsonInput').fill('{bad')
        assert page.locator('#exportButton').is_disabled()
        page.locator('#sampleButton').click()
        assert page.locator('#exportButton').is_enabled()
        page.locator('#previewButton').click()
        page.locator('#pdfPreview').wait_for(state='visible')
        assert page.locator('#previewPageNumber').inner_text() == '1 / 2'
        assert page.evaluate("nativeCalls.some(x=>x[0]==='preview-url'&&x[1]==='/preview/mock-token/0.png')")
        page.locator('#nextPage').click()
        assert page.locator('#previewPageNumber').inner_text() == '2 / 2'
        page.locator('#previousPage').click()
        assert page.locator('#previousPage').is_disabled()
        page.locator('#sharePdfButton').click()
        assert page.evaluate("nativeCalls.some(x=>x[0]==='share')")
        page.locator('#documentTitle').fill('New title')
        assert page.locator('#pdfPreview').is_hidden()
        page.locator('#exportButton').click()
        page.wait_for_function("!document.getElementById('exportButton').disabled")
        assert page.evaluate("nativeCalls.some(x=>x[0]==='generate' && x[2]===true)")
        assert page.evaluate("JSON.parse(localStorage.getItem('arabic_json_pdf_library_v1')).length===1")
        page.locator('#mobileLibraryButton').click()
        page.locator('#libraryModal').wait_for(state='visible')
        assert page.evaluate('window.handleAndroidBack()')
        assert page.locator('#libraryModal').is_hidden()
        page.locator('#themeButton').click()
        assert page.evaluate("nativeCalls.some(x=>x[0]==='theme' && x[1]===true)")
        assert not errors, errors
        browser.close()
    print('Mobile UI checks passed (mocked bridge): import, formatting, validation, preview navigation, stale-preview clearing, export, history, sharing, dark mode, viewport.')
