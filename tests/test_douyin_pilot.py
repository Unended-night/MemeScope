"""Bounded collector control flow and response shape; no real platform requests."""
import asyncio
from copy import deepcopy

import pytest

from scripts import run_douyin_pilot as runner
from scripts.xhs_year import load_original_catalog, keyword_plan


def test_plan_is_small_and_uses_original_exact_aliases():
    catalog = load_original_catalog()
    plan = runner.build_plan(catalog)
    aliases = {row['keyword'] for row in keyword_plan(catalog)}
    assert 1 <= len(plan) <= 12
    assert len(set(plan)) == len(plan)
    assert set(plan) <= aliases


def test_only_own_video_caption_is_projected_and_privacy_is_kept():
    payload = {'status_code': 0, 'data': [
        {'aweme_info': {'aweme_id': '123', 'desc': '偷感', 'create_time': 1761408000,
                        'author': 'PRIVATE', 'cookie': 'SECRET'}},
        {'title': '偷感', 'desc': 'not a video'},
        {'aweme_info': {'aweme_id': '456', 'desc': 'x', 'create_time': True}},
    ]}
    rows = runner.project_response(payload, '偷感', 'a' * 64)
    assert len(rows) == 1
    assert rows[0]['desc'] == '偷感'
    assert 'PRIVATE' not in str(rows) and 'SECRET' not in str(rows)


@pytest.mark.parametrize('payload', [
    {'status_code': 0, 'word_list': ['偷感']}, {'status_code': 403, 'data': []},
    {'status_code': 0, 'data': None}, {'status_code': True, 'data': []}, {}, [],
])
def test_suggestions_unknown_shapes_and_business_refusal_are_not_search_success(payload):
    with pytest.raises(runner.PlatformStop):
        runner.project_response(payload, '偷感', 'a' * 64)


def drive(fetch, *, target=100, initial=None):
    state = {'query_index': 0, 'database_qualified_records': 0, **(initial or {})}
    events, saves = [], []
    async def pause(seconds):
        events.append(('pause', seconds))
    def checkpoint(value):
        events.append(deepcopy(value))
    def save(index, query, rows, diagnostic):
        saves.append((index, query))
        return {'database_qualified_records': len(saves)}
    asyncio.run(runner.collect_plan({'plan': ['偷感', '红温'], 'target': target}, state,
        fetch=fetch, save=save, checkpoint=checkpoint, pause=pause))
    return state, events, saves


def test_finite_network_recovery_does_not_skip_failed_query():
    calls = []
    async def fetch(query):
        calls.append(query)
        if len(calls) == 1:
            raise runner.RecoverableNetwork('net::ERR_CONNECTION_RESET')
        return [], {}
    state, events, saves = drive(fetch)
    assert calls == ['偷感', '偷感', '红温']
    recovering = next(x for x in events if isinstance(x, dict) and x['status'] == 'recovering_network')
    assert recovering['query_index'] == 0 and recovering['retry_delay_seconds'] == 15
    assert [row[1] for row in saves] == ['偷感', '红温']
    assert state['status'] == 'plan_exhausted' and state['query_index'] == 2
    assert 'retry_at_utc' not in state


def test_real_access_stop_is_never_retried_or_advanced():
    calls = []
    async def fetch(query):
        calls.append(query)
        raise runner.PlatformStop('http_429')
    state, events, saves = drive(fetch)
    assert calls == ['偷感'] and saves == []
    assert state['query_index'] == 0
    assert state['status'] == 'stopped_access_or_diagnosis'
    assert state['stop_reason'] == 'http_429'


def test_network_retry_is_finite_and_quota_is_enforced():
    calls = []
    async def broken(query):
        calls.append(query)
        raise runner.RecoverableNetwork('net::ERR_TIMED_OUT')
    state, _, _ = drive(broken)
    assert calls == ['偷感'] * 3
    assert state['status'] == 'network_recovery_exhausted' and state['query_index'] == 0
    async def good(query):
        return [], {}
    state, _, saves = drive(good, target=1)
    assert len(saves) == 1 and state['status'] == 'target_reached'


def worker(pid, parent, creation=100):
    return dict(pid=pid, parent_pid=parent, creation_date=f'/Date({creation})/',
                exact_job_verified=True, exact_script_verified=True)


def test_native_python_launcher_and_actual_worker_are_one_chain_not_two_collectors():
    snapshot = {'workers': [worker(10, 5), worker(11, 10, 110)]}
    assert runner.single_worker(snapshot, 11)
    assert not runner.single_worker(snapshot, 10)
    snapshot['workers'].append(worker(20, 5, 120))
    assert not runner.single_worker(snapshot, 11)


def test_process_identity_creation_and_job_drift_fail_closed():
    assert not runner.single_worker({'workers': [worker(10, 5, 120), worker(11, 10, 100)]}, 11)
    item = worker(10, 5)
    item['exact_job_verified'] = False
    assert not runner.single_worker({'workers': [item]}, 10)
