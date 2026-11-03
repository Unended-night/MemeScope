"""Bounded receipt-only missing-day pilot; NEVER imports records or collector code.

LIVE EXECUTION IS DISABLED pending a reviewed redirect-safe acquisition adapter.
Playwright page.route does not intercept every redirect or popup first request.
Synthetic routing tests are not evidence of pre-network redirect prevention.
Only explicitly injected offline fake factories remain usable for unit tests.

Operator sequence (after reviewed, clean main pause):
  prepare --run-id mdp-<review-id> --audit <basename.json>
  execute --run-id mdp-<review-id> --plan-sha256 <printed digest>
  replay  --run-id mdp-<review-id> --plan-sha256 <same digest>

Audit input is a fresh artifacts/<basename.json> missing_dates_snapshot, bound to
exact paused main-state bytes and original catalog. Replay never opens a browser,
never spends/refunds budget and never enables subsequent execution. A started run
cannot be resumed online: crashes require offline replay/review, not retry.
All pilot files are exclusive-create immutable snapshots under a closed run ID.
Only the existing main runner.lock and distinct PLATFORM_STOP marker are shared.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode, urlsplit, parse_qs

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Pure exact alias policy only. No store, collector, SQLite, normalization/import.
from backend.weibo_aliases import effective_aliases
from scripts.weibo_candidate_receipt import static_metadata, MetadataError

TZ = timezone(timedelta(hours=8), 'Asia/Shanghai')
CAMPAIGN = 'weibo-year-20251026-20261025'
START, END = '2025-10-26', '2026-10-25'
CATALOG_SHA256 = '272abd447e3fc76042a8252ec088214ce058047e605b801802b6f7b3c4ccd935'
PILOT_DATES = ('2026-08-02', '2026-03-03', '2026-06-02')
QUERIES = ('人机', '牛马')
MAX_NAVIGATIONS = 6
MAX_AUDIT_AGE_SECONDS = 900
PLATFORM_STOP_NAME = 'PLATFORM_STOP'
RUN_PATTERN = r'mdp-[a-z0-9][a-z0-9-]{0,47}'
SAFE_POST_FIELDS = ('id', 'text', 'date_title', 'date_text', 'likes', 'comments', 'shares', 'truncated')
SAFE_RESULT_FIELDS = ('posts', 'cards', 'no_results', 'page_count', 'http_status', 'challenge', 'login', 'final_url')


class SafetyError(RuntimeError):
    pass


def require_reviewed_live_adapter():
    # Deliberately unconditional: no CLI/environment override. Replacing this
    # requires a separately reviewed adapter and real local redirect tests.
    raise SafetyError('live_pilot_disabled_pending_redirect_safe_adapter')


def require(condition, code):
    if not condition:
        raise SafetyError(code)


def now():
    return datetime.now(TZ).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf-8')


def read_json(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise SafetyError('unreadable_or_invalid_json:' + path.name) from exc


def closed(root, *parts):
    """Reject traversal and every symlink/junction in the output path."""
    root = Path(root).absolute()
    path = root.joinpath(*parts)
    require(path.resolve() == path, 'redirected_path')
    require(path == root or root in path.parents, 'path_outside_root')
    return path


def run_folder(root, run_id):
    require(isinstance(run_id, str) and re.fullmatch(RUN_PATTERN, run_id), 'unsafe_run_id')
    return closed(root, 'data', 'weibo_missing_days', run_id)


def immutable_bytes(path, data):
    """Exclusive create + fsync. Partial files are never overwritten or retried."""
    closed(path.parent, path.name)
    with path.open('xb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def immutable_json(path, value):
    immutable_bytes(path, json_bytes(value))


@contextmanager
def campaign_lock(root):
    """Exactly main's Windows byte-zero lock; no other collector may coexist."""
    require(os.name == 'nt', 'windows_byte_lock_required')
    import msvcrt
    folder = closed(root, 'data', 'weibo_year')
    require(folder.is_dir(), 'main_folder_missing')
    # Existing file only: pilot may not create a replacement campaign lock.
    path = closed(folder, 'runner.lock')
    with path.open('r+b') as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise SafetyError('main_campaign_lock_busy') from exc
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def binding():
    return dict(campaign_id=CAMPAIGN, start_date=START, end_date=END, timezone='Asia/Shanghai',
                catalog_sha256=CATALOG_SHA256)


def validate_binding(value):
    require(isinstance(value, dict), 'invalid_binding')
    for key, expected in binding().items():
        require(value.get(key) == expected, 'binding_mismatch:' + key)


def main_guard(root, expected_state_hash=None):
    folder = closed(root, 'data', 'weibo_year')
    require(not closed(folder, PLATFORM_STOP_NAME).exists(), 'platform_stop_requires_reviewed_removal')
    require(closed(folder, 'STOP').is_file(), 'main_STOP_required')
    state_path = closed(folder, 'state.json')
    state_bytes = state_path.read_bytes()
    state = json.loads(state_bytes)
    for key in ('campaign_id', 'start_date', 'end_date', 'timezone'):
        require(state.get(key) == binding()[key], 'main_binding_mismatch:' + key)
    require(state.get('status') == 'paused', 'main_not_cleanly_paused')
    require(not state.get('in_flight'), 'main_in_flight')
    require(not state.get('last_error'), 'main_unresolved_last_error')
    require(state.get('catalog_count') == 150, 'main_catalog_count_mismatch')
    catalog_bytes = closed(root, 'data', 'catalog.json').read_bytes()
    require(digest(catalog_bytes) == CATALOG_SHA256, 'original_catalog_hash_mismatch')
    if expected_state_hash is not None:
        require(digest(state_bytes) == expected_state_hash, 'main_state_changed_since_audit')
    return state_bytes, catalog_bytes


def parse_instant(value):
    require(isinstance(value, str), 'invalid_timestamp')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise SafetyError('invalid_timestamp') from exc
    require(parsed.utcoffset() is not None, 'timestamp_timezone_required')
    return parsed


def validate_audit(audit, state_hash, at, *, fresh):
    validate_binding(audit)
    require(audit.get('audit_kind') == 'missing_dates_snapshot', 'audit_kind_mismatch')
    require(audit.get('complete') is True and audit.get('window_complete') is False,
            'audit_not_complete_or_claims_window_complete')
    require(audit.get('main_state_sha256') == state_hash, 'audit_main_state_hash_mismatch')
    missing = audit.get('missing_dates')
    require(isinstance(missing, list) and all(isinstance(d, str) for d in missing), 'invalid_missing_dates')
    require(len(set(missing)) == len(missing), 'duplicate_missing_dates')
    for day in missing:
        try:
            parsed = date.fromisoformat(day)
        except ValueError as exc:
            raise SafetyError('invalid_missing_date') from exc
        require(parsed.isoformat() == day and START <= day <= END, 'missing_date_outside_window')
    age = (parse_instant(at) - parse_instant(audit.get('generated_at'))).total_seconds()
    require(age >= 0, 'future_audit')
    if fresh:
        require(age <= MAX_AUDIT_AGE_SECONDS, 'stale_audit')


def alias_rows(catalog):
    require(isinstance(catalog, list) and len(catalog) == 150, 'catalog_must_have_150_definitions')
    rows = []
    for item in catalog:
        require(isinstance(item, dict) and isinstance(item.get('id'), str)
                and isinstance(item.get('aliases'), list), 'invalid_catalog_entry')
        aliases = list(dict.fromkeys(a.casefold() for a in effective_aliases(item)
                                    if isinstance(a, str) and a and not any(c in a for c in '/／（）()')))
        rows.append({'meme_id': item['id'], 'aliases': aliases})
    require(len({r['meme_id'] for r in rows}) == 150, 'duplicate_definition_id')
    require(all(any(q in r['aliases'] for r in rows) for q in QUERIES), 'pilot_query_missing_in_catalog')
    return rows


def task(day, keyword):
    begin = datetime.combine(date.fromisoformat(day), datetime.min.time(), TZ)
    end = begin + timedelta(days=1)
    return dict(day=day, keyword=keyword, page=1, start_at=begin.isoformat(), end_at=end.isoformat())


def make_url(t):
    require(t == task(t['day'], t['keyword']) and t['day'] in PILOT_DATES and t['keyword'] in QUERIES,
            'task_outside_pilot')
    fmt = lambda value: parse_instant(value).strftime('%Y-%m-%d-0')
    return 'https://s.weibo.com/weibo?' + urlencode(dict(q=t['keyword'], typeall='1', suball='1',
           timescope=f"custom:{fmt(t['start_at'])}:{fmt(t['end_at'])}", page='1'))


def equivalent_scope_url(actual, expected):
    """Only the exact public first-page query; encoding/order may differ."""
    if not isinstance(actual, str):
        return False
    try:
        parsed = urlsplit(actual)
        target = urlsplit(expected)
        return (parsed.scheme == 'https' and parsed.netloc == 's.weibo.com'
                and parsed.path == '/weibo' and not parsed.fragment
                and not parsed.username and not parsed.password
                and parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
                == parse_qs(target.query, keep_blank_values=True, strict_parsing=True))
    except (ValueError, TypeError):
        return False


def prepare(root, run_id, audit_name, *, interval=4.0, at=None):
    """Call while holding campaign_lock. No browser or main-state writes."""
    at = at or now()
    require(isinstance(interval, (int, float)) and math.isfinite(interval) and interval >= 2,
            'interval_must_be_finite_and_at_least_two')
    require(isinstance(audit_name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*\.json', audit_name),
            'unsafe_audit_basename')
    state_bytes, catalog_bytes = main_guard(root)
    audit_bytes = closed(root, 'artifacts', audit_name).read_bytes()
    audit = json.loads(audit_bytes)
    validate_audit(audit, digest(state_bytes), at, fresh=True)
    aliases = alias_rows(json.loads(catalog_bytes))
    plan = dict(version=1, **binding(), run_id=run_id, created_at=at, audit_sha256=digest(audit_bytes),
                main_state_sha256=digest(state_bytes), aliases=aliases, pilot_dates=list(PILOT_DATES),
                queries=list(QUERIES), max_navigations=MAX_NAVIGATIONS, page=1, interval=float(interval),
                receipt_only=True, strategy='targeted_missing_day_first_page',
                missing_pilot_dates=[d for d in PILOT_DATES if d in audit['missing_dates']],
                skipped=[dict(day=d, reason='already_covered_in_fresh_audit')
                         for d in PILOT_DATES if d not in audit['missing_dates']])
    folder = run_folder(root, run_id)
    folder.mkdir(parents=True, exist_ok=False)
    closed(folder, 'receipts').mkdir()
    immutable_bytes(closed(folder, 'audit.json'), audit_bytes)
    immutable_bytes(closed(folder, 'catalog.json'), catalog_bytes)
    immutable_json(closed(folder, 'plan.json'), plan)
    plan_hash = digest(closed(folder, 'plan.json').read_bytes())
    save_state(folder, dict(plan_sha256=plan_hash, status='ready', attempts=[], in_flight=None,
                           request_count=0, skipped=plan['skipped'], last_error=None), previous=None)
    return plan_hash


def load_plan(root, run_id, expected_hash, *, fresh=False, at=None):
    folder = run_folder(root, run_id)
    plan_bytes = closed(folder, 'plan.json').read_bytes()
    require(re.fullmatch(r'[0-9a-f]{64}', expected_hash or '') is not None, 'reviewed_plan_hash_required')
    require(digest(plan_bytes) == expected_hash, 'plan_hash_mismatch')
    plan = json.loads(plan_bytes)
    validate_binding(plan)
    require(plan.get('run_id') == run_id and plan.get('version') == 1, 'plan_identity_mismatch')
    require(plan.get('pilot_dates') == list(PILOT_DATES) and plan.get('queries') == list(QUERIES)
            and plan.get('max_navigations') == 6 and plan.get('page') == 1
            and plan.get('receipt_only') is True, 'pilot_scope_changed')
    interval = plan.get('interval')
    require(isinstance(interval, (int, float)) and math.isfinite(interval) and interval >= 2,
            'interval_must_be_finite_and_at_least_two')
    catalog_bytes = closed(folder, 'catalog.json').read_bytes()
    require(digest(catalog_bytes) == CATALOG_SHA256, 'archived_catalog_hash_mismatch')
    require(plan['aliases'] == alias_rows(json.loads(catalog_bytes)), 'alias_policy_changed')
    audit_bytes = closed(folder, 'audit.json').read_bytes()
    require(digest(audit_bytes) == plan.get('audit_sha256'), 'audit_hash_mismatch')
    audit = json.loads(audit_bytes)
    validate_audit(audit, plan.get('main_state_sha256'), at or now(), fresh=fresh)
    require(plan['missing_pilot_dates'] == [d for d in PILOT_DATES if d in audit['missing_dates']],
            'missing_pilot_dates_changed')
    require(plan['skipped'] == [dict(day=d, reason='already_covered_in_fresh_audit')
                              for d in PILOT_DATES if d not in audit['missing_dates']], 'skip_plan_changed')
    return folder, plan


def state_paths(folder):
    paths = sorted(folder.glob('state-*.json'))
    for i, path in enumerate(paths):
        require(path.name == f'state-{i:06d}.json', 'state_history_gap_or_unknown_name')
        closed(folder, path.name)
    require(bool(paths), 'state_missing')
    return paths


def save_state(folder, state, previous):
    state = deepcopy(state)
    seq = 0 if previous is None else previous['sequence'] + 1
    state.update(sequence=seq, previous_sha256=None if previous is None else
                 digest(closed(folder, f"state-{previous['sequence']:06d}.json").read_bytes()))
    immutable_json(closed(folder, f'state-{seq:06d}.json'), state)
    return state


def attempt_id(number):
    require(type(number) is int and 1 <= number <= MAX_NAVIGATIONS, 'attempt_budget_exceeded')
    return f'a{number:02d}'


def receipt_path(folder, ident):
    require(isinstance(ident, str) and re.fullmatch(r'a0[1-6]', ident), 'unsafe_attempt_id')
    return closed(folder, 'receipts', ident + '.json')


def load_state(folder, plan_hash, plan):
    previous, previous_bytes = None, None
    for path in state_paths(folder):
        raw = path.read_bytes()
        state = json.loads(raw)
        require(state.get('plan_sha256') == plan_hash, 'state_plan_mismatch')
        require(state.get('sequence') == (0 if previous is None else previous['sequence'] + 1)
                and state.get('previous_sha256') == (None if previous_bytes is None else digest(previous_bytes)),
                'state_history_hash_mismatch')
        attempts = state.get('attempts')
        require(isinstance(attempts, list) and len(attempts) <= 6
                and type(state.get('request_count')) is int and state['request_count'] == len(attempts),
                'attempt_budget_or_count_mismatch')
        seen = set()
        for i, attempt in enumerate(attempts, 1):
            require(attempt.get('id') == attempt_id(i), 'attempt_sequence_mismatch')
            t = attempt.get('task', {})
            require(t.get('day') in plan['missing_pilot_dates'], 'attempt_not_missing_day')
            require(attempt.get('url') == make_url(t), 'attempt_url_mismatch')
            key = (t['day'], t['keyword'])
            require(key not in seen, 'duplicate_attempt_no_retries')
            seen.add(key)
            if t['keyword'] == QUERIES[1]:
                first = next((a for a in attempts[:i-1] if a['task']['day'] == t['day']), None)
                require(first is not None and first.get('outcome', {}).get('status') == 'no_eligible'
                        and first['outcome'].get('eligible_count') == 0, 'second_query_not_authorized')
        flight = state.get('in_flight')
        require(flight is None or (attempts and flight == attempts[-1]['id']
                                  and 'outcome' not in attempts[-1]), 'invalid_in_flight')
        require(all('outcome' in a for a in attempts if a['id'] != flight), 'uncommitted_attempt_without_flight')
        if previous is not None:
            require(len(attempts) >= len(previous['attempts']), 'budget_cannot_be_refunded')
            for old, current in zip(previous['attempts'], attempts):
                require(all(current.get(k) == v for k, v in old.items()), 'attempt_history_changed')
        previous, previous_bytes = state, raw
    # Orphans cannot become free budget or be accepted through arbitrary paths.
    expected = {a['id'] + '.json' for a in previous['attempts']}
    for path in closed(folder, 'receipts').iterdir():
        require(path.is_file() and path.name in expected, 'orphan_or_unknown_receipt')
        closed(folder, 'receipts', path.name)
    return previous


def publication(raw, observed):
    """Pure annual-parser semantics, without importing the DB-writing runner."""
    text = re.sub(r'\s+', ' ', str(raw or '').strip())
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})', text):
        try:
            point = datetime.fromisoformat(text.replace('Z', '+00:00'))
            return point.astimezone(TZ).date(), point
        except ValueError:
            return None
    match = re.fullmatch(r'(\d{4})[年/-](\d{1,2})[月/-](\d{1,2})日?(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?', text)
    if match:
        y, m, d, hh, mm, ss = match.groups()
    else:
        match = re.fullmatch(r'(\d{1,2})月(\d{1,2})日(?:\s+(\d{1,2}):(\d{2}))?', text)
        if match:
            m, d, hh, mm = match.groups(); y = str(observed.year); ss = None
        else:
            match = re.fullmatch(r'(今天|昨日|昨天)\s*(\d{1,2}):(\d{2})', text)
            if not match:
                return None
            label, hh, mm = match.groups()
            day = observed.date() - timedelta(days=0 if label == '今天' else 1)
            y, m, d, ss = day.year, day.month, day.day, None
    try:
        day = date(int(y), int(m), int(d))
        point = datetime(int(y), int(m), int(d), int(hh), int(mm), int(ss or 0), tzinfo=TZ) if hh else None
        return day, point
    except (ValueError, TypeError):
        return None


def contains_alias(text, aliases):
    folded = text.casefold()
    for alias in aliases:
        pattern = re.escape(alias)
        if re.fullmatch(r'[a-z0-9 +]+', alias):
            pattern = r'(?<![a-z0-9])' + pattern + r'(?![a-z0-9])'
        if re.search(pattern, folded):
            return True
    return False


def slice_position(raw, t, observed_at):
    observed = parse_instant(observed_at).astimezone(TZ)
    info = publication(raw.get('date_title'), observed) or publication(raw.get('date_text'), observed)
    if info is None:
        return 'unknown', None
    day, point = info
    begin, end = parse_instant(t['start_at']), parse_instant(t['end_at'])
    if point is not None:
        position = 'right_boundary' if point == end else 'inside' if begin <= point < end else 'outside'
    else:
        position = 'inside' if begin.date() <= day < end.date() else 'outside'
    return position, day.isoformat()


def safe_result(result):
    require(isinstance(result, dict), 'unrecognized_result_type')
    safe = {k: result.get(k) for k in SAFE_RESULT_FIELDS if k != 'posts'}
    posts = result.get('posts')
    require(isinstance(posts, list) and all(isinstance(p, dict) for p in posts), 'unrecognized_post_list')
    safe['posts'] = [{k: p.get(k) for k in SAFE_POST_FIELDS} for p in posts]
    try:
        safe.update(static_metadata(result))
    except MetadataError as exc:
        raise SafetyError(platform_error(result) or str(exc)) from None
    return safe


def platform_error(result):
    if result.get('challenge') is True or result.get('login') is True:
        return 'platform_verification_or_login_required'
    status = result.get('http_status')
    if type(status) is int and 300 <= status < 400:
        return 'platform_http_redirect_' + str(status)
    if type(status) is int and status >= 400:
        return 'platform_http_' + str(status)
    return None


def interpret(receipt, plan):
    """Interpret an immutable receipt only; never changes source data or coverage."""
    if receipt.get('error'):
        error = receipt['error']
        return dict(status='platform_stopped' if error.startswith('platform_') else 'interrupted',
                    error=error, eligible_count=0, observations=[])
    result = receipt['result']
    if not equivalent_scope_url(result.get('final_url'), make_url(receipt['task'])):
        return dict(status='platform_stopped', error='platform_scope_redirect_required',
                    eligible_count=0, observations=[])
    error = platform_error(result)
    if error:
        return dict(status='platform_stopped', error=error, eligible_count=0, observations=[])
    try:
        metadata = static_metadata(result)
    except MetadataError:
        return dict(status='needs_review', error='invalid_static_metadata', eligible_count=0, observations=[])
    if metadata and metadata['should_halt']:
        return dict(status='needs_review', error='static_' + metadata['reason'],
                    eligible_count=0, observations=[])
    if (result.get('http_status') != 200 or result.get('challenge') is not False
            or result.get('login') is not False or type(result.get('no_results')) is not bool
            or (not result.get('posts') and not result.get('no_results'))):
        return dict(status='needs_review', error='unrecognized_search_response', eligible_count=0, observations=[])
    if result['no_results']:
        return dict(status='no_eligible', eligible_count=0, observations=[],
                    ignored_recommendations=len(result['posts']), positions={})
    observations, rejected, positions = [], Counter(), Counter()
    for raw in result['posts']:
        position, day = slice_position(raw, receipt['task'], receipt['completed_at'])
        positions[position] += 1
        if position != 'inside':
            rejected[position] += 1
            continue
        if day is None or not START <= day <= END:
            rejected['outside_year'] += 1
            continue
        text = raw.get('text')
        source_id = raw.get('id')
        if (type(source_id) not in (str, int) or not re.fullmatch(r'[0-9]+', str(source_id))
                or not isinstance(text, str) or not text.strip()):
            rejected['invalid_source_or_text'] += 1
            continue
        matches = [row['meme_id'] for row in plan['aliases'] if contains_alias(text, row['aliases'])]
        if not matches:
            rejected['no_literal'] += 1
            continue
        observations.append(dict(source_id=str(raw['id']), published_date_shanghai=day,
                                 slice_position='inside', meme_ids=matches))
    # One-page pilot cannot resolve a right-boundary-only response by pagination.
    unverified = bool(positions['outside'] or positions['unknown']
                      or positions['right_boundary'] == len(result['posts']))
    if unverified:
        return dict(status='needs_review', error='requested_slice_not_verified', eligible_count=0,
                    observations=[], positions=dict(positions), rejected=dict(rejected))
    return dict(status='first_page_observed' if observations else 'no_eligible', eligible_count=len(observations),
                observations=observations, positions=dict(positions), rejected=dict(rejected))


def mark_platform_stop(root, run_id, ident, error):
    path = closed(root, 'data', 'weibo_year', PLATFORM_STOP_NAME)
    if not path.exists():
        immutable_json(path, dict(source='missing_day_receipt_only_pilot', run_id=run_id,
                                 attempt_id=ident, error=error,
                                 removal='explicit human review required; no resume flag overrides'))


def validate_receipt(receipt, attempt, plan_hash):
    require(isinstance(receipt, dict), 'invalid_receipt')
    for key, expected in dict(version=1, plan_sha256=plan_hash, attempt_id=attempt['id'], task=attempt['task'],
                              url=attempt['url'], started_at=attempt['started_at']).items():
        require(receipt.get(key) == expected, 'receipt_binding_mismatch:' + key)
    require(parse_instant(receipt['completed_at']) >= parse_instant(receipt['started_at']), 'receipt_time_reversed')
    require((receipt.get('error') is None) != (receipt.get('result') is None), 'invalid_receipt_outcome')
    if receipt.get('error'):
        require(re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,100}', receipt['error']), 'unsafe_receipt_error')
    else:
        require(receipt['result'] == safe_result(receipt['result']), 'unsafe_receipt_fields')
        require(receipt.get('final_url') == receipt['result'].get('final_url'), 'receipt_final_url_mismatch')


def source_date_conflicts(outcomes):
    dates = {}
    for outcome in outcomes:
        for row in outcome.get('observations', []) + outcome.get('conflicting_observations', []):
            dates.setdefault(row['source_id'], set()).add(row['published_date_shanghai'])
    return [dict(source_id=source_id, publication_dates=sorted(days))
            for source_id, days in sorted(dates.items()) if len(days) > 1]


def interpret_attempt(receipt, plan, previous_attempts):
    outcome = interpret(receipt, plan)
    if outcome['status'] == 'first_page_observed':
        conflicts = source_date_conflicts([a.get('outcome', {}) for a in previous_attempts] + [outcome])
        if conflicts:
            # Previous immutable outcomes stay intact. Preserve conflicting
            # candidates separately and revoke their aggregate date proof.
            conflict_ids = {row['source_id'] for row in conflicts}
            candidates = [row for row in outcome['observations'] if row['source_id'] in conflict_ids]
            outcome.update(status='needs_review', error='source_id_publication_date_conflict',
                           eligible_count=0, observations=[], conflicting_observations=candidates,
                           identity_conflicts=conflicts)
    return outcome


def commit_receipt(root, folder, plan, state, receipt):
    attempt = state['attempts'][-1]
    validate_receipt(receipt, attempt, state['plan_sha256'])
    outcome = interpret_attempt(receipt, plan, state['attempts'][:-1])
    if outcome['status'] == 'platform_stopped':
        mark_platform_stop(root, plan['run_id'], attempt['id'], outcome['error'])
    current = deepcopy(state)
    current['attempts'][-1].update(outcome=outcome, receipt_sha256=digest(receipt_path(folder, attempt['id']).read_bytes()))
    current['in_flight'] = None
    current['status'] = 'running' if outcome['status'] in ('first_page_observed', 'no_eligible') else outcome['status']
    current['last_error'] = outcome.get('error')
    return save_state(folder, current, state)


def next_task(plan, state):
    require(state['in_flight'] is None, 'one_in_flight_only')
    require(state['request_count'] <= MAX_NAVIGATIONS, 'attempt_budget_exceeded')
    for day in plan['missing_pilot_dates']:
        attempts = [a for a in state['attempts'] if a['task']['day'] == day]
        if not attempts:
            return task(day, QUERIES[0])
        if len(attempts) == 1 and attempts[0]['outcome']['status'] == 'no_eligible':
            return task(day, QUERIES[1])
    return None


def report(folder, plan, state):
    conflicts = source_date_conflicts([a.get('outcome', {}) for a in state['attempts']])
    conflict_ids = {row['source_id'] for row in conflicts}
    accepted = [o for a in state['attempts'] for o in a.get('outcome', {}).get('observations', [])
                if o['source_id'] not in conflict_ids]
    skipped = list(plan['skipped'])
    for a in state['attempts']:
        if a['task']['keyword'] == QUERIES[0] and a.get('outcome', {}).get('eligible_count', 0):
            skipped.append(dict(day=a['task']['day'], keyword=QUERIES[1], reason='first_query_has_eligible'))
    value = dict(version=1, **binding(), plan_sha256=state['plan_sha256'], run_id=plan['run_id'],
                 state_sequence=state['sequence'], state_sha256=digest(closed(folder, f"state-{state['sequence']:06d}.json").read_bytes()),
                 status=state['status'], last_error=state['last_error'], receipt_only=True,
                 strategy='targeted_missing_day_first_page', representative=False, query_selected=True,
                 monthly_coverage_claimed=False, window_complete=False, global_frequency=None,
                 db_coverage_changed=False, imported_posts=0, db_new_ids=None, db_existing_ids=None,
                 requests_consumed=state['request_count'], navigation_limit=6, in_flight=state['in_flight'],
                 navigation_budget_kind='intentional_page1_goto_attempts', asset_requests_counted=False,
                 identity_conflicts=conflicts, invalidated_source_ids=sorted(conflict_ids),
                 eligible_observations=len(accepted), unique_source_ids=len({o['source_id'] for o in accepted}),
                 first_page_observed_dates=sorted({o['published_date_shanghai'] for o in accepted}),
                 skipped=skipped, outcomes=[dict(attempt_id=a['id'], task=a['task'], **a.get('outcome',
                                       {'status': 'unconfirmed_requires_review'})) for a in state['attempts']],
                 caveat='Receipt-only query-selected observations, not DB coverage, semantic validation, day exhaustion, monthly completion or global frequency.')
    path = closed(folder, f"report-{state['sequence']:06d}.json")
    data = json_bytes(value)
    if path.exists():
        require(path.read_bytes() == data, 'immutable_report_mismatch')
    else:
        immutable_bytes(path, data)
    return value


def replay(root, run_id, expected_hash):
    """Offline only, terminal: no browser import, no request, no budget refund."""
    folder, plan = load_plan(root, run_id, expected_hash)
    state = load_state(folder, expected_hash, plan)
    for index, attempt in enumerate(state['attempts']):
        path = receipt_path(folder, attempt['id'])
        if attempt['id'] != state['in_flight']:
            require(path.is_file() and digest(path.read_bytes()) == attempt['receipt_sha256'], 'committed_receipt_missing_or_changed')
            receipt = read_json(path)
            validate_receipt(receipt, attempt, expected_hash)
            require(interpret_attempt(receipt, plan, state['attempts'][:index]) == attempt['outcome'],
                    'receipt_interpretation_changed')
    if state['in_flight']:
        path = receipt_path(folder, state['in_flight'])
        if not path.is_file():
            if state['status'] != 'needs_review' or state['last_error'] != 'missing_receipt_no_automatic_retry':
                current = deepcopy(state)
                current.update(status='needs_review', last_error='missing_receipt_no_automatic_retry')
                state = save_state(folder, current, state)
        else:
            state = commit_receipt(root, folder, plan, state, read_json(path))
    if state['status'] in ('ready', 'running'):
        current = deepcopy(state)
        current.update(status='replayed_offline', last_error=None)
        state = save_state(folder, current, state)
    return report(folder, plan, state)


async def execute(root, run_id, expected_hash, *, browser_factory=None, sleep=asyncio.sleep, clock=now):
    """Hold campaign_lock for this entire call. Only explicit offline fakes run."""
    if browser_factory is None:
        require_reviewed_live_adapter()
    folder, plan = load_plan(root, run_id, expected_hash, fresh=True, at=clock())
    main_guard(root, plan['main_state_sha256'])
    state = load_state(folder, expected_hash, plan)
    require(state['status'] == 'ready' and state['request_count'] == 0 and state['sequence'] == 0,
            'started_pilot_requires_offline_replay_never_online_resume')
    require(not closed(folder, 'STOP').exists(), 'pilot_STOP_present')
    current = deepcopy(state)
    current['status'] = 'running'
    state = save_state(folder, current, state)
    # Mark started before browser attach; even attach/crash is not auto-resumable.
    if not plan['missing_pilot_dates']:
        current = deepcopy(state); current['status'] = 'completed'
        state = save_state(folder, current, state)
        return report(folder, plan, state)
    factory = browser_factory or existing_browser_page
    primary = None
    try:
        async with factory() as (page, fetch):
            while state['status'] == 'running':
                scope_check = getattr(fetch, 'check_scope', None)
                if scope_check is not None:
                    scope_check()
                main_guard(root, plan['main_state_sha256'])
                if closed(folder, 'STOP').exists():
                    current = deepcopy(state); current.update(status='stopped', last_error='pilot_STOP_present')
                    state = save_state(folder, current, state)
                    break
                t = next_task(plan, state)
                if t is None:
                    current = deepcopy(state); current['status'] = 'completed'
                    state = save_state(folder, current, state)
                    break
                require(state['request_count'] < 6, 'attempt_budget_exceeded')
                ident = attempt_id(state['request_count'] + 1)
                attempt = dict(id=ident, task=t, url=make_url(t), started_at=clock())
                current = deepcopy(state)
                current['attempts'].append(attempt)
                current.update(in_flight=ident, request_count=state['request_count'] + 1)
                state = save_state(folder, current, state)  # Budget/intent BEFORE navigation.
                main_guard(root, plan['main_state_sha256'])
                require(not closed(folder, 'STOP').exists(), 'pilot_STOP_present')
                result, error = None, None
                try:
                    result = safe_result(await fetch(page, attempt['url']))
                except Exception as exc:
                    message = str(exc)
                    error = message if re.fullmatch(r'platform_[a-z0-9_]{1,80}', message) else type(exc).__name__
                    if message == 'unrecognized_search_response':
                        # The shared fetcher uses this for other HTTP failures or
                        # unrecognized platform UI. Do not let a possible refusal
                        # become a main-runner resume without explicit review.
                        error = 'platform_unrecognized_search_response'
                    if error.startswith('platform_'):
                        # Marker must survive even if the error-receipt write fails.
                        mark_platform_stop(root, run_id, ident, error)
                receipt = dict(version=1, plan_sha256=expected_hash, attempt_id=ident, task=t,
                               url=attempt['url'], started_at=attempt['started_at'], completed_at=clock(),
                               result=result, error=error,
                               final_url=result.get('final_url') if result is not None else None)
                # No interpretation/acceptance before the immutable receipt exists.
                immutable_json(receipt_path(folder, ident), receipt)
                state = commit_receipt(root, folder, plan, state, receipt)
                if state['status'] != 'running':
                    raise SafetyError(state['last_error'] or state['status'])
                # Post-completion, serial spacing. No gathering, parallelism or retries.
                await sleep(plan['interval'])
    except BaseException as exc:
        primary = exc
        # Reload durable history rather than persisting any partially mutated state.
        try:
            durable = load_state(folder, expected_hash, plan)
            platform_stop = str(exc) if re.fullmatch(r'platform_[a-z0-9_]{1,80}', str(exc)) else getattr(exc, 'platform_stop_error', None)
            if platform_stop:
                ident = durable['attempts'][-1]['id'] if durable['attempts'] else None
                mark_platform_stop(root, run_id, ident, platform_stop)
            if platform_stop and durable['status'] in ('running', 'completed', 'stopped'):
                current = deepcopy(durable)
                current.update(status='platform_stopped', last_error=platform_stop)
                save_state(folder, current, durable)
            elif durable['status'] == 'running':
                current = deepcopy(durable)
                current.update(status='interrupted', last_error=type(exc).__name__)
                save_state(folder, current, durable)
            elif durable['status'] in ('completed', 'stopped'):
                # The request loop finished, but leaving our browser context
                # failed. Never report a completely successful pilot cleanup.
                current = deepcopy(durable)
                current.update(status='cleanup_failed', last_error='cleanup_' + type(exc).__name__,
                               status_before_cleanup_failure=durable['status'],
                               error_before_cleanup_failure=durable['last_error'])
                save_state(folder, current, durable)
        except BaseException:
            pass  # Original failure wins; durable history remains fail-closed.
        raise
    finally:
        # A report failure may never erase a fetch/platform/cleanup primary error.
        try:
            report(folder, plan, load_state(folder, expected_hash, plan))
        except BaseException:
            if primary is None:
                raise
    return report(folder, plan, state)


from contextlib import asynccontextmanager


class PageScopeGuard:
    """Persistent own-page guard; violations never reset between attempts."""
    def __init__(self, page):
        self.page = page
        self.expected = None
        self.blocked = False
        self.installed = False
        self.handler = self._route

    async def _route(self, route):
        request = route.request
        if request.is_navigation_request():
            try:
                top_level = request.frame == self.page.main_frame
            except Exception:
                top_level = True
            if top_level and (self.expected is None or not equivalent_scope_url(request.url, self.expected)):
                self.blocked = True
                await route.abort('blockedbyclient')
                return
        await route.continue_()

    def check(self):
        valid = self.page.url == 'about:blank' if self.expected is None else equivalent_scope_url(self.page.url, self.expected)
        if self.blocked or not valid:
            self.blocked = True
            raise SafetyError('platform_scope_redirect_required')

    async def install(self):
        await self.page.route('**/*', self.handler)
        self.installed = True

    async def remove(self):
        if self.installed:
            await self.page.unroute('**/*', self.handler)
            self.installed = False


async def fetch_scoped_page(page, url, fetch, *, scope_guard=None):
    """One explicit goto; assets/subframes are not pilot navigation attempts.

    The live adapter supplies a persistent guard covering inter-request spacing.
    Standalone callers get a per-call guard; neither mode follows bad top-frame
    redirects. Final URL checking also catches request-free history URL changes.
    """
    guard = scope_guard or PageScopeGuard(page)
    owns_guard, primary = scope_guard is None, None
    try:
        if owns_guard:
            await guard.install()
        guard.check()
        guard.expected = url
        try:
            result = await fetch(page, url)
        except Exception:
            if guard.blocked:
                raise SafetyError('platform_scope_redirect_required') from None
            raise
        guard.check()
        return {**result, 'final_url': page.url}
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if owns_guard:
            try:
                await guard.remove()
            except BaseException:
                if primary is None:
                    raise


@asynccontextmanager
async def existing_browser_page():
    """Unapproved route prototype: disabled before any live capability."""
    require_reviewed_live_adapter()
    from playwright.async_api import async_playwright
    from scripts.weibo_year_browser import owned_browser, fetch_page
    manager = async_playwright()
    pw = await manager.__aenter__()
    page, primary, scope = None, None, None
    try:
        browser = await owned_browser(pw, reuse_only=True)
        require(len(browser.contexts) == 1, 'owned_browser_context_not_unique')
        page = await browser.contexts[0].new_page()
        scope = PageScopeGuard(page)
        await scope.install()
        async def scoped_fetch(owned_page, url):
            require(owned_page is page, 'unexpected_page_owner')
            return await fetch_scoped_page(owned_page, url, fetch_page, scope_guard=scope)
        scoped_fetch.check_scope = scope.check
        yield page, scoped_fetch
        scope.check()
    except BaseException as exc:
        primary = exc
        raise
    finally:
        cleanup = None
        if scope is not None:
            try:
                scope.check()
            except BaseException as exc:
                cleanup = exc
                if primary is not None:
                    primary.platform_stop_error = 'platform_scope_redirect_required'
            try:
                await scope.remove()
            except BaseException as exc:
                cleanup = cleanup or exc
        if page is not None:
            try:
                await page.close()  # Never close browser, context or an existing tab.
            except BaseException as exc:
                cleanup = cleanup or exc
        try:
            await manager.__aexit__(None, None, None)
        except BaseException as exc:
            cleanup = cleanup or exc
        if primary is None and cleanup is not None:
            raise cleanup


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'execute', 'replay'))
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--audit', help='Fresh snapshot basename within artifacts, prepare only')
    parser.add_argument('--plan-sha256', help='Explicit reviewed immutable plan digest, execute/replay')
    parser.add_argument('--interval', type=float, default=4.0)
    args = parser.parse_args(argv)
    if args.mode == 'execute':
        require_reviewed_live_adapter()
    run_folder(ROOT, args.run_id)
    with campaign_lock(ROOT):
        if args.mode == 'prepare':
            require(args.audit is not None and args.plan_sha256 is None, 'prepare_requires_audit_only')
            result = {'plan_sha256': prepare(ROOT, args.run_id, args.audit, interval=args.interval)}
        else:
            require(args.audit is None and args.interval == 4.0, 'execution_uses_immutable_plan_only')
            if args.mode == 'execute':
                result = asyncio.run(execute(ROOT, args.run_id, args.plan_sha256))
            else:
                result = replay(ROOT, args.run_id, args.plan_sha256)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
