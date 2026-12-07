"""Offline public-rule, import, durable-page and campaign-control regression tests."""
import asyncio
import hashlib
import json
import sqlite3
from types import SimpleNamespace

import pytest

from backend import store
from scripts import own_text_policy as policy, kuaishou_year as year
from scripts import kuaishou_browser as browser, run_kuaishou_campaign as runner
from scripts import xhs_year


@pytest.fixture
def catalog():
    return [dict(id='m001', name='牛马', aliases=['牛马']),
            dict(id='m002', name='草台班子', aliases=['草台班子']),
            dict(id='m003', name='唐', aliases=['唐', '唐完了']),
            dict(id='m004', name='菊花', aliases=['菊花']),
            dict(id='m005', name='给', aliases=['给']),
            dict(id='m006', name='人机', aliases=['人机'])]


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / 'corpus.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', path)
    store.init_db()
    return path


@pytest.mark.parametrize('text', [
    '#牛马', '#牛马[话题]#', '＃牛马', '标题 #牛马 #人机',
    '#今天做牛马 的日子#', '@牛马(Oabcdefghi) 的精彩视频',
    'https://example.org/牛马', '编辑：牛马', '给我建议',
    '小孙悟空排队，唐僧没看到', '唐人街真热闹', '菊花➕枸杞泡茶',
])
def test_nonbody_and_known_ordinary_uses_do_not_qualify(catalog, text):
    assert policy.body_hits(text, catalog) == []


def test_tags_cannot_hide_or_create_body_matches_and_offsets_stay_original(catalog):
    text = '#草台班子[话题]# 我是牛马。@人机 #人机'
    hits = policy.body_hits(text, catalog)
    assert [(h['meme_id'], h['term']) for h in hits] == [('m001', '牛马')]
    assert text[hits[0]['start']:hits[0]['end']] == '牛马'
    assert hits[0]['start'] == 13
    assert len(policy.masked_body(text)) == len(text)
    assert policy.body_hits('给！', catalog)[0]['term'] == '给'
    assert policy.body_hits('太唐了', catalog)[0]['term'] == '唐'


def raw(i=1, **changes):
    return dict(photo_id=str(i), desc='打工牛马真累 #草台班子',
                public_timestamp=1761408000000, source_keyword='草台班子',
                collection_method=year.METHOD, response_sha256='a' * 64, **changes)


def content(*rows):
    return b''.join((json.dumps(r, ensure_ascii=False) + '\n').encode() for r in rows)


def test_any_catalog_body_match_qualifies_without_original_query(catalog):
    row = raw()
    result, reason = year.prepare(row, catalog, source_file='fixture.jsonl', source_line=1, line=content(row))
    assert reason is None
    rec, hits = result
    assert [h['term'] for h in hits] == ['牛马']
    assert rec['query'] == '草台班子'
    assert json.loads(rec['metadata'])['own_text_policy'] == policy.VERSION
    assert rec['source_id'] == 'video:1'


@pytest.mark.parametrize(('stamp', 'accepted'), [
    (1761407999999, False), (1761408000000, True),
    (1792943999999, True), (1792944000000, False), (True, False), (None, False),
])
def test_timestamp_uses_original_shanghai_year(catalog, stamp, accepted):
    row = raw()
    row['public_timestamp'] = stamp
    result, _ = year.prepare(row, catalog, source_file='fixture.jsonl', source_line=1, line=content(row))
    assert (result is not None) is accepted


def test_replay_dedup_new_rule_and_cap_beyond_100(catalog, db):
    rows = [raw(i) for i in range(105)]
    first = year.import_content(content(*rows), source_file='fixture.jsonl', catalog=catalog, db_path=db, target=103)
    assert first['database_qualified_records'] == 103
    assert first['inserted'] == 103
    assert first['target_cap_not_inserted'] == 2
    again = year.import_content(content(*rows), source_file='fixture.jsonl', catalog=catalog, db_path=db, target=103)
    assert again['database_qualified_records'] == 103
    assert again.get('inserted', 0) == 0
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT count(*) FROM hits WHERE term='草台班子'").fetchone()[0] == 0


def test_invalid_batch_cannot_partly_import_and_target_cannot_expand(catalog, db):
    with pytest.raises(ValueError):
        year.import_content(content(raw()) + b'not json\n', source_file='fixture.jsonl', catalog=catalog, db_path=db)
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT count(*) FROM records').fetchone()[0] == 0
    with pytest.raises(ValueError, match='cap'):
        year.import_content(b'', source_file='fixture.jsonl', catalog=catalog, db_path=db, target=100001)


def insert(con, platform, ident, text):
    rec = store.normalize(dict(source_id=ident, title=text, published_at='2026-04-01T00:00:00+00:00'), platform)
    cols = list(rec)
    con.execute(f"INSERT INTO records ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", list(rec.values()))
    con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (rec['id'], 'm001', '牛马', 1, 3))
    return rec


def test_cleanup_deletes_only_rejected_posts_and_rebuilds_body_hits(catalog, db):
    with sqlite3.connect(db) as con:
        a = insert(con, 'ks', 'video:one', '#牛马')
        b = insert(con, 'xhs', 'tea', '菊花➕枸杞泡茶')
        c = insert(con, 'ks', 'video:two', '我真牛马 #草台班子')
        d = insert(con, 'zhihu', 'answer:one', '#牛马')
    with sqlite3.connect(db) as con:
        plan = policy.cleanup_plan(con, catalog, explicitly_remove=[b['id']])
        result = policy.apply_cleanup(con, plan)
        assert result['ks_deleted'] == result['xhs_deleted'] == 1
        assert {r[0] for r in con.execute('SELECT id FROM records')} == {c['id'], d['id']}
        assert policy.was_excluded(con, 'ks', a['source_id'])
        assert policy.was_excluded(con, 'xhs', b['source_id'])
        assert con.execute('SELECT text FROM records WHERE id=?', (c['id'],)).fetchone()[0] == c['text']
        assert {r[0] for r in con.execute('SELECT term FROM hits WHERE record_id=?', (c['id'],))} == {'牛马'}
        assert con.execute('SELECT count(*) FROM hits WHERE record_id IN (?,?)', (a['id'], b['id'])).fetchone()[0] == 0


def test_cleanup_rolls_back_on_source_drift(catalog, db):
    with sqlite3.connect(db) as con:
        a = insert(con, 'ks', 'video:a', '#牛马')
        b = insert(con, 'xhs', 'b', '#牛马')
    with sqlite3.connect(db) as con:
        plan = policy.cleanup_plan(con, catalog)
        con.execute('UPDATE records SET text=? WHERE id=?', ('changed', b['id']))
        con.commit()
        with pytest.raises(ValueError, match='source_changed'):
            policy.apply_cleanup(con, plan)
        assert con.execute('SELECT count(*) FROM records WHERE id=?', (a['id'],)).fetchone()[0] == 1


def test_xhs_receipt_replay_cannot_reintroduce_tags_or_explicit_rejections(catalog, db):
    def receipt(ident, text):
        result, reason = xhs_year.prepare_note(dict(note_id=ident, type='normal', title=text, desc='', time=1761408000000),
            '牛马', catalog, batch='fixture', collected_at='2026-12-06T00:00:00+00:00', response_sha256='a' * 64)
        assert reason is None
        return result
    tag = receipt('a' * 24, '#牛马[话题]#')
    assert xhs_year.import_receipt(tag, db_path=db, catalog=catalog) == 'excluded_by_own_body_policy'
    good = receipt('b' * 24, '牛马很累')
    assert xhs_year.import_receipt(good, db_path=db, catalog=catalog) == 'inserted'
    with sqlite3.connect(db) as con:
        plan = policy.cleanup_plan(con, catalog, explicitly_remove=[con.execute("SELECT id FROM records WHERE platform='xhs'").fetchone()[0]])
        policy.apply_cleanup(con, plan)
    assert xhs_year.import_receipt(good, db_path=db, catalog=catalog) == 'excluded_by_own_body_policy'


def test_response_projection_is_private_and_unknown_or_refusal_stops():
    payload = dict(result=1, feeds=[dict(photo=dict(id='abc', caption='牛马', timestamp=1761408000000,
        user_id='secret'), author=dict(name='secret'))], pcursor='2', searchSessionId='secret')
    rows, diagnostic = browser.project_response(payload, '牛马', 'a' * 64)
    assert 'secret' not in json.dumps([rows, diagnostic])
    assert diagnostic['response_cursor'] == browser.cursor_key('2')
    for invalid in (dict(result=2), dict(result=1, feeds={}), dict(result=1, feeds=[{}]), dict(result=True)):
        with pytest.raises(browser.Stop):
            browser.project_response(invalid, '牛马', 'a' * 64)


def test_business_failure_preserves_numeric_diagnosis_without_private_payload():
    payload = dict(result=405, message='private-user-details', passToken='private-token')
    with pytest.raises(browser.Stop, match='unknown_business_error_requires_diagnosis') as caught:
        browser.project_response(payload, '牛马', 'a' * 64)
    assert caught.value.diagnostic == {'api_result': 405, 'failure_category': 'unclassified_business_error'}
    assert 'private' not in json.dumps(caught.value.diagnostic)


@pytest.mark.parametrize('result', [405, 2])
def test_explicit_operation_denial_is_identified_by_message_not_number(result):
    message = '对方不允许该操作'
    payload = dict(result=result, error_msg=message, passToken='private-token', user=dict(name='private-user'))
    with pytest.raises(browser.Stop, match='platform_operation_denied') as caught:
        browser.project_response(payload, '牛马', 'a' * 64)
    assert caught.value.diagnostic == dict(api_result=result, failure_category='operation_denied',
        website_error_message=message, error_message_sha256=hashlib.sha256(message.encode()).hexdigest())
    assert 'private' not in json.dumps(caught.value.diagnostic)


def test_unknown_error_message_is_not_stored_as_user_data_or_mislabeled_refusal():
    message = 'private-user private-token'
    with pytest.raises(browser.Stop, match='unknown_business_error_requires_diagnosis') as caught:
        browser.project_response(dict(result=405, error_msg=message), '牛马', 'a' * 64)
    assert caught.value.diagnostic['failure_category'] == 'unclassified_business_error'
    assert caught.value.diagnostic['error_message_sha256'] == hashlib.sha256(message.encode()).hexdigest()
    assert 'private' not in json.dumps(caught.value.diagnostic)


def test_campaign_persists_failure_diagnosis_without_retry():
    manifest = dict(plan=['牛马'], interval_seconds=0, max_pages_per_query=500, record_target=100000)
    state = dict(query_index=0, page_index=0, previous_cursor=None, database_qualified_records=733)
    calls = []
    async def refuse(*args):
        calls.append(args)
        browser.project_response(dict(result=405), '牛马', 'a' * 64)
    def unexpected_save(*args):
        pytest.fail('failed search cannot create a durable success page')
    asyncio.run(runner.collect_campaign(manifest, state, fetch=refuse, save=unexpected_save, checkpoint=lambda s: None))
    assert len(calls) == 1
    assert state['status'] == 'stopped_access_or_diagnosis'
    assert state['stop_diagnostic'] == {'api_result': 405, 'failure_category': 'unclassified_business_error'}
    assert state['database_qualified_records'] == 733


def test_request_observer_only_accepts_website_keyword_and_sanitized_cursor():
    request = SimpleNamespace(url='https://www.kuaishou.com/rest/v/search/feed?signature=private',
                              post_data_json=dict(keyword='牛马', pcursor='2', searchSessionId='private'))
    assert browser.request_info(request, '牛马') == dict(request_cursor=browser.cursor_key('2'), endpoint_path='/rest/v/search/feed')
    assert browser.request_info(request, '红温') is None
    request.post_data_json['pcursor'] = 'opaque-website-cursor'
    assert browser.request_info(request, '牛马')['request_cursor'] == browser.cursor_key('opaque-website-cursor')
    request.post_data_json['pcursor'] = ['invalid']
    with pytest.raises(browser.Stop):
        browser.request_info(request, '牛马')


def test_campaign_plan_uses_all_original_aliases_once(catalog):
    plan = runner.build_plan(catalog)
    assert {p.casefold() for p in plan} == {a.casefold() for row in catalog for a in row['aliases']}
    assert len(plan) == len(set(plan))


def test_stopped_campaign_only_resumes_after_verified_local_scroll_fix():
    access = dict(status='stopped_access_or_diagnosis', stop_reason='search_http_429')
    assert not runner.prepare_resume(access, resume=True)
    assert access['stop_reason'] == 'search_http_429'
    unknown = dict(status='stopped_access_or_diagnosis', stop_reason='response_parse_or_transport_requires_diagnosis')
    assert not runner.prepare_resume(unknown, resume=True)
    assert not runner.prepare_resume(unknown, resume=True)
    scroll = dict(status='stopped_access_or_diagnosis', stop_reason='verified_local_ui_scroll_fix')
    assert runner.prepare_resume(scroll, resume=True)
    assert scroll['repaired_stop_reason'] == 'verified_local_ui_scroll_fix'
    assert not runner.prepare_resume(dict(status='target_reached'), resume=True)
    reloaded = dict(status='stopped_access_or_diagnosis', stop_reason='verified_local_ui_scroll_fix',
                    browser_ui_position_invalidated_by_normal_reload=True)
    assert not runner.prepare_resume(reloaded, resume=True)
    assert reloaded['status'] == 'stopped_access_or_diagnosis'


def test_campaign_stops_exactly_at_cap_not_pilot_100_and_never_retries_refusal():
    manifest = dict(plan=['牛马'], interval_seconds=0, max_pages_per_query=500, record_target=100000)
    state = dict(query_index=0, page_index=0, previous_cursor=None, database_qualified_records=99999)
    calls = []
    async def fetch(query, page, cursor):
        calls.append((query, page, cursor))
        return [], dict(request_cursor='', response_cursor='next', query_exhausted=False, identity_sha256='a')
    def save(s, q, rows, diag):
        return diag, dict(database_qualified_records=100000)
    asyncio.run(runner.collect_campaign(manifest, state, fetch=fetch, save=save, checkpoint=lambda s: None))
    assert state['status'] == 'target_reached'
    assert len(calls) == 1
    state = dict(query_index=0, page_index=0, previous_cursor=None, database_qualified_records=101)
    async def refuse(*args):
        calls.append('refused')
        raise browser.Stop('search_http_429')
    asyncio.run(runner.collect_campaign(manifest, state, fetch=refuse, save=save, checkpoint=lambda s: None))
    assert state['status'] == 'stopped_access_or_diagnosis'
    assert state['stop_reason'] == 'search_http_429'
    assert calls.count('refused') == 1


def test_legacy_pilot_first_receipt_revalidates_locally_without_recollection(catalog, db, tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'ROOT', tmp_path)
    job = tmp_path / 'data/crawler/kuaishou-browser-100-fixture'
    job.mkdir(parents=True)
    source = job / 'search-q000-p000.jsonl'
    row = raw()
    row['collection_method'] = year.PILOT_METHOD
    data = content(row)
    source.write_bytes(data)
    (job / 'manifest.json').write_text(json.dumps(dict(plan=['草台班子'], catalog_sha256=xhs_year.ORIGINAL_CATALOG_SHA256)))
    receipt = dict(job=job.relative_to(tmp_path).as_posix(), catalog_sha256=xhs_year.ORIGINAL_CATALOG_SHA256,
        window=xhs_year.WINDOW, query='草台班子', http_status=200, api_result=1,
        endpoint_path='/rest/v/search/feed', own_caption_rows=1, response_sha256='a' * 64,
        source_projection_sha256=hashlib.sha256(data).hexdigest())
    (job / 'page-q000-p000.json').write_text(json.dumps(receipt))
    result = year.reconcile_pilot(job, catalog)
    assert result['database_qualified_records'] == result['inserted'] == 1
    assert result['new_platform_requests'] == 0
    assert year.reconcile_pilot(job, catalog).get('inserted', 0) == 0


def test_resume_recovers_durable_page_and_refuses_orphan(catalog, db, tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    job = tmp_path / 'job'
    job.mkdir()
    rows = [raw()]
    diagnostic = dict(http_status=200, api_result=1, endpoint_path='/rest/v/search/feed',
        own_caption_rows=1, response_sha256='a' * 64, request_cursor='1', query_exhausted=False)
    diagnostic['response_cursor'] = 'opaque-next'
    runner.save_page(job, dict(query_index=0, page_index=0), '草台班子', rows, diagnostic)
    state = dict(query_index=0, page_index=0)
    manifest = dict(plan=['草台班子'], max_pages_per_query=500)
    runner.reconcile_saved(job, manifest, state, catalog)
    assert (state['query_index'], state['page_index'], state['previous_cursor']) == (0, 1, 'opaque-next')
    with sqlite3.connect(db) as con:
        assert year.qualified_count(con) == 1
    (job / 'search-q000-p001.jsonl').write_bytes(b'')
    with pytest.raises(browser.Stop, match='orphan'):
        runner.reconcile_saved(job, manifest, state, catalog)


class FakeContext:
    """Only website-generated fake responses; no HTTP client exists in this fixture."""
    def __init__(self, cursor='1', status=200, payload=None):
        self.cursor, self.status, self.payload = cursor, status, payload
        self.listener = self.route_handler = None
        self.actions, self.requests = [], []

    async def cookies(self):
        return [dict(name='passToken', value='fixture-not-exported')]

    async def route(self, glob, handler):
        self.route_handler = handler

    async def unroute(self, glob, handler):
        assert self.route_handler == handler
        self.route_handler = None

    def on(self, event, handler):
        self.listener = handler

    def remove_listener(self, event, handler):
        assert self.listener == handler
        self.listener = None

    async def website_request(self):
        request = SimpleNamespace(url='https://www.kuaishou.com/rest/v/search/feed',
            post_data_json=dict(keyword='牛马', pcursor=self.cursor), resource_type='fetch')
        owner = self
        class Handle:
            async def abort(self):
                owner.requests.append('aborted')
            async def continue_(self):
                owner.requests.append('website')
                async def body():
                    return json.dumps(owner.payload if owner.payload is not None else dict(result=1, pcursor='3', feeds=[dict(photo=dict(id='one', caption='牛马', timestamp=1761408000000))])).encode()
                owner.listener(SimpleNamespace(request=request, url=request.url, status=owner.status, body=body))
        handle = Handle()
        handle.request = request
        await self.route_handler(handle)


class FakePage:
    def __init__(self, context):
        self.context = context
        self.frames = []
        self.main_frame = self
        self.mouse = self
        self.text_lookup = False

    def get_by_text(self, *args, **kwargs):
        return SimpleNamespace(count=self.no_matches)

    async def no_matches(self):
        return 0

    def get_by_placeholder(self, *args):
        return self

    async def count(self):
        return 1

    def nth(self, index):
        return self

    async def is_visible(self):
        return True

    async def fill(self, text):
        self.context.actions.append(('fill', text))

    async def press(self, key):
        self.context.actions.append(('press', key))
        await self.context.website_request()

    async def evaluate(self, expression):
        return dict(width=800, height=600)

    async def move(self, x, y):
        self.context.actions.append(('move', x, y))

    async def wheel(self, x, y):
        self.context.actions.append(('wheel', x, y))
        await self.context.website_request()


def test_browser_search_uses_normal_input_and_wheel_without_request_replay():
    context = FakeContext()
    page = FakePage(context)
    rows, diagnostic = asyncio.run(browser.search(context, page, '牛马'))
    assert context.actions == [('fill', '牛马'), ('press', 'Enter')]
    assert context.requests == ['website']
    assert rows[0]['collection_method'] == year.METHOD
    context = FakeContext(cursor='opaque-next')
    rows, diagnostic = asyncio.run(browser.search(context, FakePage(context), '牛马', advance=True, previous_cursor=browser.cursor_key('opaque-next')))
    assert context.actions == [('move', 440.00000000000006, 300.0), ('wheel', 0, 1800)]
    assert diagnostic['request_cursor'] == browser.cursor_key('opaque-next')
    assert context.requests == ['website']


def test_browser_blocks_nonsequential_page_before_network_and_never_retries_429():
    context = FakeContext(cursor='3')
    with pytest.raises(browser.Stop, match='not_advancing'):
        asyncio.run(browser.search(context, FakePage(context), '牛马', advance=True, previous_cursor='1'))
    assert context.requests == ['aborted']
    context = FakeContext(status=429)
    with pytest.raises(browser.Stop, match='http_429'):
        asyncio.run(browser.search(context, FakePage(context), '牛马'))
    assert context.requests == ['website']
    assert context.listener is context.route_handler is None


def test_browser_carries_actual_denial_diagnosis_to_checkpoint_without_retry():
    payload = dict(result=405, error_msg='对方不允许该操作')
    context = FakeContext(cursor='', payload=payload)
    state = dict(query_index=0, page_index=0, previous_cursor=None, database_qualified_records=733)
    manifest = dict(plan=['牛马'], interval_seconds=0, max_pages_per_query=500, record_target=100000)
    async def fetch(query, page, cursor):
        return await browser.search(context, FakePage(context), query)
    def no_save(*args):
        pytest.fail('denied response is not a successful data page')
    asyncio.run(runner.collect_campaign(manifest, state, fetch=fetch, save=no_save, checkpoint=lambda s: None))
    assert state['stop_reason'] == 'platform_operation_denied'
    assert state['stop_diagnostic']['website_error_message'] == payload['error_msg']
    assert state['stop_diagnostic']['http_status'] == 200
    assert state['stop_diagnostic']['endpoint_path'] == '/rest/v/search/feed'
    assert state['stop_diagnostic']['request_cursor'] == ''
    assert len(state['stop_diagnostic']['response_sha256']) == 64
    assert state['database_qualified_records'] == 733
    assert context.requests == ['website']
    assert context.listener is context.route_handler is None


def test_durable_projection_pair_rejects_tampering(catalog, tmp_path):
    state = dict(query_index=0, page_index=0)
    rows = [raw()]
    diagnostic = dict(http_status=200, api_result=1, endpoint_path='/rest/v/search/feed',
        own_caption_rows=1, response_sha256='a' * 64, request_cursor='1', query_exhausted=False)
    source, data, receipt = runner.save_page(tmp_path, state, '草台班子', rows, diagnostic)
    assert year.verify_projection(source, receipt, query='草台班子') == data
    with pytest.raises(browser.Stop, match='overwrite'):
        runner.save_page(tmp_path, state, '草台班子', rows, diagnostic)
    source.write_bytes(data.replace('牛马'.encode(), '人机'.encode()))
    with pytest.raises(ValueError, match='provenance'):
        year.verify_projection(source, receipt, query='草台班子')
