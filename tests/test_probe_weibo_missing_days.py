"""Deterministic TEMP-only pilot tests. No real browser/network/DB or live state.

Run with -B, -p no:cacheprovider and --basetemp within $env:TEMP. Synthetic
catalog SHA is injected; the production digest is never weakened in source.
"""
from __future__ import annotations

import asyncio
import ast
from contextlib import asynccontextmanager
from copy import deepcopy
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

from scripts import probe_weibo_missing_days as pilot

OBS = '2026-10-26T09:00:00+08:00'
RUN = 'mdp-offline-test'
REPOSITORY = Path(__file__).resolve().parents[1]


def forbidden(*args, **kwargs):
    raise AssertionError('Real network/browser/DB access forbidden in isolated tests')


class Crash(BaseException):
    pass


class FakeClock:
    def __init__(self):
        self.seconds = 0
        self.sleeps = []

    def now(self):
        return (datetime.fromisoformat(OBS) + timedelta(seconds=self.seconds)).isoformat()

    async def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.seconds += seconds


@pytest.fixture
def offline(tmp_path, monkeypatch):
    # Fixture writes are explicitly under OS TEMP, never cwd or the live roots.
    require_temp = Path(os.environ.get('TEMP', '/tmp')).resolve()
    assert require_temp in tmp_path.resolve().parents
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(pilot, 'existing_browser_page', forbidden)
    monkeypatch.setattr(pilot, 'now', lambda: OBS)
    root = tmp_path
    main = root / 'data' / 'weibo_year'
    main.mkdir(parents=True)
    (root / 'artifacts').mkdir()
    (main / 'STOP').write_bytes(b'offline retained main STOP\n')
    (main / 'runner.lock').write_bytes(b'0')
    catalog = [{'id': 'm001', 'name': '人机', 'aliases': ['人机']},
               {'id': 'm002', 'name': '牛马一', 'aliases': ['牛马']},
               {'id': 'm003', 'name': '牛马二', 'aliases': ['牛马']},
               {'id': 'm149', 'name': '退退退', 'aliases': ['退退退']},
               {'id': 'm005', 'name': 'man', 'aliases': ['man', '8+1']}]
    catalog += [{'id': f'fixture{i:03}', 'name': f'词{i}', 'aliases': [f'fixtureword{i}']}
                for i in range(145)]
    catalog_path = root / 'data' / 'catalog.json'
    catalog_path.write_bytes(pilot.json_bytes(catalog))
    monkeypatch.setattr(pilot, 'CATALOG_SHA256', pilot.digest(catalog_path.read_bytes()))
    state = dict(campaign_id=pilot.CAMPAIGN, start_date=pilot.START, end_date=pilot.END,
                 timezone='Asia/Shanghai', catalog_count=150, status='paused', in_flight=None,
                 tasks=[dict(id=f't{i:04}', status='error' if i < 23 else 'pending',
                             error=f'error{i}' if i < 23 else None, page=3) for i in range(1859)],
                 request_count=7657, saved_observations=60432, last_error=None,
                 task_status_counts={'error': 23, 'pending': 1836})
    (main / 'state.json').write_bytes(pilot.json_bytes(state))
    audit = dict(**pilot.binding(), audit_kind='missing_dates_snapshot', complete=True,
                 window_complete=False, main_state_sha256=pilot.digest((main / 'state.json').read_bytes()),
                 generated_at=OBS, missing_dates=list(pilot.PILOT_DATES))
    audit_path = root / 'artifacts' / 'fresh-offline.json'
    audit_path.write_bytes(pilot.json_bytes(audit))
    baseline = {p: p.read_bytes() for p in (main / 'state.json', main / 'STOP', catalog_path)}
    case = SimpleNamespace(root=root, main=main, catalog=catalog, audit=audit, audit_path=audit_path,
                           state=state, baseline=baseline, clock=FakeClock())
    yield case
    for path, original in baseline.items():
        # Tests deliberately mutating input guards use baseline updates below.
        assert path.read_bytes() == original
    assert not list(root.rglob('*.sqlite*'))


def amend(case, path, value):
    path.write_bytes(pilot.json_bytes(value))
    if path in case.baseline:
        case.baseline[path] = path.read_bytes()


def prepare(case, **kwargs):
    plan_hash = pilot.prepare(case.root, RUN, case.audit_path.name, at=OBS, **kwargs)
    case.folder = pilot.run_folder(case.root, RUN)
    case.plan_hash = plan_hash
    case.plan = pilot.read_json(case.folder / 'plan.json')
    return plan_hash


def current(case):
    return pilot.load_state(case.folder, case.plan_hash, case.plan)


def result(posts=None, **kwargs):
    posts = posts or []
    return dict(posts=posts, cards=len(posts), no_results=not posts, page_count=999,
                next='https://s.weibo.com/weibo?page=999', http_status=200,
                challenge=False, login=False, **kwargs)


def post(day='2026-08-02', text='人机真实字面测试', source='100001', **kwargs):
    return dict(id=source, text=text, date_title=f'{day} 12:30', date_text='',
                date_href='https://example.invalid/must-not-save', likes='2',
                comments=None, shares='0', truncated=False, **kwargs)


def fake_factory(case, responder, *, on_close=None):
    events = []
    case.events = events
    in_flight = 0
    page = object()

    async def fetch(actual_page, url):
        nonlocal in_flight
        assert actual_page is page and in_flight == 0
        in_flight += 1
        state = current(case)
        assert state['in_flight'] == f"a{state['request_count']:02}"
        assert state['attempts'][-1]['url'] == url
        events.append(('fetch', case.clock.seconds, url))
        try:
            response = responder(url, state)
            if isinstance(response, dict):
                response.setdefault('final_url', url)
            return response
        finally:
            case.clock.seconds += 1
            in_flight -= 1
            events.append(('completed', case.clock.seconds))

    @asynccontextmanager
    async def factory():
        events.append(('new_own_page',))
        primary = None
        try:
            yield page, fetch
        except BaseException as exc:
            primary = exc
            raise
        finally:
            events.append(('close_own_page',))
            if on_close:
                try:
                    on_close()
                except BaseException:
                    if primary is None:
                        raise
    return factory


def execute(case, responder, **kwargs):
    return asyncio.run(pilot.execute(case.root, RUN, case.plan_hash,
                       browser_factory=fake_factory(case, responder, **kwargs),
                       sleep=case.clock.sleep, clock=case.clock.now))


def test_immutable_plan_fresh_audit_original_definitions(offline):
    prepare(offline)
    assert offline.plan['max_navigations'] == 6
    assert offline.plan['interval'] == 4
    assert offline.plan['pilot_dates'] == list(pilot.PILOT_DATES)
    assert offline.plan['queries'] == ['人机', '牛马']
    assert offline.plan['audit_sha256'] == pilot.digest(offline.audit_path.read_bytes())
    assert offline.plan['main_state_sha256'] == pilot.digest(offline.baseline[offline.main / 'state.json'])
    with pytest.raises(FileExistsError):
        pilot.immutable_json(offline.folder / 'plan.json', {})
    with pytest.raises(FileExistsError):
        prepare(offline)


@pytest.mark.parametrize('key,value,error', [
    ('status', 'running', 'main_not_cleanly_paused'),
    ('in_flight', {'id': 'old'}, 'main_in_flight'),
    ('campaign_id', 'another', 'main_binding_mismatch'),
    ('start_date', '2025-10-25', 'main_binding_mismatch'),
    ('end_date', '2026-10-26', 'main_binding_mismatch'),
    ('timezone', 'UTC', 'main_binding_mismatch'),
    ('catalog_count', 149, 'main_catalog_count_mismatch'),
    ('last_error', 'platform_http_429', 'main_unresolved_last_error'),
    ('last_error', 'OSError', 'main_unresolved_last_error'),
])
def test_main_guards(offline, key, value, error):
    offline.state[key] = value
    amend(offline, offline.main / 'state.json', offline.state)
    with pytest.raises(pilot.SafetyError, match=error):
        prepare(offline)
    assert not (offline.root / 'data' / 'weibo_missing_days').exists()


@pytest.mark.parametrize('key,value,error', [
    ('complete', False, 'audit_not_complete'),
    ('window_complete', True, 'claims_window_complete'),
    ('audit_kind', 'annual_complete', 'audit_kind'),
    ('main_state_sha256', '0' * 64, 'audit_main_state_hash'),
    ('catalog_sha256', '0' * 64, 'binding_mismatch'),
    ('campaign_id', 'another', 'binding_mismatch'),
    ('generated_at', '2026-10-26T08:44:59+08:00', 'stale_audit'),
    ('generated_at', '2026-10-26T09:00:01+08:00', 'future_audit'),
    ('generated_at', '2026-10-26T09:00:00', 'timestamp_timezone'),
    ('missing_dates', ['2026-08-02', '2026-08-02'], 'duplicate_missing'),
    ('missing_dates', ['2026-10-26'], 'outside_window'),
    ('missing_dates', ['2026-02-30'], 'invalid_missing_date'),
])
def test_audit_guards(offline, key, value, error):
    offline.audit[key] = value
    amend(offline, offline.audit_path, offline.audit)
    with pytest.raises(pilot.SafetyError, match=error):
        prepare(offline)


@pytest.mark.parametrize('interval', [0, 1.99, float('nan'), float('inf'), -float('inf')])
def test_interval_guard(offline, interval):
    with pytest.raises(pilot.SafetyError, match='interval'):
        prepare(offline, interval=interval)


@pytest.mark.parametrize('ident', ['../escape', 'mdp-../x', 'mdp-A', 'mdp-x.json', 'mdp-x/y', 'CON', 'mdp-x:ads', 'mdp-'])
def test_closed_run_ids(offline, ident):
    with pytest.raises(pilot.SafetyError, match='unsafe_run_id'):
        pilot.run_folder(offline.root, ident)


@pytest.mark.parametrize('ident', ['../x', 'a00', 'a07', 'a38', 'C:\\secret', 'a01.json', 'a01:ads'])
def test_closed_receipt_ids(offline, ident):
    with pytest.raises(pilot.SafetyError, match='unsafe_attempt_id'):
        pilot.receipt_path(offline.root, ident)


def test_main_stop_absent_and_platform_stop_fail_closed(offline):
    stop = offline.main / 'STOP'
    original = stop.read_bytes()
    stop.unlink()  # TEMP fixture path, never live STOP.
    with pytest.raises(pilot.SafetyError, match='main_STOP_required'):
        prepare(offline)
    stop.write_bytes(original)
    (offline.main / 'PLATFORM_STOP').write_bytes(b'offline refusal')
    with pytest.raises(pilot.SafetyError, match='platform_stop'):
        prepare(offline)


def test_catalog_hash_guard(offline):
    path = offline.root / 'data' / 'catalog.json'
    path.write_bytes(path.read_bytes() + b' ')
    offline.baseline[path] = path.read_bytes()
    with pytest.raises(pilot.SafetyError, match='original_catalog_hash'):
        prepare(offline)


def test_six_serial_first_pages_no_retries_and_post_completion_spacing(offline):
    prepare(offline)
    output = execute(offline, lambda *_: result())
    fetches = [e for e in offline.events if e[0] == 'fetch']
    assert len(fetches) == output['requests_consumed'] == 6
    assert [e[1] for e in fetches] == [0, 5, 10, 15, 20, 25]
    assert offline.clock.sleeps == [4] * 6
    assert [parse_qs(urlsplit(e[2]).query)['q'][0] for e in fetches] == ['人机', '牛马'] * 3
    for _, _, url in fetches:
        params = parse_qs(urlsplit(url).query)
        assert params['page'] == ['1']
        assert params['timescope'][0].startswith('custom:2026-')
    assert output['status'] == 'completed'
    assert output['receipt_only'] and not output['db_coverage_changed']
    assert output['global_frequency'] is None and output['monthly_coverage_claimed'] is False
    assert output['representative'] is False and output['imported_posts'] == 0
    assert output['db_new_ids'] is None and output['db_existing_ids'] is None
    for path in (offline.folder / 'receipts').iterdir():
        receipt = pilot.read_json(path)
        assert 'next' not in receipt['result']  # Never follow pagination/unsafe hrefs.
    before = {p.name: p.read_bytes() for p in offline.folder.iterdir() if p.is_file()}
    replayed = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert replayed == output
    assert before == {p.name: p.read_bytes() for p in offline.folder.iterdir() if p.is_file()}
    with pytest.raises(pilot.SafetyError, match='never_online_resume'):
        execute(offline, forbidden)


def test_first_query_success_skips_second_and_keeps_shared_definition_ids(offline):
    prepare(offline)
    def respond(url, state):
        day = state['attempts'][-1]['task']['day']
        return result([post(day, text='牛马与人机', source=day.replace('-', ''))])
    output = execute(offline, respond)
    assert output['requests_consumed'] == 3
    assert output['eligible_observations'] == 3
    assert output['unique_source_ids'] == 3
    assert all(o['observations'][0]['meme_ids'] == ['m001', 'm002', 'm003'] for o in output['outcomes'])
    assert len([s for s in output['skipped'] if s['reason'] == 'first_query_has_eligible']) == 3
    assert sorted(output['first_page_observed_dates']) == sorted(pilot.PILOT_DATES)
    for path in (offline.folder / 'receipts').iterdir():
        assert 'date_href' not in pilot.read_json(path)['result']['posts'][0]


def test_skip_dates_already_covered_no_browser_when_all_covered(offline):
    offline.audit['missing_dates'] = []
    amend(offline, offline.audit_path, offline.audit)
    prepare(offline)
    # Explicit offline injection; even this fake must not be entered for no work.
    output = asyncio.run(pilot.execute(offline.root, RUN, offline.plan_hash,
                                      browser_factory=forbidden, clock=offline.clock.now))
    assert output['status'] == 'completed' and output['requests_consumed'] == 0
    assert len(output['skipped']) == 3


def test_only_missing_subset_is_planned(offline):
    offline.audit['missing_dates'] = ['2026-03-03']
    amend(offline, offline.audit_path, offline.audit)
    prepare(offline)
    output = execute(offline, lambda *_: result())
    assert output['requests_consumed'] == 2
    assert {o['task']['day'] for o in output['outcomes']} == {'2026-03-03'}


def synthetic_receipt(case, posts, **changes):
    response = result(posts)
    response['final_url'] = pilot.make_url(pilot.task(pilot.PILOT_DATES[0], '人机'))
    response.update(changes)
    return dict(task=pilot.task(pilot.PILOT_DATES[0], '人机'), completed_at=OBS,
                error=None, result=response)


@pytest.mark.parametrize('raw,position', [
    ('2026-08-02T00:00:00+08:00', 'inside'),
    ('2026-08-01T16:00:00Z', 'inside'),
    ('2026-08-02 23:59:59', 'inside'),
    ('2026-08-03 00:00:00', 'right_boundary'),
    ('2026-08-03', 'outside'),
    ('2026-08-01 23:59', 'outside'),
    ('2025-08-02 12:00', 'outside'),
    ('08月02日 12:00', 'inside'),
    ('未知', 'unknown'),
    ('来源于2026-08-02 12:00', 'unknown'),
    ('2026-02-30', 'unknown'),
])
def test_day_boundaries(offline, raw, position):
    t = pilot.task('2026-08-02', '人机')
    assert pilot.slice_position({'date_title': raw}, t, OBS)[0] == position


@pytest.mark.parametrize('raw', ['2026-08-03 00:00', '2026-08-31 23:59', '未知', '2025-08-02'])
def test_boundary_only_outside_or_unknown_halts_even_next_present(offline, raw):
    prepare(offline)
    row = post(); row['date_title'] = raw
    with pytest.raises(pilot.SafetyError, match='requested_slice_not_verified'):
        execute(offline, lambda *_: result([row]))
    state = current(offline)
    assert state['request_count'] == 1 and state['status'] == 'needs_review'
    assert state['attempts'][0]['outcome']['eligible_count'] == 0


def test_no_results_recommendations_ignored_before_scope(offline):
    prepare(offline)
    receipt = synthetic_receipt(offline, [post('2020-01-01')], no_results=True)
    outcome = pilot.interpret(receipt, offline.plan)
    assert outcome['status'] == 'no_eligible' and outcome['ignored_recommendations'] == 1


@pytest.mark.parametrize('text,ids', [
    ('牛马', ['m002', 'm003']), ('无人机', ['m001']),
    ('退！退！退！', ['m149']), ('退退退', ['m149']), ('退！', []),
    ('woman human', []), ('这个MAN', ['m005']), ('18+11', []), ('8+1', ['m005']),
    ('相近但没有正式词形', []),
])
def test_exact_original_and_effective_aliases_not_semantic_inference(offline, text, ids):
    prepare(offline)
    outcome = pilot.interpret(synthetic_receipt(offline, [post(text=text)]), offline.plan)
    assert [o['meme_ids'] for o in outcome['observations']] == ([ids] if ids else [])


@pytest.mark.parametrize('source,text', [('x123', '人机'), ('', '人机'), ('１２３', '人机'),
                                         ('١٢٣', '人机'), (True, '人机'), (False, '人机'),
                                         ('123', ''), ('123', '普通正文')])
def test_invalid_source_blank_or_no_literal_ineligible(offline, source, text):
    prepare(offline)
    outcome = pilot.interpret(synthetic_receipt(offline, [post(source=source, text=text)]), offline.plan)
    assert outcome['eligible_count'] == 0 and outcome['status'] == 'no_eligible'


@pytest.mark.parametrize('error', ['platform_http_401', 'platform_http_403', 'platform_http_418',
                                  'platform_http_429', 'platform_verification_or_login_required',
                                  'platform_login_or_redirect_required'])
def test_refusal_shared_marker_receipt_budget_and_no_retry(offline, error):
    prepare(offline)
    def fail(*_):
        raise RuntimeError(error)
    with pytest.raises(pilot.SafetyError, match=error):
        execute(offline, fail)
    state = current(offline)
    assert state['status'] == 'platform_stopped' and state['request_count'] == 1
    assert state['in_flight'] is None
    marker = offline.main / 'PLATFORM_STOP'
    original = marker.read_bytes()
    assert pilot.read_json(marker)['error'] == error
    assert pilot.replay(offline.root, RUN, offline.plan_hash)['status'] == 'platform_stopped'
    assert marker.read_bytes() == original
    with pytest.raises(pilot.SafetyError, match='platform_stop'):
        execute(offline, forbidden)
    assert offline.events == []  # No browser entry on refused second execute.


@pytest.mark.parametrize('changes', [{'http_status': 403}, {'http_status': 503}, {'login': True}, {'challenge': True}])
def test_structured_refusal_saved_before_interpretation(offline, changes, monkeypatch):
    prepare(offline)
    original = pilot.interpret
    def interpret(receipt, plan):
        assert pilot.receipt_path(offline.folder, receipt['attempt_id']).is_file()
        return original(receipt, plan)
    monkeypatch.setattr(pilot, 'interpret', interpret)
    response = result(); response.update(changes)
    with pytest.raises(pilot.SafetyError, match='platform_'):
        execute(offline, lambda *_: response)
    assert (offline.main / 'PLATFORM_STOP').is_file()


def test_unrecognized_platform_response_also_requires_main_review(offline):
    prepare(offline)
    def fail(*_):
        raise RuntimeError('unrecognized_search_response')
    with pytest.raises(pilot.SafetyError, match='platform_unrecognized_search_response'):
        execute(offline, fail)
    assert pilot.read_json(offline.main / 'PLATFORM_STOP')['error'] == 'platform_unrecognized_search_response'
    assert current(offline)['request_count'] == 1


def test_transport_failure_consumes_budget_and_stops(offline):
    prepare(offline)
    def fail(*_):
        raise OSError('synthetic error no public data')
    with pytest.raises(pilot.SafetyError, match='OSError'):
        execute(offline, fail)
    assert current(offline)['request_count'] == 1
    assert not (offline.main / 'PLATFORM_STOP').exists()
    output = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert output['requests_consumed'] == 1 and output['status'] == 'interrupted'


def test_own_stop_checked_between_requests(offline):
    prepare(offline)
    def respond(*_):
        (offline.folder / 'STOP').write_bytes(b'offline stop')
        return result()
    output = execute(offline, respond)
    assert output['requests_consumed'] == 1 and output['status'] == 'stopped'
    assert offline.clock.sleeps == [4]


def test_main_byte_hash_change_refused_before_browser(offline):
    prepare(offline)
    path = offline.main / 'state.json'
    path.write_bytes(path.read_bytes() + b' ')
    offline.baseline[path] = path.read_bytes()
    with pytest.raises(pilot.SafetyError, match='main_state_changed'):
        execute(offline, forbidden)
    assert offline.events == [] and current(offline)['request_count'] == 0


@pytest.mark.parametrize('stage', ['budget_before_fetch', 'receipt_before_interpret', 'interpret_before_checkpoint', 'committed_checkpoint'])
def test_crash_boundaries_replay_offline_no_free_budget(offline, monkeypatch, stage):
    prepare(offline)
    original_save, original_write, original_interpret = pilot.save_state, pilot.immutable_json, pilot.interpret
    fired = False
    def save(folder, state, previous):
        nonlocal fired
        result_state = original_save(folder, state, previous)
        if not fired and ((stage == 'budget_before_fetch' and state.get('in_flight')) or
                          (stage == 'committed_checkpoint' and state['attempts'] and 'outcome' in state['attempts'][-1])):
            fired = True
            raise Crash(stage)
        return result_state
    def write(path, value):
        original_write(path, value)
        if stage == 'receipt_before_interpret' and path.parent.name == 'receipts':
            raise Crash(stage)
    def interpret(receipt, plan):
        if stage == 'interpret_before_checkpoint':
            raise Crash(stage)
        return original_interpret(receipt, plan)
    with monkeypatch.context() as patch:
        patch.setattr(pilot, 'save_state', save)
        patch.setattr(pilot, 'immutable_json', write)
        patch.setattr(pilot, 'interpret', interpret)
        with pytest.raises(Crash, match=stage):
            execute(offline, lambda *_: result([post()]))
    assert current(offline)['request_count'] == 1
    before = {p: p.read_bytes() for p in (offline.folder / 'receipts').iterdir()}
    replayed = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert replayed['requests_consumed'] == 1
    assert replayed['eligible_observations'] == (0 if stage == 'budget_before_fetch' else 1)
    if stage == 'budget_before_fetch':
        assert replayed['in_flight'] == 'a01'
        assert replayed['last_error'] == 'missing_receipt_no_automatic_retry'
    for path, data in before.items():
        assert path.read_bytes() == data
    replay_twice = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert replay_twice == replayed
    with pytest.raises(pilot.SafetyError, match='never_online_resume'):
        execute(offline, forbidden)


def test_partial_receipt_is_not_retried_or_overwritten(offline, monkeypatch):
    prepare(offline)
    original = pilot.immutable_json
    def partial(path, value):
        if path.parent.name == 'receipts':
            path.write_bytes(b'{partial')
            raise Crash('partial')
        original(path, value)
    with monkeypatch.context() as patch:
        patch.setattr(pilot, 'immutable_json', partial)
        with pytest.raises(Crash, match='partial'):
            execute(offline, lambda *_: result())
    before = (offline.folder / 'receipts' / 'a01.json').read_bytes()
    with pytest.raises(pilot.SafetyError, match='invalid_json'):
        pilot.replay(offline.root, RUN, offline.plan_hash)
    assert (offline.folder / 'receipts' / 'a01.json').read_bytes() == before
    assert current(offline)['request_count'] == 1


def test_platform_marker_survives_receipt_disk_failure_and_cleanup(offline, monkeypatch):
    prepare(offline)
    original = pilot.immutable_json
    def disk_failure(path, value):
        if path.parent.name == 'receipts':
            raise OSError('offline disk failure')
        original(path, value)
    def refused(*_):
        raise RuntimeError('platform_http_429')
    def cleanup():
        raise RuntimeError('offline cleanup failure')
    with monkeypatch.context() as patch:
        patch.setattr(pilot, 'immutable_json', disk_failure)
        with pytest.raises(OSError, match='offline disk failure'):
            execute(offline, refused, on_close=cleanup)
    assert (offline.main / 'PLATFORM_STOP').exists()
    assert current(offline)['request_count'] == 1 and current(offline)['in_flight'] == 'a01'


def test_cleanup_does_not_mask_primary_refusal(offline):
    prepare(offline)
    def refused(*_):
        raise RuntimeError('platform_http_429')
    def cleanup():
        raise RuntimeError('offline cleanup failure')
    with pytest.raises(pilot.SafetyError, match='platform_http_429'):
        execute(offline, refused, on_close=cleanup)
    assert current(offline)['status'] == 'platform_stopped'
    assert current(offline)['last_error'] == 'platform_http_429'
    assert offline.events[-1] == ('close_own_page',)


def test_tampered_binding_or_receipt_refused_offline(offline):
    prepare(offline)
    execute(offline, lambda *_: result())
    receipt = offline.folder / 'receipts' / 'a01.json'
    receipt.write_bytes(receipt.read_bytes() + b' ')
    with pytest.raises(pilot.SafetyError, match='committed_receipt_missing_or_changed'):
        pilot.replay(offline.root, RUN, offline.plan_hash)
    with pytest.raises(pilot.SafetyError, match='plan_hash_mismatch'):
        pilot.replay(offline.root, RUN, '0' * 64)


def test_attempt_budget_guard_and_no_arbitrary_extension(offline):
    for number in (0, 7, 38, 39, True):
        with pytest.raises(pilot.SafetyError, match='attempt_budget'):
            pilot.attempt_id(number)
    with pytest.raises(pilot.SafetyError, match='task_outside_pilot'):
        pilot.make_url(pilot.task('2026-08-03', '人机'))
    t = pilot.task('2026-08-02', '人机'); t['page'] = 2
    with pytest.raises(pilot.SafetyError, match='task_outside_pilot'):
        pilot.make_url(t)


def test_no_db_collector_imports_or_assert_safety_gates():
    source = Path(pilot.__file__).read_text(encoding='utf-8')
    tree = ast.parse(source)
    assert not any(isinstance(node, ast.Assert) for node in ast.walk(tree))
    imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    imports += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
    assert not any('store' in name or 'run_weibo_year' in name or 'sqlite' in name
                   or 'import_weibo' in name for name in imports)


OPTIMIZED_CHILD = r'''
import sys
sys.path.insert(0, sys.argv[1])
from scripts import probe_weibo_missing_days as p
if 'backend.store' in sys.modules or 'scripts.run_weibo_year' in sys.modules or 'sqlite3' in sys.modules:
    raise RuntimeError('unexpected DB import')
for call in (lambda: p.require(False, 'guard'), lambda: p.attempt_id(7),
             lambda: p.run_folder(sys.argv[2], '../escape')):
    try: call()
    except p.SafetyError: pass
    else: raise RuntimeError('guard removed under -O')
'''


def test_optimized_python_keeps_guards_and_import_is_inert(offline):
    with (offline.root / 'optimized.out').open('wb') as out:
        child = subprocess.run([sys.executable, '-B', '-O', '-c', OPTIMIZED_CHILD,
                                str(REPOSITORY), str(offline.root)], cwd=offline.root,
                               stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                               env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, timeout=20, check=False)
    assert child.returncode == 0, (offline.root / 'optimized.out').read_text()


LOCK_CHILD = r'''
import sys
sys.path.insert(0, sys.argv[1])
from scripts import probe_weibo_missing_days as p
try:
    with p.campaign_lock(sys.argv[2]): pass
except (p.SafetyError, OSError): raise SystemExit(23)
'''


@pytest.mark.skipif(os.name != 'nt', reason='Actual same Windows byte lock')
def test_actual_windows_main_byte_lock_contention_and_release(offline):
    import msvcrt
    def contender():
        with (offline.root / 'lock-child.out').open('ab') as out:
            return subprocess.run([sys.executable, '-B', '-c', LOCK_CHILD, str(REPOSITORY), str(offline.root)],
                                  cwd=offline.root, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                                  env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, timeout=20, check=False).returncode
    with (offline.main / 'runner.lock').open('r+b') as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            assert contender() == 23
        finally:
            handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    assert contender() == 0
    assert (offline.main / 'runner.lock').read_bytes() == b'0'


@pytest.mark.parametrize('target', ['plan.json', 'audit.json', 'catalog.json'])
def test_archived_binding_tamper_blocks_offline_replay(offline, target):
    prepare(offline)
    path = offline.folder / target
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(pilot.SafetyError, match='hash_mismatch'):
        pilot.replay(offline.root, RUN, offline.plan_hash)


def test_execute_rechecks_freshness_without_opening_browser(offline):
    prepare(offline)
    offline.clock.seconds = 901
    with pytest.raises(pilot.SafetyError, match='stale_audit'):
        execute(offline, forbidden)
    assert offline.events == [] and current(offline)['request_count'] == 0


def test_own_stop_present_before_start_keeps_zero_budget(offline):
    prepare(offline)
    (offline.folder / 'STOP').write_bytes(b'offline stop')
    with pytest.raises(pilot.SafetyError, match='pilot_STOP_present'):
        execute(offline, forbidden)
    assert offline.events == [] and current(offline)['request_count'] == 0


def test_stop_written_at_intent_checkpoint_prevents_navigation(offline, monkeypatch):
    prepare(offline)
    original = pilot.save_state
    def save(folder, state, previous):
        saved = original(folder, state, previous)
        if state.get('in_flight'):
            (offline.folder / 'STOP').write_bytes(b'offline checkpoint stop')
        return saved
    with monkeypatch.context() as patch:
        patch.setattr(pilot, 'save_state', save)
        with pytest.raises(pilot.SafetyError, match='pilot_STOP_present'):
            execute(offline, forbidden)
    assert not [e for e in offline.events if e[0] == 'fetch']
    assert current(offline)['request_count'] == 1
    output = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert output['last_error'] == 'missing_receipt_no_automatic_retry'


def test_mixed_inside_and_outside_page_does_not_claim_coverage(offline):
    prepare(offline)
    outcome = pilot.interpret(synthetic_receipt(offline, [post(), post('2026-08-31')]), offline.plan)
    assert outcome['status'] == 'needs_review'
    assert outcome['observations'] == [] and outcome['eligible_count'] == 0


def test_right_boundary_excluded_when_inside_posts_exist(offline):
    prepare(offline)
    boundary = post('2026-08-03'); boundary['date_title'] = '2026-08-03 00:00'
    outcome = pilot.interpret(synthetic_receipt(offline, [post(), boundary]), offline.plan)
    assert outcome['status'] == 'first_page_observed'
    assert outcome['eligible_count'] == 1 and outcome['positions']['right_boundary'] == 1


def test_orphan_receipt_is_not_free_budget(offline):
    prepare(offline)
    (offline.folder / 'receipts' / 'a01.json').write_bytes(b'{}')
    with pytest.raises(pilot.SafetyError, match='orphan_or_unknown_receipt'):
        pilot.replay(offline.root, RUN, offline.plan_hash)
    with pytest.raises(pilot.SafetyError, match='orphan_or_unknown_receipt'):
        execute(offline, forbidden)


def test_second_query_requires_proven_zero_eligible(offline):
    prepare(offline)
    state = current(offline)
    t = pilot.task('2026-08-02', '牛马')
    changed = deepcopy(state)
    changed.update(status='running', request_count=1, in_flight='a01',
                   attempts=[dict(id='a01', task=t, url=pilot.make_url(t), started_at=OBS)])
    pilot.save_state(offline.folder, changed, state)
    with pytest.raises(pilot.SafetyError, match='second_query_not_authorized'):
        current(offline)


def test_broken_state_hash_chain_blocks_replay(offline):
    prepare(offline)
    execute(offline, lambda *_: result())
    path = offline.folder / 'state-000001.json'
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(pilot.SafetyError, match='state_history_hash_mismatch'):
        pilot.replay(offline.root, RUN, offline.plan_hash)


def test_completed_fetches_but_cleanup_failure_is_durable_not_completed(offline):
    prepare(offline)
    def cleanup():
        raise RuntimeError('offline close failure after all six requests')
    with pytest.raises(RuntimeError, match='close failure'):
        execute(offline, lambda *_: result(), on_close=cleanup)
    state = current(offline)
    assert state['status'] == 'cleanup_failed' and state['last_error'] == 'cleanup_RuntimeError'
    assert state['status_before_cleanup_failure'] == 'completed'
    report = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert report['status'] == 'cleanup_failed' and report['requests_consumed'] == 6
    assert report['last_error'] == 'cleanup_RuntimeError'


@pytest.mark.parametrize('error', ['platform_http_429', 'offline_transport_failure'])
def test_cleanup_after_primary_failure_preserves_durable_primary(offline, error):
    prepare(offline)
    def fail(*_):
        raise OSError(error)
    def cleanup():
        raise RuntimeError('offline cleanup failure')
    expected = error if error.startswith('platform_') else 'OSError'
    with pytest.raises(pilot.SafetyError, match=expected):
        execute(offline, fail, on_close=cleanup)
    assert current(offline)['last_error'] == expected
    assert current(offline)['status'] in ('platform_stopped', 'interrupted')


def altered_url(kind):
    url = pilot.make_url(pilot.task('2026-08-02', '人机'))
    if kind == 'missing_scope':
        return 'https://s.weibo.com/weibo?q=人机&page=1'
    if kind == 'page2':
        return url.replace('page=1', 'page=2')
    if kind == 'changed_query':
        return url.replace('q=', 'q=changed')
    if kind == 'external':
        return url.replace('s.weibo.com', 'external.invalid')
    if kind == 'login':
        return 'https://passport.weibo.com/login'
    if kind == 'fragment':
        return url + '#unexpected'
    if kind == 'auth':
        return url.replace('https://', 'https://user:secret@')
    if kind == 'extra':
        return url + '&extra=1'
    if kind == 'duplicate':
        return url + '&page=1'
    raise ValueError(kind)


@pytest.mark.parametrize('kind', ['missing_scope', 'page2', 'changed_query', 'external',
                                  'login', 'fragment', 'auth', 'extra', 'duplicate'])
def test_scope_drift_including_no_results_cannot_authorize_query_two(offline, kind):
    prepare(offline)
    response = result(); response['final_url'] = altered_url(kind)
    with pytest.raises(pilot.SafetyError, match='platform_scope_redirect_required'):
        execute(offline, lambda *_: response)
    state = current(offline)
    assert state['request_count'] == 1 and state['status'] == 'platform_stopped'
    assert (offline.main / 'PLATFORM_STOP').is_file()
    receipt = pilot.read_json(offline.folder / 'receipts' / 'a01.json')
    assert receipt['final_url'] == response['final_url']
    report = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert report['requests_consumed'] == 1 and report['eligible_observations'] == 0


class ScopedPage:
    def __init__(self, *, unroute_failure=False):
        self.main_frame = object()
        self.url = 'about:blank'
        self.handler = None
        self.continued = []
        self.aborted = []
        self.unroute_failure = unroute_failure
        self.unroute_count = 0

    async def route(self, pattern, handler):
        assert pattern == '**/*' and self.handler is None
        self.handler = handler

    async def unroute(self, pattern, handler):
        assert pattern == '**/*' and self.handler is handler
        self.unroute_count += 1
        if self.unroute_failure:
            raise RuntimeError('offline unroute failure')
        self.handler = None

    async def request(self, url, *, navigation=True, top_level=True):
        request = SimpleNamespace(url=url, is_navigation_request=lambda: navigation,
                                  frame=self.main_frame if top_level else object())
        allowed = False
        async def continuation():
            nonlocal allowed
            allowed = True
            self.continued.append(url)
            if navigation and top_level:
                self.url = url
        async def abort(reason):
            assert reason == 'blockedbyclient'
            self.aborted.append(url)
        await self.handler(SimpleNamespace(request=request, continue_=continuation, abort=abort))
        return allowed


@pytest.mark.parametrize('kind', ['missing_scope', 'page2', 'changed_query', 'external', 'login', 'auth', 'fragment'])
def test_scoped_route_aborts_unexpected_top_navigation_before_followup(offline, kind):
    page = ScopedPage()
    url = pilot.make_url(pilot.task('2026-08-02', '人机'))
    redirect = altered_url(kind)
    async def fetch(actual, requested):
        assert actual is page and await page.request(requested)
        assert not await page.request(redirect)
        raise RuntimeError('offline goto blocked')
    with pytest.raises(pilot.SafetyError, match='platform_scope_redirect_required'):
        asyncio.run(pilot.fetch_scoped_page(page, url, fetch))
    assert page.continued == [url] and page.aborted == [redirect]
    assert page.handler is None and page.unroute_count == 1


def test_equivalent_encoding_order_final_url_preserved_and_resources_unaffected(offline):
    page = ScopedPage()
    url = pilot.make_url(pilot.task('2026-08-02', '人机'))
    base, query = url.split('?')
    equivalent = base + '?' + '&'.join(reversed(query.split('&')))
    equivalent = equivalent.replace('%E4%BA%BA%E6%9C%BA', '人机')
    async def fetch(actual, requested):
        assert await page.request(requested)
        assert await page.request('https://assets.invalid/asset.js', navigation=False)
        assert await page.request('https://frame.invalid/', top_level=False)
        assert await page.request(equivalent)
        return result()
    output = asyncio.run(pilot.fetch_scoped_page(page, url, fetch))
    assert output['final_url'] == equivalent and pilot.equivalent_scope_url(equivalent, url)
    assert not page.aborted and page.handler is None


@pytest.mark.parametrize('primary', [False, True])
def test_route_cleanup_failure_priority_and_history_only_url_drift(offline, primary):
    page = ScopedPage(unroute_failure=True)
    url = pilot.make_url(pilot.task('2026-08-02', '人机'))
    async def fetch(actual, requested):
        assert await page.request(requested)
        if primary:
            page.url = altered_url('missing_scope')  # history.replaceState: no new request.
        return result()
    expected = 'platform_scope_redirect_required' if primary else 'offline unroute failure'
    with pytest.raises(RuntimeError, match=expected):
        asyncio.run(pilot.fetch_scoped_page(page, url, fetch))
    assert page.unroute_count == 1 and page.continued == [url]


@pytest.mark.parametrize('crash_before_conflict_commit', [False, True])
def test_source_identity_conflict_halts_and_revokes_all_conflicted_date_proof(offline, monkeypatch, crash_before_conflict_commit):
    prepare(offline)
    original_commit = pilot.commit_receipt
    def commit(root, folder, plan, state, receipt):
        if crash_before_conflict_commit and state['request_count'] == 2:
            raise Crash('offline before identity reconciliation checkpoint')
        return original_commit(root, folder, plan, state, receipt)
    def respond(url, state):
        return result([post(state['attempts'][-1]['task']['day'], source='100001')])
    with monkeypatch.context() as patch:
        patch.setattr(pilot, 'commit_receipt', commit)
        with pytest.raises(Crash if crash_before_conflict_commit else pilot.SafetyError):
            execute(offline, respond)
    before = {p: p.read_bytes() for p in (offline.folder / 'receipts').iterdir()}
    output = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert output['status'] == 'needs_review' and output['last_error'] == 'source_id_publication_date_conflict'
    assert output['requests_consumed'] == 2 and output['eligible_observations'] == 0
    assert output['unique_source_ids'] == 0 and output['first_page_observed_dates'] == []
    assert output['invalidated_source_ids'] == ['100001']
    assert output['identity_conflicts'] == [dict(source_id='100001', publication_dates=['2026-03-03', '2026-08-02'])]
    assert current(offline)['attempts'][0]['outcome']['status'] == 'first_page_observed'
    assert current(offline)['attempts'][1]['outcome']['eligible_count'] == 0
    assert not (offline.main / 'PLATFORM_STOP').exists()
    assert pilot.replay(offline.root, RUN, offline.plan_hash) == output
    assert before == {p: p.read_bytes() for p in (offline.folder / 'receipts').iterdir()}


def test_conflict_excludes_only_conflicted_prior_ids_not_unrelated_proof(offline):
    prepare(offline)
    def respond(url, state):
        day = state['attempts'][-1]['task']['day']
        return result([post(day, source='100001'), post(day, source=day.replace('-', ''))])
    with pytest.raises(pilot.SafetyError, match='source_id_publication_date_conflict'):
        execute(offline, respond)
    output = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert output['eligible_observations'] == 1 and output['unique_source_ids'] == 1
    assert output['first_page_observed_dates'] == ['2026-08-02']
    assert output['invalidated_source_ids'] == ['100001']


@pytest.mark.parametrize('phase', ['first_spacing', 'last_spacing', 'after_completed_exit'])
def test_late_scope_violation_durably_stops_main_outside_fetch(offline, phase):
    prepare(offline)
    page = ScopedPage()
    scope = pilot.PageScopeGuard(page)
    fetch_count = 0
    @asynccontextmanager
    async def factory():
        await scope.install()
        async def raw_fetch(actual, url):
            nonlocal fetch_count
            fetch_count += 1
            assert await page.request(url)
            return result()
        async def fetch(actual, url):
            return await pilot.fetch_scoped_page(actual, url, raw_fetch, scope_guard=scope)
        fetch.check_scope = scope.check
        try:
            yield page, fetch
            if phase == 'after_completed_exit':
                page.url = altered_url('missing_scope')
            scope.check()
        finally:
            await scope.remove()
    async def spacing(seconds):
        await offline.clock.sleep(seconds)
        target = 1 if phase == 'first_spacing' else 6
        if phase != 'after_completed_exit' and fetch_count == target:
            assert not await page.request(altered_url('external'))
    with pytest.raises(pilot.SafetyError, match='platform_scope_redirect_required'):
        asyncio.run(pilot.execute(offline.root, RUN, offline.plan_hash, browser_factory=factory,
                                 sleep=spacing, clock=offline.clock.now))
    expected = 1 if phase == 'first_spacing' else 6
    state = current(offline)
    assert fetch_count == state['request_count'] == expected
    assert state['status'] == 'platform_stopped'
    assert state['last_error'] == 'platform_scope_redirect_required'
    assert (offline.main / 'PLATFORM_STOP').is_file()
    replayed = pilot.replay(offline.root, RUN, offline.plan_hash)
    assert replayed['status'] == 'platform_stopped' and replayed['requests_consumed'] == expected
    assert page.handler is None
