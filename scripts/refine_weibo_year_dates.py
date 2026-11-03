"""Plan/apply honest daily refinement of pending annual search intervals.

Offline only: no browser, requests or corpus writes. Existing parent observations
remain intact; every replacement partition covers the entire parent interval.
A finer schedule is not new evidence and does not mark any day/month complete.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import date, datetime, time, timedelta
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_weibo_year as year


def eligible_state(state):
    if state.get('campaign_id') != year.CAMPAIGN:
        raise ValueError('unexpected_campaign')
    if state.get('status') != 'paused' or state.get('in_flight') is not None:
        raise ValueError('clean_pause_required')
    if state.get('last_error'):
        raise ValueError('unresolved_error_requires_review')


def refine(state, keywords, days):
    """Return a copy and plan; no production side effects, including on failure."""
    eligible_state(state)
    keywords = sorted(set(keywords))
    days = sorted({date.fromisoformat(value) for value in days})
    if not keywords or not days:
        raise ValueError('explicit_keywords_and_dates_required')
    known = {entry['keyword'] for entry in state['keywords']}
    if not set(keywords) <= known:
        raise ValueError('keyword_not_in_original_plan')
    if any(not year.START <= day <= year.END for day in days):
        raise ValueError('date_outside_frozen_year')
    result = deepcopy(state)
    identifiers = {item['id'] for item in result['tasks']}
    if len(identifiers) != len(result['tasks']):
        raise ValueError('duplicate_existing_task_ids')
    changes, skipped = [], []
    for parent in list(result['tasks']):
        if parent['keyword'] not in keywords or parent['status'] == 'split':
            continue
        begin, end = (datetime.fromisoformat(parent[key]) for key in ('start_at', 'end_at'))
        if begin.utcoffset() != timedelta(hours=8) or end.utcoffset() != timedelta(hours=8):
            raise ValueError('unexpected_task_timezone')
        requested = [datetime.combine(day, time(), year.TZ) for day in days
                     if begin.date() <= day < end.date()]
        if not requested:
            continue
        if parent['status'] != 'pending' or parent.get('error'):
            skipped.append({'task_id': parent['id'], 'reason': 'not_clean_pending',
                            'status': parent['status']})
            continue
        if begin.timetz().replace(tzinfo=None) != time() or end.timetz().replace(tzinfo=None) != time():
            raise ValueError('only_midnight_aligned_intervals_supported')
        cuts = {begin, end}
        for point in requested:
            cuts.add(point)
            cuts.add(min(point + timedelta(days=1), end))
        cuts = sorted(cuts)
        if len(cuts) == 2:
            skipped.append({'task_id': parent['id'], 'reason': 'already_daily'})
            continue
        children = []
        for lo, hi in zip(cuts, cuts[1:]):
            child = year.task(parent['keyword'], lo, hi, len(result['tasks']) + len(children), parent['id'])
            if child['id'] in identifiers:
                raise ValueError('child_identity_conflict')
            identifiers.add(child['id'])
            child['schedule_reason'] = 'targeted_date_refinement'
            child['target_day'] = lo.date().isoformat() if (hi-lo).days == 1 and lo.date() in days else None
            children.append(child)
        parent['status'] = 'split'
        parent['split_reason'] = 'targeted_date_refinement'
        result['tasks'].extend(children)
        changes.append({'parent_id': parent['id'], 'keyword': parent['keyword'],
                        'preserved_parent_pages': parent['pages'],
                        'children': [{'id': child['id'], 'start_at': child['start_at'],
                                      'end_at': child['end_at'], 'target_day': child['target_day']}
                                     for child in children]})
    # Original queue compares (pages, order). Put only the new target-day first
    # pages ahead of other new partitions, without changing historical ordering.
    added = result['tasks'][len(state['tasks']):]
    ordered = sorted(added, key=lambda child: (not bool(child['target_day']), child['start_at'], child['keyword']))
    for index, child in enumerate(ordered, start=len(state['tasks'])):
        child['order'] = index
    report = {'keywords': keywords, 'target_days': [day.isoformat() for day in days],
              'first_page_priority_task_ids': [child['id'] for child in ordered if child['target_day']],
              'parents_refined': len(changes), 'children_added': sum(len(c['children']) for c in changes),
              'changes': changes, 'skipped': skipped,
              'new_requests': 0, 'new_posts': 0,
              'methodology': 'Targeted dates change sampling effort; not random sampling, new evidence, or full coverage.'}
    return result, report


def make_plan(raw, keywords, days):
    _, report = refine(json.loads(raw), keywords, days)
    return {'version': 1, 'campaign_id': year.CAMPAIGN,
            'state_sha256': hashlib.sha256(raw).hexdigest(), **report}


def apply_plan(plan, folder=year.FOLDER, state_path=year.STATE):
    """Hold the campaign lock; refuse stale plans and all platform-stop states."""
    import msvcrt
    folder, state_path = Path(folder), Path(state_path)
    if plan.get('version') != 1 or plan.get('campaign_id') != year.CAMPAIGN:
        raise ValueError('unexpected_refinement_plan')
    with (folder / 'runner.lock').open('r+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            if os.path.lexists(folder / year.PLATFORM_STOP_NAME):
                raise ValueError('platform_stop_requires_review')
            if not (folder / 'STOP').is_file():
                raise ValueError('stop_marker_required_during_refinement')
            raw = state_path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != plan['state_sha256']:
                raise ValueError('stale_plan_state_changed')
            result, report = refine(json.loads(raw), plan['keywords'], plan['target_days'])
            if report['changes'] != plan['changes']:
                raise ValueError('plan_does_not_match_recomputed_changes')
            if not report['parents_refined']:
                raise ValueError('nothing_to_refine')
            attempt = uuid.uuid4().hex
            recovery = folder / 'schedule_refinements' / attempt
            recovery.mkdir(parents=True, exist_ok=False)
            with (recovery / 'state-before.json').open('xb') as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            year.atomic_json(recovery / 'plan.json', plan)
            result.setdefault('schedule_refinements', []).append({
                'id': attempt, 'at': year.now(), 'reason': 'targeted_date_refinement',
                'state_before_sha256': plan['state_sha256'], 'keywords': plan['keywords'],
                'target_days': plan['target_days'], 'parents_refined': report['parents_refined'],
                'children_added': report['children_added']})
            from collections import Counter
            result['task_status_counts'] = dict(Counter(item['status'] for item in result['tasks']))
            result['updated_at'] = year.now()
            year.atomic_json(state_path, result)
            return {'applied': True, 'backup_directory': str(recovery), **report}
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keyword', action='append', default=[])
    parser.add_argument('--day', action='append', default=[])
    parser.add_argument('--out', type=Path)
    parser.add_argument('--apply-plan', type=Path)
    args = parser.parse_args()
    if args.apply_plan:
        if args.keyword or args.day or args.out:
            parser.error('--apply-plan cannot be combined with planning arguments')
        result = apply_plan(json.loads(args.apply_plan.read_text(encoding='utf-8')))
    else:
        if args.out is None:
            parser.error('planning requires a new --out file')
        result = make_plan(year.STATE.read_bytes(), args.keyword, args.day)
        with args.out.open('x', encoding='utf-8') as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
