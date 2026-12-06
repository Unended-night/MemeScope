"""Formal website campaign seams; fixtures never contact Douyin."""
import asyncio
from copy import deepcopy

import pytest

from scripts import run_douyin_campaign as runner
from scripts import run_douyin_pilot as pilot


def test_formal_plan_uses_every_exact_alias_except_verified_completed_queries():
    catalog = [{'id': 'm001', 'aliases': ['甲', '甲词']},
               {'id': 'm002', 'aliases': ['乙', '甲']}]
    assert runner.build_plan(catalog, completed_queries=['甲']) == ['甲词', '乙']
    with pytest.raises(ValueError):
        runner.build_plan(catalog, completed_queries=['not-in-original-catalog'])


def drive(fetch, *, max_pages=10):
    state = {'query_index': 0, 'page_index': 0, 'next_cursor': 0,
             'database_qualified_records': 105}
    saves, events = [], []
    async def pause(seconds):
        events.append(('pause', seconds))
    def checkpoint(value):
        events.append(deepcopy(value))
    def save(index, page, query, rows, diagnostic):
        saves.append((index, page, query))
        return {'database_qualified_records': 105 + len(saves)}
    asyncio.run(runner.collect_campaign(
        {'plan': ['甲', '乙'], 'max_pages_per_query': max_pages,
         'interval_seconds': 15}, state, fetch=fetch, save=save,
        checkpoint=checkpoint, pause=pause))
    return state, saves, events


def test_formal_campaign_pages_forward_and_does_not_stop_at_100_records():
    calls = []
    async def fetch(query, page, cursor):
        calls.append((query, page, cursor))
        return [], {'has_more': int(query == '甲' and page == 0), 'cursor': 16}
    state, saves, _ = drive(fetch)
    assert calls == [('甲', 0, 0), ('甲', 1, 16), ('乙', 0, 0)]
    assert len(saves) == 3
    assert state['query_index'] == 2 and state['status'] == 'plan_exhausted'
    assert state['database_qualified_records'] == 108


@pytest.mark.parametrize('reason', ['http_401', 'http_403', 'http_429',
                                    'normal_user_verification_required',
                                    'unexpected_search_shape'])
def test_formal_campaign_never_retries_access_or_unknown_response(reason):
    calls = []
    async def fetch(query, page, cursor):
        calls.append(query)
        raise pilot.PlatformStop(reason)
    state, saves, _ = drive(fetch)
    assert calls == ['甲'] and saves == []
    assert state['status'] == 'stopped_access_or_diagnosis'
    assert state['query_index'] == state['page_index'] == 0


def test_formal_network_recovery_is_finite_on_same_cursor():
    calls = []
    async def fetch(query, page, cursor):
        calls.append((query, page, cursor))
        raise pilot.RecoverableNetwork('net::ERR_CONNECTION_RESET')
    state, saves, events = drive(fetch)
    assert calls == [('甲', 0, 0)] * 3 and not saves
    assert state['status'] == 'network_recovery_exhausted'
    assert state['retry_at_utc'] is None
    assert ('pause', 15) in events and ('pause', 30) in events


@pytest.mark.parametrize('diagnostic', [{'has_more': None}, {'has_more': True},
                                       {'has_more': 1, 'cursor': 0}])
def test_unknown_or_nonadvancing_pagination_stops_without_another_request(diagnostic):
    calls = []
    async def fetch(query, page, cursor):
        calls.append(query)
        return [], diagnostic
    state, saves, _ = drive(fetch)
    assert calls == ['甲'] and len(saves) == 1
    assert state['status'] == 'stopped_access_or_diagnosis'


def test_formal_page_budget_is_finite_even_when_website_always_has_more():
    async def fetch(query, page, cursor):
        return [], {'has_more': 1, 'cursor': cursor + 16}
    state, saves, _ = drive(fetch, max_pages=2)
    assert saves == [(0, 0, '甲'), (0, 1, '甲'), (1, 0, '乙'), (1, 1, '乙')]
    assert state['status'] == 'plan_exhausted'


@pytest.mark.parametrize(('advance', 'offset', 'expected', 'refused'), [
    (False, 0, 0, False), (True, 16, 16, False), (True, 32, 16, True)])
def test_formal_browser_uses_only_normal_navigation_or_scroll_and_checks_cursor(
        monkeypatch, advance, offset, expected, refused):
    import json
    from types import SimpleNamespace
    from scripts import douyin_year as year
    events = []
    class Page:
        url = 'https://www.douyin.com/search/甲?type=video'
        def __init__(self):
            self.handlers = {}
            self.mouse = SimpleNamespace(move=self.move, wheel=self.wheel)
        async def route(self, pattern, handler):
            self.route_handler = handler
        async def unroute(self, pattern, handler):
            pass
        def on(self, name, handler):
            self.handlers[name] = handler
        def remove_listener(self, name, handler):
            self.handlers.pop(name)
        async def evaluate(self, source):
            return {'width': 800, 'height': 800}
        async def move(self, x, y):
            events.append('move')
        async def wheel(self, x, y):
            events.append('scroll')
            await self.request()
        async def goto(self, url, **kwargs):
            events.append('navigate')
            await self.request()
        async def request(self):
            request_url = 'https://www.douyin.com/aweme/v1/web/search/item/?keyword=甲&offset=' + str(offset)
            async def body():
                return json.dumps({'status_code': 0, 'has_more': 1, 'cursor': 32,
                    'data': [{'aweme_info': {'aweme_id': '123', 'desc': '甲',
                                             'create_time': 1761408000}}]}).encode()
            async def allow():
                events.append('website_request')
                self.handlers['response'](SimpleNamespace(url=request_url, status=200, body=body))
            async def abort():
                events.append('abort')
            await self.route_handler(SimpleNamespace(
                request=SimpleNamespace(url=request_url, resource_type='xhr'),
                continue_=allow, abort=abort))
    async def logged_in(page, context):
        return True
    monkeypatch.setattr(pilot, 'login_ok', logged_in)
    async def call():
        return await pilot.browser_search(Page(), None, '甲', advance=advance,
            expected_cursor=expected, collection_method=year.CAMPAIGN_METHOD)
    if refused:
        with pytest.raises(pilot.PlatformStop, match='website_request_cursor_mismatch'):
            asyncio.run(call())
        assert 'website_request' not in events
    else:
        rows, diagnostic = asyncio.run(call())
        assert rows[0]['collection_method'] == year.CAMPAIGN_METHOD
        assert diagnostic['has_more'] == 1 and diagnostic['cursor'] == 32
        assert diagnostic['website_search_requests'] == 1
    assert ('navigate' in events) is not advance
    assert ('scroll' in events) is advance


def test_resume_recovers_durable_page_before_considering_another_search(tmp_path):
    import hashlib
    import json
    source = tmp_path / 'search-q000-p000.jsonl'
    source.write_bytes(b'')
    receipt = dict(query_index=0, page_index=0, query='甲', source_filename=source.name,
        source_file_sha256=hashlib.sha256(b'').hexdigest(), http_status=200, api_status=0,
        endpoint_path='/aweme/v1/web/search/item/', own_caption_rows=0,
        has_more=1, cursor=16, response_sha256='a' * 64)
    path = tmp_path / 'page-q000-p000.json'
    path.write_text(json.dumps(receipt), encoding='utf-8')
    manifest = {'plan': ['甲', '乙'], 'max_pages_per_query': 10}
    state = {}
    runner.reconcile_saved_pages(tmp_path, manifest, state)
    assert state == {'query_index': 0, 'page_index': 1, 'next_cursor': 16}
    source.write_bytes(b'changed')
    with pytest.raises(pilot.PlatformStop, match='saved_page_provenance_mismatch'):
        runner.reconcile_saved_pages(tmp_path, manifest, state)


def test_orphan_projection_never_causes_a_blind_replay(tmp_path):
    (tmp_path / 'search-q000-p000.jsonl').write_bytes(b'')
    with pytest.raises(pilot.PlatformStop, match='orphan_projection'):
        runner.reconcile_saved_pages(tmp_path, {'plan': ['甲'], 'max_pages_per_query': 10}, {})


def test_campaign_import_lock_releases_on_failure_and_reconciliation_uses_it(monkeypatch, tmp_path):
    import sys
    from types import SimpleNamespace
    calls = []
    directory = tmp_path / 'artifacts/douyin-year'
    directory.mkdir(parents=True)
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setitem(sys.modules, 'msvcrt', SimpleNamespace(
        LK_LOCK=1, LK_UNLCK=2,
        locking=lambda descriptor, mode, count: calls.append((mode, count))))
    with pytest.raises(RuntimeError, match='expected'):
        with runner.import_lock():
            raise RuntimeError('expected')
    assert calls == [(1, 1), (2, 1)]
    calls.clear()
    monkeypatch.setattr(runner, '_reconcile_sources', lambda catalog: 'imported')
    assert runner.reconcile_sources([]) == 'imported'
    assert calls == [(1, 1), (2, 1)]
    assert (directory / 'importer.lock').read_bytes() == b'0'
