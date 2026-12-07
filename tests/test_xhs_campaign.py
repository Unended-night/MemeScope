"""Public qualification/import and campaign CLI seams, temporary data only."""
from __future__ import annotations

import argparse
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
import sys
import types

import pytest

from backend import store
from scripts import run_xhs_campaign as runner
from scripts import xhs_year as model


@pytest.fixture
def catalog():
    return [{'id': f'm{i:03d}', 'name': f'term{i:03d}', 'aliases': [f'term{i:03d}']} for i in range(1, 151)]


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / 'corpus.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', path)
    store.init_db()
    return path


def note(index=1, text='term001', stamp=1761408000000):
    return {'note_id': f'{index:024x}', 'type': 'normal', 'title': text, 'desc': '', 'time': stamp,
            'interact_info': {'liked_count': 3}, 'user': {'user_id': 'must-not-export'},
            'xsec_token': 'must-not-export'}


def receipt(catalog, **changes):
    return model.prepare_note({**note(), **changes}, 'term001', catalog, batch='xhs-test',
        collected_at='2026-12-01T00:00:00+00:00', response_sha256='a' * 64)


@pytest.mark.parametrize(('stamp', 'accepted'), [
    (1761407999999, False), (1761408000000, True),
    (1792943999999, True), (1792944000000, False), (None, False), (True, False),
])
def test_qualification_uses_exact_shanghai_year_not_identifier_or_collection_time(catalog, stamp, accepted):
    result, reason = receipt(catalog, time=stamp)
    assert (result is not None) is accepted


def test_unmatched_note_cannot_inherit_query_context_or_user_fields(catalog):
    result, reason = receipt(catalog, title='unrelated', context='term001', parent_content='term001')
    assert result is None
    assert reason == 'own_text_missing_target_alias'
    result, _ = receipt(catalog)
    serialized = json.dumps(result)
    assert 'must-not-export' not in serialized
    assert 'xsec_token' not in serialized
    assert result['record']['context'] == ''
    assert result['record']['note_url'] == 'https://www.xiaohongshu.com/explore/000000000000000000000001'


def test_import_is_append_only_replayable_and_hard_capped(catalog, db):
    first, _ = receipt(catalog)
    assert model.import_receipt(first, db_path=db, catalog=catalog, target=1) == 'inserted'
    assert model.import_receipt(first, db_path=db, catalog=catalog, target=1) == 'existing'
    second, _ = receipt(catalog, note_id=f'{2:024x}')
    assert model.import_receipt(second, db_path=db, catalog=catalog, target=1) == 'target_reached'
    assert model.existing_sources(db) == ({f'{1:024x}'}, 1)
    bad = deepcopy(first)
    bad['record']['title'] = 'not the same source text'
    with pytest.raises(ValueError, match='revalidation'):
        model.import_receipt(bad, db_path=db, catalog=catalog)


def test_shared_alias_keeps_each_original_definition(catalog, db):
    catalog[1]['aliases'] = ['term001']
    value, _ = receipt(catalog)
    assert {h['meme_id'] for h in value['hits']} == {'m001', 'm002'}
    assert model.import_receipt(value, db_path=db, catalog=catalog) == 'inserted'
    with sqlite3.connect(db) as con:
        assert set(con.execute('SELECT meme_id FROM hits')) == {('m001',), ('m002',)}


class Response:
    status_code = 200
    status = 200

    def __init__(self, payload, status=200):
        self.status_code = status
        self.payload = payload
        self.content = json.dumps(payload).encode()
        self.headers = {}

    def json(self):
        return self.payload


@pytest.fixture
def offline_campaign(tmp_path, monkeypatch, catalog, db):
    """Real Campaign.run with fake SDK boundary and fake HTTP/browser services."""
    monkeypatch.setattr(runner, 'FOLDER', tmp_path / 'campaign')
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'PROFILE', tmp_path / 'profile')
    monkeypatch.setattr(model, 'load_original_catalog', lambda: catalog)
    fake_sdk = tmp_path / 'sdk'
    source = fake_sdk / 'media_platform/xhs/client.py'
    source.parent.mkdir(parents=True)
    source.write_text('# fixture client', encoding='utf-8')
    monkeypatch.setattr(runner, 'SDK', fake_sdk)
    source_catalog = tmp_path / 'catalog.json'
    source_catalog.write_text(json.dumps(catalog), encoding='utf-8')
    monkeypatch.setattr(store, 'CATALOG_PATH', source_catalog)
    monkeypatch.setattr(runner.inspect, 'getsourcefile', lambda func: str(source))
    env = types.SimpleNamespace(active=0, max_active=0, calls=[], status=None, fail_status=None,
                                duplicate=False, stop_after_first=False, page_starts=[], closed=False,
                                synchronize_first_searches=False, search_barrier=None, source_offset=0,
                                fail_payload=None, fail_headers=None, header_timing=[])

    class Page:
        url = 'https://www.xiaohongshu.com/explore'

        async def goto(self, *args, **kwargs):
            return Response({})

        async def wait_for_timeout(self, *args):
            pass

        def locator(self, *args):
            return self

        async def inner_text(self, **kwargs):
            return 'normal page'

        async def evaluate(self, *args):
            return 'fixture-user-agent'

    class Context:
        pages = [Page()]
        browser = types.SimpleNamespace(version='fixture')

        async def close(self):
            env.closed = True

    class Playwright:
        chromium = None

        def __init__(self):
            self.chromium = self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def launch_persistent_context(self, *args, **kwargs):
            assert kwargs['headless'] is True
            assert kwargs['ignore_https_errors'] is False
            return Context()

    class Http:
        def __init__(self, *args, **kwargs):
            assert kwargs['follow_redirects'] is False
            assert kwargs['trust_env'] is False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def request(self, method, url, **kwargs):
            env.header_timing.append(('request', id(kwargs['headers'])))
            env.calls.append((method, url))
            env.active += 1
            env.max_active = max(env.max_active, env.active)
            if env.synchronize_first_searches and url.endswith('/search/notes'):
                if env.search_barrier is None:
                    env.search_barrier = asyncio.Event()
                if env.active == 5:
                    env.search_barrier.set()
                await asyncio.wait_for(env.search_barrier.wait(), timeout=5)
            await asyncio.sleep(0.002)
            env.active -= 1
            payload = json.loads(kwargs.get('data', '{}'))
            if url.endswith('/selfinfo'):
                return Response({'success': True, 'data': {'result': {'success': True}}})
            if env.fail_status:
                response = Response(env.fail_payload or {'success': False, 'data': {}}, env.fail_status)
                response.headers = env.fail_headers or {}
                return response
            if url.endswith('/search/notes'):
                query, page = payload['keyword'], payload['page']
                env.page_starts.append((query, page))
                index = int(query[-3:])
                items = [{'model_type': 'note', 'id': f'{(1 if env.duplicate else index * 100 + i + env.source_offset):024x}',
                          'xsec_token': 'private-token'} for i in range(1, 5)]
                return Response({'success': True, 'data': {'items': items, 'has_more': False}})
            ident = payload['source_note_id']
            query = kwargs['headers']['query']
            value = note(int(ident, 16), query)
            if env.stop_after_first:
                env.stop_after_first = False
                state = json.loads((runner.FOLDER / 'state.json').read_bytes())
                runner.atomic_json(runner.FOLDER / 'pause-request.json', {'run_id': state['run_id']})
            return Response({'success': True, 'data': {'items': [{'note_card': value}]}})

    class Base:
        def __init__(self, *, headers, **kwargs):
            self.headers = headers

        async def _pre_headers(self, uri, params=None, payload=None):
            env.header_timing.append(('sign', id(self.headers)))
            return self.headers

        async def get(self, uri, params):
            headers = await self._pre_headers(uri, params=params)
            return await self.request('GET', 'https://edith.xiaohongshu.com' + uri, headers=headers)

        async def get_note_by_keyword(self, keyword, *, search_id, page, sort, note_type):
            self.headers['query'] = keyword
            await self._pre_headers('/api/sns/web/v1/search/notes', payload={'keyword': keyword, 'page': page})
            return await self.request('POST', 'https://edith.xiaohongshu.com/api/sns/web/v1/search/notes',
                data=json.dumps({'keyword': keyword, 'page': page}), headers=self.headers)

        async def get_note_by_id(self, ident, source, token):
            await self._pre_headers('/api/sns/web/v1/feed', payload={'source_note_id': ident})
            data = await self.request('POST', 'https://edith.xiaohongshu.com/api/sns/web/v1/feed',
                                     data=json.dumps({'source_note_id': ident}), headers=self.headers)
            return data['items'][0]['note_card']

    async def cookies(*args, **kwargs):
        return 'private-cookie', {'web_session': 'private-cookie'}

    modules = {
        'media_platform.xhs.client': types.SimpleNamespace(XiaoHongShuClient=Base),
        'media_platform.xhs.field': types.SimpleNamespace(SearchNoteType=types.SimpleNamespace(IMAGE=2),
            SearchSortType=types.SimpleNamespace(GENERAL='general')),
        'media_platform.xhs.help': types.SimpleNamespace(get_search_id=lambda: 'fixture-id'),
        'config': types.SimpleNamespace(),
        'tools': types.SimpleNamespace(utils=types.SimpleNamespace(logger=types.SimpleNamespace(disabled=False),
            convert_browser_context_cookies=cookies)),
    }
    for key, value in modules.items():
        monkeypatch.setitem(sys.modules, key, value)
    import httpx
    import playwright.async_api
    monkeypatch.setattr(httpx, 'AsyncClient', Http)
    monkeypatch.setattr(playwright.async_api, 'async_playwright', Playwright)
    env.args = argparse.Namespace(target=12, concurrency=5, interval=0, global_interval=0,
                                 max_search_pages=200, resume=False)
    env.catalog = catalog
    env.db = db
    return env


def test_five_workers_share_cap_and_keep_receipts_credential_free(offline_campaign):
    env = offline_campaign
    env.synchronize_first_searches = True
    with runner.singleton():
        campaign = runner.Campaign(env.args)
        assert asyncio.run(campaign.run()) == 0
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    assert state['status'] == 'target_reached'
    assert model.existing_sources(env.db)[1] == 12
    assert env.max_active == 5
    assert env.closed
    assert not state['in_flight_requests']
    all_text = ''.join(p.read_text(encoding='utf-8') for p in runner.FOLDER.rglob('*.json*'))
    assert 'private-cookie' not in all_text
    assert 'private-token' not in all_text
    assert not any('comment/' in url for _, url in env.calls)


@pytest.mark.parametrize('status', [401, 403, 429, 461, 471])
def test_platform_restriction_stops_all_workers_without_retry(offline_campaign, status):
    env = offline_campaign
    env.fail_status = status
    with runner.singleton():
        campaign = runner.Campaign(env.args)
        assert asyncio.run(campaign.run()) == 2
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    assert state['status'] == 'stopped_requires_review'
    assert (runner.FOLDER / 'PLATFORM_STOP.json').exists()
    assert state['qualified_records'] == 0
    assert len(env.calls) <= 6  # login plus at most five already-started requests
    assert env.closed


def test_operator_pause_resume_finishes_partially_processed_page_without_dropping_notes(offline_campaign):
    env = offline_campaign
    env.args.concurrency = 1
    env.args.target = 4
    env.stop_after_first = True
    with runner.singleton():
        first = runner.Campaign(env.args)
        assert asyncio.run(first.run()) == 0
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    assert state['status'] == 'operator_paused'
    assert model.existing_sources(env.db)[1] == 1
    env.args.resume = True
    with runner.singleton():
        second = runner.Campaign(env.args)
        assert asyncio.run(second.run()) == 0
    assert model.existing_sources(env.db)[1] == 4
    assert env.page_starts[:2] == [('term001', 1), ('term002', 1)]


def test_resume_does_not_skip_remaining_notes_on_same_page(offline_campaign):
    env = offline_campaign
    env.args.concurrency = 1
    env.args.target = 4
    env.stop_after_first = True
    # One query isolates the interrupted-page replay contract.
    original_plan = runner.model.keyword_plan
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(runner.model, 'keyword_plan', lambda catalog: original_plan(catalog)[:1])
        with runner.singleton():
            first = runner.Campaign(env.args)
            assert asyncio.run(first.run()) == 0
        env.args.resume = True
        with runner.singleton():
            second = runner.Campaign(env.args)
            assert asyncio.run(second.run()) == 0
        assert model.existing_sources(env.db)[1] == 4
        assert env.page_starts == [('term001', 1), ('term001', 1)]


def test_late_platform_stop_overrides_operator_pause(offline_campaign):
    with runner.singleton():
        campaign = runner.Campaign(offline_campaign.args)
        campaign.request_stop('operator_pause', platform=False)
        campaign.request_stop('platform_http_429')
        assert campaign.stop_reason == 'platform_http_429'
        gate = json.loads((runner.FOLDER / 'PLATFORM_STOP.json').read_bytes())
        assert gate['reason'] == 'platform_http_429'


def test_changed_search_page_records_original_unread_tail_as_explicit_gap(offline_campaign, monkeypatch):
    env = offline_campaign
    env.args.concurrency = 1
    env.args.target = 100
    env.stop_after_first = True
    original_plan = model.keyword_plan
    monkeypatch.setattr(model, 'keyword_plan', lambda catalog: original_plan(catalog)[:1])
    with runner.singleton():
        first = runner.Campaign(env.args)
        assert asyncio.run(first.run()) == 0
    env.args.resume = True
    env.source_offset = 1000
    with runner.singleton():
        second = runner.Campaign(env.args)
        assert asyncio.run(second.run()) == 2
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    row = state['queries'][0]
    assert row['status'] == 'limited'
    assert row['reason'] == 'unread_candidates_missing_on_rediscovery'
    assert row['missing_unread_ids'] == [f'{i:024x}' for i in (102, 103, 104)]
    assert state['counts']['unread_candidates_missing_on_rediscovery'] == 3


def test_461_retains_safe_verification_diagnostic_not_tokens_or_body(offline_campaign):
    env = offline_campaign
    env.fail_status = 461
    env.fail_headers = {'Verifytype': 'private-type', 'Verifyuuid': 'private-verification-id',
                        'Set-Cookie': 'private-cookie', 'Retry-After': '60'}
    env.fail_payload = {'code': 300011, 'success': False,
                        'msg': '\u8bf7\u5b8c\u6210\u5b89\u5168\u9a8c\u8bc1 private-message',
                        'data': {'token': 'private-body-token'}}
    with runner.singleton():
        campaign = runner.Campaign(env.args)
        assert asyncio.run(campaign.run()) == 2
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    diagnostic = state['last_refusal']['diagnostic']
    assert diagnostic['category'] == 'verification_required'
    assert diagnostic['api_code'] == 300011
    assert diagnostic['verify_type_header_present'] is True
    assert diagnostic['verify_id_header_present'] is True
    assert diagnostic['retry_after_seconds'] == 60
    gate = json.loads((runner.FOLDER / 'PLATFORM_STOP.json').read_bytes())
    # Gate preserves the FIRST refusal; other requests can already be in flight.
    assert gate['diagnostic']['diagnostic'] == diagnostic
    assert gate['diagnostic']['attempt'] <= state['last_refusal']['attempt']
    serialized = ''.join(p.read_text(encoding='utf-8') for p in runner.FOLDER.rglob('*.json*'))
    for secret in ('private-type', 'private-verification-id', 'private-cookie',
                   'private-message', 'private-body-token'):
        assert secret not in serialized


def test_successful_diagnostic_is_not_mislabeled_as_refusal():
    diagnostic = model.response_diagnostic(200, {}, {'success': True, 'code': 0})
    assert diagnostic['category'] == 'success'


def test_cli_defaults_keep_five_workers_but_limit_global_request_rate(monkeypatch, catalog, capsys):
    monkeypatch.setattr(sys, 'argv', ['run_xhs_campaign.py', '--plan'])
    monkeypatch.setattr(model, 'load_original_catalog', lambda: catalog)
    assert runner.main() == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan['concurrency'] == 5
    assert plan['global_start_interval_seconds'] == 5


def test_rate_wait_precedes_native_signing_so_queued_headers_do_not_age(offline_campaign, monkeypatch):
    env = offline_campaign
    original_pace = runner.Campaign.pace

    async def pace(owner, client):
        await original_pace(owner, client)
        env.header_timing.append(('pace', id(client.headers)))

    monkeypatch.setattr(runner.Campaign, 'pace', pace)
    with runner.singleton():
        campaign = runner.Campaign(env.args)
        assert asyncio.run(campaign.run()) == 0
    for identity in {identity for _, identity in env.header_timing}:
        sequence = [kind for kind, ident in env.header_timing if ident == identity]
        for index, kind in enumerate(sequence):
            if kind == 'request':
                assert sequence[index - 2:index] == ['pace', 'sign']


def make_review(env):
    state_path = runner.FOLDER / 'state.json'
    gate = runner.FOLDER / 'PLATFORM_STOP.json'
    state_bytes = state_path.read_bytes()
    state = json.loads(state_bytes)
    gate_sha = hashlib.sha256(gate.read_bytes()).hexdigest()
    state_sha = hashlib.sha256(state_bytes).hexdigest()
    proof = {'status': 'bounded_access_check_passed_not_campaign_recovery',
             'manual_site_search_and_note_confirmed': True, 'login_confirmed': True,
             'detail_identity_verified': True, 'gate_unchanged': True, 'checkpoint_unchanged': True,
             'gate_sha256': gate_sha, 'checkpoint_sha256': state_sha,
             'finished_at': runner.now(),
             'responses': [{'http_status': 200, 'success': True} for _ in range(3)]}
    proof_path = runner.ROOT / 'access-probe.json'
    proof_path.write_text(json.dumps(proof), encoding='utf-8')
    review = {'schema': 'memescope.xhs.reviewed-resume.v1', 'created_at': runner.now(),
              'authorization': 'user_explicit_resume_after_manual_site_check',
              'previous_run_id': state['run_id'], 'checkpoint_sha256': state_sha,
              'gate_sha256': gate_sha, 'target': env.args.target,
              'proof_path': 'access-probe.json',
              'proof_sha256': hashlib.sha256(proof_path.read_bytes()).hexdigest()}
    folder = runner.FOLDER / 'reviews'
    folder.mkdir(exist_ok=True)
    path = folder / 'approved.json'
    path.write_text(json.dumps(review), encoding='utf-8')
    return path, gate.read_bytes()


def test_explicit_review_resumes_without_deleting_gate_and_cannot_be_reused(offline_campaign, monkeypatch):
    env = offline_campaign
    env.fail_status = 461
    with runner.singleton():
        assert asyncio.run(runner.Campaign(env.args).run()) == 2
    path, gate_bytes = make_review(env)
    env.args.reviewed_resume = str(path)
    env.args.global_interval = env.args.interval = 5
    env.fail_status = None

    async def offline_pace(owner, client):
        owner.check_stop()
        await asyncio.sleep(0)

    monkeypatch.setattr(runner.Campaign, 'pace', offline_pace)
    with runner.singleton():
        assert asyncio.run(runner.Campaign(env.args).run()) == 0
    assert model.existing_sources(env.db)[1] == env.args.target
    assert (runner.FOLDER / 'PLATFORM_STOP.json').read_bytes() == gate_bytes
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    assert len(state['manual_reviews']) == 1
    with runner.singleton(), pytest.raises(runner.Stop):
        runner.Campaign(env.args)


def test_changed_checkpoint_or_new_refusal_cannot_reuse_old_review(offline_campaign):
    env = offline_campaign
    env.fail_status = 461
    with runner.singleton():
        assert asyncio.run(runner.Campaign(env.args).run()) == 2
    path, _ = make_review(env)
    env.args.reviewed_resume = str(path)
    env.args.global_interval = env.args.interval = 5
    state_path = runner.FOLDER / 'state.json'
    changed = json.loads(state_path.read_bytes())
    changed['stop_reason'] = 'platform_http_429'
    runner.atomic_json(state_path, changed)
    before = state_path.read_bytes()
    with runner.singleton(), pytest.raises(runner.Stop):
        runner.Campaign(env.args)
    assert state_path.read_bytes() == before
