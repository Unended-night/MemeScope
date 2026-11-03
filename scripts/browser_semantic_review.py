"""Post-publication browser acceptance for http://127.0.0.1:8765.

PREPARATION ONLY until the parent publishes the reviewed overlay and frontend.
Run with the existing Python/Playwright installation, not a collection profile.
This script never builds, deploys, collects, resets, configures keys, or follows
external evidence links. Live checks use server responses, not fixtures. Fault
injection has separate ephemeral contexts and is explicitly labelled in JSON.
Exit 0 means all executed assertions passed AND real WebGL drawing was observed;
exit 1 includes startup failures, partial/unverified 3D, and assertion failures.
Canvas edge hit-testing and semantic accuracy are NOT certified by this script.
"""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765'
OUT = ROOT / 'artifacts' / 'semantic-review-20261029' / 'browser-acceptance'
SOURCE_SHA = '5adfe9e963a66840d352034b537139db94c6b12a38b18c2df69fc818d2c38fd1'
TYPE_COUNTS = {'duplicate_entry': 12, 'near_meaning': 5,
               'construction_extension': 1, 'evaluative_application': 1, 'paired_quotation': 1}
LABELS = {'duplicate_entry': '同词形资料', 'lexical_variant': '词形变体',
          'shared_referent': '同一指称', 'near_meaning': '局部语义近似',
          'contextual_contrast': '语境对照', 'derived_expression': '衍生表达',
          'shared_origin': '共同来源', 'paired_quotation': '成组引用',
          'construction_extension': '共时称呼构式', 'evaluative_application': '语境评价套用'}

# Observation only: native getContext/draw methods execute with their original
# arguments and return values. No context, scene, edge, or response is invented.
CANVAS_OBSERVER = r"""(() => {
  const records = new WeakMap();
  const original = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
    const context = original.call(this, kind, ...args);
    if (context && !records.has(this)) {
      const record = {kind, draws: 0, version: null, renderer: null};
      records.set(this, record);
      if (/^webgl|experimental-webgl/.test(kind)) {
        record.version = context.getParameter(context.VERSION);
        record.renderer = context.getParameter(context.RENDERER);
        for (const method of ['drawArrays', 'drawElements']) {
          const draw = context[method];
          context[method] = function(...values) { record.draws++; return draw.apply(this, values); };
        }
      }
    }
    return context;
  };
  window.__semanticCanvasObservation = () => Array.from(document.querySelectorAll('.graph-stage canvas'))
    .map(canvas => ({...(records.get(canvas) || {}), width: canvas.width, height: canvas.height,
      visible: canvas.getBoundingClientRect().width > 0 && canvas.getBoundingClientRect().height > 0}));
})();"""
NO_WEBGL = r"""(() => {
  const original = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
    if (/^(webgl2?|experimental-webgl)$/.test(kind)) return null;
    return original.call(this, kind, ...args);
  };
})();"""
FOCUSABLE = "button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex='0']"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def document_dimensions(page):
    # body.scrollWidth uses pre-zoom CSS pixels; the root scrollWidth and
    # viewport already use viewport pixels. Keep both raw and physical values.
    return page.evaluate('''() => {
      const root = document.documentElement, body = document.body;
      const rootZoom = Number(getComputedStyle(root).zoom);
      const bodyZoom = Number(getComputedStyle(body).zoom);
      return {viewport: innerWidth, document: root.scrollWidth,
        body: body.scrollWidth, rootZoom, bodyZoom,
        bodyPhysical: body.scrollWidth * rootZoom * bodyZoom};
    }''')


def api_url(url, path, mode=None):
    parsed = urlsplit(url)
    return (parsed.scheme + '://' + parsed.netloc == URL and parsed.path == path
            and (mode is None or parse_qs(parsed.query).get('data_mode') == [mode]))


def sha_json(body):
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


class Run:
    def __init__(self):
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        self.out = OUT / stamp
        self.stage = 'startup'
        self.report = {
            'url': URL, 'started_at': datetime.now(timezone.utc).isoformat(),
            'overall': 'running', 'checks': [], 'screenshots': [], 'diagnostics': [],
            'verification_boundaries': {
                'live': '真实服务响应与DOM；无伪造响应。安全闸只阻止外域和未授权写请求。',
                'fault_injection': '独立临时context注入404/503/网络失败/错ID/无WebGL，不是线上故障。',
                'canvas_observation': '原生上下文及draw调用透传观察；不伪造WebGL、不证明硬件GPU。',
                'not_certified': ['canvas边的像素命中', '外部链接在线可用性', '语义准确率或人类审核',
                                  '后台采集完整性', '完整后端测试套件通过'],
                'profiles': '仅browser.new_context临时无登录上下文，绝不使用采集persistent profile',
            },
        }

    def check(self, name, kind, operation):
        self.stage = name
        row = {'name': name, 'kind': kind, 'status': 'running'}
        self.report['checks'].append(row)
        start = time.perf_counter()
        try:
            observed = operation() or {}
            row.update(status='not_verified' if observed.pop('_not_verified', False) else 'pass', observed=observed)
            return observed
        except Exception as exc:
            row.update(status='fail', error=str(exc), traceback=traceback.format_exc())
            raise
        finally:
            row['elapsed_seconds'] = round(time.perf_counter() - start, 3)

    def screenshot(self, page, filename):
        path = self.out / filename
        # A fixed modal is best evidenced in the actual viewport, not a
        # stitched full-page capture that relocates it relative to page scroll.
        # Finish finite CSS transitions (not the continuous graph render loop)
        # so a just-closed mobile drawer is not captured halfway offscreen.
        page.evaluate("""async () => {
            await Promise.all(document.getAnimations()
                .filter(a => a.effect.getComputedTiming().iterations !== Infinity)
                .map(a => a.finished.catch(() => {})));
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        }""")
        page.screenshot(path=str(path), full_page='evidence' not in filename)
        self.report['screenshots'].append(str(path.relative_to(ROOT)))
        return str(path.relative_to(ROOT))


class Diagnostics:
    def __init__(self, run, kind, name):
        self.run, self.kind, self.name = run, kind, name
        self.requests, self.errors, self.failures, self.http_errors = [], [], [], []
        self.blocked, self.popups, self.expected_fault_requests = [], [], set()
        self.started = {}
        self.teardown = False

    def attach(self, context):
        context.on('request', self.request)
        context.on('requestfailed', self.failed)
        context.on('response', self.response)
        context.on('page', self.page)
        # No fixtures here: approved requests reach the real server unchanged.
        # A regression cannot accidentally start collection or send data outside.
        context.route('**/*', self.guard)

    def guard(self, route):
        request = route.request
        parsed = urlsplit(request.url)
        local = parsed.scheme + '://' + parsed.netloc == URL
        allowed = request.method in ('GET', 'HEAD', 'OPTIONS')
        if request.method == 'POST' and local and parsed.path == '/api/analyze':
            try:
                allowed = request.post_data_json.get('mode') == 'rules'
            except Exception:
                allowed = False
        if local and allowed:
            route.continue_()
        else:
            self.blocked.append({'url': request.url, 'method': request.method, 'stage': self.run.stage})
            route.abort('blockedbyclient')

    def page(self, page):
        page.on('pageerror', lambda error: self.errors.append({'error': str(error), 'stage': self.run.stage}))
        page.on('crash', lambda: self.errors.append({'error': 'page crashed', 'stage': self.run.stage}))
        page.on('popup', self.popup)

    def popup(self, page):
        self.popups.append(page.url)
        page.close()

    def request(self, request):
        self.started[request] = time.perf_counter()
        self.requests.append({'url': request.url, 'method': request.method, 'stage': self.run.stage})

    def response(self, response):
        if response.status >= 400:
            self.http_errors.append({'url': response.url, 'status': response.status,
                                     'expected_injection': response.request in self.expected_fault_requests,
                                     'stage': self.run.stage})

    def failed(self, request):
        elapsed = time.perf_counter() - self.started.get(request, time.perf_counter())
        injected = request in self.expected_fault_requests
        # Slow API deadline aborts are NOT silently classified as normal cleanup.
        cancelled = (api_url(request.url, urlsplit(request.url).path)
                     and urlsplit(request.url).path.startswith('/api/')
                     and 'ERR_ABORTED' in str(request.failure) and elapsed < 19.5)
        self.failures.append({'url': request.url, 'error': request.failure,
                              'elapsed_seconds': round(elapsed, 3), 'stage': self.run.stage,
                              'expected': injected or cancelled or self.teardown,
                              'reason': 'explicit fault injection' if injected else 'context teardown' if self.teardown
                              else 'short API cancellation during UI lifecycle' if cancelled else 'unexpected'})

    def semantic_gets(self):
        return [row for row in self.requests if row['method'] == 'GET'
                and urlsplit(row['url']).path.startswith('/api/semantic-review/')
                and parse_qs(urlsplit(row['url']).query).get('data_mode') == ['real']]

    def finish(self):
        record = {'context': self.name, 'kind': self.kind, 'page_errors': self.errors,
                  'request_failures': self.failures, 'http_errors': self.http_errors,
                  'blocked_requests': self.blocked, 'unexpected_popups': self.popups,
                  'requests': self.requests}
        self.run.report['diagnostics'].append(record)
        require(not self.errors, f'{self.name}: pageerror/crash: {self.errors}')
        require(not self.blocked and not self.popups, f'{self.name}: forbidden request or popup')
        require(not [row for row in self.failures if not row['expected']], f'{self.name}: unexpected requestfailure')
        require(not [row for row in self.http_errors if not row['expected_injection']], f'{self.name}: unexpected HTTP error')
        return {'requests': len(self.requests), 'expected_failures': len(self.failures), 'page_errors': 0}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        raise RuntimeError(f'Unexpected deployment-gate redirect ({code}); not followed: {new_url}')


def deployment_gate(run):
    request = Request(URL + '/api/graph?data_mode=real', headers={'Accept': 'application/json'})
    with build_opener(NoRedirect()).open(request, timeout=25) as response:
        require(response.status == 200, f'graph HTTP {response.status}')
        require(response.headers.get_content_type() == 'application/json', 'graph is not JSON')
        graph = json.load(response)
    require(graph.get('data_mode') == 'real', 'old/wrong mode graph; publish before running')
    meta = graph.get('review_meta') or {}
    require(meta.get('status') == 'ready', f'review is not published/ready: {meta.get("status")}')
    nodes, links = graph.get('nodes', []), graph.get('links', [])
    require(len(nodes) == 150 and len({node['id'] for node in nodes}) == 150, 'expected 150 distinct source nodes')
    require(len(links) == 20 and len({edge['id'] for edge in links}) == 20, 'expected 20 distinct accepted edges')
    require(Counter(edge['type'] for edge in links) == TYPE_COUNTS, 'published edge type counts differ from parent decisions')
    ids = {node['id'] for node in nodes}
    for edge in links:
        require(edge.get('status') == 'accepted' and edge.get('cross_review', {}).get('decision') == 'accepted', 'nonaccepted edge leaked')
        require(edge['source'] in ids and edge['target'] in ids, 'edge has missing endpoint')
        require(all(edge.get(key) for key in ('claim', 'rationale', 'counterexample_or_limit')), 'edge lacks scoped claim or limit')
    counts = [node.get('literal_posts') for node in nodes]
    require(all(type(value) is int and value >= 0 for value in counts), 'literal counts must be known nonnegative integers')
    production_path = ROOT / 'data' / 'semantic_review.json'
    production_bytes = production_path.read_bytes()
    production_sha = hashlib.sha256(production_bytes).hexdigest()
    require(production_sha == 'a8b7b4a61c8f2835797c5bd490a888da6b32650c950b89788f2d367ab22a2349', 'production review SHA differs from the parent-published baseline')
    production = json.loads(production_bytes)
    run.production_reviews = {review['id']: review for review in production['definition_reviews']}
    run.production_evidence = {item['id']: item for item in production['evidence']}
    frozen_counts = production['frozen_literal_counts']
    actual_counts = {node['id']: node['literal_posts'] for node in nodes}
    zero_ids = sorted(mid for mid, count in actual_counts.items() if count == 0)
    expected_zero_ids = sorted(mid for mid, count in frozen_counts.items() if count == 0)
    require(actual_counts == frozen_counts, 'API literal counts differ from pinned production frozen_literal_counts')
    require(actual_counts.get('m126') == 0, 'source row m126 must have exactly zero frozen literal posts')
    require(zero_ids == expected_zero_ids, f'API zero IDs differ from pinned production: actual={zero_ids}, expected={expected_zero_ids}')
    expected_edges = {edge['id'] for edge in production['relations'] if edge['status'] == 'accepted'}
    require({edge['id'] for edge in links} == expected_edges, 'API accepted edge IDs differ from pinned production')
    decisions = meta.get('relation_decisions') or {}
    require(decisions.get('accepted') == 20 and decisions.get('pending') == 1
            and decisions.get('downgraded') == 3 and sum(decisions.values()) == 24, 'parent decisions 20/1/3 not published')
    snapshot = meta.get('source_snapshot') or {}
    expected = {'start_date': '2025-10-26', 'end_date': '2026-10-25', 'time_zone': 'Asia/Shanghai',
                'sample_posts': 68964, 'source_bundle_sha256': SOURCE_SHA}
    require(all(snapshot.get(key) == value for key, value in expected.items()), 'frozen source/window differs from reviewed snapshot')
    connected = {edge[side] for edge in links for side in ('source', 'target')}
    require(len(ids - connected) == 115 and meta.get('isolated_nodes') == 115, 'expected 115 isolated nodes, not zero-count nodes')
    run.graph, run.nodes = graph, {node['id']: node for node in nodes}
    run.report['deployment'] = {'graph_sha256': sha_json(graph), 'source_snapshot': snapshot,
                                'production_sha256': production_sha,
                                'nodes': 150, 'edges': 20, 'zero_nodes': len(zero_ids),
                                'zero_ids': zero_ids, 'expected_zero_ids_from_production': expected_zero_ids,
                                'isolated_nodes': len(ids - connected), 'edge_types': dict(TYPE_COUNTS)}
    return run.report['deployment']


def choose(page, mid):
    page.locator('#review-node-selection').select_option(mid)
    expect(page.locator('.semantic-node-heading h2')).to_be_visible()
    expect(page.locator('#review-node-selection')).to_have_value(mid)


def relation_buttons(page):
    return page.locator('.semantic-relation-list > li > button')


def open_relation(page, edge, keyboard=False):
    button = relation_buttons(page).filter(has_text=edge['claim'])
    expect(button).to_have_count(1)
    if keyboard:
        button.focus()
        button.press('Enter')
    else:
        button.click()
    dialog = page.get_by_role('dialog')
    expect(dialog).to_be_visible()
    expect(dialog.locator('.sr-summary')).to_have_text(edge['claim'])
    return dialog, button


def close_dialog(page):
    page.keyboard.press('Escape')
    expect(page.get_by_role('dialog')).to_have_count(0)


def unfold(scope, prefix):
    summary = scope.locator('summary').filter(has_text=re.compile('^' + re.escape(prefix)))
    expect(summary).to_have_count(1)
    if not summary.evaluate('(el) => el.parentElement.open'):
        summary.click()
    require(summary.evaluate('(el) => el.parentElement.open'), f'fold failed to open: {prefix}')
    return summary.locator('..')
    return summary.locator('..')


def focus_cycle(page, dialog, opener):
    expect(dialog).to_be_visible()
    page.wait_for_function("document.querySelector('[role=dialog]')?.contains(document.activeElement)")
    count = dialog.evaluate('(root, selector) => [...root.querySelectorAll(selector)].filter(el => el.offsetParent !== null).length', FOCUSABLE)
    require(count >= 2, 'dialog has fewer than two focusable controls')
    dialog.evaluate('(root, selector) => [...root.querySelectorAll(selector)].filter(el => el.offsetParent !== null).at(-1).focus()', FOCUSABLE)
    page.keyboard.press('Tab')
    require(dialog.evaluate('(root, selector) => document.activeElement === [...root.querySelectorAll(selector)].filter(el => el.offsetParent !== null)[0]', FOCUSABLE), 'Tab did not wrap to first control')
    page.keyboard.press('Shift+Tab')
    require(dialog.evaluate('(root, selector) => document.activeElement === [...root.querySelectorAll(selector)].filter(el => el.offsetParent !== null).at(-1)', FOCUSABLE), 'Shift+Tab did not wrap to last control')
    for _ in range(count + 1):
        page.keyboard.press('Tab')
        require(dialog.evaluate('(el) => el.contains(document.activeElement)'), 'Tab escaped modal')
    close_dialog(page)
    expect(opener).to_be_focused()
    return {'focusable_controls': count, 'tab_trapped': True, 'escape_closed': True, 'focus_returned': True}


def open_word(page, mid):
    choose(page, mid)
    with page.expect_response(lambda response: api_url(response.url, '/api/semantic-review/' + mid, 'real')) as pending:
        page.get_by_role('button', name='完整逐义研读与证据', exact=True).click()
    response = pending.value
    require(response.status == 200, f'full review {mid}: HTTP {response.status}')
    body = response.json()
    require(body.get('review_meta', {}).get('status') == 'ready' and body.get('review', {}).get('id') == mid, 'wrong or unpublished full review response')
    dialog = page.get_by_role('dialog')
    expect(dialog.locator('.semantic-review')).to_have_attribute('aria-label', f'{mid} 的AI逐义研读')
    expect(dialog.locator('.sr-summary')).to_have_text(body['review']['reading_summary'])
    return dialog, body['review']


def safe_links(scope):
    hrefs = scope.locator('.semantic-review a[href]').evaluate_all('(links) => links.map(link => ({href: link.href, target: link.target, rel: link.rel}))')
    for entry in hrefs:
        parsed = urlsplit(entry['href'])
        require(parsed.scheme in ('http', 'https') and not parsed.username and not parsed.password, 'unsafe evidence link')
        require(entry['target'] == '_blank' and {'noopener', 'noreferrer'} <= set(entry['rel'].split()), 'unsafe external-link attributes')
    return len(hrefs)


def live_suite(run, page, diagnostic):
    graph, nodes = run.graph, run.nodes

    def independent_check(name, operation):
        try:
            return run.check(name, 'live', operation)
        except Exception as exc:
            # The failed check remains in the report and still forces exit 1.
            # Close only the current dialog with real Escape before continuing
            # an independent navigation flow; never mock or replace responses.
            run.report.setdefault('continued_after_failures', []).append({'check': name, 'error': str(exc)})
            if page.get_by_role('dialog').count():
                close_dialog(page)
            return None

    def atlas_start():
        with page.expect_response(lambda response: api_url(response.url, '/api/graph', 'real')) as pending:
            page.goto(URL + '/#atlas', wait_until='domcontentloaded')
        response = pending.value
        require(response.status == 200 and sha_json(response.json()) == sha_json(graph), 'browser graph differs from deployment gate')
        expect(page.locator('#review-node-selection option')).to_have_count(151)
        expect(relation_buttons(page)).to_have_count(20)
        option_ids = page.locator('#review-node-selection option').evaluate_all('(options) => options.map(o => o.value).filter(Boolean)')
        require(set(option_ids) == set(nodes), 'select does not preserve every original ID')
        expect(page.locator('.semantic-atlas')).to_contain_text(f'无已接受边节点：{run.report["deployment"]["isolated_nodes"]}')
        status = page.get_by_label('研读发布状态', exact=True)
        # The refined UI nests the checksum under the source/limits disclosure.
        # Follow the visible user path; never force-click hidden descendants.
        unfold(status, '研读范围、统计口径与冻结来源')
        for value in ('2025-10-26', '2026-10-25', 'Asia/Shanghai', '68,964', '不是人类专家审核', '不表示关系强度'):
            expect(status).to_contain_text(value)
        unfold(status, '冻结来源包校验标识')
        expect(status).to_contain_text(SOURCE_SHA)
        require(not diagnostic.semantic_gets(), 'full word review fetched before explicit request')
        require(not any(urlsplit(row['url']).path == '/api/overview' for row in diagnostic.requests), 'Atlas fetched unrelated overview statistics')
        return {'api_nodes': 150, 'select_ids': len(option_ids), 'relation_buttons': 20,
                'zero_node_ids': [mid for mid, node in nodes.items() if node['literal_posts'] == 0]}
    run.check('desktop published graph, isolated/zero nodes and frozen disclosures', 'live', atlas_start)

    def rendered_3d():
        expect(page.locator('.graph-stage canvas').first).to_be_visible(timeout=45000)
        if page.get_by_role('button', name='3D 图谱', exact=True).get_attribute('aria-pressed') != 'true':
            expect(page.locator('.webgl-note')).to_be_visible()
            return {'_not_verified': True, 'real_webgl_draws_observed': False, 'reason': 'actual environment fell back to 2D'}
        page.wait_for_function("window.__semanticCanvasObservation().some(c => /^webgl|experimental-webgl/.test(c.kind) && c.draws > 2 && c.visible && c.width > 100)", timeout=45000)
        evidence = page.evaluate('window.__semanticCanvasObservation()')
        screenshot = run.screenshot(page, '01-desktop-atlas.png')
        return {'real_webgl_draws_observed': True, 'canvases': evidence, 'screenshot': screenshot, 'hardware_gpu_claimed': False}
    run.check('actual 3D renderer observed, never inferred from button alone', 'live', rendered_3d)

    def rendered_2d():
        page.get_by_role('button', name='2D 视图', exact=True).click()
        expect(page.get_by_role('button', name='2D 视图', exact=True)).to_have_attribute('aria-pressed', 'true')
        expect(page.get_by_role('img', name=re.compile('二维审核图谱'))).to_be_visible()
        page.wait_for_function("window.__semanticCanvasObservation().some(c => c.kind === '2d' && c.visible && c.width > 100)")
        if not run.report['screenshots']:
            run.screenshot(page, '01-desktop-atlas.png')
        return {'canvases': page.evaluate('window.__semanticCanvasObservation()'), 'edges_via_accessible_list': 20}
    run.check('actual 2D canvas and accessible graph alternative', 'live', rendered_2d)

    def node_retention():
        connected = {edge[side] for edge in graph['links'] for side in ('source', 'target')}
        isolated = next(mid for mid in nodes if mid not in connected)
        choose(page, isolated)
        expect(page.locator('.semantic-neighbors > li')).to_have_count(0)
        expect(page.locator('.selected-panel')).to_contain_text('不据此补边或判定词义不存在')
        choose(page, 'm126')
        require(nodes['m126']['literal_posts'] == 0, 'm126 no longer frozen zero')
        expect(page.locator('.semantic-node-count')).to_contain_text('冻结年度字面命中帖数：0（未消歧，不是热度）')
        original = page.locator('.selected-panel details.semantic-original')
        require(not original.evaluate('(el) => el.open'), 'original node material should start folded')
        original.locator('summary').press('Enter')
        require(original.evaluate('(el) => el.open'), 'keyboard did not open original material')
        expect(original).to_contain_text(nodes['m126']['current_meaning'])
        expect(original).to_contain_text('不是研读已核实的结论')
        require(not diagnostic.semantic_gets(), 'selection/original fold eagerly fetched full review')
        return {'isolated_selected': isolated, 'm126_literal_posts': 0, 'original_text_unchanged': True}
    run.check('isolated and m126 zero remain selectable; original text stays separate', 'live', node_retention)

    def filters():
        edge = next(item for item in graph['links'] if item['type'] == 'duplicate_entry')
        mid = edge['source']
        choose(page, mid)
        def verify_neighbors(links):
            adjacent = [item for item in links if mid in (item['source'], item['target'])]
            expect(page.locator('.semantic-neighbors > li')).to_have_count(len(adjacent))
            for index, item in enumerate(adjacent):
                other = item['target'] if item['source'] == mid else item['source']
                expect(page.locator('.semantic-neighbors > li').nth(index)).to_contain_text(f'（{other}）')
            return len(adjacent)
        before = verify_neighbors(graph['links'])
        page.get_by_role('checkbox', name='同词形资料', exact=True).uncheck()
        remaining = [item for item in graph['links'] if item['type'] != 'duplicate_entry']
        expect(relation_buttons(page)).to_have_count(8)
        expect(page.locator('#review-node-selection option')).to_have_count(151)
        after = verify_neighbors(remaining)
        page.get_by_role('checkbox', name='同词形资料', exact=True).check()
        expect(relation_buttons(page)).to_have_count(20)
        verify_neighbors(graph['links'])
        for type_name in ('construction_extension', 'evaluative_application'):
            box = page.get_by_role('checkbox', name=LABELS[type_name], exact=True)
            box.uncheck(); expect(relation_buttons(page)).to_have_count(19)
            box.check(); expect(relation_buttons(page)).to_have_count(20)
        category = nodes[mid]['category']
        category_ids = {key for key, node in nodes.items() if node['category'] == category}
        category_links = [item for item in graph['links'] if item['source'] in category_ids and item['target'] in category_ids]
        page.get_by_label('图谱原分类筛选', exact=True).select_option(category)
        expect(page.locator('#review-node-selection option')).to_have_count(len(category_ids) + 1)
        expect(relation_buttons(page)).to_have_count(len(category_links))
        verify_neighbors(category_links)
        page.get_by_label('图谱原分类筛选', exact=True).select_option('')
        query = 'm126'
        matching = {key for key, node in nodes.items() if query in ' '.join(str(node.get(field) or '') for field in ('id', 'name', 'original_meaning', 'current_meaning')) + ' ' + str((node.get('review') or {}).get('reading_summary') or '')}
        page.get_by_label('图谱搜索', exact=True).fill(query)
        expect(page.locator('#review-node-selection option')).to_have_count(len(matching) + 1)
        search_links = [item for item in graph['links'] if item['source'] in matching and item['target'] in matching]
        expect(relation_buttons(page)).to_have_count(len(search_links))
        verify_neighbors(search_links)
        page.get_by_label('图谱搜索', exact=True).fill('')
        expect(relation_buttons(page)).to_have_count(20)
        return {'selected_id': mid, 'neighbors_before': before, 'neighbors_without_duplicate': after,
                'type_filtered_edges': 8, 'category_filtered_edges': len(category_links), 'search_node_ids': sorted(matching)}
    run.check('real checkbox/category/search filters and neighbor lists agree', 'live', filters)

    def keyboard_modal():
        edge = graph['links'][0]
        dialog, opener = open_relation(page, edge, keyboard=True)
        return {'relation_id': edge['id'], **focus_cycle(page, dialog, opener)}
    run.check('keyboard Enter opens evidence; Tab trap Escape and focus return', 'live', keyboard_modal)

    def edge_evidence():
        categories = {
            'catalog': next((edge for edge in graph['links'] if edge.get('catalog_evidence')), None),
            'external': next((edge for edge in graph['links'] if edge.get('external_evidence')), None),
            'saved': next((edge for edge in graph['links'] if edge.get('evidence_details')), None),
        }
        require(all(categories.values()), 'published graph lacks a required catalog/external/saved evidence path')
        observed = {}
        for kind, edge in categories.items():
            dialog, _ = open_relation(page, edge)
            if kind == 'catalog':
                fold = unfold(dialog, '原表字段引用')
                expect(fold).to_contain_text('只证明原表有此记录，不证明词义/起源事实或全部同义')
                for item in edge['catalog_evidence']:
                    require(item['definition_id'] in (edge['source'], edge['target']), 'unbound catalog evidence')
                    expect(fold).to_contain_text(item['definition_id'])
                    for value in item.get('quoted_fields', {}).values():
                        if isinstance(value, str) and value:
                            expect(fold).to_contain_text(value)
            elif kind == 'external':
                fold = unfold(dialog, '外部证据')
                for item in edge['external_evidence']:
                    expect(fold).to_contain_text(item['excerpt'])
                    expect(fold).to_contain_text(item['supported_claim'])
                expect(fold).to_contain_text('不是全页存档')
            else:
                fold = unfold(dialog, '冻结语境证据')
                for item in edge['evidence_details']:
                    expect(fold).to_contain_text(item['source_id'])
                    if item.get('excerpt'):
                        expect(fold).to_contain_text(item['excerpt'])
                expect(fold).to_contain_text('来源链接未作在线可用性核验')
            observed[kind] = {'relation_id': edge['id'], 'safe_links_not_opened': safe_links(dialog)}
            if kind == 'catalog':
                run.screenshot(page, '02-desktop-evidence.png')
            close_dialog(page)
        for type_name, boundary in (('construction_extension', '不表示已核实历史先后或首创'),
                                    ('evaluative_application', '不是近义、因果或全称事实')):
            edge = next(item for item in graph['links'] if item['type'] == type_name)
            dialog, _ = open_relation(page, edge)
            expect(dialog.locator('p.sr-notice').filter(has_text=boundary).first).to_be_visible()
            if type_name == 'evaluative_application':
                expect(dialog).to_contain_text('评价表达 → 被套用标签')
            close_dialog(page)
        return observed
    run.check('catalog quotations external evidence source IDs and new-type limitations', 'live', edge_evidence)

    def full_words():
        before = len(diagnostic.semantic_gets())
        dialog, unresolved = open_word(page, 'm074')
        require(unresolved.get('support_status') == 'unresolved', 'm074 incorrectly confirmed')
        network = next(sense for sense in unresolved['senses'] if sense['key'] == 'network')
        require('未确认' in network['meaning'] and '待核' in network.get('usage_function', ''), 'm074 money meaning no longer explicitly unresolved')
        require(all('network' not in item.get('supports_sense_keys', []) for item in unresolved.get('evidence_reviews', [])), 'm074 evidence wrongly confirms money sense')
        expect(dialog.locator('.sr-badge').first).to_have_text('尚未消歧 / 依据不足')
        expect(dialog).to_contain_text(network['meaning'])
        close_dialog(page)
        dialog, external = open_word(page, 'm073')
        require(external.get('support_status') == 'external_evidence_support', 'm073 must distinguish external evidence')
        require(bool(external.get('external_evidence')), 'm073 external records absent')
        fold = unfold(dialog, '外部证据')
        for item in external['external_evidence']:
            expect(fold).to_contain_text(item['supported_claim'])
        expect(fold).to_contain_text('good game')
        safe_links(dialog)
        close_dialog(page)
        require(len(diagnostic.semantic_gets()) - before == 2, 'expected one explicit full-review GET per opened word')
        return {'m074_status': unresolved['support_status'], 'm074_money_confirmed': False,
                'm073_status': external['support_status'], 'explicit_real_review_gets': 2}
    run.check('full reviews use real async GET: m074 unresolved and m073 external', 'live', full_words)

    def latest_word_revision(mid, source_id):
        expected = run.production_reviews[mid]
        expected_record = next(item for item in expected['evidence_reviews'] if item['source_id'] == source_id)
        expected_context = run.production_evidence[expected_record['evidence_id']]
        dialog, actual = open_word(page, mid)  # Captures this browser's real GET response.
        actual_record = next(item for item in actual['evidence_reviews'] if item['source_id'] == source_id)
        for field in ('reading_summary', 'senses', 'support_status'):
            require(actual.get(field) == expected.get(field), f'{mid}: actual HTTP {field} differs from pinned v3 production')
        for field in ('reason', 'reading', 'supports_sense_keys'):
            require(actual_record.get(field) == expected_record.get(field), f'{mid}/{source_id}: actual HTTP {field} differs from pinned v3 production')
        if mid == 'm115':
            require(actual_record['reading'] == '网络义' and actual_record['supports_sense_keys'] == ['m115-figurative-overwhelm'], 'm115 unchanged reading/key contract violated')
        else:
            require(actual_record['reading'] == '引用讨论' and actual_record['supports_sense_keys'] == [], 'm119 must not bind this source to the song sense')
        context = actual_record['context']
        for field in ('source_id', 'excerpt', 'frozen_body_sha256'):
            require(context.get(field) == expected_context.get(field), f'{mid}/{source_id}: actual frozen context {field} mismatch')
        summary = dialog.locator('p.sr-summary')
        summary.scroll_into_view_if_needed()
        expect(summary).to_have_text(expected['reading_summary'])
        expect(summary).to_be_in_viewport()
        fold = unfold(dialog, '逐源判读与冻结语境')
        article = fold.locator('article.sr-evidence').filter(has=page.locator('h4 > code').filter(has_text=re.compile('^' + source_id + '$')))
        expect(article).to_have_count(1)
        facts = article.locator(':scope > dl.sr-facts > div')
        expected_display = {'判读': expected_record['reading'], '理由': expected_record['reason'],
                            '此条支持的义项': '、'.join(expected_record['supports_sense_keys']) if expected_record['supports_sense_keys'] else '未注明支持任何义项；可能是反例或不足以判断。'}
        for label, text in expected_display.items():
            value = facts.filter(has=page.locator('dt').filter(has_text=re.compile('^' + re.escape(label) + '$'))).locator('dd')
            expect(value).to_have_count(1)
            value.scroll_into_view_if_needed()
            expect(value).to_have_text(text)
            expect(value).to_be_in_viewport()
        quotation = article.locator('blockquote')
        quotation.scroll_into_view_if_needed()
        expect(quotation).to_have_text(expected_context['excerpt'])
        expect(quotation).to_be_in_viewport()
        close_dialog(page)
        return {'word_id': mid, 'source_id': source_id, 'production_sha256': run.report['deployment']['production_sha256'],
                'actual_reading_summary': actual['reading_summary'], 'actual_reason': actual_record['reason'],
                'actual_reading': actual_record['reading'], 'actual_supports_sense_keys': actual_record['supports_sense_keys'],
                'actual_support_status': actual['support_status'], 'senses_equal_pinned_production': True,
                'actual_frozen_body_sha256': context['frozen_body_sha256'],
                'summary_reason_reading_keys_and_quotation_scrolled_into_view': True}

    for mid, source_id in (('m115', '5261281500071494'), ('m119', '5338126013697169')):
        independent_check(f'latest v3 production fields in real HTTP and expanded browser review: {mid}/{source_id}',
                          lambda mid=mid, source_id=source_id: latest_word_revision(mid, source_id))

    def catalog_detail():
        choose(page, 'm074')
        before = len(diagnostic.semantic_gets())
        with page.expect_response(lambda response: api_url(response.url, '/api/memes/m074', 'real')) as pending:
            page.get_by_role('button', name='词典原资料与研读', exact=True).click()
        body = pending.value.json()
        require(pending.value.status == 200 and body['meme']['id'] == 'm074', 'catalog detail wrong ID/HTTP')
        dialog = page.get_by_role('dialog')
        expect(dialog.locator('.semantic-review').first).to_have_attribute('aria-label', 'm074 的AI逐义研读')
        original = dialog.locator('details.semantic-original').first
        require(not original.evaluate('(el) => el.open'), 'catalog original not folded')
        original.locator('summary').click()
        expect(original).to_contain_text(body['meme']['current_meaning'])
        expect(original).to_contain_text('不覆盖原文')
        require(len(diagnostic.semantic_gets()) == before, 'catalog made duplicate semantic-review GET')
        close_dialog(page)
        return {'meme_id': 'm074', 'original_current_meaning': body['meme']['current_meaning'], 'duplicate_full_gets': 0}
    independent_check('original Catalog entry reuses detail response without overwriting raw text', catalog_detail)

    def annual():
        # Navigate away and back to observe a fresh real annual response, not a
        # guessed label or previously cached test fixture. No collection button.
        page.get_by_role('button', name='关系图谱 Semantic Atlas', exact=True).click()
        with page.expect_response(lambda response: api_url(response.url, '/api/annual') and parse_qs(urlsplit(response.url).query).get('cohort') == ['all']) as pending:
            page.get_by_role('button', name='梗词典 Meme Library', exact=True).click()
        response = pending.value
        require(response.status == 200, 'annual GET failed')
        body = response.json()
        require(body['summary']['sample_posts'] == 68964 and body['days'] == 365 and body['catalog_count'] == 150, 'annual totals differ from accepted baseline')
        require(body['cohort']['scope'] == 'all', 'annual response is not the requested all-sample scope')
        dates = body['dates']
        require(len(dates) == len(set(dates)) == 365 and dates[0] == '2025-10-26' and dates[-1] == '2026-10-25', 'annual daily axis is not the frozen 365-day window')
        require(len(body['daily_sample_posts']) == 365 and sum(value or 0 for value in body['daily_sample_posts']) == 68964, 'annual denominator disagrees with actual daily samples')
        literal_items = sum((item.get('matched_posts') or 0) > 0 for item in body['items'])
        require(len(body['items']) == 150 and literal_items == 149, 'annual literal hit scope must be 149/150')
        require(body['summary']['sampling_quality']['items_with_literal_evidence'] == literal_items, 'annual quality not grounded in item counts')
        panel = page.get_by_label('微博年度真实样本对比', exact=True)
        expect(panel.locator('.annual-counts')).to_contain_text('68,964')
        expect(panel.locator('.annual-counts')).to_contain_text('/ 365')
        expect(panel).to_contain_text('有字面证据条目 149 / 150')
        expect(panel).to_contain_text('词形命中，不等于梗义或检索覆盖')
        expect(panel).to_contain_text('不代表平台总体趋势')
        expect(panel.locator('.annual-selector input')).to_have_count(150)
        return {'sample_posts': 68964, 'window_days': 365, 'literal_hit_items': literal_items, 'source_rows': 150,
                'note': '年度及冻结样本字面计数不等于消歧语义频率或平台使用频率；m126为词条ID'}
    independent_check('minimum annual regression from actual API and DOM only', annual)

    def rules():
        page.get_by_role('button', name='语义识别 Meaning Analysis', exact=True).click()
        page.get_by_label('待分析文本', exact=True).fill('今天阳光很好。')
        page.get_by_label('分析引擎', exact=True).select_option('rules')
        with page.expect_response(lambda response: api_url(response.url, '/api/analyze') and response.request.method == 'POST') as pending:
            page.get_by_role('button', name='识别句子含义', exact=True).click()
        require(pending.value.status == 200 and pending.value.json().get('engine') == 'rules', 'did not run explicit rules engine')
        expect(page.locator('.engine-badge')).to_have_text('规则示例 · 非 LLM')
        expect(page.locator('.rule-disclaimer')).to_contain_text('不等于大模型语义理解，不推断真实意图')
        return {'engine': 'rules', 'accuracy_measured': False, 'llm_or_key_configured': False}
    independent_check('existing rules example remains explicitly non-LLM, not an accuracy test', rules)

    def demo():
        page.get_by_role('button', name='关系图谱 Semantic Atlas', exact=True).click()
        expect(relation_buttons(page)).to_have_count(20)
        before = len(diagnostic.semantic_gets())
        with page.expect_response(lambda response: api_url(response.url, '/api/graph', 'demo')) as pending:
            page.get_by_role('button', name='演示数据', exact=True).click()
        require(pending.value.status == 200 and pending.value.json().get('data_mode') == 'demo', 'demo graph failed')
        expect(relation_buttons(page)).to_have_count(0)
        expect(page.locator('#review-node-selection option')).to_have_count(151)
        choose(page, 'm074')
        page.get_by_role('button', name='完整逐义研读与证据', exact=True).click()
        dialog = page.get_by_role('dialog')
        expect(dialog).to_contain_text('演示模式不提供真实冻结语料研读，也不生成模拟关系')
        expect(dialog.locator('.semantic-review')).to_have_count(0)
        # This is an event-loop barrier, not a claim to monitor indefinitely.
        page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
        require(len(diagnostic.semantic_gets()) == before, 'demo leaked real full-review GET')
        close_dialog(page)
        with page.expect_response(lambda response: api_url(response.url, '/api/graph', 'real')):
            page.get_by_role('button', name='真实数据', exact=True).click()
        expect(relation_buttons(page)).to_have_count(20)
        return {'real_review_gets_during_demo': 0, 'demo_edges': 0, 'original_nodes': 150}
    independent_check('demo does not display real reviews or send real-review GET', demo)

    def mobile():
        real_mode = page.get_by_role('button', name='真实数据', exact=True)
        if real_mode.get_attribute('aria-pressed') != 'true':
            real_mode.click()
        page.set_viewport_size({'width': 320, 'height': 780})
        page.get_by_label('打开导航菜单', exact=True).click()
        expect(page.locator('.sidebar.open')).to_be_visible()
        page.get_by_role('button', name='关系图谱 Semantic Atlas', exact=True).click()
        expect(page.locator('.sidebar.open')).to_have_count(0)
        expect(page.locator('.semantic-atlas')).to_be_visible()
        expect(relation_buttons(page)).to_have_count(20)
        expect(page.locator('#review-node-selection option')).to_have_count(151)
        # Keep the full, unfiltered graph at 320px. Overflow inside designated
        # scroll regions is allowed; document/modal viewport overflow is not.
        def dimensions():
            return document_dimensions(page)
        size = dimensions()
        require(size['document'] <= 322 and size['bodyPhysical'] <= 322, f'320px document overflow: {size}')
        run.screenshot(page, '03-mobile-atlas.png')
        edge = next(item for item in graph['links'] if item.get('catalog_evidence'))
        dialog, opener = open_relation(page, edge, keyboard=True)
        unfold(dialog, '原表字段引用')
        box = dialog.bounding_box()
        require(box is not None and box['x'] >= -1 and box['x'] + box['width'] <= 321, f'modal outside 320px viewport: {box}')
        require(dimensions()['document'] <= 322, 'expanded mobile evidence caused document overflow')
        run.screenshot(page, '04-mobile-evidence.png')
        focus = focus_cycle(page, dialog, opener)
        return {'viewport_width': 320, 'document_dimensions': size, 'modal_box': box, **focus}
    run.check('320px mobile navigation expanded evidence overflow and modal keyboard', 'live', mobile)


def fault_case(run, browser, scenario):
    context = browser.new_context(viewport={'width': 1280, 'height': 900}, device_scale_factor=1,
                                  service_workers='block')
    diagnostic = Diagnostics(run, 'fault-injection', scenario)
    diagnostic.attach(context)
    state = {'inject': True, 'hits': 0}
    try:
        if scenario == 'no-webgl':
            context.add_init_script(NO_WEBGL)
        else:
            def inject(route):
                if not state['inject']:
                    route.continue_()
                    return
                state['hits'] += 1
                diagnostic.expected_fault_requests.add(route.request)
                if scenario in ('http-404', 'http-503'):
                    route.fulfill(status=int(scenario[-3:]), json={'detail': 'INJECTED ' + scenario})
                elif scenario == 'network-error':
                    route.abort('failed')
                else:
                    response = route.fetch()
                    require(response.status == 200, 'cannot inject ID mismatch without actual ready review')
                    body = response.json()
                    body['review']['id'] = 'injected-wrong-id'
                    body['review']['reading_summary'] = 'INJECTED WRONG-ID SENTINEL MUST NOT DISPLAY'
                    route.fulfill(response=response, json=body)
            context.route(URL + '/api/semantic-review/m074?data_mode=real', inject)
        page = context.new_page()
        page.set_default_timeout(30000)
        page.goto(URL + '/#atlas', wait_until='domcontentloaded')
        expect(relation_buttons(page)).to_have_count(20)
        if scenario == 'no-webgl':
            expect(page.get_by_role('button', name='3D 图谱', exact=True)).to_be_disabled()
            expect(page.get_by_role('button', name='2D 视图', exact=True)).to_have_attribute('aria-pressed', 'true')
            expect(page.locator('.webgl-note')).to_be_visible()
            expect(page.get_by_role('img', name=re.compile('二维审核图谱'))).to_be_visible()
            require(page.locator('.graph-stage canvas').first.evaluate('(canvas) => !!canvas.getContext("2d")'), 'fallback did not create real 2D context')
            dialog, opener = open_relation(page, run.graph['links'][0], keyboard=True)
            focus_cycle(page, dialog, opener)
            return {'injected': 'getContext(webgl/webgl2)=null', 'actual_2d_fallback': True, 'real_3d_claimed': False}
        choose(page, 'm074')
        page.get_by_role('button', name='完整逐义研读与证据', exact=True).click()
        dialog = page.get_by_role('dialog')
        if scenario == 'id-mismatch':
            expect(dialog).to_contain_text('词条ID不匹配')
            expect(dialog.locator('.semantic-review')).to_have_count(0)
            expect(dialog).not_to_contain_text('INJECTED WRONG-ID SENTINEL')
            require(state['hits'] == 1, 'wrong-ID injection did not execute exactly once')
            return {'injected': 'real review envelope with deliberately wrong review.id', 'wrong_body_hidden': True}
        expect(dialog.get_by_role('alert')).to_be_visible()
        expect(dialog.locator('.semantic-review')).to_have_count(0)
        if scenario.startswith('http-'):
            expect(dialog.get_by_role('alert')).to_contain_text('INJECTED ' + scenario)
        else:
            expect(dialog.get_by_role('alert')).to_contain_text('无法连接后端 API')
        require(state['hits'] == 1, 'fault injection did not execute exactly once')
        state['inject'] = False
        with page.expect_response(lambda response: api_url(response.url, '/api/semantic-review/m074', 'real')) as pending:
            dialog.get_by_role('button', name='重新连接', exact=True).click()
        response = pending.value
        require(response.status == 200 and response.json()['review']['id'] == 'm074', 'retry did not reach real server')
        expect(dialog.locator('.semantic-review')).to_have_attribute('aria-label', 'm074 的AI逐义研读')
        expect(dialog.get_by_role('alert')).to_have_count(0)
        return {'injected': scenario, 'injected_requests': state['hits'], 'retry_from_real_server': True}
    finally:
        diagnostic.teardown = True
        try:
            context.close()
        finally:
            run.check('network/pageerror diagnostics: ' + scenario, 'fault-injection', diagnostic.finish)


def main():
    run = Run()
    browser = context = diagnostic = playwright = None
    try:
        run.out.mkdir(parents=True, exist_ok=False)
        run.check('publication gate: real ready 150 nodes 20 edges exact frozen source', 'live-api', lambda: deployment_gate(run))
        # Deliberately import inside try so missing Playwright still writes report.
        global expect
        from playwright.sync_api import sync_playwright, expect
        expect.set_options(timeout=30000)
        candidates = [Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'),
                      Path(r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe')]
        if os.environ.get('LOCALAPPDATA'):
            candidates.append(Path(os.environ['LOCALAPPDATA']) / 'Google/Chrome/Application/chrome.exe')
        executable = next((str(path) for path in candidates if path.is_file()), None)
        require(executable is not None, 'installed local Chrome not found; no installation/download attempted')
        run.report['browser_executable'] = executable
        playwright = sync_playwright().start()
        browser = browser_start(run, playwright, executable)
        context = browser.new_context(viewport={'width': 1600, 'height': 1050}, device_scale_factor=1,
                                      service_workers='block')
        diagnostic = Diagnostics(run, 'live', 'desktop-to-mobile-live')
        diagnostic.attach(context)
        context.add_init_script(CANVAS_OBSERVER)
        page = context.new_page()
        page.set_default_timeout(30000)
        page.set_default_navigation_timeout(45000)
        try:
            live_suite(run, page, diagnostic)
        except Exception as exc:
            run.report['live_flow_stopped'] = str(exc)
        finally:
            diagnostic.teardown = True
            context.close()
            context = None
            try:
                run.check('network/pageerror diagnostics: live context', 'live', diagnostic.finish)
            except Exception:
                pass
        # No live-flow failure can turn an injected scenario into a real claim.
        for scenario in ('http-404', 'http-503', 'network-error', 'id-mismatch', 'no-webgl'):
            try:
                run.check('explicit isolated fault scenario: ' + scenario, 'fault-injection',
                          lambda scenario=scenario: fault_case(run, browser, scenario))
            except Exception:
                continue
    except Exception as exc:
        run.report['startup_or_outer_error'] = {'error': str(exc), 'traceback': traceback.format_exc()}
    finally:
        cleanup_errors = []
        if diagnostic:
            diagnostic.teardown = True
        for resource in (context, browser, playwright):
            if resource:
                try:
                    resource.stop() if resource is playwright else resource.close()
                except Exception as exc:
                    cleanup_errors.append(str(exc))
        run.report['cleanup_errors'] = cleanup_errors
        statuses = [row['status'] for row in run.report['checks']]
        good = (bool(statuses) and all(status == 'pass' for status in statuses)
                and not cleanup_errors and 'startup_or_outer_error' not in run.report
                and 'live_flow_stopped' not in run.report)
        run.report['overall'] = 'pass' if good else 'partial' if 'not_verified' in statuses and 'fail' not in statuses and 'startup_or_outer_error' not in run.report and 'live_flow_stopped' not in run.report else 'fail'
        run.report['completed_at'] = datetime.now(timezone.utc).isoformat()
        run.report['exit_code'] = 0 if good else 1
        run.out.mkdir(parents=True, exist_ok=True)
        report_path = run.out / 'report.json'
        report_path.write_text(json.dumps(run.report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'overall': run.report['overall'], 'report': str(report_path),
                          'checks': len(statuses), 'exit_code': run.report['exit_code']}, ensure_ascii=False))
    return run.report['exit_code']


def browser_start(run, playwright, executable):
    started = time.perf_counter()
    browser = playwright.chromium.launch(headless=True, executable_path=executable,
        args=['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    run.report['browser_version'] = browser.version
    run.report['browser_start_seconds'] = round(time.perf_counter() - started, 3)
    return browser


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
