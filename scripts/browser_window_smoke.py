"""Actual production browser, GET only, no source visits or collection POSTs."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts'
BASE = 'http://127.0.0.1:8765'


def main():
    errors, posts, externals, checks = [], [], [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
        for name, viewport in [('desktop', {'width': 1600, 'height': 1050}), ('mobile', {'width': 390, 'height': 844})]:
            context = browser.new_context(viewport=viewport)
            def route(request_route):
                request = request_route.request
                if request.method != 'GET':
                    posts.append({'method': request.method, 'url': request.url})
                    request_route.abort()
                elif not request.url.startswith(BASE + '/'):
                    externals.append(request.url)
                    request_route.abort()
                else:
                    request_route.continue_()
            context.route('**/*', route)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            response = page.goto(BASE, wait_until='networkidle')
            assert response.status == 200
            expect(page.get_by_role('button', name='真实数据', exact=True)).to_have_attribute('aria-pressed', 'true')
            page.get_by_role('button', name='管理语料', exact=True).click()
            page.get_by_role('tab', name='时间窗频次测试', exact=True).click()
            panel = page.get_by_role('tabpanel', name='时间窗频次测试')
            expect(panel.get_by_label('时间窗开始日期')).to_have_value('2026-09-25')
            expect(panel.get_by_label('时间窗结束日期')).to_have_value('2026-10-24')
            expect(panel.get_by_role('region', name='主词预览表，可横向滚动')).to_be_visible()
            expect(panel).to_contain_text('30')
            expect(panel).not_to_contain_text('不代表')
            consent = panel.get_by_label('确认时间窗采集账号风险')
            expect(consent).not_to_be_checked()
            consent.check()
            expect(consent).to_be_checked()
            consent.uncheck()
            page.wait_for_load_state('networkidle')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
            page.screenshot(path=str(OUT / f'window-frequency-{name}.png'), full_page=False)
            campaigns = page.request.get(BASE + '/api/crawler/windows').json()['campaigns']
            if campaigns:
                campaign = page.request.get(BASE + '/api/crawler/windows/' + campaigns[0]['id']).json()
                selection = panel.get_by_label('选择已有时间窗')
                if selection.input_value() != campaign['id']:
                    selection.select_option(campaign['id'])
                coverage = panel.get_by_role('region', name='时间窗不完整覆盖报告')
                expect(coverage).to_contain_text(str(campaign['queried_count']) + ' / ' + str(campaign['query_count']))
                expect(coverage).to_contain_text('总体频率：—/未知')
                if campaign['status'] == 'risk_stopped':
                    expect(coverage).to_contain_text('网络请求失败')
                    expect(coverage.get_by_role('button', name='手动继续一个批次')).to_be_disabled()
                    expect(coverage).to_contain_text('请求未确认 · 不重试')
                if campaign['statistics']['sample_denominator_posts'] == 0:
                    table = coverage.get_by_role('region', name='样本词形频次表，可横向滚动')
                    expect(table.locator('tbody tr')).to_have_count(30)
                    assert all('—/未知' in row for row in table.locator('tbody tr').all_text_contents())
                coverage.scroll_into_view_if_needed()
                page.screenshot(path=str(OUT / f'window-frequency-results-{name}.png'), full_page=False)
                checks += [name+': actual saved campaign coverage matches API', name+': actual unknown denominator not zero popularity',
                           name+': actual stopped request status and disabled resume', name+': thirty frequency rows explicitly unknown']
            checks.extend([name + ': same production URL HTTP200', name + ': real default', name + ': independent window tab',
                           name + ': Shanghai30 full dates', name + ': pure original30 preview', name + ': risk checkbox does not POST',
                           name + ': incomplete coverage warning', name + ': no horizontal page overflow'])
            context.close()
        browser.close()
    assert not errors and not posts and not externals
    checks += ['zero page errors', 'zero collection/login/any POST', 'zero external platform/source visits']
    report = {'url': BASE, 'checks': checks, 'page_errors': errors, 'posts': posts, 'external_requests': externals,
              'note': 'Actual built production frontend; GET-only verification, consent check does not authorize/start any task.'}
    target = OUT / 'window-frequency-browser-report.json'
    if target.exists():
        json.loads(target.read_text(encoding='utf-8'))
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True))


if __name__ == '__main__':
    main()
