"""Offline owned CDP pre-API startup recovery tests; no browser/platform access."""
from copy import deepcopy
import asyncio
from types import SimpleNamespace
import httpx
from fastapi.testclient import TestClient
from datetime import datetime, timedelta, timezone
import json

import pytest
from backend import crawler, store, window_sampling as windows


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(crawler, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(crawler, 'ACTIVE', {})
    monkeypatch.setattr(windows, 'WINDOWS', tmp_path / 'windows')
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'db.sqlite3')
    monkeypatch.setattr(store, 'load_catalog', lambda: [
        {'id': 'm001', 'name': 'synthetic', 'aliases': ['synthetic'], 'provenance': {'row': 1}}
    ])
    monkeypatch.setattr(crawler.subprocess, 'Popen', lambda *a, **k: pytest.fail('must not launch'))
    monkeypatch.setattr(crawler, 'status', lambda: {'ready': True})
    store.init_db()
    return tmp_path


def failed_startup():
    state = windows.create('2020-01-01', '2020-01-02', 1)
    jid = 'b' * 32
    state.update(status='review', jobs=[jid])
    windows.save(state)
    stamp = (datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat()
    guard = {'status': 'starting', 'purpose': 'window', 'requests': 0,
             'search_pages': 0, 'posts': 0, 'comments': 0}
    job = {'id': jid, 'campaign_id': state['id'], 'collection_mode': 'window',
           'status': 'failed', 'platform': 'wb', 'purpose': 'crawl',
           'created_at': stamp, 'finished_at': stamp, 'guard': guard}
    crawler._save(job)
    folder = crawler._folder(jid)
    (folder / 'guard-state.json').write_text(json.dumps(guard), encoding='utf-8')
    log = '\n'.join([
        '[BrowserLauncher] Browser is ready on port 9235',
        '[CDPBrowserManager] CDP port 9235 is accessible',
        '[CDPBrowserManager] Failed to get WebSocket URL: All connection attempts failed',
        '[BrowserLauncher] Browser process already exited, no cleanup needed',
        '  File "synthetic.py", line 1, in window_start',
        '  File "synthetic.py", line 2, in launch',
        '  File "synthetic.py", line 3, in launch_and_connect',
        '  File "synthetic.py", line 4, in _connect_via_cdp',
        '  File "synthetic.py", line 5, in _get_browser_websocket_url',
        'httpx.ConnectError: All connection attempts failed',
    ])
    (folder / 'crawler.log').write_text(log, encoding='utf-8')
    return state, job


def update_guard(job, key, value):
    job['guard'][key] = value
    crawler._save(job)
    (crawler._folder(job['id']) / 'guard-state.json').write_text(json.dumps(job['guard']), encoding='utf-8')


def test_exact_owned_cdp_failure_recovers_only_state_and_preserves_evidence(isolated):
    state, job = failed_startup()
    folder = crawler._folder(job['id'])
    before = {name: (folder / name).read_bytes() for name in ['job.json', 'guard-state.json', 'crawler.log']}
    queries = deepcopy(state['queries'])
    result = crawler.review_window_startup(state['id'], True)
    after = windows.load(state['id'])
    assert after['status'] == 'ready' and after['inflight'] is None
    assert after['queries'] == queries and after['jobs'] == [job['id']]
    review = result['review']
    assert review['job_id'] == job['id'] and review['campaign_id'] == state['id']
    assert review['requests'] == review['search_pages'] == 0
    assert review['kind'] == 'owned_cdp_startup_failure_before_api'
    assert review['new_human_choice_per_failure'] is False
    assert datetime.fromisoformat(review['reviewed_at']).utcoffset().total_seconds() == 0
    assert all((folder / name).read_bytes() == data for name, data in before.items())
    # Relaunch, when separately performed, still uses normal gap/login/quota preflight.
    crawler._save({'id': 'a' * 32, 'purpose': 'login', 'platform': 'wb', 'status': 'login_ready',
                   'created_at': job['created_at']})
    crawler._preflight('wb', 'crawl', True)


@pytest.mark.parametrize('key,value', [('requests', 1), ('search_pages', 1), ('posts', 1),
                                       ('comments', 1), ('requests', False), ('status', 'risk_stopped')])
def test_zero_api_and_exact_starting_guard_are_mandatory(isolated, key, value):
    state, job = failed_startup()
    update_guard(job, key, value)
    assert crawler._startup_evidence(job) is None
    with pytest.raises(ValueError, match='证据'):
        crawler.review_window_startup(state['id'], True)


@pytest.mark.parametrize('changed', ['no_exception', 'wrong_exception', 'no_exit', 'no_ready', 'wrong_port',
                                    'wrong_stack', 'HTTP 403', 'HTTP 429', 'captcha', 'login_required', 'Page.goto'])
def test_generic_or_platform_failures_never_qualify_as_startup_recovery(isolated, changed):
    state, job = failed_startup()
    path = crawler._folder(job['id']) / 'crawler.log'
    text = path.read_text(encoding='utf-8')
    if changed == 'no_exception':
        text = text.replace('httpx.ConnectError: All connection attempts failed', 'unknown startup failed')
    elif changed == 'wrong_exception':
        text = text.replace('httpx.ConnectError: All connection attempts failed', 'httpx.ReadTimeout: timeout')
    elif changed == 'no_exit':
        text = text.replace('[BrowserLauncher] Browser process already exited, no cleanup needed', '')
    elif changed == 'no_ready':
        text = text.replace('[BrowserLauncher] Browser is ready on port 9235', '')
    elif changed == 'wrong_port':
        text = text.replace('9235', '9999')
    elif changed == 'wrong_stack':
        text = text.replace('in _get_browser_websocket_url', 'in create_weibo_client')
    else:
        text += '\n' + changed
    path.write_text(text, encoding='utf-8')
    assert crawler._startup_evidence(job) is None
    with pytest.raises(ValueError, match='证据'):
        crawler.review_window_startup(state['id'], True)


@pytest.mark.parametrize('condition', ['active', 'unfinished', 'no_ack', 'not_latest', 'wrong_owner',
                                      'inflight', 'request_unconfirmed', 'import_gap', 'output_exists', 'other_risk'])
def test_recovery_requires_owned_latest_finished_job_and_no_unknown_work(isolated, condition):
    state, job = failed_startup()
    if condition == 'active':
        crawler.ACTIVE['f' * 32] = {}
    elif condition == 'unfinished':
        job.pop('finished_at')
        crawler._save(job)
    elif condition == 'not_latest':
        state['jobs'].append('f' * 32)
    elif condition == 'wrong_owner':
        job['campaign_id'] = 'f' * 32
        crawler._save(job)
    elif condition == 'inflight':
        state['inflight'] = {'index': 0, 'page': 1}
    elif condition == 'request_unconfirmed':
        state['queries'][0]['status'] = 'request_unconfirmed'
    elif condition == 'import_gap':
        state['queries'][0]['observations']['123'] = '2020-01-01T00:00:00+00:00'
    elif condition == 'output_exists':
        output = crawler._folder(job['id']) / 'output'
        output.mkdir()
        (output / 'unconfirmed.jsonl').write_text('{}', encoding='utf-8')
    elif condition == 'other_risk':
        crawler._save({'id': 'f' * 32, 'platform': 'wb', 'purpose': 'crawl', 'status': 'risk_stopped',
                       'created_at': job['created_at']})
    windows.save(state)
    with pytest.raises(ValueError):
        crawler.review_window_startup(state['id'], condition != 'no_ack')
    assert not windows.load(state['id']).get('startup_recoveries')


def test_same_failed_startup_job_can_never_be_authorized_twice(isolated):
    state, _ = failed_startup()
    crawler.review_window_startup(state['id'], True)
    saved = windows.load(state['id'])
    saved['status'] = 'review'
    windows.save(saved)
    with pytest.raises(ValueError, match='一次恢复'):
        crawler.review_window_startup(state['id'], True)
    assert len(windows.load(state['id'])['startup_recoveries']) == 1


def test_startup_api_inherits_origin_security_and_ack_requirement(isolated):
    from backend.main import app
    state, _ = failed_startup()
    client = TestClient(app)
    path = '/api/crawler/windows/' + state['id'] + '/startup-review'
    assert client.post(path, json={'risk_acknowledged': True}, headers={'Origin': 'https://evil.example'}).status_code == 403
    assert client.post(path, json={'risk_acknowledged': False}, headers={'Origin': 'http://127.0.0.1:8765'}).status_code == 409
    response = client.post(path, json={'risk_acknowledged': True}, headers={'Origin': 'http://127.0.0.1:8765'})
    assert response.status_code == 200
    assert response.json()['campaign']['status'] == 'ready'


@pytest.mark.parametrize('failures', [2, 3])
def test_local_cdp_connect_retry_is_at_most_three_attempts(tmp_path, failures):
    from backend.mediacrawler_guard import Guard, owned_cdp_discovery
    guard = Guard(tmp_path, 'window')
    manager = SimpleNamespace(debug_port=9235, launcher=SimpleNamespace(browser_process=object()))
    calls, waits = [], []
    async def discover(port):
        calls.append(port)
        if len(calls) <= failures:
            raise httpx.ConnectError('All connection attempts failed')
        return 'ws://127.0.0.1:9235/devtools/browser/synthetic'
    async def sleep(delay):
        waits.append(delay)
    operation = owned_cdp_discovery(manager, guard, discover, 9235, sleep=sleep)
    if failures == 3:
        with pytest.raises(httpx.ConnectError):
            asyncio.run(operation)
    else:
        assert asyncio.run(operation).startswith('ws://127.0.0.1:9235/')
    assert calls == [9235] * 3 and waits == [0.5, 1.0]
    assert guard.requests == guard.search_pages == guard.posts == guard.comments == 0


@pytest.mark.parametrize('reason', ['other_port', 'unowned', 'api_already_started', 'platform_exception', 'non_connect'])
def test_cdp_retry_never_expands_beyond_owned_pre_api_connect_failure(tmp_path, reason):
    from backend.mediacrawler_guard import Guard, owned_cdp_discovery
    guard = Guard(tmp_path, 'window')
    manager = SimpleNamespace(debug_port=9235, launcher=SimpleNamespace(browser_process=object()))
    port = 9235
    if reason == 'other_port':
        port = manager.debug_port = 9236
    elif reason == 'unowned':
        manager.launcher.browser_process = None
    elif reason == 'api_already_started':
        guard.requests = 1
    failure = RuntimeError('non-JSON local discovery') if reason == 'non_connect' else httpx.ConnectError(
        'HTTP 403 challenge' if reason == 'platform_exception' else 'All connection attempts failed')
    calls = []
    async def discover(port):
        calls.append(port)
        raise failure
    async def no_sleep(delay):
        pytest.fail('unexpected retry')
    with pytest.raises(type(failure)):
        asyncio.run(owned_cdp_discovery(manager, guard, discover, port, sleep=no_sleep))
    assert len(calls) == 1


@pytest.mark.parametrize('status,ws,valid', [
    (200, 'ws://127.0.0.1:9235/devtools/browser/synthetic', True),
    (302, None, False), (403, None, False),
    (200, 'ws://evil.example:9235/devtools/browser/synthetic', False),
    (200, 'ws://127.0.0.1:9236/devtools/browser/synthetic', False),
    (200, 'ws://user:secret@127.0.0.1:9235/devtools/browser/synthetic', False),
])
def test_direct_cdp_get_is_loopback_no_proxy_no_redirect_and_validated(monkeypatch, status, ws, valid):
    from backend.mediacrawler_guard import owned_loopback_websocket_url
    calls = []
    class Client:
        def __init__(self, **kwargs):
            assert kwargs == {'trust_env': False, 'follow_redirects': False}
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def get(self, url, **kwargs):
            assert url == 'http://127.0.0.1:9235/json/version' and kwargs == {'timeout': 10}
            calls.append(url)
            return httpx.Response(status, json={'webSocketDebuggerUrl': ws})
    monkeypatch.setattr(httpx, 'AsyncClient', Client)
    if valid:
        assert asyncio.run(owned_loopback_websocket_url(9235)) == ws
    else:
        with pytest.raises(RuntimeError):
            asyncio.run(owned_loopback_websocket_url(9235))
    assert len(calls) == 1
