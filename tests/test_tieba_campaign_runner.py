"""Offline campaign integration: synthetic browser, catalog, receipts and database."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest
from scripts import run_tieba_campaign as runner


@pytest.mark.parametrize('status', [401, 403, 429])
def test_refusal_never_parses_body(status):
    with pytest.raises(runner.Stop) as caught:
        runner.checked_json(status, '{"data":{}}')
    assert caught.value.platform


def test_post_discussing_verification_is_ordinary_content():
    payload = {'error_code': 0, 'thread': {'title': '请完成安全验证'}, 'post_list': [{'content': '访问过于频繁'}]}
    assert runner.checked_json(200, json.dumps(payload)) == payload


def test_top_level_challenge_stops():
    with pytest.raises(runner.Stop) as caught:
        runner.checked_json(200, '{"error_msg":"请完成安全验证"}')
    assert caught.value.platform


def test_empty_root_is_not_successfully_parsed_detail():
    rows = runner.api.records_from_detail({'thread': {'id': '123'}, 'page': {'total_page': 1}})
    result = runner.detail_outcome({'page': {'total_page': 1}}, rows, 1)
    assert result['parsed_count'] == 0 and not result['empty_confirmed']


def test_unknown_card_is_not_confirmed_empty():
    parsed = runner.api.parse_search({'data': {'has_more': 0, 'card_list': [{'cardStyle': 'new_shape'}]}})
    assert not runner.search_outcome(parsed, 1)['empty_confirmed']


def test_repeated_detail_fingerprint_excludes_page_and_clock():
    rows = [{'kind': 'post', 'source_id': '123', 'title': '人机'}, {'kind': 'comment', 'source_id': '234', 'text': '人机'}]
    one = runner.detail_outcome({'page': {'current_page': 1, 'total_page': 3}}, rows, 1)
    two = runner.detail_outcome({'page': {'current_page': '2', 'total_page': '3'}}, rows, 2)
    assert one['fingerprint'] == two['fingerprint']


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    catalog = [{'id': f'm{i:03d}', 'name': '人机', 'aliases': ['人机']} for i in range(1, 151)]
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data/catalog.json').write_text(json.dumps(catalog), encoding='utf-8')
    db = tmp_path / 'data/test.sqlite3'
    with sqlite3.connect(db) as con:
        con.executescript('''CREATE TABLE records (
            id TEXT PRIMARY KEY,platform TEXT,kind TEXT,source_id TEXT,post_id TEXT,parent_id TEXT,
            text TEXT,context TEXT,url TEXT,published_at TEXT,collected_at TEXT,
            likes INTEGER,comments INTEGER,shares INTEGER,views INTEGER,data_mode TEXT,
            query TEXT,batch TEXT,metadata TEXT);
            CREATE TABLE hits (record_id TEXT,meme_id TEXT,term TEXT,start INTEGER,end INTEGER,
            PRIMARY KEY(record_id,meme_id,start,end));
            CREATE TABLE existing_state (payload TEXT); INSERT INTO existing_state VALUES ('unchanged');''')
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'FOLDER', tmp_path / 'campaign')
    monkeypatch.setattr(runner, 'PROFILE', tmp_path / 'fake-profile')
    runner.FOLDER.mkdir()
    args = SimpleNamespace(db=db, status=False, resume_after_manual=False, interval=0, max_api_requests=0)
    return args


class FakePage:
    url = runner.ORIGIN
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.requests = 0
    async def goto(self, *args, **kwargs):
        return SimpleNamespace(status=200)
    async def title(self):
        return '贴吧'
    def locator(self, value):
        return self
    async def inner_text(self, **kwargs):
        return '正常首页'
    async def evaluate(self, script, args):
        self.requests += 1
        if not self.payloads:
            raise AssertionError('unexpected_extra_network_request')
        return {'status': 200, 'text': json.dumps(self.payloads.pop(0))}


class FakeBrowser:
    def __init__(self, page):
        self.chromium = self
        self.pages = [page]
        self.closed = False
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        pass
    async def launch_persistent_context(self, *args, **kwargs):
        return self
    async def close(self):
        self.closed = True


def browser(monkeypatch, payloads):
    page = FakePage(payloads)
    context = FakeBrowser(page)
    monkeypatch.setitem(sys.modules, 'playwright.async_api', SimpleNamespace(async_playwright=lambda: context))
    return page, context


PAYLOADS = [
    {'no': 0, 'data': {'card_list': [{'cardStyle': 'thread', 'data': {'tid': 123}}], 'current_page': 1, 'has_more': 0}},
    {'error_code': 0, 'data': {'anti': {'tbs': 'SECRET_TBS_MUST_NOT_PERSIST'}}},
    {'error_code': 0, 'page': {'total_page': 1, 'current_page': 1},
     'thread': {'id': 123, 'title': '人机', 'reply_num': 1},
     'first_floor': {'tid': 123, 'id': 124, 'time': 1770000000, 'content': [{'type': 0, 'text': '人机'}]},
     'post_list': [{'id': 124, 'floor': '1', 'time': 1770000000, 'content': '人机'},
                   {'id': 125, 'floor': 2, 'time': 1770000100, 'content': '像人机'}],
     'user_list': [{'user_id': 'PRIVATE_AUTHOR_ID', 'name': 'PRIVATE_AUTHOR_NAME'}]},
]


def test_complete_visible_plan_imports_real_shaped_content_and_no_secrets(isolated, monkeypatch):
    page, context = browser(monkeypatch, deepcopy(PAYLOADS))
    assert asyncio.run(runner.run(isolated)) == 0
    result = json.loads((runner.FOLDER / 'summary.json').read_text(encoding='utf-8'))
    assert result['visible_work_done'] and not result['window_complete']
    assert len(result['memes']) == 150 and result['query_count'] == 1
    assert result['database']['real_tieba_by_kind'] == {'post': 1, 'comment': 1}
    assert page.requests == 3 and context.closed
    for path in runner.FOLDER.rglob('*'):
        if path.is_file():
            body = path.read_text(encoding='utf-8')
            assert 'SECRET_TBS_MUST_NOT_PERSIST' not in body
            assert 'PRIVATE_AUTHOR_ID' not in body and 'PRIVATE_AUTHOR_NAME' not in body
    with sqlite3.connect(isolated.db) as con:
        assert con.execute('SELECT payload FROM existing_state').fetchone() == ('unchanged',)
        assert con.execute('SELECT COUNT(DISTINCT meme_id) FROM hits').fetchone()[0] == 150


def test_preview_import_does_not_change_primary_page_evidence(isolated, monkeypatch):
    payloads = deepcopy(PAYLOADS)
    primary = runner.api.records_from_detail(payloads[2])
    expected = runner.detail_outcome(payloads[2], primary, 1)
    payloads[2]['post_list'][1]['sub_post_list'] = {'pid': 125, 'sub_post_list': [
        {'id': 126, 'time': 1770000110, 'content': '子回复人机',
         'author': {'id': 'PRIVATE_CHILD', 'name': 'PRIVATE_CHILD_NAME'}},
        {'id': 127, 'time': 1792944000, 'content': '窗外人机'},
    ]}
    page, context = browser(monkeypatch, payloads)
    assert asyncio.run(runner.run(isolated)) == 0
    saved = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    detail = next(row for row in saved['plan']['receipts'].values() if row['task']['kind'] == 'detail')
    receipt = json.loads((runner.FOLDER / detail['receipt']['path']).read_text(encoding='utf-8'))
    assert detail['outcome'] == expected and receipt['page_outcome'] == expected
    assert receipt['collection_scope'] == {'embedded_previews_checked': True, 'nested_replies_complete': False}
    assert page.requests == 3 and context.closed
    assert 'PRIVATE_CHILD' not in json.dumps(receipt)
    with sqlite3.connect(isolated.db) as con:
        assert {row[0] for row in con.execute('SELECT source_id FROM records')} == {'123', '125', '126'}
        row = con.execute("SELECT parent_id,post_id,text,context,metadata FROM records WHERE source_id='126'").fetchone()
    assert row[:3] == ('125', '123', '子回复人机') and '像人机' in row[3]
    assert json.loads(row[4])['reply_collection_scope'] == 'preview_only'


@pytest.mark.parametrize('message,markers', [
    ('未分类错误', []),
    ('PRIVATE_ACCOUNT_99881 PRIVATE_TOKEN TBS过期，参数无效，请稍后重试',
     ['expired', 'invalid', 'tbs', 'parameter', 'retry_later']),
])
def test_unknown_code_four_preserves_pending_task_and_blocks_automatic_resume(isolated, monkeypatch, message, markers):
    payloads = deepcopy(PAYLOADS[:2]) + [{'error_code': '4', 'error_msg': message}]
    page, context = browser(monkeypatch, payloads)
    assert asyncio.run(runner.run(isolated)) == 2
    path = runner.FOLDER / 'state.json'
    before = path.read_bytes()
    state = json.loads(before)
    assert state['runtime']['status'] == 'stopped_requires_manual'
    assert state['runtime']['platform_stop']['reason'] == 'platform_api_error'
    assert state['plan']['in_flight']['thread_id'] == '123'
    audit_text = (runner.FOLDER / 'responses.jsonl').read_text(encoding='utf-8')
    event = json.loads(audit_text.splitlines()[-1])
    assert event['api_error_code'] == '4' and event['api_error_markers'] == markers
    assert 'PRIVATE_' not in audit_text and '99881' not in audit_text
    assert page.requests == 3 and context.closed
    browser(monkeypatch, [])
    with pytest.raises(runner.Stop, match='manual_review_required_before_resume'):
        asyncio.run(runner.run(isolated))
    assert path.read_bytes() == before


def test_commit_before_checkpoint_replays_without_network_or_duplicates(isolated, monkeypatch):
    original = runner.import_receipts
    failed = False
    def committed_then_crash(paths, **kwargs):
        nonlocal failed
        report = original(paths, **kwargs)
        if report['inserted_records'] and not failed:
            failed = True
            raise RuntimeError('DO_NOT_PERSIST_EXCEPTION_MESSAGE')
        return report
    monkeypatch.setattr(runner, 'import_receipts', committed_then_crash)
    browser(monkeypatch, deepcopy(PAYLOADS))
    assert asyncio.run(runner.run(isolated)) == 2
    page, context = browser(monkeypatch, [])
    assert asyncio.run(runner.run(isolated)) == 0
    assert page.requests == 0 and context.closed
    with sqlite3.connect(isolated.db) as con:
        assert con.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 2
    state = (runner.FOLDER / 'state.json').read_text(encoding='utf-8')
    assert 'DO_NOT_PERSIST_EXCEPTION_MESSAGE' not in state


def test_receipt_before_sidecar_crash_recovers_without_refetch(isolated, monkeypatch):
    original = runner.atomic_json
    failed = False
    def crash_on_first_event(path, value):
        nonlocal failed
        if Path(path).parent.name == 'events' and not failed:
            failed = True
            raise RuntimeError('simulated_crash')
        return original(path, value)
    monkeypatch.setattr(runner, 'atomic_json', crash_on_first_event)
    first, _ = browser(monkeypatch, deepcopy(PAYLOADS))
    assert asyncio.run(runner.run(isolated)) == 2
    assert first.requests == 1
    receipt = next((runner.FOLDER / 'receipts').glob('*.json'))
    original_bytes = receipt.read_bytes()
    resumed, _ = browser(monkeypatch, deepcopy(PAYLOADS[1:]))
    assert asyncio.run(runner.run(isolated)) == 0
    assert resumed.requests == 2 and receipt.read_bytes() == original_bytes


def recovery_fixture(kind):
    task = {'kind': kind, 'keyword': '人机', 'page': 1,
            'thread_id': '123' if kind == 'detail' else None}
    if kind == 'detail':
        records = runner.api.records_from_detail(deepcopy(PAYLOADS[2]))
        navigation = []
        pagination = runner.page_evidence(PAYLOADS[2]['page'])
        outcome = runner.detail_outcome(PAYLOADS[2], records, 1)
        route = '/c/f/pb/page_pc'
    else:
        parsed = runner.api.parse_search(deepcopy(PAYLOADS[0]))
        records, navigation = [], parsed['navigation']
        pagination = runner.page_evidence(parsed['pagination'])
        outcome = runner.search_outcome(parsed, 1)
        route = '/mo/q/search/multsearch'
    receipt = {'schema': 'memescope.tieba.receipt.v1', 'platform': 'tieba',
               'batch': runner.CAMPAIGN, 'query': '人机', 'records': records,
               'navigation': navigation, 'pagination': pagination, 'page_outcome': outcome,
               'provenance': {'request_kind': 'api_' + kind, 'route': route, 'page': 1}}
    return task, receipt


@pytest.mark.parametrize('kind', ['search', 'detail'])
def test_recovery_accepts_existing_v1_receipt_without_new_metadata(kind):
    task, receipt = recovery_fixture(kind)
    before = deepcopy(receipt)
    assert runner.receipt_task_outcome(receipt, task) == receipt['page_outcome']
    assert receipt == before


@pytest.mark.parametrize('path,value', [
    (('schema',), 'wrong-schema'), (('platform',), 'weibo'),
    (('batch',), 'another-batch'), (('query',), 'another-query'),
    (('provenance', 'page'), True), (('provenance', 'page'), 2),
    (('provenance', 'request_kind'), 'api_search'),
    (('provenance', 'route'), '/mo/q/search/multsearch'),
    (('pagination', 'current_page'), 2),
    (('records', 0, 'thread_id'), '456'), (('records', 1, 'thread_id'), '456'),
    (('records', 0, 'source_id'), '456'), (('records',), []),
    (('navigation',), [{'tid': '456'}]),
])
def test_recovery_rejects_receipt_from_wrong_request(path, value):
    task, receipt = recovery_fixture('detail')
    target = receipt
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        runner.receipt_task_outcome(receipt, task)


def test_search_recovery_cannot_import_a_detail_body():
    task, receipt = recovery_fixture('search')
    receipt['records'] = recovery_fixture('detail')[1]['records']
    with pytest.raises(ValueError, match='search_receipt_contains_body_records'):
        runner.receipt_task_outcome(receipt, task)


@pytest.mark.parametrize('wrong_part', ['thread', 'request_kind', 'actual_page'])
def test_wrong_orphan_detail_stops_before_browser_or_import(isolated, monkeypatch, wrong_part):
    original = runner.atomic_json
    def crash_on_detail_sidecar(path, value):
        if Path(path).parent.name == 'events' and not value['outcome']['thread_ids']:
            raise RuntimeError('simulated_detail_sidecar_crash')
        return original(path, value)
    monkeypatch.setattr(runner, 'atomic_json', crash_on_detail_sidecar)
    first, _ = browser(monkeypatch, deepcopy(PAYLOADS))
    assert asyncio.run(runner.run(isolated)) == 2 and first.requests == 3
    before = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    task = before['plan']['in_flight']
    assert task['kind'] == 'detail'
    path = runner.FOLDER / 'receipts' / (task['task_id'] + '.json')
    receipt = json.loads(path.read_text(encoding='utf-8'))
    if wrong_part == 'thread':
        receipt['records'][0]['thread_id'] = '456'
    elif wrong_part == 'request_kind':
        receipt['provenance']['request_kind'] = 'api_search'
    else:
        receipt['pagination']['current_page'] = 2
    path.write_text(json.dumps(receipt), encoding='utf-8')
    monkeypatch.setattr(runner, 'atomic_json', original)
    second, context = browser(monkeypatch, [])
    assert asyncio.run(runner.run(isolated)) == 2
    after = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    assert after['runtime']['status'] == 'paused_local_error'
    assert after['plan']['in_flight'] == task
    assert after['plan']['threads']['123']['read_pages'] == []
    assert second.requests == 0 and not context.closed
    assert not (runner.FOLDER / 'events' / (task['task_id'] + '.json')).exists()
    with sqlite3.connect(isolated.db) as con:
        assert con.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 0


@pytest.mark.parametrize('wrong_part', ['outcome', 'event_type', 'task_id'])
def test_sidecar_cannot_replace_receipt_evidence_or_task(isolated, monkeypatch, wrong_part):
    original = runner.import_receipts
    def fail_import(*args, **kwargs):
        raise RuntimeError('simulated_pre_import_crash')
    monkeypatch.setattr(runner, 'import_receipts', fail_import)
    browser(monkeypatch, deepcopy(PAYLOADS))
    assert asyncio.run(runner.run(isolated)) == 2
    before = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    task = before['plan']['in_flight']
    path = runner.FOLDER / 'events' / (task['task_id'] + '.json')
    event = json.loads(path.read_text(encoding='utf-8'))
    if wrong_part == 'outcome':
        event['outcome']['parsed_count'] += 1
    elif wrong_part == 'event_type':
        event['type'] = 'resume'
    else:
        event['task_id'] = 'another-task'
    path.write_text(json.dumps(event), encoding='utf-8')
    monkeypatch.setattr(runner, 'import_receipts', original)
    page, context = browser(monkeypatch, [])
    assert asyncio.run(runner.run(isolated)) == 2
    after = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    assert after['runtime']['status'] == 'paused_local_error'
    assert after['plan']['in_flight'] == task
    assert after['plan']['queries'][task['query_id']]['search']['read_pages'] == []
    assert page.requests == 0 and not context.closed
    with sqlite3.connect(isolated.db) as con:
        assert con.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 0


def test_budget_pause_never_marks_plan_complete(isolated, monkeypatch):
    isolated.max_api_requests = 1
    page, _ = browser(monkeypatch, deepcopy(PAYLOADS))
    assert asyncio.run(runner.run(isolated)) == 0
    state = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    assert state['runtime']['status'] == 'paused'
    assert state['runtime']['reason'] == 'batch_request_budget'
    assert state['plan']['in_flight']['kind'] == 'detail'
    assert not runner.progress.completion_summary(state['plan'])['visible_work_done']
    assert page.requests == 1


def test_explicit_deleted_source_is_not_a_global_login_refusal():
    with pytest.raises(runner.Stop) as caught:
        runner.checked_json(200, json.dumps({'error_code': 4, 'error_msg': '该贴已被删除'}))
    assert caught.value.reason == 'source_deleted'
    assert not caught.value.platform and caught.value.api_error_code == '4'
    with pytest.raises(runner.Stop) as login:
        runner.checked_json(200, json.dumps({'error_code': 4, 'error_msg': '请登录后查看，该贴已被删除'}))
    assert login.value.platform and login.value.reason == 'manual_login_required'


def test_unverified_detail_has_more_is_not_end_evidence():
    outcome = runner.detail_outcome({'page': {'has_more': 0}}, [{'kind': 'post', 'source_id': '123', 'title': '人机'}], 1)
    assert outcome['has_more'] is None


def test_deleted_thread_does_not_block_other_accessible_threads(isolated, monkeypatch):
    payloads = deepcopy(PAYLOADS)
    payloads[0]['data']['card_list'].append({'cardStyle': 'thread', 'data': {'tid': 456}})
    payloads[2]['thread']['id'] = 456
    payloads[2]['first_floor']['tid'] = 456
    payloads.insert(2, {'error_code': 4, 'error_msg': '该贴已被删除'})
    page, _ = browser(monkeypatch, payloads)
    assert asyncio.run(runner.run(isolated)) == 0
    saved = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    assert saved['runtime']['status'] == 'requires_coverage_review'
    assert saved['runtime']['platform_stop'] is None
    assert saved['plan']['threads']['123']['reason'] == 'source_deleted'
    assert saved['plan']['threads']['456']['visible_end']
    assert not runner.progress.completion_summary(saved['plan'])['visible_work_done']
    assert page.requests == 4


@pytest.mark.parametrize('wrapped', [False, True])
def test_preview_shape_is_observation_without_content_or_account_values(wrapped):
    entries = [{'id': 126, 'time': 1770000100, 'content': [{'type': 0, 'text': 'PRIVATE_BODY'}],
                'author': {'id': 'PRIVATE_AUTHOR', 'name': 'PRIVATE_NAME'}}]
    value = {'pid': 125, 'sub_post_list': entries, 'token': 'PRIVATE_TOKEN'} if wrapped else entries
    shape = runner.preview_shapes([{'id': 125, 'sub_post_list': value}])
    assert shape['observed_entries'] == shape['entries_with_epoch_shaped_time'] == 1
    child = shape['samples'][0]['entries'][0]
    assert child['id'] == '126' and child['time'] == 1770000100 and child['type0_text_present']
    assert 'PRIVATE_' not in json.dumps(shape)


def test_preview_shape_rejects_non_native_id_and_non_epoch_time():
    shape = runner.preview_shapes([{'id': True, 'sub_post_list': [
        {'id': False, 'time': 'PRIVATE_TIME', 'content': None},
        {'id': 126.5, 'time': 1770000100.0, 'content': []}]}])
    assert shape['entries_with_epoch_shaped_time'] == 0
    assert shape['samples'][0]['parent_pid'] is None
    assert all(entry['id'] is None and entry['time'] is None for entry in shape['samples'][0]['entries'])
    assert 'PRIVATE_TIME' not in json.dumps(shape)


def test_cooperative_pause_acknowledges_page_and_old_marker_does_not_block_resume(isolated, monkeypatch):
    real_import = runner.import_receipts
    def import_then_request(*args, **kwargs):
        report = real_import(*args, **kwargs)
        assert runner.request_pause(runner.FOLDER)['requested']
        return report
    monkeypatch.setattr(runner, 'import_receipts', import_then_request)
    first, context = browser(monkeypatch, deepcopy(PAYLOADS))
    assert asyncio.run(runner.run(isolated)) == 0
    saved = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    assert saved['runtime']['reason'] == 'operator_checkpoint_pause'
    assert saved['plan']['in_flight'] is None
    assert saved['runtime']['runs'][-1]['reason'] == 'operator_checkpoint_pause'
    assert first.requests == 1 and context.closed
    monkeypatch.setattr(runner, 'import_receipts', real_import)
    second, context = browser(monkeypatch, deepcopy(PAYLOADS[1:]))
    assert asyncio.run(runner.run(isolated)) == 0
    saved = json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))
    assert second.requests == 2 and context.closed
    assert saved['runtime']['status'] == 'visible_scope_finished'
    assert 'reason' not in saved['runtime']
    assert not runner.request_pause(runner.FOLDER)['requested']
