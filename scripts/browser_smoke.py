"""Actual browser checks using locally installed Chrome. No mocked app data."""
import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts'
URL = os.environ.get('MEMESCOPE_URL', 'http://127.0.0.1:8765')


def main():
    OUT.mkdir(exist_ok=True)
    errors, failed_requests = [], []
    browser_paths = [Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'), Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')]
    executable = next((str(p) for p in browser_paths if p.exists()), None)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=executable,
                                   args=['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        context = browser.new_context(viewport={'width': 1600, 'height': 1050}, device_scale_factor=1)
        page = context.new_page()
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('requestfailed', lambda req: failed_requests.append({'url': req.url, 'error': req.failure}))
        page.goto(URL, wait_until='networkidle')
        expect(page.get_by_role('heading', name='网络梗词典', exact=True)).to_be_visible()
        expect(page.locator('.meme-card')).to_have_count(12)
        expect(page.get_by_role('button', name='真实数据', exact=True)).to_have_attribute('aria-pressed', 'true')
        page.screenshot(path=str(OUT / 'catalog-real.png'), full_page=True)
        page.get_by_label('搜索梗词条').fill('出生')
        expect(page.locator('.meme-card').first).to_be_visible()
        page.wait_for_function("document.querySelector('.catalog-meta')?.textContent.includes('出生')")
        expect(page.locator('.meme-card')).to_have_count(1)
        page.locator('.meme-card').first.click()
        expect(page.get_by_role('dialog')).to_be_visible()
        expect(page.get_by_text('来源可追溯', exact=True)).to_be_visible()
        page.screenshot(path=str(OUT / 'catalog-detail.png'), full_page=True)
        page.keyboard.press('Escape')
        expect(page.get_by_role('dialog')).to_have_count(0)
        page.get_by_label('搜索梗词条').fill('')
        page.get_by_role('button', name='演示数据', exact=True).click()
        expect(page.locator('.demo-notice')).to_be_visible()
        page.wait_for_function("document.querySelector('.chart-dates')?.textContent.includes('至')")
        page.screenshot(path=str(OUT / 'catalog-demo.png'), full_page=True)
        page.get_by_role('button', name='关系图谱 Semantic Atlas').click()
        expect(page.locator('.graph-stage canvas').first).to_be_visible(timeout=45000)
        page.locator('#node-selection').select_option('m001')
        expect(page.locator('.selected-heading h2')).to_have_text('人机')
        # A rendered WebGL canvas + frames confirms actual 3D engine initialized.
        is_3d = page.get_by_role('button', name='3D 图谱', exact=True).get_attribute('aria-pressed') == 'true'
        if is_3d:
            page.wait_for_function("document.querySelector('.graph-stage canvas')?.width > 100")
            page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        page.screenshot(path=str(OUT / 'atlas-3d.png'), full_page=True)
        page.get_by_role('button', name='2D 视图', exact=True).click()
        expect(page.get_by_role('button', name='2D 视图', exact=True)).to_have_attribute('aria-pressed', 'true')
        page.screenshot(path=str(OUT / 'atlas-2d.png'), full_page=True)
        page.get_by_role('button', name='语义识别 Meaning Analysis').click()
        page.get_by_label('待分析文本').fill('你就是个伞兵，没脑子还乱喷。')
        page.get_by_label('分析引擎').select_option('rules')
        page.get_by_role('button', name='识别句子含义', exact=True).click()
        expect(page.locator('.analysis-results')).to_be_visible()
        expect(page.locator('.overall-result')).to_have_class('overall-result harmful')
        expect(page.locator('.highlighted-sentence mark')).to_have_text('伞兵')
        page.screenshot(path=str(OUT / 'analysis-rules.png'), full_page=True)
        page.get_by_label('待分析文本').fill('我出生于2001年，出生地在安徽。')
        page.get_by_role('button', name='识别句子含义', exact=True).click()
        expect(page.locator('.overall-result')).to_have_class('overall-result normal')
        page.get_by_label('分析引擎').select_option('llm')
        page.get_by_role('button', name='识别句子含义', exact=True).click()
        expect(page.get_by_role('alert')).to_be_visible()
        expect(page.get_by_text('这不是模型判断结果，未生成任何替代结论。')).to_be_visible()
        # Mobile layout and settings dialog, without entering a real key.
        page.set_viewport_size({'width': 390, 'height': 844})
        page.get_by_label('打开导航菜单').click()
        expect(page.locator('.sidebar.open')).to_be_visible()
        page.get_by_role('button', name='梗词典 Meme Library').click()
        expect(page.locator('.meme-card').first).to_be_visible()
        overflow = page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 2')
        page.screenshot(path=str(OUT / 'mobile-catalog.png'), full_page=True)
        page.get_by_label('模型与 API 设置').click()
        expect(page.get_by_role('dialog')).to_be_visible()
        page.keyboard.press('Escape')
        context.close()
        browser.close()
    non_abort = [r for r in failed_requests if 'ERR_ABORTED' not in str(r['error'])]
    report = {'url': URL, 'actual_browser': executable, 'webgl_3d': is_3d, 'mobile_overflow': overflow,
              'page_errors': errors, 'non_abort_failed_requests': non_abort,
              'checks': ['catalog150/source', 'search', 'detail/escape', 'real-demo isolation', '3D rendered', '2D switch', 'harmful rule', 'normal rule', 'LLM missing-key error', 'mobile', 'settings'],
              'note': '规则结果并非真实LLM；真实采集与模型未配置时不冒充成功。'}
    (OUT / 'browser-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert not errors, errors
    assert not non_abort, non_abort
    assert not overflow, 'mobile horizontal overflow'
    assert is_3d, 'WebGL3D did not initialize; fallback alone insufficient for3D test'

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
