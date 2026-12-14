"""Run after the frontend build: python -m scripts.browser_ui_acceptance.

No lifespan hooks, live server or model credentials. Only local GETs are passed
through to the application; config and analysis use isolated browser fixtures.
"""
from itertools import product
from pathlib import Path
import os
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from backend import community, evidence, semantic_review, store
from backend.main import app


def audit_records():
    """Check every definition and every available scope, not just the visible rows."""
    catalog = store.load_catalog()
    names = {item['id']: item['name'] for item in catalog}
    document, meta = semantic_review.load_review()
    assert meta['status'] == 'ready' and len(names) == len(catalog) == 150
    graph = community.catalog_links()
    for mid in names:
        review = semantic_review.expanded_word_review(document, mid)
        assert review and review['id'] == mid and review['senses'], mid
        for item in review['evidence_reviews']:
            assert item['context']['source_id'] == item['source_id'], mid
        for link in semantic_review.expanded_relations(document, mid):
            assert mid in (link['source'], link['target'])
            assert link['source'] in names and link['target'] in names
        assert not graph.get(mid) or graph[mid] in names
    snapshot = evidence.summary()['snapshot_id']
    count = empty = examples = 0
    for platform, role, month in product(('all', 'wb', 'tieba'), ('all', 'post', 'floor', 'preview'), ['all', *evidence.MONTHS]):
        filters = dict(platform=platform, role=role, month=month)
        data = evidence.summary(**filters, snapshot_id=snapshot)
        assert data['filters'] == filters and data['snapshot_id'] == snapshot
        rows = data['items']
        assert {row['meme_id']: row['name'] for row in rows} == names
        totals = data['summary']
        n = totals['denominator_records']
        if not n:
            assert totals['sample_status'] == 'no_sample' and totals['literal_records'] is None
            assert all(row['matched_records'] is None for row in rows)
            empty += 1
        else:
            assert 0 <= totals['literal_records'] <= n
            assert sum(row['matched_records'] > 0 for row in rows) == totals['nonzero_definitions']
            assert all(0 <= row['with_context'] <= row['matched_records'] <= n for row in rows)
        count += 1
    for mid in names:
        result = evidence.examples(mid, snapshot_id=snapshot)
        assert result['meme_id'] == mid and result['name'] == names[mid]
        for record in result['examples']:
            assert all(hit['meme_id'] == mid for hit in record['hits'])
            examples += 1
    print(f'Checked {len(names)} definitions, {count} scopes ({empty} empty), {examples} example records', flush=True)

OUT = Path(__file__).resolve().parents[1] / 'artifacts' / 'ui-acceptance'
BASE = 'http://localhost/'


def run(browser):
    client = TestClient(app)
    errors, posts, failures = [], [], set()
    config = dict(configured=False, has_key=False, base_url='https://example.test/v1', model='fixture')
    page = browser.new_page(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce', service_workers='block')
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(10000)
    expect.set_options(timeout=10000)

    def serve(route):
        request = route.request
        url = urlsplit(request.url)
        path = url.path
        if not request.url.startswith(BASE):
            errors.append('Unexpected external request'); return route.abort()
        if path in failures:
            return route.fulfill(status=503, json={'detail': '临时不可用'})
        if request.method == 'POST':
            body = request.post_data_json
            posts.append((path, body))
            if path == '/api/config/test':
                return route.fulfill(json=dict(model='fixture', elapsed_ms=250, summary='测试反馈'))
            if path == '/api/config':
                config.update(configured=True, has_key=True, model=body['model'])
                return route.fulfill(json=config)
            if path == '/api/analyze':
                match = dict(meme_id='m001', term='人机', start=0, end=2, label='uncertain', meaning='演示释义', reason='模拟判断', evidence=[])
                return route.fulfill(json=dict(engine='llm', model='fixture', overall_label='uncertain', summary='模拟结果',
                                               matches=[match], request_id=str(len(posts))))
        if request.method != 'GET':
            errors.append('Unexpected write: ' + path); return route.abort()
        if path == '/api/config':
            return route.fulfill(json=config)
        response = client.get(path + ('?' + url.query if url.query else ''))
        if not response.is_success:
            errors.append(f'{response.status_code}: {path}')
        route.fulfill(body=response.content, status=response.status_code, content_type=response.headers.get('content-type', ''))

    page.route('**/*', serve)
    find = page.locator
    click = lambda selector: find(selector).first.click()
    button = lambda name: page.get_by_role('button', name=name, exact=True)

    def check(name):
        page.evaluate('document.fonts.ready')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), name
        assert not errors, errors
        assert not find('body').get_by_text('NaN', exact=True).count()
        page.screenshot(path=OUT / f'{name}.png', animations='disabled')
        print('OK', name, flush=True)

    def choose(label, index):
        field = page.get_by_role('combobox', name=label, exact=True)
        field.click()
        page.get_by_role('option').nth(index).click()
        expect(field).to_have_attribute('aria-expanded', 'false')

    def close_dialog():
        page.keyboard.press('Escape'); expect(find('[role=dialog]')).to_have_count(0)

    page.goto(BASE + '#unknown')
    expect(find('.meme-card')).to_have_count(12)
    check('catalog')
    page.keyboard.press('/')
    search = page.get_by_label('搜索梗词条')
    expect(search).to_be_focused()
    search.fill('zzzz-not-a-word'); button('清除筛选').click()
    expect(find('.meme-card')).to_have_count(12)
    choose('梗类别', 1); button('重置').click()
    choose('词条排序', 2); button('重置').click()
    expect(find('.meme-card')).to_have_count(12)
    button('下一页').click(); expect(button('第 2 页')).to_have_attribute('aria-current', 'page')
    button('上一页').click(); search.fill('老六')
    expect(find('.meme-card h3').first).to_have_text('老六'); click('.meme-card')
    expect(find('.definition-picker button')).to_have_count(2)
    find('.definition-picker button').last.click()
    expect(find('.definition-picker button').last).to_have_attribute('aria-pressed', 'true')
    expect(find('.drawer [role=tab]')).to_have_count(2)
    expect(find('.sr-summary').first).to_be_visible(); check('homonyms')
    close_dialog(); expect(search).to_have_value('老六')
    button('重置').click(); expect(find('.meme-card')).to_have_count(12)
    click('.meme-card'); click('#word-detail-examples'); expect(find('.drawer .ce-examples h4')).to_be_visible()
    choose('原句平台', 1); expect(find('.drawer .ce-examples h4')).to_be_visible()
    check('drawer-examples'); close_dialog()
    click('.ranking-list button'); expect(find('.drawer')).to_be_visible(); close_dialog()
    click('#catalog-section-annual')
    for platform in ['wb', 'tieba', 'zhihu']:
        click('#annual-platform-' + platform)
        expect(find('.annual-choice')).to_have_count(150)
        expect(find('.annual-panel canvas').first).to_be_visible()
        check('annual-' + platform)
        button('清空选择').click(); expect(find('.annual-panel canvas')).to_have_count(0)
        for i in range(6):
            find('.annual-choice').nth(i).click()
        expect(find('.annual-choice').nth(6)).to_be_disabled()
        find('.annual-filter input').fill('zzzzz'); expect(find('.annual-choice')).to_have_count(0)
        button('清除筛选').click()
        with page.expect_download() as download:
            click('.annual-controls .button')
        assert download.value.suggested_filename.endswith('.json')
        page.get_by_role('tab', name='统计明细').click()
        expect(find('.annual-table tbody tr')).to_have_count(151)
        click('.annual-table tbody button'); expect(find('.drawer .sr-summary').first).to_be_visible()
        page.go_back(); expect(find('.drawer')).to_have_count(0)
        page.go_forward(); expect(find('.drawer')).to_be_visible(); close_dialog()
        check('table-' + platform)
    page.reload(); expect(find('#annual-platform-zhihu')).to_have_attribute('aria-selected', 'true')
    click('#catalog-section-evidence'); expect(find('.ce-table-wrap tbody tr')).to_have_count(150)
    choose('原句记录类型', 1); expect(find('.ce-summary')).to_be_visible()
    choose('原句发表月份', 1); expect(find('.ce-summary')).to_be_visible()
    choose('原句发表月份', 0); expect(find('.ce-summary')).to_be_visible()
    choose('原句记录类型', 0); expect(find('.ce-summary')).to_be_visible()
    check('evidence')
    click('#evidence-view-pairs')
    expect(find('.ce-pair-list')).to_contain_text('含同形重叠')
    expect(find('.ce-pair-list')).not_to_contain_text('同形重叠 1 条')
    click('.ce-pair-list button'); expect(find('#ce-pair-selected .ce-record').first).to_be_visible()
    check('pairs'); button('返回组合列表').click(); click('#evidence-view-records')
    find('.ce-search input').fill(' m001 '); expect(find('.ce-table-wrap tbody tr')).to_have_count(1)
    click('.ce-table-wrap button'); click('.ce-context summary')
    original = find('.ce-record').filter(has=find('details[open]')).first
    sentence = original.locator('.ce-body').text_content(); background = original.locator('pre').text_content()
    original.get_by_text('分析这句话').click()
    expect(find('#analysis-text')).to_have_value(sentence); expect(find('#analysis-context')).to_have_value(background)
    assert not posts and page.url.endswith('#analysis')
    page.go_back(); expect(find('.ce-summary')).to_be_visible()
    page.go_forward(); expect(find('#analysis-text')).to_have_value(sentence)
    find('#analysis-text').fill('人机'); expect(button('识别句子含义')).to_be_disabled()
    find('#analysis-text').press('Control+Enter'); assert not posts
    button('请先配置模型服务').click(); expect(find('.model-settings')).to_be_visible()
    find('.model-settings input[type=url]').fill('bad'); expect(button('保存配置')).to_be_disabled()
    find('.model-settings input[type=url]').fill(config['base_url']); find('input[type=password]').fill('fixture-only')
    button('测试连接').click(); expect(find('.config-test-result')).to_be_visible(); check('settings')
    button('保存配置').click(); expect(page.get_by_text('配置已保存。')).to_be_visible(); close_dialog()
    expect(button('识别句子含义')).to_be_enabled()
    expect(find('.analysis-workbench [role=combobox], .analysis-workbench input, .analysis-workbench details')).to_have_count(0)
    button('识别句子含义').click()
    expect(find('.analysis-results')).to_be_visible(); assert posts[-1] == ('/api/analyze', {'text': '人机'})
    check('result'); click('.match-top button'); expect(find('.drawer')).to_be_visible(); close_dialog()
    expect(find('.analysis-results')).to_be_visible(); button('查看上下文并附加').click()
    find('#analysis-context').fill('练习赛'); find('#analysis-text').press('Control+Enter')
    expect(find('.analysis-results')).to_be_visible()
    assert posts[-1] == ('/api/analyze', {'text': '人机', 'context': '练习赛'})
    assert len(posts) == 4
    button('图谱与研究').click(); expect(find('.community-key strong')).to_contain_text('183 个节点 · 471 条关系')
    check('atlas')
    canvas = find('.community-canvas')
    button('放大').click(); canvas.focus(); page.keyboard.press('ArrowRight')
    bounds = canvas.bounding_box(); scroll = page.evaluate('scrollY')
    page.keyboard.press('Enter'); expect(find('.community-detail')).to_be_visible()
    assert canvas.bounding_box() == bounds and page.evaluate('scrollY') == scroll
    page.keyboard.press('Escape'); expect(find('.community-detail')).to_have_count(0)
    assert canvas.bounding_box() == bounds and page.evaluate('scrollY') == scroll
    button('全景').click()
    click('.community-groups button'); expect(find('.community-members')).to_be_visible()
    click('.community-members button'); expect(find('.community-detail')).to_be_visible()
    button('关闭详情').click(); button('重置').click()
    page.get_by_label('搜索图谱').fill('m001'); button('定位').click(); button('只看邻居').click()
    click('.community-row'); expect(page.get_by_label('关系详情')).to_be_visible(); check('relation')
    button('返回词条').click(); button('查看词条和原句 ↗').click(); expect(find('.drawer')).to_be_visible()
    button('探索词条关系').click(); expect(find('.community-detail')).to_be_visible()
    button('关闭详情').click(); find('.community-canvas').focus(); page.keyboard.press('ArrowRight'); page.keyboard.press('Enter')
    expect(find('.community-detail')).to_be_visible(); page.keyboard.press('Escape')
    button('数据分析').click(); click('#catalog-section-annotations'); expect(find('.ann-summary')).to_be_visible()
    button('前 10').click(); find('.ann-filter button').last.click(); button('记录数').click(); check('annotations')
    button('全部样本').click(); button('组内占比').click()
    for path, api, selector in [('catalog','memes','.meme-card'), ('catalog/annual/wb','annual','.annual-choice'),
                                ('catalog/annual/tieba','evidence/trends','.annual-choice'), ('catalog/annual/zhihu','annual/zhihu','.annual-choice'),
                                ('catalog/evidence','evidence','.ce-summary'), ('annotations','annotations','.ann-summary'), ('atlas','community-graph','.community-canvas')]:
        failures.add('/api/' + api)
        page.goto(BASE + '?' + api + '#' + path)
        expect(find('[role=alert]:visible').first).to_be_visible(); failures.clear()
        button('重试读取' if api == 'evidence' else '重新连接').click(); expect(find(selector).first).to_be_visible()
        print('Retry OK', api, flush=True)
    failures.add('/api/config'); page.goto(BASE + '?config#analysis')
    expect(find('.api-status')).to_be_visible(); find('#analysis-text').fill('人机')
    expect(button('识别句子含义')).to_be_disabled()
    failures.clear(); button('重试').click(); expect(button('识别句子含义')).to_be_enabled()
    page.goto(BASE + '?word#catalog?word=m001'); expect(find('.drawer .sr-summary').first).to_be_visible()
    click('#word-detail-examples'); expect(find('.drawer .ce-examples h4')).to_be_visible()
    page.get_by_role('combobox', name='原句平台').click(); page.keyboard.press('Escape')
    expect(find('.drawer')).to_be_visible(); close_dialog(); expect(find('.meme-card').first).to_be_visible()
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({'width': width, 'height': 844})
        for path, target in [('catalog','.meme-card'), ('catalog?word=m001','.drawer .sr-summary'),
                             ('catalog/annual/wb','.annual-choice'), ('catalog/annual/tieba','.annual-choice'),
                             ('catalog/annual/zhihu','.annual-choice'), ('catalog/evidence','.ce-summary'),
                             ('annotations','.ann-summary'), ('atlas','.community-canvas'), ('analysis','#analysis-text')]:
            page.goto(BASE + '#' + path); expect(find(target).first).to_be_visible()
            check(f"{width}-{path.split('?')[0].replace('/', '-')}{'-drawer' if '?' in path else ''}")
        if width <= 390:
            button('打开导航菜单').click(); button('模型设置').click(); expect(find('.model-settings')).to_be_visible()
            check(f'{width}-settings'); close_dialog()
            button('打开导航菜单').click(); page.keyboard.press('Escape'); expect(button('打开导航菜单')).to_be_focused()
            button('打开导航菜单').click(); button('数据分析').click(); expect(find('.meme-card').first).to_be_visible()
    assert not errors, errors
    page.close(); client.close()


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    audit_records()
    with sync_playwright() as manager:
        browser = manager.chromium.launch(channel=os.getenv('BROWSER_CHANNEL', 'chrome'), headless=True)
        try:
            run(browser)
        finally:
            browser.close()
