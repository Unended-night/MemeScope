"""Read-only real-browser acceptance for the existing annual MemeScope UI."""
import argparse
import json
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts'
URL = 'http://127.0.0.1:8765'
SCOPES = {'all': '全部年度真实样本', 'campaign': '仅本任务已观察样本'}


class Diagnostics:
    """Browser-observed timings, not a claim about server execution duration."""
    def __init__(self, clock=time.perf_counter):
        self.clock = clock
        self.started = clock()
        self.stage = 'setup'
        self.stages = []
        self.tracked = {}
        self.events = []
        self.tearing_down = False
        self.errors, self.failed, self.http_errors = [], [], []
        self.api_reads, self.payloads = [], []
        self.partial_checks = {}
        self.cleanup_errors = []

    def mark(self, stage):
        self.stage = stage
        self.stages.append({'stage': stage, 'elapsed_seconds': round(self.clock()-self.started, 3)})

    def event(self, entry, event):
        self.events.append({'request_id': entry['request_id'], 'event': event,
                            'stage': self.stage, 'elapsed_seconds': round(self.clock()-self.started, 3),
                            'during_teardown': self.tearing_down})

    def start(self, request):
        if urlsplit(request.url).path.startswith('/api/'):
            started = self.clock()
            entry = {'request_id': len(self.tracked)+1, 'url': request.url, 'method': request.method,
                     'status': 'pending', 'start_stage': self.stage,
                     'started_elapsed_seconds': round(started-self.started, 3)}
            self.tracked[request] = (entry, started)
            self.event(entry, 'start')

    def response(self, response):
        if response.request in self.tracked:
            entry, started = self.tracked[response.request]
            entry.update(http_status=response.status,
                         response_elapsed_seconds=round(self.clock()-started, 3))
            self.event(entry, 'response')
        if response.status >= 400:
            self.http_errors.append({'url': response.url, 'status': response.status})

    def end(self, request, failed=False):
        if failed:
            self.failed.append({'url': request.url, 'error': request.failure,
                                'stage': self.stage, 'during_teardown': self.tearing_down})
        if request in self.tracked:
            entry, started = self.tracked[request]
            entry.update(status='failed' if failed else 'finished',
                         browser_observed_elapsed_seconds=round(self.clock()-started, 3),
                         error=request.failure if failed else None,
                         end_stage=self.stage, during_teardown=self.tearing_down)
            self.event(entry, 'failure' if failed else 'finish')

    def snapshot(self):
        timings = []
        for entry, started in self.tracked.values():
            row = dict(entry)
            if row['status'] == 'pending':
                row['browser_observed_elapsed_seconds'] = round(self.clock()-started, 3)
            timings.append(row)
        # Same threshold as the monthly QA. A candidate is not proof of timeout:
        # mode-switch cancellation can also happen near the client GET deadline.
        deadline_aborts = [row for row in timings if row.get('error') == 'net::ERR_ABORTED'
                           and row.get('browser_observed_elapsed_seconds', 0) >= 19.5
                           and not row.get('during_teardown')]
        return {'stage': self.stage, 'stage_history': list(self.stages),
                'elapsed_seconds': round(self.clock()-self.started, 3),
                'api_request_timings': timings, 'api_events': list(self.events),
                'near_deadline_aborts': deadline_aborts,
                'abort_classification': 'Observed ERR_ABORTED after >=19.5s before teardown; timeout candidate, not proven cause.',
                'page_errors': list(self.errors), 'http_errors': list(self.http_errors),
                'failed_requests': list(self.failed),
                'non_abort_failed_requests': [row for row in self.failed if 'ERR_ABORTED' not in str(row['error'])],
                'annual_reads': list(self.api_reads), 'partial_checks': dict(self.partial_checks),
                'cleanup_errors': list(self.cleanup_errors)}


def write_report(path, report):
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


def failure_snapshot(page, output, diagnostic, error):
    """Best-effort evidence capture before closing Chrome; never replace the cause."""
    report = {'success': False, 'exception_type': type(error).__name__, 'exception': str(error),
              'traceback': traceback.format_exc(), **diagnostic.snapshot(), 'diagnostic_errors': []}
    if page is not None:
        try:
            report['page_url'] = page.url
            report['visible_dom'] = page.evaluate('''() => ({
                ready_state: document.readyState,
                visibility_state: document.visibilityState,
                title: document.title,
                annual_selector_count: document.querySelectorAll('.annual-selector input').length,
                annual_panel_count: document.querySelectorAll('.annual-panel').length,
                annual_panel_text: document.querySelector('.annual-panel')?.innerText || null,
                visible_errors: [...document.querySelectorAll('[role="alert"], .error-notice, .annual-error')]
                    .filter(el => el.getClientRects().length).map(el => el.innerText),
                body_text: document.body?.innerText.slice(0, 40000) || ''
            })''')
        except Exception as capture_error:
            report['diagnostic_errors'].append({'operation': 'visible_dom', 'error': repr(capture_error)})
        try:
            path = output/'weibo-year-failure.png'
            page.screenshot(path=str(path), full_page=True, timeout=5000)
            report['failure_screenshot'] = str(path)
        except Exception as capture_error:
            report['diagnostic_errors'].append({'operation': 'screenshot', 'error': repr(capture_error)})
    try:
        write_report(output/'weibo-year-failure.json', report)
    except Exception as capture_error:
        report['diagnostic_errors'].append({'operation': 'failure_json', 'error': repr(capture_error)})
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return report


def cleanup_owned(context, browser, diagnostic):
    """Attempt both closes even when one fails; caller keeps the primary exception."""
    diagnostic.tearing_down = True
    for name, resource in (('context', context), ('browser', browser)):
        if resource is not None:
            try:
                resource.close()
            except Exception as error:
                diagnostic.cleanup_errors.append({'resource': name, 'error': repr(error)})


def capture_panel(page, panel, path):
    panel.evaluate('(el)=>{for(let node=el.parentElement;node;node=node.parentElement)node.scrollTop=0;}')
    page.evaluate('window.scrollTo(0,0)')
    page.screenshot(path=str(path), full_page=True, clip=panel.bounding_box())


def annual_response_url(url, scope=None):
    parsed = urlsplit(url)
    return parsed.path == '/api/annual' and (
        scope is None or parse_qs(parsed.query).get('cohort', ['all'])[0] == scope)


def annual_response(response, scope=None):
    return response.status == 200 and annual_response_url(response.url, scope)


def recompute_sampling_quality(body):
    """Derive expectations only from this response's raw daily/month/item series."""
    dates, daily = body['dates'], body['daily_sample_posts']
    assert len(dates) == len(daily) and len(set(dates)) == len(dates)
    assert dates == sorted(dates)
    assert all(value is None or (type(value) is int and value > 0) for value in daily)
    by_date = dict(zip(dates, daily))
    total = sum(value or 0 for value in daily)
    assert total == body['summary']['sample_posts']
    assert sum(value is not None for value in daily) == body['summary']['days_with_samples']
    ends = []
    for month in body['months']:
        month_dates = [date for date in dates if date[:7] == month['month']]
        assert month_dates and month['start_date'] == month_dates[0]
        assert month['end_date'] == month_dates[-1] and month['days'] == len(month_dates)
        denominator = sum(by_date[date] or 0 for date in month_dates)
        assert denominator == (month['sample_posts'] or 0)
        end_posts = by_date[month_dates[-1]]
        ends.append({'month': month['month'], 'end_date': month_dates[-1],
                     'sample_posts': end_posts,
                     'share_of_month': end_posts / denominator if end_posts is not None and denominator else None})
    assert [month['month'] for month in body['months']] == list(dict.fromkeys(date[:7] for date in dates))
    end_total = sum(row['sample_posts'] or 0 for row in ends)
    return {'days_without_samples': sum(value is None for value in daily),
            'days_with_1_to_5_posts': sum(value is not None and 1 <= value <= 5 for value in daily),
            'month_slice_end_sample_posts': end_total,
            'month_slice_end_sample_share': end_total / total if total else None,
            'month_slice_ends': ends,
            'items_with_literal_evidence': sum((item['matched_posts'] or 0) > 0 for item in body['items'])}


def assert_sampling_quality(body):
    expected = recompute_sampling_quality(body)
    actual = body['summary']['sampling_quality']
    for field, value in expected.items():
        assert actual[field] == value, f"sampling_quality.{field}: {actual[field]!r} != {value!r}"
    return expected


def quality_dom_text(body):
    """Match the deployed number/percentage/null presentation, not live constants."""
    quality = assert_sampling_quality(body)
    percent = lambda value: '未知' if value is None else f'{value * 100:.2f}%'
    lines = [
        f"缺样日期 {quality['days_without_samples']:,} / {len(body['dates']):,} 天（无已入库样本，不是零微博）；仅有1–5帖日期 {quality['days_with_1_to_5_posts']:,} 天（不含缺样日）。",
        f"{len(body['months'])}个月片段末日合计样本 {quality['month_slice_end_sample_posts']:,} 条，占所选范围样本 {percent(quality['month_slice_end_sample_share'])}（首尾按部分月片段末日）。",
        f"有字面证据条目 {quality['items_with_literal_evidence']:,} / {len(body['items']):,}（词形命中，不等于梗义或检索覆盖）。",
    ]
    rows = [f"{row['month']} · {row['end_date']}：" + (
                '无已入库样本（未知，不是零微博）' if row['sample_posts'] is None else
                f"{row['sample_posts']:,} 条样本 · 占该月片段 {percent(row['share_of_month'])}")
            for row in quality['month_slice_ends']]
    return {'heading': f"当前范围采样质量 · {SCOPES[body['cohort']['scope']]}（同一报告快照）",
            'lines': lines, 'rows': rows}


def check_quality_dom(page, body, output, diagnostic, stage):
    """Wait for one response's whole quality block atomically, then capture it open."""
    quality = assert_sampling_quality(body)
    expected = quality_dom_text(body)
    assert len(quality['month_slice_ends']) == 13
    assert quality['month_slice_ends'][-1]['end_date'] == '2026-10-25'
    warning = page.get_by_role('note', name='年度采样偏差警示', exact=True)
    region = page.get_by_label('当前范围采样质量', exact=True)
    expect(warning).to_be_visible()
    expect(warning).to_contain_text('按缺口定向补样并非随机抽样，不代表全微博趋势。')
    expect(region).to_be_visible()
    detail = region.locator('details')
    if detail.get_attribute('open') is None:
        detail.locator('summary').click()
    expect(page.get_by_label('各月片段末日采样质量', exact=True)).to_be_visible()
    # A single DOM evaluation cannot mix old/new scope or refresh renders.
    page.wait_for_function('''expected => {
        const root = document.querySelector('[aria-label="当前范围采样质量"]');
        return root && root.querySelector(':scope > strong')?.textContent === expected.heading
            && JSON.stringify([...root.querySelectorAll(':scope > div')].map(n => n.textContent)) === JSON.stringify(expected.lines)
            && JSON.stringify([...root.querySelectorAll('details li')].map(n => n.textContent)) === JSON.stringify(expected.rows);
    }''', arg=expected, timeout=10000)
    rows = region.locator('details li')
    expect(rows).to_have_count(13)
    expect(rows.last).to_contain_text('2026-10-25')
    warning.scroll_into_view_if_needed()
    nonrandom_visible = warning.evaluate('''el => {
        const node = [...el.childNodes].find(n => n.nodeType === Node.TEXT_NODE && n.textContent.includes('并非随机抽样'));
        if (!node) return false;
        const text = '按缺口定向补样并非随机抽样，不代表全微博趋势。';
        const start = node.textContent.indexOf(text);
        if (start < 0) return false;
        const range = document.createRange(); range.setStart(node, start); range.setEnd(node, start + text.length);
        return [...range.getClientRects()].every(r => r.width > 0 && r.height > 0 && r.top >= 0 && r.bottom <= innerHeight);
    }''')
    assert nonrandom_visible, 'Non-random sampling warning is not visible in the actual viewport'
    style = warning.evaluate('el => ({background: getComputedStyle(el).backgroundColor, border: getComputedStyle(el).borderColor})')
    screenshot = output / f'weibo-year-quality-{stage}.png'
    warning.screenshot(path=str(screenshot))
    diagnostic.partial_checks.setdefault('sampling_quality_dom', []).append({
        'stage': stage, 'scope': body['cohort']['scope'], 'generated_at': body['generated_at'],
        'sample_posts': body['summary']['sample_posts'], 'quality': quality,
        'expected_dom': expected, 'nonrandom_warning_visible_in_viewport': nonrandom_visible,
        'warning_style': style, 'screenshot': str(screenshot)})


def capture_response(response, diagnostic):
    if not annual_response(response):
        return
    body = response.json()
    scope = parse_qs(urlsplit(response.url).query).get('cohort', ['all'])[0]
    assert body['cohort']['scope'] == scope
    assert body['cohort']['all_sample_posts'] == body['cohort']['current_campaign_posts'] + body['cohort']['other_real_posts']
    assert body['summary']['sample_posts'] == body['cohort']['all_sample_posts' if scope == 'all' else 'current_campaign_posts']
    assert sum(month['sample_posts'] or 0 for month in body['months']) == body['summary']['sample_posts']
    for month in body['months']:
        assert month['current_campaign_posts'] + month['other_real_posts'] == (month['sample_posts'] or 0)
    if scope == 'campaign':
        assert body['summary']['other_real_posts'] == 0
        assert all(example['current_campaign'] for item in body['items'] for example in item['examples'])
    quality = assert_sampling_quality(body)
    diagnostic.payloads.append(body)
    diagnostic.api_reads.append({'summary': body['summary'], 'campaign': body['campaign'], 'cohort': body['cohort'],
                                 'generated_at': body['generated_at'], 'month_denominators': body['months'],
                                 'items': len(body['items']), 'days': len(body['dates']), 'months': len(body['months']),
                                 'sampling_quality_recomputed': quality})


def run_checks(page, diagnostic, output):
    api_reads, payloads = diagnostic.api_reads, diagnostic.payloads
    page.on('response', lambda response: capture_response(response, diagnostic))
    page.route('**/*', lambda route: route.continue_() if urlsplit(route.request.url).netloc == urlsplit(URL).netloc else route.abort())
    diagnostic.mark('initial_real_load')
    with page.expect_response(lambda r: annual_response(r, 'all'), timeout=60000) as initial_response:
        page.goto(URL, wait_until='networkidle', timeout=60000)
    expect(page.get_by_role('heading', name='微博年度真实样本对比', exact=True)).to_be_visible()
    expect(page.locator('.annual-selector input')).to_have_count(150, timeout=45000)
    expect(page.get_by_role('region', name='150条释义年度月度统计表').locator('tbody tr')).to_have_count(151)
    expect(page.locator('.sidebar nav button')).to_have_count(3)
    expect(page.get_by_label('年度样本范围', exact=True)).to_have_value('all')
    expect(page.get_by_label('年度对比指标')).to_have_value('per_1000')
    expect(page.get_by_label('年度采样偏差警示')).to_be_visible()
    expect(page.get_by_label('所选范围月度样本分母与来源构成').locator('li')).to_have_count(13)
    assert api_reads and api_reads[-1]['items'] == 150 and api_reads[-1]['days'] == 365 and api_reads[-1]['months'] == 13
    panel = page.locator('.annual-panel')
    check_quality_dom(page, initial_response.value.json(), output, diagnostic, 'all-initial')
    panel.locator('details.annual-detail').first.locator('summary').click()
    panel.scroll_into_view_if_needed()
    capture_panel(page, panel, output / 'weibo-year-desktop.png')
    diagnostic.mark('metrics_and_coverage')
    page.get_by_label('年度时间粒度').select_option('day')
    expect(page.get_by_role('img', name='全部年度真实样本：年度多释义每千样本帖含词帖数逐日对比，未知数据保留空缺')).to_be_visible()
    page.get_by_label('年度对比指标').select_option('occurrences')
    expect(page.get_by_role('img', name='全部年度真实样本：年度多释义字面出现次数逐日对比，未知数据保留空缺')).to_be_visible()
    page.get_by_label('年度时间粒度').select_option('month')
    page.get_by_label('年度对比指标').select_option('matched_posts')
    expect(page.get_by_role('img', name='全部年度真实样本：年度多释义含词帖子数月度对比，未知数据保留空缺')).to_be_visible()
    page.get_by_label('年度对比指标').select_option('per_1000')
    page.get_by_text('检索覆盖矩阵 · 关键词 × 13月份（与样本数量分开）', exact=True).click()
    coverage = page.get_by_role('region', name='关键词月份检索覆盖表')
    expect(coverage).to_be_visible()
    assert coverage.locator('tbody tr').count() == 143
    coverage.screenshot(path=str(output / 'weibo-year-coverage.png'))
    page.get_by_text('检索覆盖矩阵 · 关键词 × 13月份（与样本数量分开）', exact=True).click()
    page.get_by_text('已选释义的真实例帖与来源', exact=True).click()
    sources = page.locator('.annual-examples a').evaluate_all('(nodes)=>nodes.map(n=>n.href)')
    assert sources and all('weibo.' in url for url in sources)
    page.get_by_text('已选释义的真实例帖与来源', exact=True).click()
    diagnostic.mark('switch_campaign')
    with page.expect_response(lambda r: annual_response(r, 'campaign'), timeout=45000) as campaign_response:
        page.get_by_label('年度样本范围', exact=True).select_option('campaign')
    expect(page.locator('.annual-scope-context strong')).to_have_text(SCOPES['campaign'], timeout=45000)
    expect(page.locator('.annual-selector input')).to_have_count(150)
    campaign_body = campaign_response.value.json()
    expect(page.locator('.annual-counts > div').nth(3).locator('strong')).to_have_text(
        f"{campaign_body['summary']['current_campaign_posts']:,} / 0")
    check_quality_dom(page, campaign_body, output, diagnostic, 'campaign')
    # Each scope re-mounts the table; close only this specific open detail for a compact capture.
    detail = panel.locator('details.annual-detail').first
    if detail.get_attribute('open') is not None:
        detail.locator('summary').click()
    capture_panel(page, panel, output / 'weibo-year-campaign.png')
    diagnostic.partial_checks['campaign_switch'] = True
    diagnostic.mark('campaign_export')
    with page.expect_download() as pending_download:
        page.get_by_role('button', name='导出当前报告', exact=True).click()
    download = pending_download.value
    exported = json.loads(Path(download.path()).read_text(encoding='utf-8'))
    assert download.suggested_filename.endswith('-campaign.json')
    assert exported['cohort']['scope'] == 'campaign' and exported['summary']['other_real_posts'] == 0
    export_check = {'filename': download.suggested_filename, 'scope': exported['cohort']['scope'],
                    'posts': exported['summary']['sample_posts'], 'sampling_quality_recomputed': assert_sampling_quality(exported)}
    diagnostic.partial_checks['scoped_export'] = export_check
    diagnostic.mark('campaign_auto_refresh')
    # Actual scheduled GET after this scope's request settles; no mocked data or sleeps.
    with page.expect_response(lambda r: annual_response(r, 'campaign'), timeout=45000) as refresh_response:
        pass
    check_quality_dom(page, refresh_response.value.json(), output, diagnostic, 'campaign-refresh')
    assert sum(item['cohort']['scope'] == 'campaign' for item in api_reads) >= 2
    campaign_timings = [entry for entry, _ in diagnostic.tracked.values()
                        if annual_response_url(entry['url'], 'campaign')]
    previous, refreshed = campaign_timings[-2:]
    refresh_gap = refreshed['started_elapsed_seconds'] - (previous['started_elapsed_seconds'] + previous['browser_observed_elapsed_seconds'])
    assert 14 <= refresh_gap <= 20, f'Expected 15s post-completion refresh, observed {refresh_gap:.3f}s'
    diagnostic.partial_checks['campaign_auto_refresh'] = True
    diagnostic.partial_checks['campaign_refresh_gap_seconds'] = round(refresh_gap, 3)
    diagnostic.mark('switch_all')
    with page.expect_response(lambda r: annual_response(r, 'all'), timeout=45000) as all_response:
        page.get_by_label('年度样本范围', exact=True).select_option('all')
    expect(page.locator('.annual-scope-context strong')).to_have_text(SCOPES['all'], timeout=45000)
    expect(page.locator('.annual-selector input')).to_have_count(150)
    check_quality_dom(page, all_response.value.json(), output, diagnostic, 'all-return')
    detail = panel.locator('details.annual-detail').first
    if detail.get_attribute('open') is not None:
        detail.locator('summary').click()
    diagnostic.partial_checks['all_campaign_all_switch'] = True
    diagnostic.mark('mobile_layout')
    page.set_viewport_size({'width': 390, 'height': 844})
    panel.locator('details.annual-denominators summary').click()
    panel.scroll_into_view_if_needed()
    overflow = page.evaluate('document.documentElement.scrollWidth>window.innerWidth+2')
    capture_panel(page, panel, output / 'weibo-year-mobile.png')
    capture_panel(page, page.get_by_role('note', name='年度采样偏差警示', exact=True), output / 'weibo-year-quality-mobile.png')
    assert not overflow, 'Annual page overflows narrow viewport'
    diagnostic.partial_checks['mobile_overflow'] = overflow
    page.set_viewport_size({'width': 1600, 'height': 1080})
    diagnostic.mark('real_to_demo')
    page.get_by_role('button', name='演示数据', exact=True).click()
    expect(panel).to_have_count(0)
    diagnostic.partial_checks['real_to_demo'] = True
    diagnostic.mark('demo_to_real')
    with page.expect_response(lambda r: annual_response(r, 'all'), timeout=45000) as real_response:
        page.get_by_role('button', name='真实数据', exact=True).click()
    expect(page.locator('.annual-selector input')).to_have_count(150, timeout=45000)
    check_quality_dom(page, real_response.value.json(), output, diagnostic, 'real-return')
    diagnostic.partial_checks['real_demo_real'] = True
    diagnostic.mark('three_main_pages')
    visited = ['梗词典']
    for index, name, filename in [(1, '关系图谱', 'weibo-year-atlas.png'),
                                   (2, '语义识别', 'weibo-year-analysis.png')]:
        button = page.locator('.sidebar nav button').nth(index)
        expect(button).to_contain_text(name)
        if index == 1:
            with page.expect_response(lambda r: urlsplit(r.url).path == '/api/graph' and r.status == 200, timeout=45000):
                button.click()
            expect(page.get_by_text('正在构建语义网络', exact=True)).to_have_count(0, timeout=45000)
            expect(page.locator('canvas').first).to_be_visible(timeout=45000)
        else:
            button.click()
            expect(page.locator('textarea').first).to_be_visible()
        expect(panel).to_have_count(0)
        expect(page.locator('.sidebar nav button')).to_have_count(3)
        page.screenshot(path=str(output / filename), full_page=True)
        visited.append(name)
    diagnostic.partial_checks['main_pages_visited'] = visited
    diagnostic.mark('final_assertions')
    return {'checks': ['real API 200', '150 definitions', '365 dates/13 months', '3 main pages', 'multi-term series',
                       'default per-1000 and all three metrics', '143 query coverage matrix', 'source links',
                       'all/campaign/all real API switching', 'cohort examples and monthly denominators',
                       'all response sampling quality independently recomputed', 'same-payload quality DOM after stable scopes',
                       '13 expanded month slice ends through 2026-10-25', 'visible non-random sampling note',
                       'scoped JSON download with quality', '15 second post-completion auto-refresh', 'mobile no horizontal overflow', 'real-demo isolation'],
            'source_example_urls': sources, 'scoped_export': export_check, 'mobile_overflow': overflow}


def main(output=None):
    output = Path(output) if output is not None else OUT
    # Explicit runs cannot overwrite previous evidence; the historical default remains usable.
    output.mkdir(parents=True, exist_ok=output == OUT)
    diagnostic = Diagnostics()
    report = {'url': URL, 'actual_browser': 'Chrome/headless/isolated temporary profile',
              'source_url_availability_checked': False, 'success': False}
    browser = context = page = None
    primary_error = None
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True, executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
                context = browser.new_context(viewport={'width': 1600, 'height': 1080}, device_scale_factor=1)
                page = context.new_page()
                page.on('pageerror', lambda error: diagnostic.errors.append(str(error)))
                page.on('request', diagnostic.start)
                page.on('response', diagnostic.response)
                page.on('requestfinished', diagnostic.end)
                page.on('requestfailed', lambda request: diagnostic.end(request, True))
                report.update(run_checks(page, diagnostic, output))
                snapshot = diagnostic.snapshot()
                assert not diagnostic.errors, diagnostic.errors
                assert not diagnostic.http_errors, diagnostic.http_errors
                assert not snapshot['non_abort_failed_requests'], snapshot['non_abort_failed_requests']
                assert not snapshot['near_deadline_aborts'], snapshot['near_deadline_aborts']
                diagnostic.mark('checks_completed')
                report['success'] = True
            except BaseException as error:
                primary_error = error
                report['failure'] = failure_snapshot(page, output, diagnostic, error)
                raise
            finally:
                cleanup_owned(context, browser, diagnostic)
        # Preserve the original post-cleanup error assertions as well.
        snapshot = diagnostic.snapshot()
        assert not diagnostic.errors, diagnostic.errors
        assert not diagnostic.http_errors, diagnostic.http_errors
        assert not snapshot['non_abort_failed_requests'], snapshot['non_abort_failed_requests']
        assert not snapshot['near_deadline_aborts'], snapshot['near_deadline_aborts']
        if diagnostic.cleanup_errors:
            raise RuntimeError(f'Owned browser cleanup failed: {diagnostic.cleanup_errors}')
    except BaseException as error:
        report['success'] = False
        if primary_error is None:
            primary_error = error
            report['failure'] = failure_snapshot(page, output, diagnostic, error)
        raise
    finally:
        report.update(diagnostic.snapshot())
        if diagnostic.cleanup_errors:
            report['success'] = False
        try:
            write_report(output/'weibo-year-browser-report.json', report)
        except Exception:
            if primary_error is None:
                raise
            traceback.print_exc()
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='New directory for this isolated diagnostic run')
    main(parser.parse_args().out)
