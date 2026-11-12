"""Exact API28 regression against production; all browser and DB I/O is synthetic."""
import asyncio
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
from types import SimpleNamespace

import pytest
from scripts import run_tieba_campaign as runner

SPEC = importlib.util.spec_from_file_location('missing_topic_legacy', Path(__file__).with_name('test_tieba_campaign_runner.py'))
legacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(legacy)
isolated = legacy.isolated
MISSING = '您浏览的主题已不存在，去看看其他贴子吧'
MISSING_PAYLOAD = {'error_code': 28, 'error_msg': MISSING}


@pytest.fixture(autouse=True)
def offline_only(tmp_path, monkeypatch):
    connect = sqlite3.connect
    def temporary_connect(database, *args, **kwargs):
        value = str(database)
        if value != ':memory:':
            if value.startswith('file:'):
                assert value.casefold().startswith(tmp_path.resolve().as_uri().casefold() + '/')
            else:
                assert Path(value).resolve().is_relative_to(tmp_path.resolve())
        return connect(database, *args, **kwargs)
    def forbidden(*args, **kwargs):
        raise AssertionError('real_network_or_child_process_forbidden')
    monkeypatch.setattr(sqlite3, 'connect', temporary_connect)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(socket, 'getaddrinfo', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)


def checkpoint():
    return json.loads((runner.FOLDER / 'state.json').read_bytes())


def proofs():
    return list((runner.FOLDER / 'failures').glob('*.json'))


def database_rows(args):
    with sqlite3.connect(args.db) as con:
        return {table: con.execute('SELECT * FROM ' + table + ' ORDER BY 1').fetchall()
                for table in ('records', 'hits', 'existing_state')}


def search_for(*tids):
    payload = deepcopy(legacy.PAYLOADS[0])
    payload['data']['card_list'] = [{'cardStyle': 'thread', 'data': {'tid': tid}} for tid in tids]
    return payload


def good_detail(tid):
    payload = deepcopy(legacy.PAYLOADS[-1])
    payload['thread']['id'] = tid
    payload['first_floor']['tid'] = tid
    return payload


def seed_reserved(args, monkeypatch, *tids):
    args.max_api_requests = 1
    page, _ = legacy.browser(monkeypatch, [search_for(*(tids or (123,)))])
    assert asyncio.run(runner.run(args)) == 0 and page.requests == 1
    assert checkpoint()['plan']['in_flight']['kind'] == 'detail'
    args.max_api_requests = 0


@pytest.mark.parametrize('skip', [False, True])
@pytest.mark.parametrize('code', [28, '28'])
@pytest.mark.parametrize('field', ['error', 'error_msg'])
def test_exact_missing_topic_requires_explicit_detail_context(skip, code, field):
    payload = json.dumps({'error_code': code, field: MISSING})
    with pytest.raises(runner.Stop) as ordinary:
        runner.checked_json(200, payload, protect_failure_skips=skip)
    assert ordinary.value.platform and ordinary.value.reason == 'platform_api_error'
    with pytest.raises(runner.Stop) as detail:
        runner.checked_json(200, payload, protect_failure_skips=skip, detail_response=True)
    assert detail.value.reason == 'source_deleted' and not detail.value.platform
    assert detail.value.api_error_code == '28' and detail.value.api_error_markers == ['not_found']


@pytest.mark.parametrize('skip', [False, True])
@pytest.mark.parametrize('message', ['', '不存在', '主题不存在', 'not_found', 'not found', MISSING + ' ', ' ' + MISSING, MISSING + '其他信息'])
def test_other_code28_messages_remain_platform_gates(skip, message):
    with pytest.raises(runner.Stop) as error:
        runner.checked_json(200, json.dumps({'error_code': 28, 'error_msg': message}), protect_failure_skips=skip, detail_response=True)
    assert error.value.platform and error.value.reason == 'platform_api_error'


@pytest.mark.parametrize('code', [4, 1989002, 999, '028', '28.0', True])
def test_exact_template_does_not_authorize_other_error_codes(code):
    with pytest.raises(runner.Stop) as error:
        runner.checked_json(200, json.dumps({'error_code': code, 'error_msg': MISSING}), detail_response=True)
    assert error.value.platform and error.value.reason == 'platform_api_error'


@pytest.mark.parametrize('skip', [False, True])
@pytest.mark.parametrize('field', ['error', 'error_msg'])
def test_other_top_level_message_cannot_be_ignored(skip, field):
    other = 'error_msg' if field == 'error' else 'error'
    with pytest.raises(runner.Stop) as error:
        runner.checked_json(200, json.dumps({'error_code': 28, field: MISSING, other: '未知错误'}), protect_failure_skips=skip, detail_response=True)
    assert error.value.platform


@pytest.mark.parametrize('skip', [False, True])
@pytest.mark.parametrize('field', ['error', 'error_msg'])
@pytest.mark.parametrize('message', ['权限不足', '请登录', '验证码', 'permission denied', 'captcha', 'token_invalid', 'session expired', 'TBS失效', '访问过于频繁', '参数无效', '系统错误', '稍后重试'])
@pytest.mark.parametrize('missing', [MISSING, '该帖不存在'])
def test_any_top_level_access_clue_wins_in_both_modes(skip, field, message, missing):
    other = 'error_msg' if field == 'error' else 'error'
    with pytest.raises(runner.Stop) as error:
        runner.checked_json(200, json.dumps({'error_code': 28, field: message, other: missing}), protect_failure_skips=skip, detail_response=True)
    assert error.value.platform and error.value.reason != 'source_deleted'


@pytest.mark.parametrize('skip', [False, True])
@pytest.mark.parametrize('status', [401, 403, 429, 302, 404, 500])
def test_http_refusal_wins_over_exact_missing_topic(skip, status):
    with pytest.raises(runner.Stop) as error:
        runner.checked_json(status, json.dumps(MISSING_PAYLOAD), protect_failure_skips=skip, detail_response=True)
    assert error.value.platform and error.value.reason != 'source_deleted'


@pytest.mark.parametrize('skip', [False, True])
def test_post_content_is_not_an_access_message(isolated, monkeypatch, skip):
    isolated.skip_failed_pages = skip
    payloads = deepcopy(legacy.PAYLOADS)
    payloads[-1]['thread']['title'] = MISSING + ' 权限 登录 验证 token TBS 人机'
    page, context = legacy.browser(monkeypatch, payloads)
    assert asyncio.run(runner.run(isolated)) == 0 and page.requests == 3 and context.closed
    assert checkpoint()['plan']['threads']['123']['status'] == 'done' and not proofs()


def proof_fixture(kind='detail'):
    task = {'task_id': 'a' * 16 + '-0000000001', 'kind': kind, 'query_id': 'q0001', 'thread_id': '123', 'page': 1}
    event = {'route': '/c/f/pb/page_pc', 'method': 'POST', 'http_status': 200, 'body_sha256': 'b' * 64,
             'stop_reason': 'source_deleted', 'api_error_code': '28', 'api_error_markers': ['not_found']}
    return task, event, runner.Stop('source_deleted')


@pytest.mark.parametrize('kind', ['detail', 'preview'])
def test_missing_topic_proof_is_bound_to_detail_route_and_reserved_kind(kind):
    task, event, error = proof_fixture(kind)
    proof = runner.failure_proof(error, task, SimpleNamespace(last_event=event), enabled=True)
    assert proof == {'task': runner.failure_task(task), 'route': '/c/f/pb/page_pc', 'http_status': 200,
                     'api_error_code': '28', 'reason': 'source_deleted', 'response_sha256': 'b' * 64}
    runner.validate_failure_proof(proof, task)
    assert runner.failure_proof(error, task, SimpleNamespace(last_event=event), enabled=False) is None


@pytest.mark.parametrize('field,value', [('route', '/c/s/pc/sync'), ('route', '/mo/q/search/multsearch'), ('method', 'GET'),
    ('http_status', 403), ('http_status', True), ('body_sha256', ''), ('body_sha256', 'B' * 64), ('body_sha256', 'b' * 63),
    ('stop_reason', 'platform_api_error'), ('api_error_markers', ['not_found', 'permission']), ('api_error_markers', None)])
def test_failure_proof_rejects_wrong_context_and_unsafe_markers(field, value):
    task, event, error = proof_fixture()
    event[field] = value
    assert runner.failure_proof(error, task, SimpleNamespace(last_event=event), enabled=True) is None


def test_search_cannot_replay_a_missing_topic_proof():
    task, event, error = proof_fixture('search')
    task['thread_id'] = None
    event.update(route='/mo/q/search/multsearch', method='GET')
    assert runner.failure_proof(error, task, SimpleNamespace(last_event=event), enabled=True) is None
    proof = {'task': runner.failure_task(task), 'route': event['route'], 'http_status': 200,
             'api_error_code': '28', 'reason': 'source_deleted', 'response_sha256': 'b' * 64}
    with pytest.raises(ValueError, match='failure_proof_reason_mismatch'):
        runner.validate_failure_proof(proof, task)


@pytest.mark.parametrize('skip', [False, True])
@pytest.mark.parametrize('phase', ['search', 'sync'])
def test_exact_topic_message_from_search_or_sync_is_never_swallowed(isolated, monkeypatch, skip, phase):
    isolated.skip_failed_pages = skip
    payloads = ([deepcopy(legacy.PAYLOADS[0])] if phase == 'sync' else []) + [MISSING_PAYLOAD]
    page, _ = legacy.browser(monkeypatch, payloads)
    assert asyncio.run(runner.run(isolated)) == 2
    envelope = checkpoint()
    assert page.requests == (2 if phase == 'sync' else 1)
    assert envelope['runtime']['platform_stop']['reason'] == 'platform_api_error'
    assert envelope['plan']['in_flight'] is not None and not proofs()
    assert all(item['task']['kind'] == 'search' for item in envelope['plan']['receipts'].values())
    assert database_rows(isolated)['records'] == []


@pytest.mark.parametrize('skip', [False, True])
def test_missing_topic_is_gap_but_next_genuine_detail_ack_and_database_proceed(isolated, monkeypatch, skip):
    isolated.skip_failed_pages = skip
    page, _ = legacy.browser(monkeypatch, [search_for(123, 456), deepcopy(legacy.PAYLOADS[1]), MISSING_PAYLOAD, good_detail(456)])
    assert asyncio.run(runner.run(isolated)) == 0 and page.requests == 4
    envelope = checkpoint()
    plan = envelope['plan']
    missing = plan['threads']['123']
    assert missing['status'] == 'error' and missing['reason'] == 'source_deleted'
    assert missing['read_pages'] == [] and missing['next_page'] == 1 and not missing['visible_end']
    assert plan['threads']['456']['status'] == 'done'
    assert len(plan['receipts']) == 2 and all(row['status'] == 'imported' for row in plan['receipts'].values())
    assert not any(row['task']['thread_id'] == '123' for row in plan['receipts'].values())
    assert len(proofs()) == int(skip)
    if skip:
        proof = json.loads(proofs()[0].read_bytes())
        assert proof['api_error_code'] == '28' and proof['reason'] == 'source_deleted'
        assert not (runner.FOLDER / 'receipts' / proofs()[0].name).exists()
        assert not (runner.FOLDER / 'events' / proofs()[0].name).exists()
    assert envelope['runtime']['platform_stop'] is None and 'unknown_page_failure_streak' not in envelope['runtime']
    assert not runner.progress.completion_summary(plan)['visible_work_done'] and not plan['window_complete']
    with sqlite3.connect(isolated.db) as con:
        assert {row[0] for row in con.execute('SELECT source_id FROM records')} == {'456', '125'}
        assert con.execute('SELECT COUNT(*) FROM hits').fetchone()[0] > 0
        assert con.execute('SELECT payload FROM existing_state').fetchone() == ('unchanged',)


@pytest.mark.parametrize('skip', [False, True])
def test_known_missing_topic_does_not_increment_or_clear_existing_unknown_streak(isolated, monkeypatch, skip):
    seed_reserved(isolated, monkeypatch)
    envelope = checkpoint()
    task = envelope['plan']['in_flight']
    streak = {'sources': ['thread:111', 'thread:222'], 'last_task_id': task['task_id']}
    envelope['runtime']['unknown_page_failure_streak'] = deepcopy(streak)
    runner.atomic_json(runner.FOLDER / 'state.json', envelope)
    old_database = database_rows(isolated)
    isolated.skip_failed_pages = skip
    page, _ = legacy.browser(monkeypatch, [deepcopy(legacy.PAYLOADS[1]), MISSING_PAYLOAD])
    assert asyncio.run(runner.run(isolated)) == 0 and page.requests == 2
    after = checkpoint()
    assert after['runtime']['unknown_page_failure_streak'] == streak
    assert after['plan']['receipts'] == envelope['plan']['receipts'] and database_rows(isolated) == old_database


def test_durable_missing_topic_proof_replays_without_refetch_or_fake_ack(isolated, monkeypatch):
    seed_reserved(isolated, monkeypatch)
    envelope = checkpoint()
    task = envelope['plan']['in_flight']
    streak = {'sources': ['thread:111', 'thread:222'], 'last_task_id': task['task_id']}
    envelope['runtime']['unknown_page_failure_streak'] = deepcopy(streak)
    runner.atomic_json(runner.FOLDER / 'state.json', envelope)
    old_database = database_rows(isolated)
    transition = runner.progress.state_transition
    def crash_after_proof(plan, event):
        if event['type'] == 'task_failed':
            raise KeyboardInterrupt()
        return transition(plan, event)
    isolated.skip_failed_pages = True
    with monkeypatch.context() as patch:
        patch.setattr(runner.progress, 'state_transition', crash_after_proof)
        page, _ = legacy.browser(patch, [deepcopy(legacy.PAYLOADS[1]), MISSING_PAYLOAD])
        assert asyncio.run(runner.run(isolated)) == 0 and page.requests == 2
    assert checkpoint()['plan']['in_flight'] == task
    proof_path = proofs()[0]
    proof_bytes = proof_path.read_bytes()
    isolated.skip_failed_pages = False
    page, _ = legacy.browser(monkeypatch, [])
    assert asyncio.run(runner.run(isolated)) == 0 and page.requests == 0
    after = checkpoint()
    assert proof_path.read_bytes() == proof_bytes and after['plan']['in_flight'] is None
    assert after['plan']['threads']['123']['reason'] == 'source_deleted'
    assert after['plan']['receipts'] == envelope['plan']['receipts']
    assert after['runtime']['unknown_page_failure_streak'] == streak
    assert not (runner.FOLDER / 'receipts' / proof_path.name).exists()
    assert not (runner.FOLDER / 'events' / proof_path.name).exists()
    assert database_rows(isolated) == old_database


def test_three_unknown_sources_still_stop_before_fourth_and_before_resume_browser(isolated, monkeypatch):
    isolated.skip_failed_pages = True
    page, _ = legacy.browser(monkeypatch, [search_for(123, 456, 789, 999), deepcopy(legacy.PAYLOADS[1])] + [{'error_code': 4}] * 3)
    assert asyncio.run(runner.run(isolated)) == 2 and page.requests == 5
    envelope = checkpoint()
    assert envelope['runtime']['platform_stop']['reason'] == 'consecutive_unknown_page_failures'
    assert envelope['runtime']['unknown_page_failure_streak']['sources'] == ['thread:123', 'thread:456', 'thread:789']
    assert len(proofs()) == 3 and envelope['plan']['threads']['999']['status'] == 'pending'
    assert len(envelope['plan']['receipts']) == 1 and envelope['plan']['in_flight'] is None
    page, _ = legacy.browser(monkeypatch, [])
    with pytest.raises(runner.Stop, match='manual_review_required_before_resume'):
        asyncio.run(runner.run(isolated))
    assert page.requests == 0
    isolated.resume_after_manual = True
    assert asyncio.run(runner.run(isolated)) == 2 and page.requests == 0
    assert checkpoint()['runtime']['unknown_page_failure_streak'] == envelope['runtime']['unknown_page_failure_streak']


def test_only_genuine_import_ack_resets_unknown_streak(isolated, monkeypatch):
    isolated.skip_failed_pages = True
    page, _ = legacy.browser(monkeypatch, [search_for(123, 456, 789, 999), deepcopy(legacy.PAYLOADS[1]), {'error_code': 4}, {'error_code': 4}, good_detail(789), {'error_code': 4}])
    assert asyncio.run(runner.run(isolated)) == 0 and page.requests == 6
    envelope = checkpoint()
    assert envelope['runtime']['platform_stop'] is None
    assert envelope['runtime']['unknown_page_failure_streak']['sources'] == ['thread:999']
    assert envelope['plan']['threads']['789']['status'] == 'done'
    assert len(proofs()) == 3 and len(envelope['plan']['receipts']) == 2


@pytest.mark.parametrize('skip', [False, True])
def test_missing_preview_blocks_source_without_changing_original_ack_or_database(isolated, monkeypatch, skip):
    spec = importlib.util.spec_from_file_location('missing_topic_preview_helpers', Path(__file__).with_name('test_tieba_empty_preview.py'))
    preview = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preview)
    preview.seed_preview_pages(isolated, monkeypatch)
    before = checkpoint()
    old_database = database_rows(isolated)
    isolated.skip_failed_pages = skip
    page, _ = legacy.browser(monkeypatch, [deepcopy(legacy.PAYLOADS[1]), MISSING_PAYLOAD])
    assert asyncio.run(runner.run(isolated)) == 0 and page.requests == 2
    after = checkpoint()
    assert after['plan']['source_blocks']['123'] == 'source_deleted'
    assert all(row['status'] == 'error' and row['read_pages'] == [] and not row['visible_end'] for row in after['plan']['previews'].values())
    assert after['plan']['receipts'] == before['plan']['receipts'] and database_rows(isolated) == old_database
    assert len(proofs()) == int(skip)
    if skip:
        assert json.loads(proofs()[0].read_bytes())['task']['kind'] == 'preview'
    assert not runner.progress.completion_summary(after['plan'])['visible_work_done']
