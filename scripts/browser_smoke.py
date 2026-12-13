"""Actual browser checks using locally installed Chrome. No mocked app data."""
import json
import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts'
URL = os.environ.get('MEMESCOPE_URL', 'http://127.0.0.1:8765')


def main():
    OUT.mkdir(exist_ok=True)
    errors, failed_requests, requests = [], [], []
    browser_paths = [Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'), Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')]
    executable = next((str(p) for p in browser_paths if p.exists()), None)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=executable)
        context = browser.new_context(viewport={'width': 1600, 'height': 1050}, device_scale_factor=1)
        page = context.new_page()
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('requestfailed', lambda req: failed_requests.append({'url': req.url, 'error': req.failure}))
        page.on('request', lambda req: requests.append(urlsplit(req.url)))
        page.goto(URL, wait_until='networkidle')
        expect(page.get_by_role('button', name='查询 Library')).to_have_attribute('aria-current', 'page')
        expect(page.get_by_role('heading', name='梗词典', exact=True)).to_be_visible()
        expect(page.locator('.catalog-meta b')).to_have_text(['139', '150'])
        expect(page.locator('.meme-card')).to_have_count(12)
        expect(page.locator('.meme-card h3').first).to_have_text('人机')
        page.screenshot(path=str(OUT / 'catalog-real.png'), full_page=True)
        page.get_by_label('搜索梗词条').fill('出生')
        expect(page.locator('.meme-card')).to_have_count(1)
        expect(page.locator('.meme-card h3')).to_have_text('出生')
        page.locator('.meme-card').first.click()
        dialog = page.get_by_role('dialog')
        expect(dialog.get_by_role('tab', name='词义与用法')).to_have_attribute('aria-selected', 'true')
        dialog.get_by_role('tab', name='词表资料').click()
        expect(dialog.locator('.provenance')).to_contain_text('150个梗.xlsx')
        page.screenshot(path=str(OUT / 'catalog-detail.png'), full_page=True)
        page.keyboard.press('Escape')
        expect(dialog).to_have_count(0)
        assert not any(req.path == '/api/annual' for req in requests)
        with page.expect_response(lambda r: urlsplit(r.url).path == '/api/annual' and r.status == 200):
            page.get_by_role('tab', name='年度对比').click()
        expect(page.get_by_role('heading', name='微博年度对比')).to_be_visible()
        expect(page.locator('.annual-selector input')).to_have_count(150)
        with page.expect_response(lambda r: urlsplit(r.url).path == '/api/community-graph' and r.status == 200), \
             page.expect_response(lambda r: urlsplit(r.url).path == '/api/research' and r.status == 200):
            page.get_by_role('button', name='图谱与研究 Research').click()
        expect(page.locator('canvas.community-canvas')).to_be_visible()
        expect(page.get_by_role('region', name='研究图表').get_by_role('heading').first).to_be_visible()
        page.screenshot(path=str(OUT / 'community-research.png'), full_page=True)
        page.get_by_role('button', name='语境分析 Meaning Analysis').click()
        page.get_by_label('待分析文本').fill('你就是个伞兵，没脑子还乱喷。')
        page.get_by_role('combobox', name='分析引擎').click()
        page.get_by_role('option', name='规则匹配').click()
        page.get_by_role('button', name='识别句子含义', exact=True).click()
        expect(page.locator('.analysis-results')).to_be_visible()
        expect(page.locator('.overall-result')).to_have_class('overall-result harmful')
        expect(page.locator('.highlighted-sentence mark')).to_have_text('伞兵')
        page.screenshot(path=str(OUT / 'analysis-rules.png'), full_page=True)
        page.get_by_label('待分析文本').fill('我出生于2001年，出生地在安徽。')
        page.get_by_role('button', name='识别句子含义', exact=True).click()
        expect(page.locator('.overall-result')).to_have_class('overall-result normal')
        # Mobile layout and settings dialog, without entering a real key.
        page.set_viewport_size({'width': 390, 'height': 844})
        page.get_by_label('打开导航菜单').click()
        expect(page.locator('.sidebar.open')).to_be_visible()
        page.get_by_role('button', name='查询 Library').click()
        expect(page.locator('.meme-card').first).to_be_visible()
        overflow = page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 2')
        page.screenshot(path=str(OUT / 'mobile-catalog.png'), full_page=True)
        page.get_by_label('打开导航菜单').click()
        page.get_by_role('button', name='模型设置', exact=True).click()
        expect(dialog).to_be_visible()
        page.keyboard.press('Escape')
        context.close()
        browser.close()
    non_abort = [r for r in failed_requests if 'ERR_ABORTED' not in str(r['error'])]
    report = {'url': URL, 'actual_browser': executable, 'mobile_overflow': overflow,
              'page_errors': errors, 'non_abort_failed_requests': non_abort,
              'checks': ['catalog150/source', 'search', 'detail/escape', 'on-demand annual', 'community map and research',
                         'harmful rule', 'normal rule', 'mobile', 'settings']}
    (OUT / 'browser-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert not errors, errors
    assert not non_abort, non_abort
    assert not overflow, 'mobile horizontal overflow'
    assert all(parse_qs(req.query).get('data_mode', ['real']) == ['real'] for req in requests)

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
