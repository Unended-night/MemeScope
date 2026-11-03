"""Actual8765 UI acceptance for on-demand monthly evidence, no Weibo access."""
import argparse
import json
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765'


def monthly_response(response, identity, month, scope):
    parsed = urlsplit(response.url)
    query = parse_qs(parsed.query)
    return (parsed.path == '/api/annual/examples' and response.status == 200
            and query.get('meme_id') == [identity] and query.get('month') == [month]
            and query.get('cohort') == [scope])


def main_response(response, scope):
    parsed = urlsplit(response.url)
    return (parsed.path == '/api/annual' and response.status == 200
            and parse_qs(parsed.query).get('cohort', ['all']) == [scope])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=False)
    errors, requests, failures, bad_http, results = [], [], [], [], []
    tracked = {}
    tearing_down = False
    def track_start(request):
        if urlsplit(request.url).path.startswith('/api/'):
            tracked[request] = ({'url': request.url, 'status': 'pending'}, time.perf_counter())
    def track_end(request, failed=False):
        if request in tracked:
            entry, started = tracked[request]
            entry.update(status='failed' if failed else 'finished',
                         browser_observed_elapsed_seconds=round(time.perf_counter()-started, 3),
                         error=request.failure if failed else None,
                         during_teardown=tearing_down)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
        context = browser.new_context(viewport={'width': 1600, 'height': 1080}, device_scale_factor=1)
        try:
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', track_start)
            page.on('requestfinished', track_end)
            page.on('requestfailed', lambda request: track_end(request, True))
            page.on('requestfailed', lambda request: failures.append({'url': request.url, 'error': request.failure}))
            page.on('request', lambda request: requests.append(request.url)
                    if urlsplit(request.url).path == '/api/annual/examples' else None)
            page.on('response', lambda response: bad_http.append({'url': response.url, 'status': response.status})
                    if response.status >= 400 else None)
            page.goto(URL, wait_until='domcontentloaded', timeout=60000)
            expect(page.locator('.annual-selector input')).to_have_count(150, timeout=60000)
            panel = page.get_by_role('region', name='指定月份真实例帖核查', exact=True, include_hidden=True)
            if not panel.is_visible():
                panel.locator('xpath=ancestor::details[1]').locator('summary').click()
            expect(panel).to_be_visible()
            identities = page.get_by_label('月度核查释义', exact=True)
            months = page.get_by_label('月度核查月份', exact=True)
            expect(identities.locator('option[value^="m"]')).to_have_count(150)
            expect(months.locator('option')).to_have_count(13)
            assert not requests, 'monthly data must not be fetched on page load'

            def paint():
                page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')

            def read(identity, month, scope):
                before = len(requests)
                identities.select_option(identity)
                months.select_option(month)
                paint()
                assert len(requests) == before, 'selector changes must not trigger hidden requests'
                expect(panel.locator('a[href]')).to_have_count(0)
                with page.expect_response(lambda response: monthly_response(response, identity, month, scope), timeout=60000) as pending:
                    panel.get_by_role('button', name='读取该月例帖', exact=True).click()
                result = pending.value.json()
                assert result['cohort']['scope'] == scope and result['meme_id'] == identity and result['month'] == month
                assert result['data_mode'] == 'real' and result['platform'] == 'wb'
                assert result['current_campaign_posts'] + result['other_real_posts'] == result['sample_posts']
                assert result['cohort']['all_sample_posts'] == result['cohort']['current_campaign_posts'] + result['cohort']['other_real_posts']
                assert len(result['examples']) == min(10, result['matched_posts'] or 0)
                assert result['limit'] == 10
                if result['sample_posts']:
                    assert result['per_1000'] == round(1000*result['matched_posts']/result['sample_posts'], 3)
                else:
                    assert all(result[key] is None for key in ('matched_posts', 'occurrences', 'per_1000'))
                for example in result['examples']:
                    assert example['published_date_shanghai'].startswith(month)
                    assert len(example['text']) <= 700 and isinstance(example['text_truncated'], bool)
                    assert example['body_truncated'] is None or isinstance(example['body_truncated'], bool)
                if scope == 'campaign':
                    assert result['other_real_posts'] == 0
                    assert all(example['current_campaign'] for example in result['examples'])
                expect(panel).to_contain_text(month)
                expected_urls = [example['url'] for example in result['examples'] if example['url']]
                expect(panel.locator('a[href]')).to_have_count(len(expected_urls))
                assert panel.locator('a[href]').evaluate_all('(nodes)=>nodes.map(node=>node.href)') == expected_urls
                assert len(requests) == before + 1
                results.append(result)
                return result

            read('m001', '2026-01', 'all')
            panel.screenshot(path=str(output/'monthly-evidence-all.png'))
            read('m001', '2026-09', 'all')
            read('m126', '2026-09', 'all')
            with page.expect_response(lambda response: main_response(response, 'campaign'), timeout=60000):
                page.get_by_label('年度样本范围', exact=True).select_option('campaign')
            expect(page.locator('.annual-scope-context strong')).to_have_text('仅本任务已观察样本')
            expect(panel.locator('a[href]')).to_have_count(0)
            if not panel.is_visible():
                panel.locator('xpath=ancestor::details[1]').locator('summary').click()
            selected = read('m001', '2026-01', 'campaign')
            panel.screenshot(path=str(output/'monthly-evidence-campaign.png'))
            count_before_refresh = len(requests)
            with page.expect_response(lambda response: main_response(response, 'campaign'), timeout=60000):
                pass
            paint()
            assert len(requests) == count_before_refresh, 'main refresh must not refetch monthly evidence'
            expected_urls = [example['url'] for example in selected['examples'] if example['url']]
            expect(panel.locator('a[href]')).to_have_count(len(expected_urls))
            assert panel.locator('a[href]').evaluate_all('(nodes)=>nodes.map(node=>node.href)') == expected_urls
            page.set_viewport_size({'width': 390, 'height': 844})
            def align_visible(locator):
                locator.evaluate('''el=>{el.scrollIntoView({block:'start'});
                    for(let a=el.parentElement;a;a=a.parentElement){
                        if(a.scrollHeight>a.clientHeight+1 && ['auto','scroll'].includes(getComputedStyle(a).overflowY)){
                            a.scrollTop=Math.max(0,a.scrollTop-90);return;}}
                    window.scrollBy(0,-90);}''')
                paint()
            align_visible(panel)
            overflow = page.evaluate('document.documentElement.scrollWidth>window.innerWidth+2')
            assert not overflow, 'monthly evidence overflows the mobile viewport'
            controls = panel.locator('.annual-evidence-controls')
            assert controls.evaluate('(el)=>getComputedStyle(el).alignItems') == 'stretch'
            widths = controls.evaluate('(el)=>[el.getBoundingClientRect().width,...Array.from(el.querySelectorAll("label"),n=>n.getBoundingClientRect().width)]')
            assert all(abs(width-widths[0]) <= 2 for width in widths[1:]), widths
            page.screenshot(path=str(output/'monthly-evidence-mobile.png'))
            evidence_list = panel.get_by_role('region', name='该月真实例帖列表', exact=True)
            evidence_list.focus()
            align_visible(evidence_list)
            page.keyboard.press('PageDown')
            page.wait_for_function('(el)=>el.scrollTop>0', arg=evidence_list.element_handle())
            page.screenshot(path=str(output/'monthly-evidence-mobile-posts.png'))
            with page.expect_response(lambda response: main_response(response, 'all'), timeout=60000):
                page.get_by_label('年度样本范围', exact=True).select_option('all')
            expect(panel.locator('a[href]')).to_have_count(0)
            page.get_by_role('button', name='演示数据', exact=True).click()
            expect(panel).to_have_count(0)
        except Exception:
            diagnostic = {'page_errors': errors, 'monthly_requests': requests, 'failed_requests': failures,
                          'http_errors': bad_http,
                          'panel_text': panel.inner_text() if panel.count() else None,
                          'page_url': page.url, 'api_request_timings': [entry for entry, _ in tracked.values()]}
            (output/'failure.json').write_text(json.dumps(diagnostic, ensure_ascii=False, indent=2), encoding='utf-8')
            page.screenshot(path=str(output/'failure.png'))
            print(json.dumps(diagnostic, ensure_ascii=False, indent=2))
            raise
        finally:
            tearing_down = True
            context.close()
            browser.close()
    meaningful = [item for item in failures if 'ERR_ABORTED' not in str(item['error'])]
    timings = [entry for entry, _ in tracked.values()]
    deadline_aborts = [entry for entry in timings if entry.get('error') == 'net::ERR_ABORTED'
                      and entry.get('browser_observed_elapsed_seconds', 0) >= 19.5
                      and not entry.get('during_teardown')]
    report = {'url': URL, 'actual_browser': 'Chrome/headless/isolated temporary profile',
              'checks': ['150 definition choices', '13 monthly fragments', 'no initial or selector-only monthly fetch',
                         'all January and September source examples', 'm126 read without fabricated hits',
                         'campaign month denominator and source membership', 'cross-selection data cleared',
                         'main auto-refresh preserves manual evidence snapshot without refetch',
                         'at most10 examples, separate acquisition/display truncation',
                         'mobile no overflow, full-width controls and keyboard scrolling', 'demo hidden'],
              'monthly_requests': requests, 'monthly_results': results, 'mobile_overflow': overflow,
              'api_request_timings': timings, 'near_deadline_aborts': deadline_aborts,
              'page_errors': errors, 'http_errors': bad_http, 'non_abort_failed_requests': meaningful,
              'source_url_availability_checked': False}
    (output/'monthly-evidence-browser-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'monthly_results'}, ensure_ascii=False, indent=2))
    assert not errors and not bad_http and not meaningful and not deadline_aborts, (errors, bad_http, meaningful, deadline_aborts)


if __name__ == '__main__':
    main()
