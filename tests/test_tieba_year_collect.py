"""Offline collector regressions using the installed SDK's actual method bodies.

No SDK imports with browser/proxy side effects: load its Pydantic models and AST
of the exact PC API/extractor methods, plus its real timestamp helper. Only
transport, user-agent/logging and user anonymization are stubbed. Synthetic API
payloads are not live-platform evidence.
Run: .venv/Scripts/python.exe -B -m pytest --noconftest -p no:cacheprovider
     tests/test_tieba_year_collect.py -q
"""
from __future__ import annotations

import ast
import asyncio
from copy import deepcopy
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import re
import socket
import subprocess
import sys
from types import ModuleType, SimpleNamespace
from urllib.parse import quote, urlencode

import pytest

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / 'external' / 'MediaCrawler'


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


collector = load_file('_tieba_year_collect_under_test', ROOT / 'scripts/run_tieba_year.py')


def source_class(path, name, methods, namespace):
    """Execute real upstream methods, omitting unused network/import machinery."""
    tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    node.bases = []
    node.keywords = []
    node.body = [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in methods]
    assert {n.name for n in node.body} == set(methods)
    future = ast.ImportFrom(module='__future__', names=[ast.alias(name='annotations')], level=0)
    selected = ast.fix_missing_locations(ast.Module(body=[future, node], type_ignores=[]))
    exec(compile(selected, str(path), 'exec'), namespace)
    return namespace[name]


@pytest.fixture(scope='module')
def native():
    if not (SDK / 'media_platform/tieba/client.py').is_file():
        pytest.skip('Optional installed MediaCrawler SDK is required for native integration regressions')
    models = load_file('_tieba_offline_sdk_models', SDK / 'model/m_baidu_tieba.py')
    fields = load_file('_tieba_offline_sdk_fields', SDK / 'media_platform/tieba/field.py')
    time_utils = load_file('_tieba_offline_sdk_time', SDK / 'tools/time_util.py')
    logger = logging.getLogger('tieba_year_offline_test')
    logger.disabled = True
    namespace = {
        '__name__': '_tieba_offline_sdk_methods',
        're': re, 'hashlib': hashlib, 'quote': quote, 'urlencode': urlencode,
        'const': SimpleNamespace(TIEBA_URL='https://tieba.baidu.com'),
        'utils': SimpleNamespace(logger=logger, get_user_agent=lambda: 'offline-test',
                                 get_time_str_from_unix_time=time_utils.get_time_str_from_unix_time),
        'anonymize_user_id': lambda value: 'SYNTHETIC_AUTHOR_HASH',
        'mask_nickname': lambda value: 'SYNTHETIC_ACCOUNT_NAME',
        'TiebaNote': models.TiebaNote, 'TiebaComment': models.TiebaComment,
        'SearchSortType': fields.SearchSortType, 'SearchNoteType': fields.SearchNoteType,
        'PC_SIGN_SECRET': 'offline-signature-fixture',
    }
    extractor = source_class(SDK / 'media_platform/tieba/help.py', 'TieBaExtractor', {
        '_normalize_text', '_ensure_tieba_suffix', '_tieba_link_from_name',
        '_extract_api_content_text', '_api_user_map', '_api_user_link', '_clean_title',
        'extract_search_note_list_from_api', 'extract_note_detail_from_api',
        'extract_tieba_note_parent_comments_from_api',
    }, namespace)
    base = source_class(SDK / 'media_platform/tieba/client.py', 'BaiduTieBaClient', {
        '__init__', '_sign_pc_params', '_get_pc_tbs', '_get_pc_page_data', 'get_notes_by_keyword',
    }, namespace)
    return SimpleNamespace(Base=base, extractor=extractor(), fields=fields)


def payload():
    return {
        'thread': {'id': 12345, 'title': '人机讨论', 'create_time': 1000000000, 'reply_num': 1},
        'first_floor': {'id': 80001, 'tid': 12345, 'time': 1770000000,
                        'content': [{'text': '主帖正文'}], 'author_id': 99881},
        'post_list': [
            {'id': 80001, 'floor': 1, 'time': 1770000000, 'content': [{'text': '主帖正文'}]},
            {'id': 80002, 'floor': 2, 'time': 1770000060, 'content': [{'text': '回复人机'}],
             'author_id': 99881, 'sub_post_number': 3},
        ],
        'user_list': [{'id': 99881, 'portrait': 'SYNTHETIC_PORTRAIT', 'name_show': 'SYNTHETIC_ACCOUNT_NAME'}],
        'page': {'total_page': 1},
        'anti': {'tbs': 'SYNTHETIC_AUTH_TOKEN'},
    }


def search_payload(ids=(12345,)):
    return {'error_code': 0, 'data': {'card_list': [
        {'cardInfo': 'thread', 'data': {'tid': ident, 'title': '人机', 'time': 1,
                                       'user': {'id': 99881, 'user_name': 'SYNTHETIC_ACCOUNT_NAME'}}}
        for ident in ids
    ]}}


def response(data, status=200):
    return {'status': status, 'text': data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)}


@pytest.fixture
def harness(monkeypatch, tmp_path, native):
    """A fake transport running actual SDK discovery/tbs/page/extractor methods."""
    events = []
    scenario = SimpleNamespace(responses=[], home_status=200, title='百度贴吧', body='公开首页',
                               home_error=None, calls=[], close_error=None)

    def forbidden(*args, **kwargs):
        raise AssertionError('No real network or process allowed in this test')

    monkeypatch.setattr(subprocess, 'Popen', forbidden)

    class Page:
        url = collector.ORIGIN

        async def goto(self, *args, **kwargs):
            events.append('homepage')
            if scenario.home_error:
                raise scenario.home_error
            return SimpleNamespace(status=scenario.home_status)

        async def title(self):
            return scenario.title

        def locator(self, selector):
            return self

        async def inner_text(self, **kwargs):
            return scenario.body

        async def evaluate(self, script, request):
            scenario.calls.append(deepcopy(request))
            events.append('api')
            assert "redirect:'error'" in script
            if not scenario.responses:
                raise AssertionError('Unplanned offline API request')
            item = scenario.responses.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item

    class Context:
        pages = [Page()]

        async def close(self):
            events.append('context.close')
            if scenario.close_error:
                raise scenario.close_error

    context = Context()

    class Chromium:
        async def launch_persistent_context(self, *args, **kwargs):
            events.append('launch')
            return context

    class Manager:
        async def __aenter__(self):
            return SimpleNamespace(chromium=Chromium())

        async def __aexit__(self, *args):
            events.append('playwright.exit')

    module = ModuleType('playwright.async_api')
    module.async_playwright = Manager
    monkeypatch.setitem(sys.modules, 'playwright.async_api', module)
    monkeypatch.setattr(collector, 'ROOT', tmp_path)
    monkeypatch.setattr(collector, 'FOLDER', tmp_path / 'tieba_year')
    monkeypatch.setattr(collector, 'PROFILE', tmp_path / 'browser_profile')
    monkeypatch.setattr(collector, 'native_binding', lambda: (
        native.Base, native.fields.SearchNoteType, native.fields.SearchSortType))

    async def no_sleep(interval):
        events.append(('sleep', interval))

    monkeypatch.setattr(collector.asyncio, 'sleep', no_sleep)

    original_connect = socket.socket.connect
    original_create_connection = socket.create_connection

    def run(**options):
        args = SimpleNamespace(query=['人机'], search_pages=1, thread_pages=1,
                               max_api_requests=10, interval=2.0)
        for key, value in options.items():
            setattr(args, key, value)
        async def execute():
            monkeypatch.setattr(socket.socket, 'connect', forbidden)
            monkeypatch.setattr(socket, 'create_connection', forbidden)
            return await collector.collect(args)

        try:
            code = asyncio.run(execute())
        finally:
            monkeypatch.setattr(socket.socket, 'connect', original_connect)
            monkeypatch.setattr(socket, 'create_connection', original_create_connection)
        states = list((tmp_path / 'tieba_year/runs').glob('*/state.json'))
        assert len(states) == 1
        state = json.loads(states[0].read_text(encoding='utf-8'))
        receipts = [json.loads(p.read_text(encoding='utf-8')) for p in states[0].parent.glob('receipts/*.json')]
        return SimpleNamespace(code=code, state=state, receipts=receipts, folder=states[0].parent)

    return SimpleNamespace(run=run, scenario=scenario, events=events, root=tmp_path)


def test_raw_ids_dates_first_floor_and_account_whitelist(native):
    rows = collector.records_from_page(payload(), SimpleNamespace(_page_extractor=native.extractor))
    assert [(r['kind'], r['source_id']) for r in rows] == [('post', '12345'), ('comment', '80002')]
    assert rows[0]['publication'] == {'value': 1770000000, 'source': 'first_floor.time'}
    assert rows[1]['publication'] == {'value': 1770000060, 'source': 'comment.time'}
    assert rows[1]['context'] == '人机讨论\n主帖正文'
    assert rows[1]['sub_comment_count'] == 3
    encoded = json.dumps(rows)
    for secret in ('SYNTHETIC_AUTHOR_HASH', 'SYNTHETIC_ACCOUNT_NAME', 'SYNTHETIC_PORTRAIT', 'SYNTHETIC_AUTH_TOKEN', '99881'):
        assert secret not in encoded
    assert 'SDK_FORMATTED_TIME_NOT_EVIDENCE' not in encoded


def test_missing_date_never_borrowed_from_search_or_sdk(native):
    data = payload()
    data['first_floor'].pop('time')
    data['thread'].pop('create_time')
    data['post_list'][1].pop('time')
    rows = collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))
    assert all(row['publication']['value'] is None for row in rows)


def test_explicit_thread_create_time_fallback(native):
    data = payload()
    data['first_floor'].pop('time')
    rows = collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))
    assert rows[0]['publication'] == {'value': 1000000000, 'source': 'thread.create_time'}


@pytest.mark.parametrize('ident', ['bad', '0', '１２３', '²'])
def test_reject_invalid_thread_id(native, ident):
    data = payload()
    data['thread']['id'] = ident
    data['first_floor']['tid'] = ident
    with pytest.raises((ValueError, collector.SamplingStop)):
        collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))


@pytest.mark.parametrize('ident', ['bad', '0', '１２３', '²'])
def test_reject_invalid_comment_id(native, ident):
    data = payload()
    data['post_list'][1]['id'] = ident
    with pytest.raises((ValueError, collector.SamplingStop)):
        collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))


@pytest.mark.parametrize('floor', [1, '1'])
def test_first_floor_without_first_floor_id_not_counted_as_comment(native, floor):
    data = payload()
    data['first_floor'].pop('id')
    data['post_list'][0]['floor'] = floor
    rows = collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))
    assert [r['source_id'] for r in rows if r['kind'] == 'comment'] == ['80002']


def test_thread_abstract_not_misattributed_as_first_floor_body(native):
    data = payload()
    data['first_floor'].pop('content')
    data['thread']['origin_thread_info'] = {'abstract': [{'text': 'UNVERIFIED_OTHER_THREAD_ABSTRACT'}]}
    rows = collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))
    assert 'UNVERIFIED_OTHER_THREAD_ABSTRACT' not in json.dumps(rows)


def test_conflicting_first_floor_tid_rejected(native):
    data = payload()
    data['first_floor']['tid'] = 99999
    with pytest.raises((ValueError, collector.SamplingStop)):
        collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))


@pytest.mark.parametrize('status', [401, 403, 429])
def test_http_refusal_stops_without_followup_and_closes_browser(harness, status):
    harness.scenario.responses = [response('SYNTHETIC_ACCOUNT_SECRET', status)]
    result = harness.run(query=['人机', '红温'])
    assert result.code == 2
    assert result.state['stop_reason'] == f'platform_http_{status}'
    assert result.state['api_requests'] == len(harness.scenario.calls) == 1
    assert result.state['responses'][0]['http_status'] == status
    assert len(result.receipts) == 0
    assert (harness.root / 'tieba_year/PLATFORM_STOP.json').is_file()
    assert harness.events.count('context.close') == 1
    assert harness.events.index('context.close') < harness.events.index('playwright.exit')


def test_homepage_captcha_stops_before_api_and_closes_browser(harness):
    harness.scenario.title = '百度安全验证'
    result = harness.run()
    assert result.code == 2
    assert result.state['api_requests'] == 0
    assert not harness.scenario.calls
    assert result.state['stop_reason'] == 'manual_verification_required'
    assert harness.events.count('context.close') == 1
    assert harness.events.index('context.close') < harness.events.index('playwright.exit')


def test_empty_search_is_unknown_not_exhausted(harness):
    harness.scenario.responses = [response(search_payload(()))]
    result = harness.run()
    assert result.code == 0
    assert not result.state['window_complete']
    assert not result.state['searches'][0]['visible_end']
    assert result.state['searches'][0]['status'] == 'no_parsed_candidates_coverage_unknown'
    assert harness.events.count('context.close') == 1


def test_native_sync_and_page_requests_are_budgeted(harness):
    harness.scenario.responses = [response(search_payload()),
                                  response({'data': {'anti': {'tbs': 'SYNTHETIC_AUTH_TOKEN'}}})]
    result = harness.run(max_api_requests=2)
    assert result.code == 0
    assert result.state['status'] == 'paused'
    assert result.state['stop_reason'] == 'request_budget_reached'
    assert result.state['api_requests'] == len(harness.scenario.calls) == 2
    assert [r['route'] for r in result.state['responses']] == ['/mo/q/search/multsearch', '/c/s/pc/sync']
    assert not result.receipts
    assert not (harness.root / 'tieba_year/PLATFORM_STOP.json').exists()
    assert harness.events.count('context.close') == 1


def test_success_receipt_matches_actual_thread_response_and_saves_no_accounts(harness):
    detail = response(payload())
    harness.scenario.responses = [response(search_payload()),
                                  response({'data': {'anti': {'tbs': 'SYNTHETIC_AUTH_TOKEN'}}}), detail]
    result = harness.run()
    assert result.code == 0
    assert result.state['api_requests'] == 3
    assert len(result.receipts) == 1
    receipt = result.receipts[0]
    assert receipt['provenance']['response_sha256'] == hashlib.sha256(detail['text'].encode()).hexdigest()
    assert not receipt['provenance']['second_level_replies_collected']
    assert [r['source_id'] for r in receipt['records']] == ['12345', '80002']
    assert result.state['window_complete'] is False
    assert sum(event == ('sleep', 2.0) for event in harness.events) == 2
    saved = '\n'.join(path.read_text(encoding='utf-8') for path in result.folder.rglob('*.json'))
    for secret in ('SYNTHETIC_AUTH_TOKEN', 'SYNTHETIC_PORTRAIT', 'SYNTHETIC_ACCOUNT_NAME', 'SYNTHETIC_AUTHOR_HASH', '99881'):
        assert secret not in saved


def test_response_thread_id_mismatch_writes_no_receipt(harness):
    data = payload()
    data['thread']['id'] = data['first_floor']['tid'] = 99999
    harness.scenario.responses = [response(search_payload()), response({'data': {'anti': {'tbs': 'token'}}}), response(data)]
    result = harness.run()
    assert result.code == 2
    assert result.state['stop_reason'] == 'response_thread_id_mismatch'
    assert not result.receipts


def test_transport_exception_never_leaks_exception_payload_and_closes(harness, capsys):
    harness.scenario.responses = [RuntimeError('SYNTHETIC_AUTH_TOKEN account=user')]
    result = harness.run()
    assert result.code == 2
    assert result.state['error_type'] == 'RuntimeError'
    assert result.state['api_requests'] == len(harness.scenario.calls) == 1
    assert 'http_status' not in result.state['responses'][0]
    saved = (result.folder / 'state.json').read_text(encoding='utf-8')
    assert 'SYNTHETIC_AUTH_TOKEN' not in saved + capsys.readouterr().out
    assert harness.events.count('context.close') == 1


def test_existing_stop_marker_prevents_browser_and_client_creation(harness, monkeypatch):
    stop = harness.root / 'tieba_year/PLATFORM_STOP.json'
    stop.parent.mkdir(parents=True)
    stop.write_text('{}', encoding='utf-8')
    monkeypatch.setattr(collector, 'native_binding', lambda: pytest.fail('must not bind SDK'))
    with pytest.raises(collector.SamplingStop, match='platform_stop_requires_review'):
        harness.run()
    assert not harness.events


def test_non_success_homepage_must_not_launch_api_requests(harness):
    harness.scenario.home_status = 503
    harness.scenario.responses = [response(search_payload(()))]
    result = harness.run()
    assert result.code == 2
    assert not harness.scenario.calls


def test_cleanup_error_does_not_erase_platform_stop(harness):
    harness.scenario.responses = [response('', 403)]
    harness.scenario.close_error = RuntimeError('SYNTHETIC_CLEANUP_SECRET')
    result = harness.run()
    assert result.code == 2
    assert result.state['status'] == 'stopped_requires_review'
    assert result.state['stop_reason'] == 'platform_http_403'
    assert harness.events.count('context.close') == 1


def test_manual_resume_keeps_stop_audit_and_requires_next_explicit_review(harness):
    stop = harness.root / 'tieba_year/PLATFORM_STOP.json'
    stop.parent.mkdir(parents=True)
    old = b'{"reason":"manual_verification_required","batch":"old"}'
    stop.write_bytes(old)
    harness.scenario.responses = [response(search_payload(()))]
    result = harness.run(resume_after_manual=True)
    assert result.code == 0
    assert result.state['manual_review_requested'] is True
    assert result.state['previous_stop_sha256'] == hashlib.sha256(old).hexdigest()
    assert stop.read_bytes() == old
    with pytest.raises(collector.SamplingStop, match='platform_stop_requires_review'):
        harness.run()
    assert harness.events.count('launch') == 1


@pytest.mark.parametrize('refuse_homepage', [False, True])
def test_manual_resume_never_bypasses_new_refusal(harness, refuse_homepage):
    stop = harness.root / 'tieba_year/PLATFORM_STOP.json'
    stop.parent.mkdir(parents=True)
    old = b'{"reason":"manual_verification_required","batch":"old"}'
    stop.write_bytes(old)
    if refuse_homepage:
        harness.scenario.home_status = 403
    else:
        harness.scenario.responses = [response('SYNTHETIC_AUTH_TOKEN', 403)]
    result = harness.run(resume_after_manual=True)
    assert result.code == 2
    assert result.state['stop_reason'] == 'platform_http_403'
    assert stop.read_bytes() == old
    assert json.loads((result.folder / 'platform-stop.json').read_text(encoding='utf-8'))['batch'] == result.state['batch']
    assert len(harness.scenario.calls) == (0 if refuse_homepage else 1)
    assert harness.events.count('context.close') == 1


@pytest.mark.parametrize('raw,reason', [
    ('<p>请完成安全验证</p>', 'manual_verification_required'),
    ('<html>非JSON正文</html>', 'non_json_api_response'),
    ([], 'unexpected_api_shape'),
    ({'error_code': 110, 'error_msg': '请先登录'}, 'manual_login_required'),
    ({'error_code': 999, 'error_msg': '请求被拒绝'}, 'platform_api_error'),
])
def test_api_refusal_and_unknown_shapes_stop_without_followup(harness, raw, reason):
    harness.scenario.responses = [response(raw)]
    result = harness.run(query=['人机', '红温'], search_pages=2)
    assert result.code == 2
    assert result.state['stop_reason'] == reason
    assert result.state['api_requests'] == len(harness.scenario.calls) == 1
    assert not result.receipts
    assert harness.events.count('context.close') == 1


@pytest.mark.parametrize('ident', ['bad', '0', '１２３'])
def test_invalid_search_candidate_id_never_saved_or_used_for_detail(harness, ident):
    harness.scenario.responses = [response(search_payload((ident,)))]
    result = harness.run()
    assert result.code == 2
    assert result.state['stop_reason'] == 'invalid_native_candidate_id'
    assert result.state['searches'] == []
    assert len(harness.scenario.calls) == 1


def test_budget_preserves_received_receipt_without_sending_next_page(harness):
    data = payload()
    data['page']['total_page'] = 2
    detail = response(data)
    harness.scenario.responses = [response(search_payload()), response({'data': {'anti': {'tbs': 'token'}}}), detail]
    result = harness.run(max_api_requests=3, thread_pages=2)
    assert result.code == 0
    assert result.state['status'] == 'paused'
    assert len(harness.scenario.calls) == 3
    assert len(result.receipts) == 1
    provenance = result.receipts[0]['provenance']
    assert provenance['thread_page'] == provenance['page'] == 1
    assert provenance['request_kind'] == 'api_detail'
    assert provenance['route'] == '/c/f/pb/page_pc'
    assert provenance['response_sha256'] == hashlib.sha256(detail['text'].encode()).hexdigest()


def test_homepage_title_never_persists_account_name(harness):
    harness.scenario.title = 'SYNTHETIC_ACCOUNT_NAME 的贴吧'
    harness.scenario.responses = [response(search_payload(()))]
    result = harness.run()
    assert result.code == 0
    assert 'SYNTHETIC_ACCOUNT_NAME' not in (result.folder / 'state.json').read_text(encoding='utf-8')


def test_title_only_contract_for_importer(native):
    data = payload()
    data['first_floor'].pop('content')
    row = collector.records_from_page(data, SimpleNamespace(_page_extractor=native.extractor))[0]
    assert row['title'] == '人机讨论'
    assert row['text'] == ''
    assert row['body_source'] == 'thread_title_only'
    assert row['body_truncated'] is True


def test_cli_exposes_manual_review_without_loading_application(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['run_tieba_year.py', '--help'])
    with pytest.raises(SystemExit) as exc:
        collector.main()
    assert exc.value.code == 0
    assert '--resume-after-manual' in capsys.readouterr().out


@pytest.mark.parametrize('url,allowed', [
    ('https://tieba.baidu.com', True), ('https://tieba.baidu.com:443/p/123', True),
    ('http://tieba.baidu.com', False), ('https://tieba.baidu.com:8443', False),
    ('https://tieba.baidu.com.evil.example', False), ('https://user@tieba.baidu.com', False),
])
def test_browser_origin_is_exact_https_origin(url, allowed):
    assert collector.tieba_origin(url) is allowed


def test_native_missing_tbs_exception_never_persists_upstream_payload(harness, capsys):
    harness.scenario.responses = [response(search_payload()), response({
        'data': {'anti': {}, 'user': {'account': 'SYNTHETIC_AUTH_TOKEN'}}})]
    result = harness.run()
    assert result.code == 2
    assert result.state['error_type'] == 'Exception'
    assert result.state['api_requests'] == 2
    saved = (result.folder / 'state.json').read_text(encoding='utf-8')
    assert 'SYNTHETIC_AUTH_TOKEN' not in saved + capsys.readouterr().out
    assert not result.receipts
    assert harness.events.count('context.close') == 1


def test_homepage_navigation_failure_closes_persistent_context(harness, capsys):
    harness.scenario.home_error = TimeoutError('SYNTHETIC_AUTH_TOKEN')
    result = harness.run()
    assert result.code == 2
    assert result.state['error_type'] == 'TimeoutError'
    assert result.state['api_requests'] == 0
    assert harness.events.count('context.close') == 1
    assert harness.events.index('context.close') < harness.events.index('playwright.exit')
    assert 'SYNTHETIC_AUTH_TOKEN' not in capsys.readouterr().out


@pytest.mark.parametrize('stamp', ['1770000000', '1770000000000'])
def test_real_sdk_accepts_exact_numeric_epoch_string_conversion(harness, stamp):
    search = search_payload()
    search['data']['card_list'][0]['cardStyle'] = 'thread'
    search['data']['card_list'][0]['data'].update(time=stamp, create_time=stamp)
    detail = payload()
    detail['thread']['create_time'] = stamp
    detail['first_floor']['time'] = stamp
    for row in detail['post_list']:
        row['time'] = stamp
    original = response(detail)
    harness.scenario.responses = [response(search), response({'data': {'anti': {'tbs': 'token'}}}), original]
    result = harness.run()
    assert result.code == 0
    assert len(result.receipts) == 1
    assert [event['numeric_epoch_conversions'] for event in result.state['responses']] == [2, 0, 4]
    assert result.state['responses'][0]['shape']['thread_field_types'][0]['time'] == 'str'
    receipt = result.receipts[0]
    assert [row['publication']['value'] for row in receipt['records']] == [int(stamp), int(stamp)]
    assert receipt['provenance']['response_sha256'] == hashlib.sha256(original['text'].encode()).hexdigest()


def test_epoch_conversion_changes_only_known_timestamp_fields():
    data = {'first_floor': {'time': '1770000000', 'id': '1770000000'},
            'thread': {'create_time': '1770000000000', 'id': '1770000000'},
            'post_list': [{'id': '1770000000', 'time': '1770000000'}],
            'user_list': [{'id': '1770000000', 'time': '1770000000'}],
            'data': {'card_list': [{'cardStyle': 'other', 'data': {'time': '1770000000'}}]}}
    assert collector.coerce_native_epochs(data) == 3
    assert data['first_floor'] == {'time': 1770000000, 'id': '1770000000'}
    assert data['thread'] == {'create_time': 1770000000000, 'id': '1770000000'}
    assert data['post_list'][0] == {'id': '1770000000', 'time': 1770000000}
    assert data['user_list'][0]['time'] == '1770000000'
    assert data['data']['card_list'][0]['data']['time'] == '1770000000'


@pytest.mark.parametrize('stamp', ['1770000000.0', '2026-02-02', ' 1770000000', '１７７０００００００', None])
def test_epoch_conversion_never_guesses_unsupported_dates(stamp):
    data = {'first_floor': {'time': stamp}}
    assert collector.coerce_native_epochs(data) == 0
    assert data['first_floor']['time'] == stamp


def test_error_trace_contains_only_safe_frame_identifiers(harness, capsys):
    harness.scenario.responses = [response(search_payload()), response({
        'data': {'anti': {'tbs': 'SYNTHETIC_LOCAL_SECRET'}}}),
        RuntimeError('SYNTHETIC_PRIVATE_MESSAGE')]
    result = harness.run()
    assert result.code == 2
    trace = result.state['error_trace']
    assert trace and any(frame['function'] == '_get_pc_page_data' for frame in trace)
    for frame in trace:
        assert set(frame) == {'file', 'function', 'line'}
        assert Path(frame['file']).name == frame['file']
        assert isinstance(frame['function'], str)
        assert isinstance(frame['line'], int) and frame['line'] > 0
    saved = (result.folder / 'state.json').read_text(encoding='utf-8') + capsys.readouterr().out
    for secret in ('SYNTHETIC_PRIVATE_MESSAGE', 'SYNTHETIC_LOCAL_SECRET', str(ROOT)):
        assert secret not in saved


def test_post_discussing_verification_is_not_a_platform_challenge(harness):
    data = payload()
    data['first_floor']['content'] = [{'text': '这里讨论访问过于频繁和请完成安全验证这些提示'}]
    harness.scenario.responses = [response(search_payload()), response({'data': {'anti': {'tbs': 'token'}}}), response(data)]
    result = harness.run()
    assert result.code == 0
    assert len(result.receipts) == 1
    assert '访问过于频繁' in result.receipts[0]['records'][0]['text']


@pytest.mark.parametrize('field', ['error_msg', 'error'])
def test_top_level_verification_error_still_stops(harness, field):
    harness.scenario.responses = [response({'no': 0, field: '请完成安全验证'})]
    result = harness.run()
    assert result.code == 2
    assert result.state['stop_reason'] == 'manual_verification_required'
    assert len(harness.scenario.calls) == 1
