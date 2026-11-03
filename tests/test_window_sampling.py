"""Offline window regressions: fake responses and isolated DB, zero platform access."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import httpx
import pytest
from fastapi.testclient import TestClient
from backend import crawler, store, window_sampling as windows
from backend.main import app
from backend.mediacrawler_guard import Guard, RiskStopped

START, END = '2026-09-25', '2026-10-24'


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'db.sqlite3')
    monkeypatch.setattr(windows, 'WINDOWS', tmp_path / 'windows')
    monkeypatch.setattr(crawler, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(crawler, 'ACTIVE', {})
    monkeypatch.setattr(crawler, 'status', lambda: {'ready': True})
    store.init_db()
    return tmp_path


def card(ident, stamp='2026-10-01T00:00:00+00:00', text='人机 出生'):
    raw = datetime.fromisoformat(stamp).strftime('%a %b %d %H:%M:%S %z %Y') if stamp else None
    return {'card_type': 9, 'mblog': {'id': str(ident), 'text': text, 'created_at': raw}}


def simulate(tmp_path, state, pages, budget=3, search_status=200):
    clock, calls, saved, keywords = [0.0], [], [], []
    async def sleep(seconds):
        clock[0] += seconds
    guard = Guard(tmp_path / 'guard', 'window', max_comments=0, request_budget=budget,
                  clock=lambda: clock[0], sleep=sleep)
    class Transport:
        def __init__(self, **kwargs):
            assert kwargs == {'proxy': None}
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def request(self, method, url, **kwargs):
            calls.append((url, kwargs.get('params'), clock[0]))
            assert kwargs['follow_redirects'] is False
            if url.endswith('/api/config'):
                return httpx.Response(200, request=httpx.Request(method, url), json={'ok': 1, 'data': {'login': True}})
            data = pages(kwargs['params']['keyword'], kwargs['params']['page'])
            return httpx.Response(search_status, request=httpx.Request(method, url), json={'ok': 1, 'data': data})
    client = SimpleNamespace(timeout=30)
    async def pong():
        result = await guard.request(client, Transport, 'GET', 'https://m.weibo.cn/api/config')
        return result.get('login') is True
    async def search(keyword, page, search_type):
        assert search_type == 'real_time_test_enum'
        return await guard.request(client, Transport, 'GET', 'https://m.weibo.cn/api/container/getIndex', params={'keyword': keyword, 'page': page})
    async def save(card):
        saved.append((keywords[-1], card['mblog']['id']))
    client.get_note_by_keyword = search
    client.get_note_comments = lambda *a, **k: pytest.fail('No comment request in frequency stage')
    coro = guard.collect_window(SimpleNamespace(wb_client=client), lambda cards: cards,
                                SimpleNamespace(update_weibo_note=save), SimpleNamespace(set=keywords.append),
                                pong, state['id'], 'real_time_test_enum')
    return coro, guard, calls, saved


def test_window_preview_original_order_and_no_jobs(isolated, monkeypatch):
    monkeypatch.setattr(crawler, 'status', lambda: pytest.fail('pure preview must not query mutable job status'))
    monkeypatch.setattr(crawler.subprocess, 'Popen', lambda *a, **k: pytest.fail('no process'))
    with TestClient(app) as client:
        response = client.get('/api/crawler/window-plan', params={'start_date': START, 'end_date': END, 'limit': 30})
    assert response.status_code == 200
    plan = response.json()
    assert plan['source_count'] == 30 and plan['queries'][0]['keyword'] == '人机'
    assert plan['native_date_filter_verified'] is False
    assert plan['start_utc'] == '2026-09-24T16:00:00+00:00'
    assert plan['end_utc_exclusive'] == '2026-10-24T16:00:00+00:00'
    assert sorted(r for q in plan['queries'] for r in q['source_rows']) == list(range(3, 33))
    assert not windows.WINDOWS.exists() and not crawler.JOBS.exists()


def test_connected_alias_groups_bridge_all_source_rows(isolated, monkeypatch):
    source = [{'id': 'a', 'name': '甲', 'aliases': ['甲'], 'provenance': {'row': 3}},
              {'id': 'b', 'name': '乙', 'aliases': ['乙'], 'provenance': {'row': 4}},
              {'id': 'c', 'name': '甲/乙', 'aliases': ['甲', '乙'], 'provenance': {'row': 5}}]
    monkeypatch.setattr(store, 'load_catalog', lambda: source)
    plan = windows.plan(START, END, 3)
    assert plan['query_count'] == 1
    assert plan['queries'][0]['meme_ids'] == ['a', 'b', 'c']
    assert plan['queries'][0]['aliases_omitted'] == ['乙']


@pytest.mark.parametrize('bad', [None, '昨天', '2026-09-25', 'garbage', 123, 'Fri Sep 25 00:00:00 2026'])
def test_unknown_date_is_not_imputed(bad):
    assert windows.published(bad) is None


@pytest.mark.parametrize('interval,budget', [(14, 12), (15, 13), (15, 0), (15, True)])
def test_hard_request_limits(interval, budget, tmp_path):
    with pytest.raises(ValueError):
        Guard(tmp_path, 'window', interval=interval, request_budget=budget)


def test_collects_every_valid_page_post_not_fixed_three_and_round_robin(isolated):
    state = windows.create(START, END, 2)
    def pages(keyword, page):
        posts = [card(i) for i in range(1, 60)] if keyword == '人机' else [card(1), card(60)]
        return {'cards': posts + [card(100, '2025-11-18T00:00:00+00:00'), card(101, None)]}
    coro, guard, calls, saved = simulate(isolated, state, pages)
    asyncio.run(coro)
    after = windows.load(state['id'])
    assert after['status'] == 'budget_paused' and not after['inflight']
    assert after['queries'][0]['next_page'] == after['queries'][1]['next_page'] == 2
    assert len(after['queries'][0]['observations']) == 59
    assert len(after['queries'][1]['observations']) == 2  # Shared post belongs to both queries.
    assert guard.posts == 60 and guard.comments == 0 and guard.requests == 3
    assert [c[2] for c in calls] == [0, 15, 30]
    assert len(saved) == 61
    assert all(q['unknown_dates'] == 1 and q['outside_window'] == 1 for q in after['queries'])
    assert json.loads((isolated / 'guard' / 'guard-state.json').read_text(encoding='utf-8'))['status'] == 'completed'


def test_boundary_half_open_and_old_page_not_termination(isolated):
    state = windows.create(START, END, 1)
    def pages(keyword, page):
        return {'cards': [card(1, '2025-11-18T00:00:00+00:00')]} if page == 1 else {'cards': [card(2, '2026-09-24T16:00:00+00:00'), card(3, '2026-10-24T16:00:00+00:00')]}
    coro, guard, calls, saved = simulate(isolated, state, pages)
    asyncio.run(coro)
    after = windows.load(state['id'])
    assert saved == [('人机', '2')]
    assert after['queries'][0]['outside_window'] == 2
    assert after['queries'][0]['status'] == 'in_progress' and guard.search_pages == 2


def test_reordered_repeat_page_stops_without_retry_or_full_claim(isolated):
    state = windows.create(START, END, 1)
    coro, guard, calls, saved = simulate(isolated, state, lambda k, p: {'cards': [card(1), card(2)] if p == 1 else [card(2), card(1)]}, budget=4)
    asyncio.run(coro)
    after = windows.load(state['id'])
    assert len(calls) == 3 and guard.search_pages == 2
    assert after['status'] == 'review' and after['queries'][0]['status'] == 'repeat_stopped'
    assert windows.report(after)['window_complete'] is False


def test_partial_overlap_preserves_new_ids(isolated):
    state = windows.create(START, END, 1)
    coro, guard, calls, saved = simulate(isolated, state, lambda k, p: {'cards': [card(p), card(p+1)]}, budget=4)
    asyncio.run(coro)
    assert len(windows.load(state['id'])['queries'][0]['observations']) == 4
    assert guard.search_pages == 3 and guard.posts == 4


def test_normal_empty_visible_page_not_global_frequency_zero(isolated):
    state = windows.create(START, END, 1)
    coro, guard, calls, saved = simulate(isolated, state, lambda k, p: {'cards': []})
    asyncio.run(coro)
    report = windows.report(windows.load(state['id']))
    assert report['status'] == 'visible_results_ended' and guard.search_pages == 1
    assert report['window_complete'] is False and report['statistics']['global_frequency'] is None
    assert report['statistics']['per_term'][0]['sample_per_1000'] is None


@pytest.mark.parametrize('http_status,cards', [(429, []), (200, 'malformed')])
def test_platform_failure_persists_inflight_and_risk_no_retry(isolated, http_status, cards):
    state = windows.create(START, END, 1)
    coro, guard, calls, saved = simulate(isolated, state, lambda k, p: {'cards': cards}, search_status=http_status)
    with pytest.raises(RiskStopped):
        asyncio.run(coro)
    assert len(calls) == 2 and not saved
    assert windows.load(state['id'])['inflight'] == {'index': 0, 'page': 1}
    state = windows.load(state['id'])
    state['jobs'].append('a'*32)
    windows.save(state)
    windows.finish_job(state['id'], {'id': 'a'*32, 'status': 'risk_stopped', 'message': 'test risk'})
    assert windows.load(state['id'])['status'] == 'risk_stopped'


def test_inflight_cannot_silently_retry_even_before_pong(isolated):
    state = windows.create(START, END, 1)
    windows.begin_page(state, 0)
    coro, guard, calls, saved = simulate(isolated, state, lambda k, p: {'cards': []})
    with pytest.raises(RuntimeError):
        asyncio.run(coro)
    assert not calls


def test_window_request_disallows_comments(tmp_path):
    guard = Guard(tmp_path, 'window')
    with pytest.raises(RiskStopped):
        asyncio.run(guard.request(SimpleNamespace(timeout=30), lambda **k: pytest.fail('no transport'), 'GET', 'https://m.weibo.cn/comments/hotflow'))
    assert guard.requests == 0


def test_membership_not_record_batch_and_old_missing_dates_excluded(isolated):
    epoch = int(datetime.fromisoformat('2026-09-24T16:00:00+00:00').timestamp())
    store.import_records([({'note_id': '1', 'content': '人机 人机 出生', 'create_time': epoch}, ''),
                          ({'note_id': '2', 'content': '人机旧帖', 'create_time': 1763500000}, ''),
                          ({'note_id': '3', 'content': '人机未知日期'}, '')], 'wb', batch='older-other-campaign')
    state = windows.create(START, END, 2)
    for q in state['queries']:
        q.update(pages_scanned=1, status='in_progress', observations={'1': '2026-09-24T16:00:00+00:00'})
    windows.save(state)
    report = windows.report(state)
    assert report['observed_posts'] == report['imported_observed_posts'] == 1
    assert report['statistics']['sample_denominator_posts'] == 1
    assert report['statistics']['per_term'][0]['records_with_wordform'] == 1
    assert report['statistics']['per_term'][0]['wordform_occurrences'] == 2
    assert report['statistics']['per_term'][0]['daily_observed_records'] == [{'date': START, 'count': 1}]
    assert all(q['observed_posts'] == 1 for q in report['queries'])


def test_get_report_no_mutation_and_pending_is_unknown(isolated):
    state = windows.create(START, END, 2)
    path = windows.folder(state['id']) / 'state.json'
    before = path.read_bytes()
    with TestClient(app) as client:
        report = client.get('/api/crawler/windows/' + state['id']).json()
        assert client.get('/api/crawler/windows').status_code == 200
        assert client.get('/api/crawler/windows/../../bad').status_code == 404
    assert path.read_bytes() == before
    assert report['statistics']['per_term'][0]['records_with_wordform'] is None


def login_ready():
    crawler._save({'id': 'f'*32, 'purpose': 'login', 'platform': 'wb', 'status': 'login_ready',
                   'created_at': (datetime.now(timezone.utc)-timedelta(seconds=120)).isoformat()})


def test_creation_requires_ack_before_creating_state(isolated, monkeypatch):
    login_ready()
    monkeypatch.setattr(crawler.subprocess, 'Popen', lambda *a, **k: pytest.fail('no process'))
    with TestClient(app) as client:
        response = client.post('/api/crawler/windows', json={'start_date': START, 'end_date': END})
    assert response.status_code == 409 and not windows.WINDOWS.exists()


def test_wrapper_window_budget_comments_off_shared_adapter(isolated, monkeypatch):
    login_ready()
    captures = []
    monkeypatch.setattr(crawler.subprocess, 'Popen', lambda argv, **kw: captures.append(argv) or SimpleNamespace(pid=999999, poll=lambda: 0))
    monkeypatch.setattr(crawler.threading, 'Thread', lambda **kw: SimpleNamespace(start=lambda: None))
    response = crawler.start_window(START, END, risk_acknowledged=True, search_page_budget=2)
    job = response['job']
    wrapper = (crawler._folder(job['id']) / 'runner.py').read_text(encoding='utf-8')
    assert "purpose='window'" in wrapper and 'request_budget=3' in wrapper
    assert captures[0][captures[0].index('--get_comment')+1] == 'false'
    assert job['max_notes'] is None and job['limits']['max_comments'] == 0
    assert job['collection_mode'] == 'window' and response['campaign']['jobs'] == [job['id']]


@pytest.mark.parametrize('status', ['running', 'review', 'risk_stopped', 'visible_results_ended'])
def test_resume_forbidden_for_unconfirmed_or_ended_state(isolated, monkeypatch, status):
    login_ready()
    state = windows.create(START, END, 1)
    state['status'] = status
    windows.save(state)
    monkeypatch.setattr(crawler.subprocess, 'Popen', lambda *a, **k: pytest.fail('no process'))
    with pytest.raises(ValueError):
        crawler.resume_window(state['id'], risk_acknowledged=True)


def test_window_cannot_bypass_shared_rolling_daily_budget(isolated, monkeypatch):
    login_ready()
    when = (datetime.now(timezone.utc)-timedelta(seconds=120)).isoformat()
    for i in range(30):
        crawler._save({'id': f'{i:032x}', 'purpose': 'crawl', 'collection_mode': 'window', 'platform': 'wb', 'status': 'completed', 'created_at': when})
    monkeypatch.setattr(crawler.subprocess, 'Popen', lambda *a, **k: pytest.fail('no process'))
    with pytest.raises(ValueError, match='24小时30'):
        crawler.start_window(START, END, risk_acknowledged=True)
    assert not windows.WINDOWS.exists()


@pytest.mark.parametrize('unknown,status,pages,observations', [
    (3, 'in_progress', 1, {'2': '2026-10-01T00:00:00+00:00'}),
    (0, 'unusable_response', 1, {'2': '2026-10-01T00:00:00+00:00'}),
    (0, 'repeat_stopped', 2, {'2': '2026-10-01T00:00:00+00:00'}),
    (0, 'pending', 0, {}),
    (0, 'in_progress', 1, {'1': '2026-10-01T00:00:00+00:00'}),
])
def test_zero_uncertainty_not_frequency_zero_when_other_query_has_denominator(isolated, unknown, status, pages, observations):
    epoch = int(datetime.fromisoformat('2026-10-01T00:00:00+00:00').timestamp())
    store.import_records([({'note_id': '2', 'content': '出生', 'create_time': epoch}, '')], 'wb')
    state = windows.create(START, END, 2)
    state['queries'][0].update(pages_scanned=pages, status=status, unknown_dates=unknown, observations=observations)
    state['queries'][1].update(pages_scanned=1, status='in_progress', observations={'2': '2026-10-01T00:00:00+00:00'})
    result = windows.report(state)
    assert result['statistics']['sample_denominator_posts'] == 1
    assert result['statistics']['per_term'][0]['records_with_wordform'] is None
    assert result['statistics']['per_term'][0]['sample_per_1000'] is None


def test_single_pong_plus_eleven_pages_budget_no_thirteenth_request(isolated):
    state = windows.create(START, END, 30)
    coro, guard, calls, saved = simulate(isolated, state, lambda k, p: {'cards': [card(1)]}, budget=12)
    asyncio.run(coro)
    after = windows.load(state['id'])
    assert guard.requests == 12 and guard.search_pages == 11
    assert [c[2] for c in calls] == list(range(0, 166, 15))
    assert sum(q['pages_scanned'] for q in after['queries']) == 11
    assert after['queries'][11]['status'] == 'pending' and after['queries'][11]['next_page'] == 1
    assert after['status'] == 'budget_paused'


@pytest.mark.parametrize('corrupt', [False, True])
def test_partial_written_output_recovered_without_advancing_unconfirmed_page(isolated, corrupt):
    state = windows.create(START, END, 1)
    state['jobs'].append('a'*32)
    windows.begin_page(state, 0)
    output = crawler._folder('a'*32) / 'output' / 'wb' / 'jsonl'
    output.mkdir(parents=True)
    epoch = int(datetime.fromisoformat('2026-10-01T00:00:00+00:00').timestamp())
    raw = {'note_id': '991', 'content': '人机', 'source_keyword': '人机', 'create_time': epoch}
    (output / 'search_contents_test.jsonl').write_text(json.dumps(raw)+'\n'+('{broken' if corrupt else ''), encoding='utf-8')
    if not corrupt:
        store.import_records([(raw, '')], 'wb')
    windows.finish_job(state['id'], {'id': 'a'*32, 'status': 'interrupted', 'message': 'offline interrupted test'})
    after = windows.load(state['id'])
    result = windows.report(after)
    assert after['status'] == 'review' and after['inflight'] == {'index': 0, 'page': 1}
    assert after['queries'][0]['status'] == 'request_unconfirmed'
    assert after['queries'][0]['next_page'] == 1 and after['queries'][0]['pages_scanned'] == 0
    assert result['observed_posts'] == result['recovered_query_memberships'] == 1
    assert result['imported_observed_posts'] == (0 if corrupt else 1)
    assert result['unimported_observed_posts'] == (1 if corrupt else 0)
    assert result['statistics']['per_term'][0]['sample_per_1000'] is None
