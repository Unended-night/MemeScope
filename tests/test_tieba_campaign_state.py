"""Pure offline state regressions; no SDK, production DB, corpus or network I/O.

Run: .venv/Scripts/python.exe -B -m pytest --noconftest -p no:cacheprovider
     tests/test_tieba_campaign_state.py -q
"""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from scripts import tieba_campaign_state as campaign


def sha(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def catalog(words=('alpha',)):
    return [{'id': f'm{i:03d}', 'name': f'definition-{i:03d}',
             'aliases': [words[i % len(words)]]} for i in range(150)]


def initial(words=('alpha',)):
    rows = catalog(words)
    return campaign.initial_state(rows, campaign._original_plan(rows), catalog_sha256=sha('catalog bytes'))


def report(**extra):
    return {'mode': 'apply', 'window': list(campaign.WINDOW),
            'timezone': campaign.TIMEZONE, 'catalog_count': 150, 'receipt_count': 1,
            'inserted_records': 0, 'existing_records': 0, **extra}


def saved_event(task, *, thread_ids=None, has_more=False, parsed_count=None,
                fingerprint=None, truncated=False, empty_confirmed=False):
    if thread_ids is None:
        thread_ids = ['100'] if task['kind'] == 'search' else []
    if parsed_count is None:
        parsed_count = len(thread_ids) if task['kind'] == 'search' else 1
    return {'type': 'receipt_saved', 'task_id': task['task_id'], 'durable': True,
            'receipt': {'path': f"receipts/{task['task_id']}.json", 'sha256': sha(task['task_id'])},
            'outcome': {'fingerprint': fingerprint or sha(f"{task['kind']}-{task['thread_id']}-{task['page']}"),
                        'parsed_count': parsed_count, 'has_more': has_more,
                        'thread_ids': thread_ids, 'truncated': truncated,
                        'empty_confirmed': empty_confirmed}}


def imported_event(event, *, expected_receipt_count=1, **extra):
    return {'type': 'receipt_imported', 'task_id': event['task_id'],
            'receipt_sha256': event['receipt']['sha256'],
            'expected_receipt_count': expected_receipt_count, 'report': report(**extra)}


def commit(state, task, **kwargs):
    event = saved_event(task, **kwargs)
    return campaign.state_transition(campaign.state_transition(state, event), imported_event(event))


def first_query(state):
    return state['queries']['q0001']


def test_original_plan_matches_actual_weibo_function_without_import_side_effects():
    source = Path(__file__).resolve().parents[1] / 'scripts/run_weibo_year.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'keyword_plan')
    namespace = {}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)
    rows = catalog(tuple(f'word-{i:03d}' for i in range(150)))
    rows[0]['aliases'] = [' Alpha ', 'AlphaXYZ', 'Beta', 'excluded(foo)', 'slash/term', 'Beta']
    rows[1]['aliases'] = ['alpha', 'gamma']
    rows[2]['aliases'] = ['（excluded）']
    expected = namespace['keyword_plan'](rows)
    assert campaign._original_plan(rows) == expected
    state = campaign.initial_state(rows, expected, catalog_sha256=sha('original bytes'))
    assert state['frozen']['query_plan'] == expected
    assert state['frozen']['query_plan'][0] == {'keyword': 'Alpha', 'meme_ids': ['m000', 'm001']}
    assert any(row['keyword'] == 'definition-002' for row in expected)
    assert state['frozen']['catalog_ids'] == [f'm{i:03d}' for i in range(150)]


def test_module_imports_only_pure_standard_library_dependencies():
    tree = ast.parse(Path(campaign.__file__).read_text(encoding='utf-8'))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add(node.module)
    assert imports == {'__future__', 'copy', 'hashlib', 'json', 're'}


def test_freeze_rejects_small_batches_or_missing_queries_or_changed_mapping():
    rows = catalog(('alpha', 'beta'))
    plan = campaign._original_plan(rows)
    with pytest.raises(ValueError, match='150'):
        campaign.initial_state(rows[:149], plan, catalog_sha256=sha('x'))
    with pytest.raises(ValueError, match='complete_original'):
        campaign.initial_state(rows, plan[:1], catalog_sha256=sha('x'))
    changed = deepcopy(plan)
    changed[0]['meme_ids'] = changed[0]['meme_ids'][:-1]
    with pytest.raises(ValueError, match='complete_original'):
        campaign.initial_state(rows, changed, catalog_sha256=sha('x'))
    duplicate_ids = deepcopy(rows)
    duplicate_ids[1]['id'] = duplicate_ids[0]['id']
    with pytest.raises(ValueError, match='distinct'):
        campaign.initial_state(duplicate_ids, plan, catalog_sha256=sha('x'))


def test_freeze_is_copied_and_resume_checks_content_bytes_and_query_mapping():
    rows = catalog(('alpha', 'beta'))
    plan = campaign._original_plan(rows)
    state = campaign.initial_state(rows, plan, catalog_sha256=sha('x'))
    original = deepcopy(state)
    campaign.validate_frozen(state, rows, plan, catalog_sha256=sha('x'))
    rows[0]['name'] = 'changed non-query definition'
    with pytest.raises(ValueError, match='resume_requires'):
        campaign.validate_frozen(state, rows, plan, catalog_sha256=sha('x'))
    with pytest.raises(ValueError, match='resume_requires'):
        campaign.validate_frozen(state, catalog(('alpha', 'beta')), plan, catalog_sha256=sha('other bytes'))
    plan[0]['meme_ids'].clear()
    assert state == original
    broken = deepcopy(state)
    broken['queries']['q0001']['meme_ids'].pop()
    with pytest.raises(ValueError, match='mapping_changed'):
        campaign.next_task(broken)
    broken = deepcopy(state)
    broken['frozen']['catalog_ids'].pop()
    with pytest.raises(ValueError, match='frozen_campaign_changed'):
        campaign.completion_summary(broken)


def test_round_robin_reaches_every_keyword_before_revisiting_hot_keyword():
    state = initial(tuple(f'word-{i:03d}' for i in range(150)))
    visited = []
    for i in range(150):
        before = deepcopy(state)
        state, task = campaign.next_task(state)
        assert before['in_flight'] is None
        assert task['kind'] == 'search' and task['page'] == 1
        visited.append(task['keyword'])
        # Frequent first query still cannot consume a second request this round.
        state = commit(state, task, has_more=True, thread_ids=[str(1000 + i)])
    assert visited == [f'word-{i:03d}' for i in range(150)]
    state, task = campaign.next_task(state)
    assert task['query_id'] == 'q0001' and task['kind'] == 'detail'
    state = commit(state, task, has_more=True)
    _, task = campaign.next_task(state)
    assert task['query_id'] == 'q0002'


def test_checkpoint_waits_for_durable_save_and_actual_apply():
    state, task = campaign.next_task(initial())
    before = deepcopy(state)
    event = saved_event(task, has_more=True)
    with pytest.raises(ValueError, match='saved_receipt'):
        campaign.state_transition(state, imported_event(event))
    not_durable = {**event, 'durable': False}
    with pytest.raises(ValueError, match='durably_saved'):
        campaign.state_transition(state, not_durable)
    saved = campaign.state_transition(state, event)
    assert state == before
    assert first_query(saved)['search'] == first_query(before)['search']
    assert first_query(saved)['candidate_threads'] == []
    assert saved['threads'] == {}
    for bad_report in (report(mode='dry-run'), report(catalog_count=149), report(receipt_count=2),
                       report(window=['wrong', 'window']), report(timezone='UTC')):
        ack = {**imported_event(event), 'report': bad_report}
        with pytest.raises(ValueError, match='successful_apply_report'):
            campaign.state_transition(saved, ack)
    with pytest.raises(ValueError, match='digest_mismatch'):
        campaign.state_transition(saved, {**imported_event(event), 'receipt_sha256': sha('wrong')})
    done = campaign.state_transition(saved, imported_event(event))
    assert first_query(done)['search']['next_page'] == 2
    assert first_query(done)['search']['status'] == 'pending'
    assert first_query(done)['candidate_threads'] == ['100']
    assert done['threads']['100']['status'] == 'pending'
    assert done['window_complete'] is False


def test_detail_import_accepts_cumulative_same_thread_receipts_with_exact_expected_count():
    state, task = campaign.next_task(initial())
    state = commit(state, task)
    state, task = campaign.next_task(state)
    state = commit(state, task, has_more=True)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail' and task['page'] == 2
    event = saved_event(task)
    saved = campaign.state_transition(state, event)
    with pytest.raises(ValueError, match='successful_apply_report'):
        campaign.state_transition(saved, imported_event(event, expected_receipt_count=2, receipt_count=1))
    with pytest.raises(ValueError, match='successful_apply_report'):
        campaign.state_transition(saved, imported_event(event, expected_receipt_count=2, receipt_count=True))
    committed = campaign.state_transition(saved, imported_event(event, expected_receipt_count=2, receipt_count=2))
    receipt = committed['receipts'][task['task_id']]
    assert receipt['expected_receipt_count'] == 2
    assert receipt['import_report']['receipt_count'] == 2
    assert committed['threads']['100']['status'] == 'done'
    assert campaign.state_transition(committed, imported_event(event, expected_receipt_count=2,
                                                             receipt_count=2, existing_records=9)) == committed
    with pytest.raises(ValueError, match='conflicting_import_receipt_count'):
        campaign.state_transition(committed, imported_event(event))


@pytest.mark.parametrize('expected', [None, 0, -1, True, '1', 2])
def test_search_import_requires_explicit_single_receipt_expected_count(expected):
    state, task = campaign.next_task(initial())
    event = saved_event(task)
    saved = campaign.state_transition(state, event)
    with pytest.raises(ValueError, match='explicit_expected_receipt_count'):
        campaign.state_transition(saved, imported_event(event, expected_receipt_count=expected))


def test_confirmed_empty_search_can_end_visible_scope_only_after_import():
    state, task = campaign.next_task(initial())
    event = saved_event(task, thread_ids=[], parsed_count=0, has_more=False, empty_confirmed=True)
    saved = campaign.state_transition(state, event)
    assert first_query(saved)['search']['status'] == 'pending'
    done = campaign.state_transition(saved, imported_event(event))
    assert first_query(done)['search']['status'] == 'done'
    assert first_query(done)['search']['visible_end'] is True
    assert first_query(done)['candidate_threads'] == []
    summary = campaign.completion_summary(done)
    assert summary['search_visible_end'] is True and summary['visible_work_done'] is True
    assert summary['window_complete'] is False
    assert len(summary['memes']) == 150
    assert campaign.next_task(done)[1] is None


@pytest.mark.parametrize('has_more,truncated', [(None, False), (True, False), (False, True)])
def test_confirmed_empty_still_requires_explicit_end_and_no_platform_truncation(has_more, truncated):
    state, task = campaign.next_task(initial())
    state = commit(state, task, thread_ids=[], parsed_count=0, has_more=has_more,
                   empty_confirmed=True, truncated=truncated)
    assert first_query(state)['search']['status'] == 'limited'
    assert first_query(state)['search']['visible_end'] is False
    assert first_query(state)['search']['next_page'] == 1


def test_empty_confirmation_is_not_an_escape_for_nonempty_or_detail_parse():
    state, task = campaign.next_task(initial())
    with pytest.raises(ValueError, match='empty_search_response'):
        campaign.state_transition(state, saved_event(task, empty_confirmed=True))
    with pytest.raises(ValueError, match='empty_confirmed_requires_boolean'):
        campaign.state_transition(state, saved_event(task, thread_ids=[], empty_confirmed='true'))
    state = commit(state, task)
    state, task = campaign.next_task(state)
    with pytest.raises(ValueError, match='empty_search_response'):
        campaign.state_transition(state, saved_event(task, parsed_count=0, empty_confirmed=True))


def test_restart_receipt_replay_is_idempotent_before_and_after_checkpoint():
    reserved, task = campaign.next_task(initial())
    saved = saved_event(task, has_more=True)
    # Crash after durable receipt+event, before updating the state file.
    recovered = json.loads(json.dumps(reserved))
    recovered = campaign.state_transition(recovered, saved)
    recovered_again = campaign.state_transition(recovered, saved)
    assert recovered_again == recovered
    restarted, task = campaign.next_task(json.loads(json.dumps(recovered)))
    assert restarted == recovered
    assert task['action'] == 'replay_import'
    assert task['receipt'] == saved['receipt']
    # Import committed, process crashed before checkpoint: idempotent DB replay.
    committed = campaign.state_transition(recovered, imported_event(saved, existing_records=7))
    duplicate = campaign.state_transition(committed, imported_event(saved, inserted_records=7))
    duplicate = campaign.state_transition(duplicate, saved)
    assert duplicate == committed
    assert len(first_query(duplicate)['search']['read_pages']) == 1
    assert len(first_query(duplicate)['discoveries']['100']) == 1
    altered = deepcopy(saved)
    altered['outcome']['has_more'] = False
    with pytest.raises(ValueError, match='conflicting_receipt_replay'):
        campaign.state_transition(duplicate, altered)
    altered = deepcopy(saved)
    altered['receipt']['sha256'] = sha('replacement receipt')
    with pytest.raises(ValueError, match='conflicting_receipt_replay'):
        campaign.state_transition(duplicate, altered)


@pytest.mark.parametrize('options,reason', [
    ({'has_more': None}, 'unknown_has_more'),
    ({'thread_ids': [], 'parsed_count': 0, 'has_more': False}, 'empty_parse'),
    ({'thread_ids': [], 'parsed_count': 2, 'has_more': False}, 'no_parsed_thread_ids'),
    ({'has_more': False, 'truncated': True}, 'platform_truncation'),
])
def test_uncertain_search_never_becomes_done(options, reason):
    state, task = campaign.next_task(initial())
    state = commit(state, task, **options)
    search = first_query(state)['search']
    assert search['status'] == 'limited'
    assert search['reason'] == reason
    assert search['next_page'] == 1
    assert search['visible_end'] is False
    assert campaign.completion_summary(state)['search_visible_end'] is False
    assert state['window_complete'] is False


@pytest.mark.parametrize('has_more', [0, 1, 'false', 'true', [], {}])
def test_boolean_pagination_is_not_coerced(has_more):
    state, task = campaign.next_task(initial())
    with pytest.raises(ValueError, match='explicit_boolean'):
        campaign.state_transition(state, saved_event(task, has_more=has_more))


def test_repeated_page_overrides_explicit_false_and_retains_fingerprints():
    state, task = campaign.next_task(initial())
    same = sha('same search result body')
    state = commit(state, task, has_more=True, fingerprint=same)
    state, detail = campaign.next_task(state)
    state = commit(state, detail)
    state, task = campaign.next_task(state)
    assert task['page'] == 2 and task['kind'] == 'search'
    state = commit(state, task, has_more=False, fingerprint=same)
    search = first_query(state)['search']
    assert search['next_page'] == 2
    assert search['status'] == 'limited' and search['reason'] == 'repeated_page'
    assert [row['page'] for row in search['read_pages']] == [1, 2]
    assert search['visible_end'] is False
    assert len(first_query(state)['discoveries']['100']) == 2


def test_missing_has_more_is_unknown_not_false():
    state, task = campaign.next_task(initial())
    event = saved_event(task)
    del event['outcome']['has_more']
    state = campaign.state_transition(state, event)
    state = campaign.state_transition(state, imported_event(event))
    assert first_query(state)['search']['reason'] == 'unknown_has_more'


def test_shared_detail_cache_preserves_both_query_discoveries_without_reread():
    state = initial(('alpha', 'beta'))
    for qid in ('q0001', 'q0002'):
        state, task = campaign.next_task(state)
        assert task['kind'] == 'search' and task['query_id'] == qid
        state = commit(state, task, thread_ids=['100'])
    assert len(state['threads']) == 1
    assert state['threads']['100']['discovered_by'] == ['q0001', 'q0002']
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail' and task['page'] == 1
    state = commit(state, task, has_more=False)
    state, no_task = campaign.next_task(state)
    assert no_task is None
    summary = campaign.completion_summary(state)
    assert summary['visible_work_done'] is True
    assert summary['search_visible_end'] is True
    assert summary['window_complete'] is False
    assert len(state['threads']['100']['read_pages']) == 1
    for query in state['queries'].values():
        assert query['discoveries']['100'][0]['receipt_sha256']
    assert all(row['queries'][0]['details']['threads']['100']['status'] == 'done' for row in summary['memes'])


def test_completed_search_and_pending_detail_are_independent():
    state, task = campaign.next_task(initial())
    state = commit(state, task, has_more=False)
    summary = campaign.completion_summary(state)
    row = summary['memes'][0]['queries'][0]
    assert row['search']['status'] == 'done'
    assert row['details']['status'] == 'pending'
    assert row['status'] == 'pending' and summary['visible_work_done'] is False
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail'
    state = commit(state, task, has_more=True)
    assert first_query(state)['search']['status'] == 'done'
    assert state['threads']['100']['next_page'] == 2
    _, task = campaign.next_task(state)
    assert task['kind'] == 'detail' and task['page'] == 2


def test_limited_search_still_drains_details_and_does_not_finish_query():
    state, task = campaign.next_task(initial())
    state = commit(state, task, has_more=None)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail'
    state = commit(state, task)
    state, task = campaign.next_task(state)
    assert task is None
    row = campaign.completion_summary(state)['memes'][0]['queries'][0]
    assert row['search']['status'] == 'limited'
    assert row['details']['status'] == 'done'
    assert row['status'] == 'limited'
    assert campaign.completion_summary(state)['visible_work_done'] is False


def test_detail_unknown_page_never_done_and_search_can_continue():
    state, task = campaign.next_task(initial())
    state = commit(state, task, has_more=True)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail'
    state = commit(state, task, has_more=None)
    assert state['threads']['100']['status'] == 'limited'
    state, task = campaign.next_task(state)
    assert task['kind'] == 'search' and task['page'] == 2


@pytest.mark.parametrize('options,reason', [
    ({'has_more': None}, 'unknown_has_more'),
    ({'parsed_count': 0, 'has_more': False}, 'empty_parse'),
    ({'has_more': False, 'truncated': True}, 'platform_truncation'),
])
def test_detail_uncertainty_never_marks_visible_end(options, reason):
    state, task = campaign.next_task(initial())
    state = commit(state, task)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail'
    state = commit(state, task, **options)
    detail = state['threads']['100']
    assert detail['status'] == 'limited' and detail['reason'] == reason
    assert detail['visible_end'] is False and detail['next_page'] == 1
    row = campaign.completion_summary(state)['memes'][0]['queries'][0]
    assert row['search']['search_visible_end'] is True
    assert row['status'] == 'limited'


def test_repeated_detail_page_does_not_complete_and_explicit_retry_preserves_cache():
    state, task = campaign.next_task(initial())
    state = commit(state, task)
    state, task = campaign.next_task(state)
    state = commit(state, task, has_more=True, fingerprint=sha('same detail'))
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail' and task['page'] == 2
    state = commit(state, task, has_more=False, fingerprint=sha('same detail'))
    assert state['threads']['100']['reason'] == 'repeated_page'
    state = campaign.state_transition(state, {'type': 'retry', 'kind': 'detail', 'thread_id': '100'})
    assert len(state['threads']['100']['read_pages']) == 2
    state, task = campaign.next_task(state)
    state = commit(state, task, has_more=False, fingerprint=sha('new final detail'))
    assert state['threads']['100']['status'] == 'done'
    assert state['threads']['100']['next_page'] == 3
    with pytest.raises(ValueError, match='only_limited_or_error'):
        campaign.state_transition(state, {'type': 'retry', 'kind': 'detail', 'thread_id': '100'})


def test_late_query_discovery_reuses_already_completed_shared_details():
    state = initial(('alpha', 'beta'))
    state, task = campaign.next_task(state)
    state = commit(state, task, thread_ids=['100'])
    state, task = campaign.next_task(state)
    state = commit(state, task, thread_ids=['200'], has_more=True)
    state, task = campaign.next_task(state)
    assert task['thread_id'] == '100'
    state = commit(state, task)
    state, task = campaign.next_task(state)
    assert task['thread_id'] == '200'
    state = commit(state, task)
    state, task = campaign.next_task(state)
    assert task['query_id'] == 'q0002' and task['kind'] == 'search' and task['page'] == 2
    state = commit(state, task, thread_ids=['100'])
    assert state['threads']['100']['discovered_by'] == ['q0001', 'q0002']
    assert state['queries']['q0002']['candidate_threads'] == ['200', '100']
    assert campaign.next_task(state)[1] is None
    assert len(state['threads']['100']['read_pages']) == 1
    assert campaign.completion_summary(state)['visible_work_done'] is True
    assert campaign.completion_summary(state)['window_complete'] is False


def test_detail_threads_rotate_and_search_is_not_starved():
    state, task = campaign.next_task(initial())
    state = commit(state, task, thread_ids=['100', '200'], has_more=True)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail' and task['thread_id'] == '100'
    state = commit(state, task, has_more=True)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'search' and task['page'] == 2
    state = commit(state, task, has_more=True)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail' and task['thread_id'] == '200' and task['page'] == 1


def test_pause_budget_preserves_pending_state_and_reservation_across_restart():
    state, task = campaign.next_task(initial(('alpha', 'beta')))
    before = deepcopy(state)
    paused = campaign.state_transition(state, {'type': 'pause', 'reason': 'budget'})
    paused, nothing = campaign.next_task(paused)
    assert nothing is None
    assert paused['queries'] == before['queries']
    assert paused['in_flight'] == before['in_flight']
    assert paused['window_complete'] is False
    resumed = campaign.state_transition(json.loads(json.dumps(paused)), {'type': 'resume'})
    resumed, again = campaign.next_task(resumed)
    assert again == task and again['action'] == 'fetch'
    assert resumed == before


def test_failure_does_not_advance_and_explicit_retry_keeps_other_queries_fair():
    state, task = campaign.next_task(initial(('alpha', 'beta')))
    state = campaign.state_transition(state, {'type': 'task_failed', 'task_id': task['task_id'], 'reason': 'transport'})
    assert first_query(state)['search']['status'] == 'error'
    assert first_query(state)['search']['next_page'] == 1
    state = campaign.state_transition(state, {'type': 'retry', 'kind': 'search', 'query_id': 'q0001'})
    state, next_one = campaign.next_task(state)
    assert next_one['query_id'] == 'q0002'
    state = commit(state, next_one)
    state, retried = campaign.next_task(state)
    assert retried['query_id'] == 'q0001' and retried['page'] == 1
    assert retried['task_id'] != task['task_id']
    saved = campaign.state_transition(state, saved_event(retried))
    with pytest.raises(ValueError, match='replayed_not_failed'):
        campaign.state_transition(saved, {'type': 'task_failed', 'task_id': retried['task_id'], 'reason': 'import error'})
    assert campaign.next_task(saved)[1]['action'] == 'replay_import'


def test_retry_limited_page_preserves_evidence_and_can_resolve_unknown_pagination():
    state, task = campaign.next_task(initial())
    fingerprint = sha('same body, now pagination is known')
    state = commit(state, task, has_more=None, fingerprint=fingerprint)
    state = campaign.state_transition(state, {'type': 'retry', 'kind': 'search', 'query_id': 'q0001'})
    assert len(first_query(state)['search']['read_pages']) == 1
    state, task = campaign.next_task(state)
    assert task['kind'] == 'detail'
    state = commit(state, task)
    state, task = campaign.next_task(state)
    assert task['kind'] == 'search' and task['page'] == 1
    state = commit(state, task, has_more=False, fingerprint=fingerprint)
    assert first_query(state)['search']['status'] == 'done'
    assert len(first_query(state)['search']['read_pages']) == 2


def test_summary_maps_all_150_ids_to_all_queries_including_shared_aliases():
    rows = catalog()
    rows[0]['aliases'] = ['alpha', 'beta']
    rows[1]['aliases'] = ['alpha', 'gamma']
    state = campaign.initial_state(rows, campaign._original_plan(rows), catalog_sha256=sha('catalog bytes'))
    summary = campaign.completion_summary(state)
    assert len(summary['memes']) == summary['catalog_count'] == 150
    assert [row['meme_id'] for row in summary['memes']] == [row['id'] for row in rows]
    by_id = {row['meme_id']: row for row in summary['memes']}
    assert {row['keyword'] for row in by_id['m000']['queries']} == {'alpha', 'beta'}
    assert {row['keyword'] for row in by_id['m001']['queries']} == {'alpha', 'gamma'}
    assert len(by_id['m149']['queries']) == 1
    assert all(row['window_complete'] is False for row in summary['memes'])
    assert summary['window_complete'] is False
    assert summary['window'] == ['2025-10-26', '2026-10-25']
    assert summary['timezone'] == 'Asia/Shanghai'


def test_json_roundtrip_with_sorted_keys_retains_schedule_and_summary_purity():
    state = initial(tuple(f'word-{i:03d}' for i in range(150)))
    before = deepcopy(state)
    snapshot = json.loads(json.dumps(state, sort_keys=True))
    first, task = campaign.next_task(state)
    other, other_task = campaign.next_task(snapshot)
    assert state == before
    assert first == other and task == other_task
    summary = campaign.completion_summary(first)
    summary['memes'][0]['queries'][0]['meme_ids'].clear()
    assert first_query(first)['meme_ids']
    with pytest.raises(ValueError, match='completeness'):
        campaign.completion_summary({**first, 'window_complete': True})
