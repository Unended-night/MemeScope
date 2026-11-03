"""Strictly offline transport safety regressions: synthetic jobs and responses only."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest

from backend import crawler, store, window_sampling as windows
from backend.collector_safety import (LEGACY_NETWORK_MESSAGE, LEGACY_REMOTE_DISCONNECT,
                                      PLATFORM_RISK_EVIDENCE, verified_transport_exception)
from backend.mediacrawler_guard import Guard, RiskStopped, TransportInterrupted


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(crawler, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(crawler, 'ACTIVE', {})
    monkeypatch.setattr(windows, 'WINDOWS', tmp_path / 'windows')
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.sqlite3')
    monkeypatch.setattr(store, 'load_catalog', lambda: [
        {'id': 'm001', 'name': 'synthetic', 'aliases': ['synthetic'], 'provenance': {'row': 1}}
    ])
    monkeypatch.setattr(crawler, 'status', lambda: {'ready': True})
    monkeypatch.setattr(crawler.subprocess, 'Popen', lambda *a, **k: pytest.fail('must not launch collection'))
    store.init_db()
    return tmp_path


def campaign_job(jid='b' * 32, state=None, typed=False):
    state = state or windows.create('2020-01-01', '2020-01-02', 1)
    state['jobs'].append(jid)
    state.update(status='transport_interrupted' if typed else 'risk_stopped', inflight={'index': 0, 'page': 1})
    state['queries'][0]['status'] = 'request_unconfirmed'
    windows.save(state)
    stamp = (datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat()
    job = {'id': jid, 'campaign_id': state['id'], 'collection_mode': 'window', 'platform': 'wb',
           'purpose': 'crawl', 'status': state['status'], 'created_at': stamp, 'finished_at': stamp,
           'message': '传输中断，未收到HTTP响应。' if typed else LEGACY_NETWORK_MESSAGE}
    guard = {'status': job['status'], 'purpose': 'window', 'message': job['message'], 'requests': 2}
    if typed:
        guard['transport_error'] = {'version': 1, 'kind': 'transport_interrupted',
            'error_class': 'httpx.RemoteProtocolError', 'http_response_received': False,
            'job_id': jid, 'campaign_id': state['id'], 'request_number': 2}
    job['guard'] = guard
    crawler._save(job)
    folder = crawler._folder(jid)
    (folder / 'guard-state.json').write_text(json.dumps(guard), encoding='utf-8')
    (folder / 'crawler.log').write_text('httpx.RemoteProtocolError: ' + LEGACY_REMOTE_DISCONNECT + '\n', encoding='utf-8')
    return state, job


def login_job():
    crawler._save({'id': 'a' * 32, 'platform': 'wb', 'purpose': 'login', 'status': 'login_ready',
                   'created_at': (datetime.now(timezone.utc) - timedelta(seconds=300)).isoformat()})


@pytest.mark.parametrize('typed', [False, True])
def test_explicit_review_preserves_original_evidence_and_allows_preflight(isolated, typed):
    state, job = campaign_job(typed=typed)
    login_job()
    folder = crawler._folder(job['id'])
    before = {name: (folder / name).read_bytes() for name in ('job.json', 'guard-state.json', 'crawler.log')}
    with pytest.raises(ValueError, match='暂停'):
        crawler._preflight('wb', 'crawl', True)
    response = crawler.review_window_transport(state['id'], risk_acknowledged=True)
    reviewed = windows.load(state['id'])
    assert reviewed['status'] == 'ready' and reviewed['inflight'] is None
    assert reviewed['queries'][0]['next_page'] == 1 and reviewed['queries'][0]['pages_scanned'] == 0
    assert response['review']['job_id'] == job['id'] and response['review']['campaign_id'] == state['id']
    assert response['review']['prior_request_outcome'] == 'unconfirmed_no_response'
    assert set(before) == {'job.json', 'guard-state.json', 'crawler.log'}
    assert all((folder / name).read_bytes() == value for name, value in before.items())
    assert crawler._reviewed_transport(job)
    crawler._preflight('wb', 'crawl', True)
    with pytest.raises(ValueError):
        crawler.review_window_transport(state['id'], True)


@pytest.mark.parametrize('bad', ['generic', '403', '429', 'HTTP 302', 'captcha', 'challenge', 'login_required', 'redirect', 'different_exception'])
def test_legacy_review_requires_exact_unambiguous_sanitized_evidence(isolated, bad):
    state, job = campaign_job()
    path = crawler._folder(job['id']) / 'crawler.log'
    text = path.read_text(encoding='utf-8')
    if bad == 'generic':
        text = 'network failed\n'
    elif bad == 'different_exception':
        text += 'httpx.HTTPStatusError: failure\n'
    else:
        text += bad + '\n'
    path.write_text(text, encoding='utf-8')
    with pytest.raises(ValueError, match='证据'):
        crawler.review_window_transport(state['id'], True)
    assert not windows.load(state['id']).get('transport_reviews')


def test_legacy_normal_httpx_redirect_handler_frames_are_not_redirect_evidence(isolated):
    state, job = campaign_job()
    path = crawler._folder(job['id']) / 'crawler.log'
    path.write_text(
        'Traceback (most recent call last):\n'
        '  File "synthetic_httpx_client.py", line 1665, in _send_handling_redirects\n'
        '    response = await self._send_handling_redirects(request, follow_redirects=False)\n'
        '  File "synthetic_guard.py", line 85, in request\n'
        '    response = await http.request(method, url, follow_redirects=False)\n'
        'httpx.RemoteProtocolError: ' + LEGACY_REMOTE_DISCONNECT + '\n', encoding='utf-8')
    assert crawler._transport_evidence(job) == 'httpx.RemoteProtocolError'
    assert crawler.review_window_transport(state['id'], True)['review']['job_id'] == job['id']


@pytest.mark.parametrize('line', [
    '2026-10-25 16:33:04.429 | INFO | API request started',
    '2026-10-25 16:33:04,403 | INFO | API request started',
    '  File "synthetic_httpx_client.py", line 403, in _send_handling_redirects',
    '  File "synthetic_httpx_client.py", line 429, in request',
    'requests=429 posts=403',
])
def test_log_numeric_counters_are_not_http_risk(isolated, line):
    assert not PLATFORM_RISK_EVIDENCE.search(line)
    state, job = campaign_job()
    path = crawler._folder(job['id']) / 'crawler.log'
    path.write_text(line + '\nhttpx.RemoteProtocolError: ' + LEGACY_REMOTE_DISCONNECT + '\n', encoding='utf-8')
    assert crawler._transport_evidence(job) == 'httpx.RemoteProtocolError'
    assert crawler.review_window_transport(state['id'], True)['review']['job_id'] == job['id']


@pytest.mark.parametrize('line', [
    '403', '429', '2026-10-25 16:33:04.123 | ERROR | 429',
    'HTTP403', 'HTTP/1.1 429 Too Many Requests', 'HTTP 302', 'HTTP 503',
    'status_code=403', 'response: 429', 'response_status=401', 'returned 429',
    '403 Forbidden', '429 Too Many Requests', '平台返回HTTP 403，已停止。',
    '验证码', 'challenge required', 'login_required', 'redirected',
])
@pytest.mark.parametrize('typed', [False, True])
def test_contextual_status_and_verification_logs_remain_unreviewable(isolated, line, typed):
    assert PLATFORM_RISK_EVIDENCE.search(line)
    state, job = campaign_job(typed=typed)
    path = crawler._folder(job['id']) / 'crawler.log'
    path.write_text('httpx.RemoteProtocolError: ' + LEGACY_REMOTE_DISCONNECT + '\n' + line + '\n', encoding='utf-8')
    assert crawler._transport_evidence(job) is None
    with pytest.raises(ValueError, match='证据'):
        crawler.review_window_transport(state['id'], True)


@pytest.mark.parametrize('text', ['403', 'server returned 429', 'synthetic .429', 'cookie=hidden challenge HTTP403'])
def test_native_exception_and_causes_keep_conservative_status_rejection(text):
    assert verified_transport_exception(httpx.ConnectError(text)) is None
    error = httpx.RemoteProtocolError(LEGACY_REMOTE_DISCONNECT)
    error.__cause__ = RuntimeError(text)
    assert verified_transport_exception(error) is None


@pytest.mark.parametrize('condition', ['no_ack', 'active', 'unfinished', 'not_latest', 'wrong_owner', 'other_risk'])
def test_review_requires_finished_owned_latest_job_and_no_other_risk(isolated, condition):
    state, job = campaign_job()
    if condition == 'active':
        crawler.ACTIVE['f' * 32] = {'job': {'status': 'transport_interrupted'}}
    elif condition == 'unfinished':
        job.pop('finished_at')
        crawler._save(job)
    elif condition == 'not_latest':
        state['jobs'].append('f' * 32)
        windows.save(state)
    elif condition == 'wrong_owner':
        job['campaign_id'] = 'f' * 32
        crawler._save(job)
    elif condition == 'other_risk':
        crawler._save({'id': 'f' * 32, 'platform': 'wb', 'purpose': 'crawl', 'status': 'risk_stopped',
                       'created_at': job['created_at'], 'message': 'HTTP429'})
    with pytest.raises(ValueError):
        crawler.review_window_transport(state['id'], condition != 'no_ack')
    assert not windows.load(state['id']).get('transport_reviews')


def test_future_failure_blocks_and_same_page_never_receives_second_authorization(isolated):
    state, first = campaign_job(typed=True)
    login_job()
    crawler.review_window_transport(state['id'], True)
    state, second = campaign_job('c' * 32, windows.load(state['id']), typed=True)
    # Fresh failure is not waived by the previous job's review.
    with pytest.raises(ValueError, match='暂停'):
        crawler._preflight('wb', 'crawl', True)
    with pytest.raises(ValueError, match='再次失败'):
        crawler.review_window_transport(state['id'], True)
    assert len(windows.load(state['id'])['transport_reviews']) == 1
    assert crawler._reviewed_transport(first) and not crawler._reviewed_transport(second)


@pytest.mark.parametrize('field,value', [('http_response_received', True), ('campaign_id', 'f' * 32),
                                       ('job_id', 'f' * 32), ('error_class', 'httpx.HTTPStatusError'), ('request_number', 13)])
def test_typed_evidence_metadata_cannot_be_rebound_or_misclassified(isolated, field, value):
    state, job = campaign_job(typed=True)
    job['guard']['transport_error'][field] = value
    crawler._save(job)
    (crawler._folder(job['id']) / 'guard-state.json').write_text(json.dumps(job['guard']), encoding='utf-8')
    with pytest.raises(ValueError, match='证据'):
        crawler.review_window_transport(state['id'], True)


@pytest.mark.parametrize('failure,expected', [
    (httpx.RemoteProtocolError(LEGACY_REMOTE_DISCONNECT), TransportInterrupted),
    (httpx.ReadTimeout('synthetic timeout'), TransportInterrupted),
    (httpx.RemoteProtocolError('illegal status line'), RiskStopped),
    (httpx.ConnectError('HTTP 403 challenge'), RiskStopped),
    (RuntimeError('network failed'), RiskStopped),
])
def test_guard_typed_transport_failure_no_retry_or_raw_metadata(tmp_path, failure, expected):
    calls = []
    class Transport:
        def __init__(self, **kwargs):
            assert kwargs == {'proxy': None}
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def request(self, method, url, **kwargs):
            assert kwargs['follow_redirects'] is False
            calls.append(url)
            raise failure
    guard = Guard(tmp_path / ('b' * 32), 'window', campaign_id='c' * 32)
    with pytest.raises(expected):
        asyncio.run(guard.request(SimpleNamespace(timeout=60), Transport, 'GET', 'https://m.weibo.cn/api/container/getIndex'))
    assert len(calls) == 1
    saved = json.loads((guard.folder / 'guard-state.json').read_text(encoding='utf-8'))
    assert saved['status'] == ('transport_interrupted' if expected is TransportInterrupted else 'risk_stopped')
    assert 'synthetic timeout' not in str(saved)
    assert saved['requests'] == 1
    if expected is TransportInterrupted:
        assert saved['transport_error']['http_response_received'] is False
        assert saved['transport_error']['campaign_id'] == 'c' * 32
        assert saved['transport_error']['job_id'] == 'b' * 32


@pytest.mark.parametrize('code,data', [(403, {}), (429, {}), (302, {}), (200, {'ok': 0}), (200, {'ok': 1, 'data': None})])
def test_real_response_failures_remain_platform_risk(tmp_path, code, data):
    class Transport:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def request(self, method, url, **kwargs):
            return httpx.Response(code, request=httpx.Request(method, url), json=data)
    guard = Guard(tmp_path, 'crawl')
    with pytest.raises(RiskStopped):
        asyncio.run(guard.request(SimpleNamespace(timeout=60), Transport, 'GET', 'https://m.weibo.cn/api/config'))
    assert json.loads((tmp_path / 'guard-state.json').read_text(encoding='utf-8'))['status'] == 'risk_stopped'
