from copy import deepcopy
from datetime import datetime, timedelta
import json

import pytest

from backend import annual, store
from scripts import run_weibo_year as year
from scripts import refine_weibo_year_dates as ref


def state_for_test():
    begin = datetime(2026, 3, 1, tzinfo=year.TZ)
    task = year.task('人机', begin, begin.replace(month=4), 0)
    task.update(page=5, pages=4, posts=40, last_fingerprint='old-evidence')
    return {'campaign_id': year.CAMPAIGN, 'status': 'paused', 'in_flight': None,
            'last_error': None, 'keywords': [{'keyword': '人机', 'meme_ids': ['m001']}],
            'tasks': [task], 'request_count': 100, 'imported_posts': 999,
            'window_complete': False}


def test_partition_preserves_evidence_and_exact_interval():
    state = state_for_test()
    original = deepcopy(state)
    result, plan = ref.refine(state, ['人机'], ['2026-03-03', '2026-03-10'])
    assert state == original
    parent, *children = result['tasks']
    assert parent['status'] == 'split'
    for key in ('page', 'pages', 'posts', 'last_fingerprint'):
        assert parent[key] == original['tasks'][0][key]
    assert result['request_count'] == 100 and result['imported_posts'] == 999
    assert not result['window_complete']
    assert children[0]['start_at'] == parent['start_at']
    assert children[-1]['end_at'] == parent['end_at']
    assert all(a['end_at'] == b['start_at'] for a, b in zip(children, children[1:]))
    assert sum((datetime.fromisoformat(c['end_at'])-datetime.fromisoformat(c['start_at'])).days for c in children) == 31
    assert all(c['parent'] == parent['id'] and c['pages'] == 0 and c['page'] == 1 for c in children)
    assert {c['target_day'] for c in children if c['target_day']} == {'2026-03-03', '2026-03-10'}
    assert plan['new_requests'] == plan['new_posts'] == 0
    selected = sorted(children, key=lambda child: (child['pages'], child['order']))[:2]
    assert {c['target_day'] for c in selected} == {'2026-03-03', '2026-03-10'}
    repeated, second = ref.refine(result, ['人机'], ['2026-03-03', '2026-03-10'])
    assert repeated == result and second['parents_refined'] == 0


@pytest.mark.parametrize('change', [
    {'status': 'running'}, {'status': 'needs_verification'},
    {'in_flight': {'id': 'unknown'}}, {'last_error': 'network_error'},
    {'campaign_id': 'different-year'},
])
def test_refuse_unsettled_states(change):
    state = state_for_test()
    state.update(change)
    with pytest.raises(ValueError):
        ref.refine(state, ['人机'], ['2026-03-03'])


@pytest.mark.parametrize('keywords,days', [
    (['unknown'], ['2026-03-03']), ([], ['2026-03-03']), (['人机'], []),
    (['人机'], ['2025-10-25']), (['人机'], ['2026-10-26']), (['人机'], ['not-a-date']),
])
def test_reject_outside_plan(keywords, days):
    with pytest.raises(ValueError):
        ref.refine(state_for_test(), keywords, days)


@pytest.mark.parametrize('status', ['error', 'capped', 'visible_end'])
def test_never_rewrite_resolved_or_failed_leaf(status):
    state = state_for_test()
    state['tasks'][0]['status'] = status
    result, report = ref.refine(state, ['人机'], ['2026-03-03'])
    assert result == state and report['parents_refined'] == 0


def test_six_targets_are_first_pages_under_original_scheduler():
    state = state_for_test()
    state['keywords'].append({'keyword': '牛马', 'meme_ids': ['m028']})
    state['tasks'] = []
    for month in (3, 6, 8):
        for keyword in ('牛马', '人机'):
            begin = datetime(2026, month, 1, tzinfo=year.TZ)
            item = year.task(keyword, begin, begin.replace(month=month+1), len(state['tasks']))
            item.update(page=5, pages=4)
            state['tasks'].append(item)
    result, report = ref.refine(state, ['人机', '牛马'], ['2026-03-03', '2026-06-02', '2026-08-02'])
    selected = []
    for _ in range(6):
        item = min((t for t in result['tasks'] if t['status'] == 'pending'), key=lambda t: (t['pages'], t['order']))
        assert item['target_day'] and item['page'] == 1
        selected.append(item['id'])
        item.update(page=2, pages=1)
    assert selected == report['first_page_priority_task_ids']
    assert len(set(selected)) == 6


def test_daily_sample_does_not_mark_month_complete():
    result, _ = ref.refine(state_for_test(), ['人机'], ['2026-03-03'])
    daily = next(t for t in result['tasks'] if t.get('target_day') == '2026-03-03')
    daily.update(status='visible_end', pages=1)
    catalog = [{'id': 'm001', 'name': '人机'}]
    rows, available = annual.coverage(result, catalog, [
        {'month': '2026-03', 'start_date': '2026-03-01', 'end_date': '2026-03-31'}])
    assert available and not rows[0]['months'][0]['visible_end']
    assert rows[0]['months'][0]['status'] == 'partial'


def prepared(tmp_path):
    raw = json.dumps(state_for_test(), ensure_ascii=False).encode()
    path = tmp_path/'state.json'
    path.write_bytes(raw)
    (tmp_path/'STOP').write_text('reviewed pause')
    (tmp_path/'runner.lock').write_bytes(b'0')
    return path, raw, ref.make_plan(raw, ['人机'], ['2026-03-03'])


def test_apply_backs_up_original_and_preserves_stop(tmp_path):
    path, raw, plan = prepared(tmp_path)
    result = ref.apply_plan(plan, tmp_path, path)
    from pathlib import Path
    assert (Path(result['backup_directory'])/'state-before.json').read_bytes() == raw
    saved = json.loads(path.read_bytes())
    assert saved['status'] == 'paused' and saved['in_flight'] is None
    assert saved['request_count'] == 100 and saved['imported_posts'] == 999
    assert (tmp_path/'STOP').read_text() == 'reviewed pause'
    assert saved['schedule_refinements'][0]['state_before_sha256'] == plan['state_sha256']


@pytest.mark.parametrize('scenario', ['stale', 'platform', 'no_stop', 'tampered'])
def test_apply_refuses_invalid_or_stale_plan_without_state_change(tmp_path, scenario):
    path, raw, plan = prepared(tmp_path)
    if scenario == 'stale':
        path.write_bytes(raw+b'\n')
    elif scenario == 'platform':
        (tmp_path/year.PLATFORM_STOP_NAME).write_text('verification required')
    elif scenario == 'no_stop':
        # This exact newly-created test path is the intended deletion target.
        stop = tmp_path/'STOP'
        assert stop.resolve().parent == tmp_path.resolve()
        stop.unlink()
    else:
        plan['changes'][0]['keyword'] = 'tampered'
    before = path.read_bytes()
    with pytest.raises(ValueError):
        ref.apply_plan(plan, tmp_path, path)
    assert path.read_bytes() == before
    assert not (tmp_path/'schedule_refinements').exists()
