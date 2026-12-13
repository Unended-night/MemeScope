"""Offline tests: synthetic responses, no platform login or network calls."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from backend import crawler, store, semantics
from backend.collection_plan import build_plan
from backend.collector_safety import redact_log_line
from backend.mediacrawler_guard import Guard, RiskStopped, has_login_hint


@pytest.mark.parametrize('domain,name,value,expected', [
    ('.weibo.com', 'SSOLoginState', 'mock', True),
    ('www.weibo.com', 'SUB', 'mock', True),
    ('.weibo.cn', 'SUB', 'mock', True),
    ('passport.weibo.com', 'SUB', 'mock', True),
    ('evilweibo.com', 'SUB', 'mock', False),
    ('weibo.com.evil.test', 'SUB', 'mock', False),
    ('.weibo.com', 'SUBP', 'mock', False),
    ('.weibo.com', 'SUB', '', False),
    ('.weibo.com', 'SSOLoginState', '0', False),
])
def test_local_login_hint_requires_trusted_domain_and_session_marker(domain, name, value, expected):
    assert has_login_hint([{'domain': domain, 'name': name, 'value': value}]) is expected


def test_login_hint_cannot_replace_actual_mobile_verification(tmp_path):
    guard = Guard(tmp_path, 'login')
    async def not_logged_in():
        return False
    with pytest.raises(RiskStopped, match='登录状态未确认'):
        asyncio.run(guard.collect_page(None, None, None, None, None, not_logged_in))
    state = json.loads((tmp_path / 'guard-state.json').read_text(encoding='utf-8'))
    assert state['status'] == 'risk_stopped'
    assert state['posts'] == state['comments'] == state['search_pages'] == 0
from backend.main import app


@pytest.mark.parametrize('root,expected', [('comment1', ''), ('another_comment', 'another_comment')])
def test_root_comment_is_not_its_own_parent(root, expected):
    record = store.normalize({'comment_id': 'comment1', 'note_id': 'post1',
                              'content': '人机评论', 'parent_comment_id': root}, 'wb')
    assert record['parent_id'] == expected
    assert record['post_id'] == 'post1'


def test_root_comment_context_contains_post_not_itself(isolated):
    store.import_records([
        ({'note_id': 'post1', 'content': '人机原帖'}, ''),
        ({'comment_id': 'comment1', 'note_id': 'post1', 'content': '人机评论',
          'parent_comment_id': 'comment1'}, 'comment'),
    ], 'wb')
    detail = store.detail('m001', 'real')
    comment = next(example for example in detail['examples'] if example['kind'] == 'comment')
    assert comment['context'] == '人机原帖'


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'db.sqlite3')
    monkeypatch.setattr(crawler, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(crawler, 'ACTIVE', {})
    monkeypatch.setattr(semantics, 'ENV_PATH', tmp_path / '.env')
    monkeypatch.setattr(crawler, 'status', lambda: {'ready': True})
    store.init_db()
    return tmp_path


def saved_job(purpose='login', status='login_ready', age=120):
    return {'id': ('a' if purpose == 'login' else 'b') * 32, 'platform': 'wb', 'purpose': purpose,
            'status': status, 'created_at': (datetime.now(timezone.utc)-timedelta(seconds=age)).isoformat()}


def test_first30_plan_uses_import_order_without_starting(isolated, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('plan must not start subprocesses')
    monkeypatch.setattr(crawler.subprocess, 'Popen', forbidden)
    catalog = store.load_catalog()
    plan = build_plan()
    assert plan['source_count'] == 30
    assert {m for i in plan['items'] for m in i['meme_ids']} == {m['id'] for m in catalog[:30]}
    assert sorted(r for i in plan['items'] for r in i['source_rows']) == sorted(m['provenance']['row'] for m in catalog[:30])
    assert len({i['keyword'] for i in plan['items']}) == plan['unique_keywords']
    assert plan['items'][0]['keyword'] == '人机 梗'
    assert '验证码、限流、登录限制或账号处罚' in plan['warning']
    assert not crawler.JOBS.exists()
    with pytest.raises(ValueError):
        build_plan(31)


def test_plan_deduplicates_composite_aliases(isolated, monkeypatch):
    row = {'id': 'a', 'name': '牛马', 'aliases': ['牛马'], 'provenance': {'row': 3}}
    monkeypatch.setattr(store, 'load_catalog', lambda: [row, row | {'id': 'b', 'provenance': {'row': 4}}])
    plan = build_plan(2)
    assert plan['unique_keywords'] == 1 and plan['items'][0]['meme_ids'] == ['a', 'b']


def test_preflight_requires_ack_login_and_gap(isolated):
    crawler._preflight('wb', 'login', False)  # login permission does not authorize search
    with pytest.raises(ValueError, match='账号风险'):
        crawler._preflight('wb', 'crawl', False)
    with pytest.raises(ValueError, match='先点击'):
        crawler._preflight('wb', 'crawl', True)
    crawler._save(saved_job(age=0))
    with pytest.raises(ValueError, match='60秒'):
        crawler._preflight('wb', 'crawl', True)
    crawler._save(saved_job())
    crawler._preflight('wb', 'crawl', True)
    with pytest.raises(ValueError, match='仅|本轮'):
        crawler._preflight('bili', 'crawl', True)


def test_risk_pause_survives_restart_and_later_login(isolated):
    crawler._save(saved_job())
    crawler._save(saved_job('crawl', 'failed'))
    Guard(crawler._folder('b'*32), 'crawl').signal('risk_stopped', 'HTTP429停止')
    with pytest.raises(ValueError, match='暂停'):
        crawler._preflight('wb', 'crawl', True)
    assert not crawler.ACTIVE


def test_request_guard_no_retries_and_pause_on_failure(tmp_path):
    calls = []
    class Transport:
        def __init__(self, **kwargs):
            assert kwargs['proxy'] is None
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def request(self, method, url, **kwargs):
            calls.append(url)
            assert kwargs['follow_redirects'] is False
            return httpx.Response(429, request=httpx.Request(method, url), text='sensitive-platform-page')
    guard = Guard(tmp_path, 'crawl')
    with pytest.raises(RiskStopped):
        asyncio.run(guard.request(SimpleNamespace(timeout=60), Transport, 'GET', 'https://m.weibo.cn/api/config'))
    assert len(calls) == 1
    state = json.loads((tmp_path/'guard-state.json').read_text(encoding='utf-8'))
    assert state['status'] == 'risk_stopped' and 'sensitive-platform' not in str(state)


def test_request_budget_and_interval_without_sleeping_real_time(tmp_path):
    now, waits, calls = [0.0], [], []
    async def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds
    class Transport:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def request(self, method, url, **kwargs):
            calls.append(now[0])
            return httpx.Response(200, request=httpx.Request(method, url), json={'ok': 1, 'data': {'login': True}})
    guard = Guard(tmp_path, 'crawl', request_budget=2, clock=lambda: now[0], sleep=sleep)
    async def run():
        for _ in range(2):
            await guard.request(SimpleNamespace(timeout=60), Transport, 'GET', 'https://m.weibo.cn/api/config')
        with pytest.raises(RiskStopped):
            await guard.request(SimpleNamespace(timeout=60), Transport, 'GET', 'https://m.weibo.cn/api/config')
    asyncio.run(run())
    assert calls == [0, 15] and waits == [15]


def test_login_guard_forbids_search_endpoint_before_transport(tmp_path):
    guard = Guard(tmp_path, 'login')
    with pytest.raises(RiskStopped):
        asyncio.run(guard.request(None, None, 'GET', 'https://m.weibo.cn/api/container/getIndex'))
    assert guard.requests == 0


@pytest.mark.parametrize('purpose,max_posts', [('login', 1), ('crawl', 1), ('crawl', 3)])
def test_single_page_strict_retention_no_subcomments(tmp_path, purpose, max_posts):
    calls, saved_posts, saved_comments = [], [], []
    class Client:
        async def get_note_by_keyword(self, keyword, page, search_type):
            calls.append(('search', page))
            return {'cards': [{'mblog': {'id': str(i), 'text': '牛马'}} for i in range(10)]}
        async def get_note_comments(self, note_id, max_id):
            calls.append(('comments', note_id, max_id))
            return {'max_id': 999, 'data': [{'id': i, 'text': '评论', 'comments': [{'id': 'nested'}]} for i in range(10)]}
    async def save_post(card):
        saved_posts.append(card)
    async def save_comments(note_id, comments):
        saved_comments.extend(comments)
    async def pong():
        return True
    guard = Guard(tmp_path, purpose, max_posts=max_posts)
    asyncio.run(guard.collect_page(SimpleNamespace(wb_client=Client()), SimpleNamespace(KEYWORDS='牛马'),
                                  lambda cards: cards,
                                  SimpleNamespace(update_weibo_note=save_post, batch_update_weibo_note_comments=save_comments),
                                  SimpleNamespace(set=lambda keyword: None), pong))
    if purpose == 'login':
        assert not calls and not saved_posts and not saved_comments
        assert json.loads((tmp_path/'guard-state.json').read_text(encoding='utf-8'))['status'] == 'login_ready'
    else:
        assert len(saved_posts) == max_posts
        assert len(saved_comments) == max_posts * 3
        assert calls == [('search', 1)] + [('comments', str(i), 0) for i in range(max_posts)]
        with pytest.raises(RiskStopped, match='一个搜索'):
            asyncio.run(guard.collect_page(SimpleNamespace(wb_client=Client()), SimpleNamespace(KEYWORDS='牛马'), lambda x: x, None, SimpleNamespace(set=lambda x: None), pong))


@pytest.mark.parametrize('line', ['xsec_token=secret123', "{'Cookie': 'secret123'}", 'Authorization: Bearer secret123', 'https://user:secret123@host/path', 'https://host/path?ticket=secret123'])
def test_log_redaction(line):
    assert 'secret123' not in redact_log_line(line)


def test_api_plan_login_and_no_ack_no_process(isolated, monkeypatch):
    started = []
    monkeypatch.setattr(crawler, 'start_login', lambda platform: started.append(platform) or {'id': 'a'*32, 'status': 'waiting_login', 'purpose': 'login'})
    with TestClient(app) as client:
        assert client.get('/api/crawler/plan').json()['source_count'] == 30
        assert client.get('/api/crawler/plan?limit=31').status_code == 422
        assert client.post('/api/crawler/login', json={'platform': 'wb'}).json()['job']['purpose'] == 'login'
        assert started == ['wb']
        assert client.post('/api/crawler/start', json={'keywords': '牛马'}).status_code == 409
        assert client.post('/api/crawler/start', json={'keywords': '牛马,绿茶', 'risk_acknowledged': True}).status_code == 409
        assert client.post('/api/crawler/start', json={'keywords': '牛马', 'max_notes': 4}).status_code == 422
