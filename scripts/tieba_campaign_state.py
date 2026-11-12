"""Pure, JSON-serializable progress for the complete original Tieba query plan.

No transport, SDK, file or database access. This is visible-search progress, NEVER
proof of a complete annual corpus. The window is inclusive in Asia/Shanghai.

Integration (one serial writer; persist returned states atomically)::

    state = initial_state(catalog, keyword_plan(catalog), catalog_sha256=file_sha)
    # On restart, validate_frozen(state, catalog, plan, catalog_sha256=file_sha).
    state, task = next_task(state)  # persist reservation BEFORE requesting
    # task['action'] is 'fetch', or 'replay_import' with an existing receipt.
    # Save an import_tieba_year receipt-v1 AND the receipt_saved event durably.
    state = state_transition(state, {
        'type': 'receipt_saved', 'task_id': task['task_id'], 'durable': True,
        'receipt': {'path': 'explicit-receipt.json', 'sha256': receipt_sha},
        'outcome': {'fingerprint': page_sha, 'parsed_count': 3,
                    'has_more': True, 'thread_ids': ['123'], 'truncated': False}})
    # Persist, then import_receipts(paths, apply=True, db_path=..., catalog=...).
    # Search: only the current receipt. Detail: current receipt + all earlier
    # receipts for the SAME thread, preserving actually observed parent context.
    # Caller verifies all paths/SHA values and counts distinct receipt paths.
    state = state_transition(state, {
        'type': 'receipt_imported', 'task_id': task['task_id'],
        'receipt_sha256': receipt_sha, 'expected_receipt_count': len(paths),
        'report': successful_apply_report})
    # Only now persist the advanced page checkpoint.

Replay durable receipt_saved/receipt_imported events before fetching on restart;
identical saved events and repeated apply acknowledgements are idempotent. The
append-only importer may report existing rather than inserted rows on replay.
A receipt reference is an assertion by the caller, not filesystem verification.
Journal the event beside the receipt so a crash before saving state is recoverable.
Search receipts may have records=[]; their durable outcome carries discoveries.
Only search outcomes may set empty_confirmed=True: the transport must verify
that the API has NO thread cards, not merely that its parser filtered them all.
With explicit has_more=False this is a visible zero-result end; empty parsing
without this positive evidence remains limited. Truncation always wins.
Fingerprint stable parsed content/identities, excluding request page and clock;
otherwise a repeated platform page may appear different on every request.
Thread detail receipts must follow receipt-v1, including observed context needed
by the importer. A detail task represents ONE page, not an entire thread.

Other events: {'type': 'task_failed', 'task_id': ..., 'reason': ...};
{'type': 'pause', 'reason': 'budget'}; {'type': 'resume'};
{'type': 'retry', 'kind': 'search', 'query_id': ...}, or kind='detail',
thread_id=... . Retry is explicit for limited/error streams; it preserves evidence.
Platform verification/refusal must be paused by the transport, never bypassed here.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import re

SCHEMA = 'memescope.tieba.campaign-state.v1'
SCHEMA_V2 = 'memescope.tieba.campaign-state.v2'
MANUAL_DEFERRED = 'manual_deferred_inconsistent_detail_api'
UNATTENDED_INCONSISTENT = 'unattended_inconsistent_detail_api'
QUARANTINED_SOURCE = 'unattended_conflicting_saved_receipt'
QUARANTINE_REASONS = {'conflicting_source_relationship', 'conflicting_source_publication_day', 'conflicting_native_post_id'}
BLOCKED_SOURCES = {MANUAL_DEFERRED, 'source_deleted', UNATTENDED_INCONSISTENT, QUARANTINED_SOURCE}
PREVIEW_FIELDS = ('preview_key', 'thread_id', 'page', 'query_id', 'keyword', 'meme_ids',
                  'original_task_id', 'original_receipt', 'original_bindings')
WINDOW = ['2025-10-26', '2026-10-25']
TIMEZONE = 'Asia/Shanghai'
CATALOG_COUNT = 150


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
        raise ValueError('requires_lowercase_sha256')
    return value


def _original_plan(catalog):
    # Kept identical to run_weibo_year.keyword_plan, without importing its
    # browser/store dependencies. A regression compares both actual AST bodies.
    queries = {}
    for item in catalog:
        aliases = list(dict.fromkeys(a.strip() for a in item['aliases'] if a.strip()
                           and not any(c in a for c in '/／（）()')))
        if not aliases:
            aliases = [item['name']]
        minimal = [a for a in aliases if not any(b.casefold() != a.casefold() and
                     b.casefold() in a.casefold() for b in aliases)]
        for alias in minimal:
            key = alias.casefold()
            row = queries.setdefault(key, {'keyword': alias, 'meme_ids': []})
            if item['id'] not in row['meme_ids']:
                row['meme_ids'].append(item['id'])
    return list(queries.values())


def _freeze(catalog, query_plan, catalog_sha256):
    if not isinstance(catalog, list) or len(catalog) != CATALOG_COUNT:
        raise ValueError('requires_all_150_original_catalog_entries')
    ids = [item['id'] for item in catalog]
    if any(not isinstance(ident, str) or not ident for ident in ids) or len(set(ids)) != CATALOG_COUNT:
        raise ValueError('requires_150_distinct_original_catalog_ids')
    if query_plan != _original_plan(catalog):
        raise ValueError('requires_exact_complete_original_keyword_plan')
    if not query_plan or any(not row['keyword'].strip() for row in query_plan):
        raise ValueError('requires_nonempty_keywords')
    if {ident for row in query_plan for ident in row['meme_ids']} != set(ids):
        raise ValueError('every_original_id_requires_query_mapping')
    return {'catalog_ids': ids, 'catalog_sha256': _sha(catalog_sha256),
            'catalog_content_sha256': _digest(catalog), 'query_plan': deepcopy(query_plan),
            'window': list(WINDOW), 'timezone': TIMEZONE}


def _stream():
    return {'next_page': 1, 'status': 'pending', 'reason': None,
            'visible_end': False, 'read_pages': []}


def initial_state(catalog, query_plan, *, catalog_sha256):
    """Freeze all 150 identities and the unmodified original keyword_plan output.

    catalog_sha256 is SHA256 of the original catalog file bytes, computed by the
    caller. A separate canonical content hash also detects changed catalog data.
    There is deliberately no small-catalog / selected-keywords mode.
    """
    frozen = _freeze(catalog, query_plan, catalog_sha256)
    queries = {}
    for i, row in enumerate(query_plan):
        queries[f'q{i + 1:04d}'] = {
            **deepcopy(row), 'search': _stream(), 'candidate_threads': [],
            'discoveries': {}, 'next_kind': 'search', 'detail_cursor': 0}
    return {'schema': SCHEMA, 'frozen': frozen, 'frozen_sha256': _digest(frozen),
            'queries': queries, 'threads': {}, 'query_cursor': 0,
            'task_sequence': 0, 'in_flight': None, 'receipts': {},
            'paused': False, 'pause_reason': None, 'window_complete': False}


def _check(state):
    if state.get('schema') not in {SCHEMA, SCHEMA_V2} or state.get('window_complete') is not False:
        raise ValueError('invalid_campaign_schema_or_completeness')
    if state['schema'] == SCHEMA and ('previews' in state or any(
            q.get('next_kind') == 'preview' for q in state['queries'].values())):
        raise ValueError('preview_requires_v2')
    if state['schema'] == SCHEMA_V2 and not isinstance(state.get('previews'), dict):
        raise ValueError('v2_requires_preview_registry')
    frozen = state['frozen']
    if _digest(frozen) != state['frozen_sha256']:
        raise ValueError('frozen_campaign_changed')
    if frozen['window'] != WINDOW or frozen['timezone'] != TIMEZONE or len(frozen['catalog_ids']) != CATALOG_COUNT:
        raise ValueError('invalid_frozen_window_or_catalog')
    expected_ids = [f'q{i + 1:04d}' for i in range(len(frozen['query_plan']))]
    if set(state['queries']) != set(expected_ids):
        raise ValueError('campaign_query_set_changed')
    for qid, row in zip(expected_ids, frozen['query_plan']):
        if any(state['queries'][qid][key] != row[key] for key in ('keyword', 'meme_ids')):
            raise ValueError('campaign_query_mapping_changed')
    for task_id, saved in state['receipts'].items():
        if saved.get('status') != 'quarantined':
            continue
        task, metadata = saved.get('task', {}), saved.get('quarantine', {})
        if (task.get('task_id') != task_id or task.get('kind') not in {'detail', 'preview'}
                or saved.get('import_report') is not None or 'expected_receipt_count' in saved
                or not isinstance(metadata, dict) or set(metadata) != {'reason', 'proof'}
                or _quarantine_ref(task_id, metadata.get('reason'), metadata.get('proof')) != metadata
                or state['in_flight'] is not None and state['in_flight'].get('task_id') == task_id
                or not _blocked_source(state, task['thread_id'])):
            raise ValueError('invalid_quarantined_receipt_state')
        _sha(saved['receipt']['sha256'])
        stream = _task_stream(state, task)
        thread = state['threads'][task['thread_id']]
        if (stream['status'] != 'error' or stream['visible_end'] is not False
                or thread['status'] != 'error' or thread['visible_end'] is not False):
            raise ValueError('quarantined_receipt_requires_source_gap')
        if any(page['task_id'] == task_id for page in stream['read_pages']):
            raise ValueError('quarantined_receipt_has_ack')
    if state['schema'] == SCHEMA_V2:
        blocks = state.get('source_blocks', {})
        if not isinstance(blocks, dict) or any(tid not in state['threads'] or reason not in BLOCKED_SOURCES
                                              for tid, reason in blocks.items()):
            raise ValueError('invalid_preview_source_blocks')
        for query in state['queries'].values():
            if (query.get('next_kind') not in {'search', 'detail', 'preview'}
                    or type(query.get('preview_cursor')) is not int or query['preview_cursor'] < 0):
                raise ValueError('invalid_preview_query_cursor')
        for key, item in state['previews'].items():
            if (key != _preview_key(item['thread_id'], item['page']) or item['preview_key'] != key
                    or not isinstance(item.get('original_bindings'), list) or not item['original_bindings']
                    or item['status'] not in {'pending', 'done', 'limited', 'error'}
                    or item['next_page'] != item['page'] or item['visible_end'] is not False):
                raise ValueError('invalid_preview_registry_item')
            if item['status'] in {'pending', 'done'} and (
                    type(item.get('verified_current_page')) is not int or item['verified_current_page'] != item['page']):
                raise ValueError('preview_requires_verified_original_page')
            first = item['original_bindings'][0]
            if first != {k: item[k] for k in ('original_task_id', 'original_receipt')}:
                raise ValueError('preview_primary_binding_mismatch')
            for binding in item['original_bindings']:
                original = _original_binding(state, binding['original_task_id'], binding['original_receipt'])
                if _preview_key(original['thread_id'], original['page']) != key:
                    raise ValueError('preview_binding_page_mismatch')
                if binding == first and any(item[k] != original[k] for k in ('query_id', 'keyword', 'meme_ids')):
                    raise ValueError('preview_owner_query_mismatch')
        if state['in_flight'] and state['in_flight']['kind'] == 'preview':
            _task_stream(state, state['in_flight'])


def validate_frozen(state, catalog, query_plan, *, catalog_sha256):
    """Raise rather than silently migrate a resumed campaign to another catalog."""
    _check(state)
    if state['frozen'] != _freeze(catalog, query_plan, catalog_sha256):
        raise ValueError('resume_requires_original_frozen_catalog_and_plan')


def _blocked_source(state, thread_id):
    reason = state['threads'].get(thread_id, {}).get('reason')
    if reason in BLOCKED_SOURCES:
        return reason
    return state.get('source_blocks', {}).get(thread_id)


def _preview_key(thread_id, page):
    if (not isinstance(thread_id, str) or not re.fullmatch(r'[1-9][0-9]{0,31}', thread_id)
            or type(page) is not int or page < 1):
        raise ValueError('invalid_preview_page_identity')
    return f'{thread_id}:{page}'


def _original_binding(state, task_id, ref):
    """Validate state ACK bindings only; caller verifies immutable receipt bytes."""
    item = state['receipts'].get(task_id)
    if not isinstance(item, dict) or item.get('status') != 'imported':
        raise ValueError('preview_requires_original_detail_ack')
    task = item['task']
    query = state['queries'].get(task.get('query_id'))
    if (task.get('kind') != 'detail' or task.get('task_id') != task_id or query is None
            or any(task.get(k) != query[k] for k in ('keyword', 'meme_ids'))):
        raise ValueError('preview_original_frozen_mapping_mismatch')
    _preview_key(task.get('thread_id'), task.get('page'))
    thread = state['threads'].get(task['thread_id'])
    if (thread is None or task['thread_id'] not in query['candidate_threads']
            or task['query_id'] not in thread['discovered_by']):
        raise ValueError('preview_original_thread_mismatch')
    if (not isinstance(ref, dict) or ref != item['receipt']
            or not isinstance(ref.get('path'), str) or not ref['path'].strip()):
        raise ValueError('preview_original_receipt_mismatch')
    _sha(ref.get('sha256'))
    expected, report = item.get('expected_receipt_count'), item.get('import_report')
    if (type(expected) is not int or expected < 1 or not isinstance(report, dict)
            or report.get('mode') != 'apply' or report.get('window') != WINDOW
            or report.get('timezone') != TIMEZONE or report.get('catalog_count') != CATALOG_COUNT
            or type(report.get('receipt_count')) is not int or report['receipt_count'] != expected):
        raise ValueError('preview_requires_original_successful_apply')
    pages = [p for p in thread['read_pages'] if p['task_id'] == task_id]
    if (len(pages) != 1 or type(pages[0]['page']) is not int or pages[0]['page'] != task['page']
            or pages[0]['receipt_sha256'] != ref['sha256']
            or pages[0]['fingerprint'] != item['outcome']['fingerprint']):
        raise ValueError('preview_original_read_page_mismatch')
    _outcome(item['outcome'], task)
    return task


def register_preview_backfill(state, plan):
    """Register an offline-verified ledger atomically; no I/O or authorization.

    The source checkpoint digest identifies the planner snapshot, not the latest
    growing state. Frozen data and every original imported detail ACK must match.
    Calls require no reservation. Shared (thread,page) rows retain all original
    bindings but use one owner query and one new global-sequence execution task.
    """
    _check(state)
    if state['in_flight'] is not None:
        raise ValueError('preview_registration_requires_no_in_flight')
    if (not isinstance(plan, dict) or plan.get('schema') != 'memescope.tieba.preview-backfill-plan.v1'
            or plan.get('campaign') != 'tieba-year-20251026-20261025'
            or plan.get('frozen') != state['frozen']
            or plan.get('frozen_sha256') != state['frozen_sha256']
            or type(plan.get('catalog_count')) is not int or plan['catalog_count'] != CATALOG_COUNT
            or type(plan.get('query_count')) is not int or plan['query_count'] != len(state['queries'])
            or not isinstance(plan.get('tasks'), list)):
        raise ValueError('preview_plan_frozen_or_schema_mismatch')
    source_sha = _sha(plan.get('source_checkpoint_sha'))
    result = deepcopy(state)
    result['schema'] = SCHEMA_V2
    previews = result.setdefault('previews', {})
    result.setdefault('source_blocks', {})
    for query in result['queries'].values():
        query.setdefault('preview_cursor', 0)
    shas = result.setdefault('preview_plan_shas', [])
    if source_sha not in shas:
        shas.append(source_sha)
    for row in plan['tasks']:
        if not isinstance(row, dict) or row.get('status') not in {'pending', 'limited', 'error'}:
            raise ValueError('preview_plan_requires_original_page_status')
        if 'verified_current_page' not in row:
            raise ValueError('preview_plan_requires_verified_current_page')
        task = _original_binding(result, row.get('task_id'), row.get('original_receipt'))
        if any(row.get(k) != task[k] for k in ('query_id', 'keyword', 'meme_ids', 'thread_id', 'page')):
            raise ValueError('preview_plan_original_task_mismatch')
        if type(row.get('page')) is not int:
            raise ValueError('invalid_preview_page_identity')
        key = _preview_key(task['thread_id'], task['page'])
        verified = row['verified_current_page']
        blocked = _blocked_source(result, task['thread_id'])
        page_verified = type(verified) is int and verified == task['page']
        if verified is not None and not page_verified:
            raise ValueError('preview_verified_page_mismatch')
        if (row['status'] == 'pending' and not page_verified
                or row['status'] == 'limited' and (verified is not None or row.get('reason') != 'original_page_unverifiable')
                or row['status'] == 'error' and (not blocked or row.get('reason') != blocked)):
            raise ValueError('preview_original_page_status_mismatch')
        binding = {'original_task_id': task['task_id'], 'original_receipt': deepcopy(row['original_receipt'])}
        if key not in previews:
            previews[key] = {**_stream(), 'next_page': task['page'], 'preview_key': key,
                **{k: deepcopy(task[k]) for k in ('thread_id', 'page', 'query_id', 'keyword', 'meme_ids')},
                **deepcopy(binding), 'original_bindings': [], 'verified_current_page': verified,
                'status': 'error' if blocked else row['status'],
                'reason': blocked or ('original_page_unverifiable' if not page_verified else None)}
        if binding not in previews[key]['original_bindings']:
            previews[key]['original_bindings'].append(binding)
        previews[key]['original_bindings'].sort(key=lambda value: value['original_task_id'])
        first = previews[key]['original_bindings'][0]
        owner = result['receipts'][first['original_task_id']]['task']
        previews[key].update(deepcopy(first))
        previews[key].update({k: deepcopy(owner[k]) for k in ('query_id', 'keyword', 'meme_ids')})
        # Every accumulated binding must be verified. Unknown evidence is sticky:
        # neither a later verified row nor an earlier preview ACK closes its gap.
        if not page_verified or previews[key].get('verified_current_page') is None:
            previews[key].update(status='limited', reason='original_page_unverifiable',
                                 verified_current_page=None, visible_end=False)
        if blocked:
            previews[key].update(status='error', reason=blocked, visible_end=False)
    _check(result)
    return result


def _query_ids(state):
    # Derive order from the frozen plan; JSON key order is not a scheduler input.
    return [f'q{i + 1:04d}' for i in range(len(state['frozen']['query_plan']))]


def _detail_candidate(state, query):
    queue = query['candidate_threads']
    for offset in range(len(queue)):
        index = (query['detail_cursor'] + offset) % len(queue)
        thread_id = queue[index]
        if state['threads'][thread_id]['status'] == 'pending' and not _blocked_source(state, thread_id):
            return thread_id, index
    return None


def _preview_candidate(state, qid, query):
    queue = sorted(key for key, item in state.get('previews', {}).items() if item['query_id'] == qid)
    for offset in range(len(queue)):
        index = (query['preview_cursor'] + offset) % len(queue)
        item = state['previews'][queue[index]]
        if item['status'] == 'pending' and not _blocked_source(state, item['thread_id']):
            return queue[index], index, len(queue)
    return None


def _task_view(state):
    task = deepcopy(state['in_flight'])
    if task is None:
        return None
    receipt = state['receipts'].get(task['task_id'])
    task['action'] = 'replay_import' if receipt else 'fetch'
    if receipt:
        task['receipt'] = deepcopy(receipt['receipt'])
    return task


def next_task(state):
    """Return (new_state, one page task or None), rotating ALL query IDs fairly.

    Persist the reservation before transport. A pending reservation is returned
    again after a restart; a saved receipt requests import replay, not a refetch.
    Each query alternates search/detail when both are runnable; shared threads
    and per-query thread cursors prevent duplicate reads and thread monopolies.
    None means paused or no runnable task, NOT annual completion.
    """
    _check(state)
    result = deepcopy(state)
    if result['paused']:
        return result, None
    if result['in_flight']:
        held = result['in_flight']
        blocked = _blocked_source(result, held['thread_id']) if held['kind'] != 'search' else None
        if blocked and held['task_id'] not in result['receipts']:
            _task_stream(result, held).update(status='error', reason=blocked, visible_end=False)
            result['in_flight'] = None
        else:
            return result, _task_view(result)
    query_ids = _query_ids(result)
    kinds = ('search', 'detail', 'preview') if result['schema'] == SCHEMA_V2 else ('search', 'detail')
    for offset in range(len(query_ids)):
        index = (result['query_cursor'] + offset) % len(query_ids)
        qid = query_ids[index]
        query = result['queries'][qid]
        detail = _detail_candidate(result, query)
        preview = _preview_candidate(result, qid, query) if result['schema'] == SCHEMA_V2 else None
        runnable = {'search': query['search']['status'] == 'pending', 'detail': detail is not None,
                    'preview': preview is not None}
        start = kinds.index(query['next_kind'])
        kind = next((kinds[(start + i) % len(kinds)] for i in range(len(kinds))
                     if runnable[kinds[(start + i) % len(kinds)]]), None)
        if kind is None:
            continue
        if kind == 'preview':
            stream = result['previews'][preview[0]]
            thread_id = stream['thread_id']
        else:
            thread_id = detail[0] if kind == 'detail' else None
            stream = result['threads'][thread_id] if thread_id else query['search']
        result['task_sequence'] += 1
        task = {'task_id': f"{result['frozen_sha256'][:16]}-{result['task_sequence']:010d}",
                'kind': kind, 'query_id': qid, 'keyword': query['keyword'],
                'meme_ids': list(query['meme_ids']), 'page': stream['next_page'],
                'thread_id': thread_id}
        if kind == 'preview':
            task.update({key: deepcopy(stream[key]) for key in PREVIEW_FIELDS})
            query['preview_cursor'] = (preview[1] + 1) % preview[2]
        result['in_flight'] = task
        result['query_cursor'] = (index + 1) % len(query_ids)
        query['next_kind'] = kinds[(kinds.index(kind) + 1) % len(kinds)]
        if detail and kind == 'detail':
            query['detail_cursor'] = (detail[1] + 1) % len(query['candidate_threads'])
        return result, _task_view(result)
    return result, None


def _task_stream(state, task):
    if task['kind'] == 'preview':
        item = state['previews'][task['preview_key']]
        if any(task.get(key) != item[key] for key in PREVIEW_FIELDS):
            raise ValueError('preview_reserved_task_binding_mismatch')
        return item
    if task['kind'] == 'search':
        return state['queries'][task['query_id']]['search']
    if task['kind'] == 'detail':
        return state['threads'][task['thread_id']]
    raise ValueError('unknown_task_kind')


def _outcome(raw, task):
    if not isinstance(raw, dict):
        raise ValueError('requires_page_outcome')
    fingerprint = _sha(raw.get('fingerprint'))
    count = raw.get('parsed_count')
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        raise ValueError('requires_nonnegative_parsed_count')
    has_more = raw.get('has_more')
    if has_more is not None and not isinstance(has_more, bool):
        raise ValueError('has_more_requires_explicit_boolean_or_none')
    truncated = raw.get('truncated', False)
    if not isinstance(truncated, bool):
        raise ValueError('truncated_requires_boolean')
    thread_ids = raw.get('thread_ids', [])
    if not isinstance(thread_ids, list) or any(
            not isinstance(ident, str) or not re.fullmatch(r'[1-9][0-9]{0,31}', ident)
            for ident in thread_ids):
        raise ValueError('requires_native_thread_id_strings')
    if task['kind'] == 'search' and count < len(set(thread_ids)):
        raise ValueError('thread_count_exceeds_parsed_count')
    if task['kind'] in {'detail', 'preview'} and thread_ids:
        raise ValueError('detail_outcome_does_not_discover_search_threads')
    empty_confirmed = raw.get('empty_confirmed', False)
    if not isinstance(empty_confirmed, bool):
        raise ValueError('empty_confirmed_requires_boolean')
    if empty_confirmed and (task['kind'] != 'search' or count != 0 or thread_ids):
        raise ValueError('empty_confirmed_requires_empty_search_response')
    result = {'fingerprint': fingerprint, 'parsed_count': count, 'has_more': has_more,
              'truncated': truncated, 'thread_ids': list(dict.fromkeys(thread_ids)),
              'empty_confirmed': empty_confirmed}
    if task['kind'] == 'preview':
        if (count == 0 or raw.get('embedded_previews_checked') is not True
                or type(raw.get('preview_count')) is not int or raw['preview_count'] < 0):
            raise ValueError('preview_requires_checked_previews_and_nonempty_primary_evidence')
        result.update(embedded_previews_checked=True, preview_count=raw['preview_count'])
    return result


def _saved(state, event):
    task_id = event['task_id']
    existing = state['receipts'].get(task_id)
    task = existing['task'] if existing else state['in_flight']
    if not task or task['task_id'] != task_id:
        raise ValueError('receipt_requires_reserved_task')
    if event.get('durable') is not True:
        raise ValueError('receipt_must_be_durably_saved_before_acknowledgement')
    ref = event.get('receipt', {})
    if not isinstance(ref, dict) or not isinstance(ref.get('path'), str) or not ref['path'].strip():
        raise ValueError('requires_explicit_saved_receipt_path')
    receipt = {'path': ref['path'], 'sha256': _sha(ref.get('sha256'))}
    outcome = _outcome(event.get('outcome'), task)
    if existing:
        if receipt != existing['receipt'] or outcome != existing['outcome']:
            raise ValueError('conflicting_receipt_replay')
        return
    state['receipts'][task_id] = {'task': deepcopy(task), 'receipt': receipt,
                                 'outcome': outcome, 'status': 'saved', 'import_report': None}


def _quarantine_ref(task_id, reason, ref):
    if not isinstance(reason, str) or reason not in QUARANTINE_REASONS:
        raise ValueError('unknown_receipt_quarantine_reason')
    if not isinstance(task_id, str) or re.fullmatch(r'[0-9a-f]{16}-[0-9]{10,}', task_id) is None:
        raise ValueError('invalid_quarantine_task_id')
    if (not isinstance(ref, dict) or set(ref) != {'path', 'sha256'}
            or not isinstance(ref['path'], str)
            or ref['path'] != 'quarantines/' + task_id + '.json'):
        raise ValueError('invalid_receipt_quarantine_proof_reference')
    return {'reason': reason, 'proof': {'path': ref['path'], 'sha256': _sha(ref['sha256'])}}


def _quarantined(state, event):
    task = state['in_flight']
    saved = state['receipts'].get(event.get('task_id'))
    if (task is None or task['task_id'] != event.get('task_id') or task['kind'] not in {'detail', 'preview'}
            or not isinstance(saved, dict) or saved.get('status') != 'saved'
            or saved.get('task') != task or saved.get('import_report') is not None):
        raise ValueError('quarantine_requires_current_saved_task')
    if event.get('receipt_sha256') != saved['receipt']['sha256']:
        raise ValueError('quarantine_receipt_digest_mismatch')
    metadata = _quarantine_ref(task['task_id'], event.get('reason'), event.get('proof'))
    stream = _task_stream(state, task)
    if task['page'] != stream['next_page'] or any(page['task_id'] == task['task_id'] for page in stream['read_pages']):
        raise ValueError('quarantine_requires_unacknowledged_page')
    reason = _blocked_source(state, task['thread_id']) or QUARANTINED_SOURCE
    saved.update(status='quarantined', import_report=None, quarantine=metadata)
    state['threads'][task['thread_id']].update(status='error', reason=reason, visible_end=False)
    stream.update(status='error', reason=reason, visible_end=False)
    if state['schema'] == SCHEMA_V2:
        state.setdefault('source_blocks', {})[task['thread_id']] = reason
    for preview in state.get('previews', {}).values():
        if preview['thread_id'] == task['thread_id'] and preview['status'] != 'done':
            preview.update(status='error', reason=reason, visible_end=False)
    state['in_flight'] = None


def _imported(state, event):
    saved = state['receipts'].get(event['task_id'])
    if saved is not None and saved.get('status') == 'quarantined':
        raise ValueError('quarantined_receipt_cannot_be_imported')
    if saved is None:
        raise ValueError('import_requires_saved_receipt')
    if event.get('receipt_sha256') != saved['receipt']['sha256']:
        raise ValueError('import_receipt_digest_mismatch')
    report = event.get('report')
    expected = event.get('expected_receipt_count')
    if (not isinstance(expected, int) or isinstance(expected, bool) or expected < 1
            or (saved['task']['kind'] == 'search' and expected != 1)):
        raise ValueError('requires_explicit_expected_receipt_count_search_1_detail_at_least_1')
    if (not isinstance(report, dict) or report.get('mode') != 'apply'
            or report.get('window') != WINDOW or report.get('timezone') != TIMEZONE
            or report.get('catalog_count') != CATALOG_COUNT
            or type(report.get('receipt_count')) is not int or report['receipt_count'] != expected):
        raise ValueError('requires_successful_apply_report_for_expected_receipts_and_frozen_catalog')
    if saved['status'] == 'imported':
        if saved['expected_receipt_count'] != expected:
            raise ValueError('conflicting_import_receipt_count_replay')
        return  # An idempotent import replay can have different inserted/existing counts.
    task = saved['task']
    if state['in_flight'] != task:
        raise ValueError('import_requires_current_reserved_task')
    stream = _task_stream(state, task)
    blocked_before_ack = _blocked_source(state, task['thread_id']) if task['kind'] == 'detail' else None
    outcome = saved['outcome']
    if task['page'] != stream['next_page']:
        raise ValueError('stale_page_checkpoint')
    duplicate = any(page['fingerprint'] == outcome['fingerprint'] and page['page'] != task['page']
                    for page in stream['read_pages'])
    stream['read_pages'].append({'page': task['page'], 'fingerprint': outcome['fingerprint'],
                                 'task_id': task['task_id'], 'receipt_sha256': saved['receipt']['sha256']})
    if task['kind'] == 'preview':
        outcome = _outcome(outcome, task)
        blocked = _blocked_source(state, task['thread_id'])
        reason = blocked or ('platform_truncation' if outcome['truncated'] else None)
        stream.update(status='error' if blocked else ('limited' if reason else 'done'),
                      reason=reason, visible_end=False)
        saved.update(status='imported', expected_receipt_count=expected, import_report=deepcopy(report))
        state['in_flight'] = None
        return  # A checked preview page is not a newly read primary page or thread end.
    if task['kind'] == 'search':
        query = state['queries'][task['query_id']]
        for thread_id in outcome['thread_ids']:
            if thread_id not in query['discoveries']:
                query['candidate_threads'].append(thread_id)
                query['discoveries'][thread_id] = []
            query['discoveries'][thread_id].append({'page': task['page'], 'task_id': task['task_id'],
                                                    'receipt_sha256': saved['receipt']['sha256']})
            thread = state['threads'].setdefault(thread_id, {**_stream(), 'discovered_by': []})
            if task['query_id'] not in thread['discovered_by']:
                thread['discovered_by'].append(task['query_id'])
    confirmed_empty_end = (outcome['empty_confirmed'] and outcome['has_more'] is False)
    if outcome['truncated']:
        reason = 'platform_truncation'
    elif outcome['parsed_count'] == 0 and not confirmed_empty_end:
        reason = 'empty_parse'
    elif task['kind'] == 'search' and not outcome['thread_ids'] and not confirmed_empty_end:
        reason = 'no_parsed_thread_ids'
    elif duplicate:
        reason = 'repeated_page'
    elif outcome['has_more'] is None:
        reason = 'unknown_has_more'
    else:
        reason = None
    stream['reason'] = reason
    if reason:
        stream['status'] = 'limited'
        stream['visible_end'] = False
    else:
        stream['next_page'] = task['page'] + 1
        stream['visible_end'] = outcome['has_more'] is False
        stream['status'] = 'done' if stream['visible_end'] else 'pending'
    if blocked_before_ack:
        stream.update(status='error', reason=blocked_before_ack, visible_end=False)
    saved['status'] = 'imported'
    saved['expected_receipt_count'] = expected
    saved['import_report'] = deepcopy(report)
    state['in_flight'] = None


def _acknowledged_preview(state, task_id):
    """Check durable state ACK bindings; the caller still verifies receipt bytes/DB apply."""
    saved = state['receipts'].get(task_id)
    if not isinstance(saved, dict) or saved.get('status') != 'imported':
        raise ValueError('tail_reopen_requires_imported_preview_ack')
    task = saved.get('task', {})
    if task.get('kind') != 'preview' or task.get('task_id') != task_id:
        raise ValueError('tail_reopen_requires_preview_task')
    key = _preview_key(task.get('thread_id'), task.get('page'))
    item = state.get('previews', {}).get(key)
    bindings = task.get('original_bindings')
    if (item is None or task.get('preview_key') != key or not isinstance(bindings, list) or not bindings
            or bindings[0] != {k: task.get(k) for k in ('original_task_id', 'original_receipt')}
            or any(binding not in item['original_bindings'] for binding in bindings)):
        raise ValueError('tail_reopen_preview_lineage_mismatch')
    for index, binding in enumerate(bindings):
        original = _original_binding(state, binding['original_task_id'], binding['original_receipt'])
        if (_preview_key(original['thread_id'], original['page']) != key or index == 0 and
                any(task.get(k) != original[k] for k in ('query_id', 'keyword', 'meme_ids'))):
            raise ValueError('tail_reopen_preview_identity_mismatch')
    expected, report = saved.get('expected_receipt_count'), saved.get('import_report')
    if (type(expected) is not int or expected < 1 or not isinstance(report, dict)
            or report.get('mode') != 'apply' or report.get('window') != WINDOW
            or report.get('timezone') != TIMEZONE or report.get('catalog_count') != CATALOG_COUNT
            or type(report.get('receipt_count')) is not int or report['receipt_count'] != expected):
        raise ValueError('tail_reopen_requires_successful_apply_report')
    ref = saved.get('receipt', {})
    if not isinstance(ref.get('path'), str) or not ref['path'].strip():
        raise ValueError('tail_reopen_requires_durable_receipt_reference')
    _sha(ref.get('sha256'))
    outcome = _outcome(saved['outcome'], task)
    pages = [page for page in item['read_pages'] if page['task_id'] == task_id]
    if (len(pages) != 1 or type(pages[0]['page']) is not int or pages[0]['page'] != task['page']
            or pages[0]['receipt_sha256'] != ref['sha256'] or pages[0]['fingerprint'] != outcome['fingerprint']):
        raise ValueError('tail_reopen_preview_read_page_mismatch')
    return task, outcome, ref


def _observed_unread_tail(state, task, outcome, ref):
    thread = state['threads'][task['thread_id']]
    if (outcome['has_more'] is not True or thread['status'] != 'done' or not thread['read_pages']
            or task['page'] != max(page['page'] for page in thread['read_pages'])):
        return None
    blocked = _blocked_source(state, task['thread_id'])
    return {'thread_id': task['thread_id'], 'page': task['page'], 'next_page': task['page'] + 1,
            'preview_task_id': task['task_id'], 'preview_key': task['preview_key'],
            'receipt': deepcopy(ref), 'status': 'error' if blocked else 'pending',
            'reason': blocked or 'observed_more_after_primary_end'}


def reopen_observed_detail_tail(state, preview_task_id):
    """Reopen only a newly observed tail, separately from the preview import ACK.

    The ACK and this transition should share one atomic checkpoint write. This
    does not append a primary read page or rewrite old receipts/end evidence.
    Invalid/unacknowledged preview identities are rejected; a valid ACK that no
    longer meets the done/max-page/has-more/unblocked conditions is a pure no-op.
    """
    _check(state)
    task, outcome, ref = _acknowledged_preview(state, preview_task_id)
    tail = _observed_unread_tail(state, task, outcome, ref)
    result = deepcopy(state)
    if tail and not _blocked_source(state, task['thread_id']):
        result['threads'][task['thread_id']].update(status='pending', reason=None,
                                                   visible_end=False, next_page=task['page'] + 1)
    return result


def state_transition(state, event):
    """Return a new state; never mutate inputs, perform I/O or trust dry-run acks.

    Page progress/discoveries are committed only by receipt_imported. Failures
    and pauses never mark work done. Valid has_more=False plus a nonempty,
    nonrepeated, untruncated parse (or positively confirmed zero-result search)
    is the ONLY visible-end transition.
    """
    _check(state)
    result = deepcopy(state)
    kind = event.get('type')
    if kind == 'receipt_saved':
        _saved(result, event)
    elif kind == 'receipt_imported':
        _imported(result, event)
    elif kind == 'receipt_quarantined':
        _quarantined(result, event)
    elif kind == 'task_failed':
        task = result['in_flight']
        if not task or task['task_id'] != event.get('task_id'):
            raise ValueError('failure_requires_current_reserved_task')
        if task['task_id'] in result['receipts']:
            raise ValueError('saved_receipt_must_be_replayed_not_failed')
        reason = event.get('reason')
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError('failure_requires_reason')
        stream = _task_stream(result, task)
        stream.update(status='error', reason=reason, visible_end=False)
        if task['kind'] in {'detail', 'preview'} and reason in BLOCKED_SOURCES:
            if reason == UNATTENDED_INCONSISTENT:
                result['threads'][task['thread_id']].update(status='error', reason=reason, visible_end=False)
            if result['schema'] == SCHEMA_V2:
                result.setdefault('source_blocks', {})[task['thread_id']] = reason
            for preview in result.get('previews', {}).values():
                if preview['thread_id'] == task['thread_id'] and preview['status'] != 'done':
                    preview.update(status='error', reason=reason, visible_end=False)
        result['in_flight'] = None
    elif kind == 'pause':
        reason = event.get('reason')
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError('pause_requires_reason')
        result.update(paused=True, pause_reason=reason)
    elif kind == 'resume':
        result.update(paused=False, pause_reason=None)
    elif kind == 'retry':
        if result['in_flight'] is not None:
            raise ValueError('finish_reserved_task_before_retry')
        if event.get('kind') == 'search':
            stream = result['queries'][event['query_id']]['search']
        elif event.get('kind') == 'detail':
            stream = result['threads'][event['thread_id']]
            if _blocked_source(result, event['thread_id']):
                raise ValueError('blocked_source_requires_separate_explicit_review')
        elif event.get('kind') == 'preview':
            stream = result['previews'][event['preview_key']]
            if (_blocked_source(result, stream['thread_id']) or stream['reason'] in BLOCKED_SOURCES
                    or type(stream.get('verified_current_page')) is not int
                    or stream['verified_current_page'] != stream['page']):
                raise ValueError('blocked_or_unverified_preview_requires_separate_explicit_review')
        else:
            raise ValueError('retry_requires_search_detail_or_preview')
        if stream['status'] not in {'limited', 'error'}:
            raise ValueError('only_limited_or_error_streams_are_retryable')
        stream.update(status='pending', reason=None, visible_end=False)
    else:
        raise ValueError('unknown_state_event')
    result['window_complete'] = False
    return result


def _aggregate(statuses):
    # Pending work is still schedulable even when a different stream is blocked.
    for value in ('pending', 'error', 'limited'):
        if value in statuses:
            return value
    return 'done'


def completion_summary(state):
    """Map EVERY original ID to ALL its queries, including shared detail state.

    details.status covers currently discovered candidates only. An empty queue
    is vacuously drained but not a completed query while search is unfinished.
    All visible tasks done is still not full-platform annual completeness.
    """
    _check(state)
    queries = {}
    observed_unread_tails = {}
    for task_id, saved in state['receipts'].items():
        if saved['task']['kind'] == 'preview' and saved['status'] == 'imported':
            task, outcome, ref = _acknowledged_preview(state, task_id)
            tail = _observed_unread_tail(state, task, outcome, ref)
            if tail and (task['thread_id'] not in observed_unread_tails or
                         task_id > observed_unread_tails[task['thread_id']]['preview_task_id']):
                observed_unread_tails[task['thread_id']] = tail
    preview_rows = {key: {'thread_id': item['thread_id'], 'page': item['page'], 'query_id': item['query_id'],
                          'status': item['status'], 'reason': item['reason'],
                          'receipt_count': len(item['read_pages'])}
                    for key, item in state.get('previews', {}).items()}
    for qid in _query_ids(state):
        query = state['queries'][qid]
        details = {tid: {'status': state['threads'][tid]['status'],
                         'next_page': state['threads'][tid]['next_page'],
                         'detail_visible_end': state['threads'][tid]['visible_end'],
                         'reason': state['threads'][tid]['reason'],
                         'receipt_count': len(state['threads'][tid]['read_pages'])}
                   for tid in query['candidate_threads']}
        detail_status = _aggregate([row['status'] for row in details.values()])
        candidate_set = set(query['candidate_threads'])
        previews = {key: deepcopy(row) for key, row in preview_rows.items() if row['thread_id'] in candidate_set}
        preview_status = _aggregate([row['status'] for row in previews.values()])
        tails = {tid: deepcopy(row) for tid, row in observed_unread_tails.items() if tid in candidate_set}
        tail_status = _aggregate([row['status'] for row in tails.values()])
        search = query['search']
        queries[qid] = {'query_id': qid, 'keyword': query['keyword'],
                        'meme_ids': list(query['meme_ids']),
                        'status': _aggregate([search['status'], detail_status, preview_status, tail_status]),
                        'observed_unread_tails': tails,
                        'search': {'status': search['status'], 'next_page': search['next_page'],
                                   'search_visible_end': search['visible_end'], 'reason': search['reason'],
                                   'receipt_count': len(search['read_pages'])},
                        'details': {'status': detail_status, 'threads': details},
                        'preview_backfill': {'status': preview_status, 'items': previews},
                        'candidate_threads': list(query['candidate_threads'])}
    memes = []
    for ident in state['frozen']['catalog_ids']:
        rows = [deepcopy(row) for row in queries.values() if ident in row['meme_ids']]
        memes.append({'meme_id': ident, 'status': _aggregate([row['status'] for row in rows]),
                      'queries': rows, 'window_complete': False})
    return {'catalog_count': len(memes), 'catalog_sha256': state['frozen']['catalog_sha256'],
            'query_count': len(queries), 'window': list(WINDOW), 'timezone': TIMEZONE,
            'paused': state['paused'], 'pause_reason': state['pause_reason'],
            'observed_unread_tails': observed_unread_tails,
            'search_visible_end': all(row['search']['search_visible_end'] for row in queries.values()),
            'primary_visible_work_done': all(row['search']['status'] == row['details']['status'] == 'done'
                                             for row in queries.values()),
            'visible_work_done': all(row['status'] == 'done' for row in queries.values()),
            'preview_backfill': {'registered': state['schema'] == SCHEMA_V2,
                'source_blocks': deepcopy(state.get('source_blocks', {})),
                'status': _aggregate([row['status'] for row in preview_rows.values()]),
                'counts': {status: sum(row['status'] == status for row in preview_rows.values())
                           for status in ('pending', 'done', 'limited', 'error')},
                'items': preview_rows,
                'backfill_complete': state['schema'] == SCHEMA_V2 and all(row['status'] == 'done' for row in preview_rows.values()),
                'nested_replies_complete': False},
            'window_complete': False, 'memes': memes}
