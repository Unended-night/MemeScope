"""GET-only actual-production verification of the ongoing monthly campaign."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:8765'
OUT = ROOT / 'artifacts'


def main():
    checks, forbidden, errors = [], [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
        for name, viewport in [('desktop', {'width': 1600, 'height': 1050}), ('mobile', {'width': 390, 'height': 844})]:
            context = browser.new_context(viewport=viewport)
            def route(r):
                request = r.request
                if request.method != 'GET' or not request.url.startswith(BASE + '/'):
                    forbidden.append({'method': request.method, 'url': request.url})
                    r.abort()
                else:
                    r.continue_()
            context.route('**/*', route)
            page = context.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            assert page.goto(BASE, wait_until='networkidle').status == 200
            page.get_by_role('button', name='管理语料', exact=True).click()
            page.get_by_role('tab', name='时间窗频次测试', exact=True).click()
            panel = page.get_by_role('tabpanel', name='时间窗频次测试')
            choice = panel.get_by_label('选择已有时间窗')
            expect(choice).to_be_visible()
            campaign_id = 'deb62ccef38a4cb1a496e7088d220f4e'
            if choice.input_value() != campaign_id:
                choice.select_option(campaign_id)
            coverage = panel.get_by_role('region', name='时间窗不完整覆盖报告')
            expect(coverage).to_contain_text('已核验搜索页')
            expect(coverage).to_contain_text('首轮只表示主词至少检索过一页，不是整月覆盖率')
            expect(coverage).to_contain_text('总体频率：—/未知')
            expect(coverage.get_by_role('region', name='逐主词覆盖表，可横向滚动').locator('tbody tr')).to_have_count(30)
            expect(coverage.get_by_role('region', name='样本词形频次表，可横向滚动').locator('tbody tr')).to_have_count(30)
            expect(coverage.get_by_role('region', name='候选日期诊断表，可横向滚动').locator('tbody tr')).to_have_count(30)
            if name == 'desktop':
                report_url = BASE + '/api/crawler/windows/' + campaign_id
                # Observe a real timer-driven refresh, without triggering any
                # buttons or changing the campaign/server response.
                with page.expect_response(lambda response: response.url == report_url
                                          and response.request.method == 'GET', timeout=22000) as refreshed:
                    pass
                assert refreshed.value.status == 200
                live = refreshed.value.json()
                assert live['id'] == campaign_id and live['query_count'] == 30
                assert live['window_complete'] is False
                checks.append('desktop: real timer-driven selected-report GET refresh')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
            coverage.scroll_into_view_if_needed()
            page.screenshot(path=str(OUT / ('window-month-' + name + '.png')), full_page=False)
            checks += [name + ': current original production URL', name + ':30 coverage rows', name + ':30 frequency rows',
                       name + ':30 honest date diagnostic rows', name + ':committed pages not attempted calls',
                       name + ':first round explicitly not monthly completeness', name + ':no page overflow']
            context.close()
        browser.close()
    assert not forbidden and not errors
    value = {'url': BASE, 'checks': checks, 'forbidden_requests': forbidden, 'page_errors': errors,
             'note': 'GET-only original production UI; no collector POST, source page, authenticated profile or replacement server.'}
    target = OUT / 'window-month-browser-report.json'
    if target.exists():
        target.read_text(encoding='utf-8')
    target.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(value, ensure_ascii=True))


if __name__ == '__main__':
    main()
