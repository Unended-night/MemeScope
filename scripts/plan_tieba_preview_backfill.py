"""Register historical Tieba embedded-preview backfill pages entirely offline.

Only acknowledged imported detail and preview receipts are read. A pending entry is a plan,
not a fetch, import, resume authorization, or nested-reply completeness claim.
No database, transport, browser, or collector imports. Neither checkpoints nor
receipts are modified. The optional --out exclusively creates a NEW file in an
already-existing directory; otherwise the CLI prints JSON only.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import tieba_campaign_state as progress

CAMPAIGN = 'tieba-year-20251026-20261025'
DEFAULT_FOLDER = ROOT / 'data/tieba_year/campaign-20251026-20261025'
TASK_FIELDS = ('task_id', 'query_id', 'keyword', 'meme_ids', 'thread_id', 'page')
PREVIEW_FIELDS = ('preview_key', 'original_task_id', 'original_receipt', 'original_bindings')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _native_id(value):
    return (type(value) in (str, int)
            and re.fullmatch(r'[1-9][0-9]{0,31}', str(value)) is not None)


def _detail_task(plan, key, task, *, imported=False):
    if (not isinstance(task, dict) or task.get('kind') not in {'detail', 'preview'}
            or not isinstance(key, str) or not key or task.get('task_id') != key):
        raise ValueError('detail_task_identity_mismatch')
    query = plan['queries'].get(task.get('query_id'))
    if (query is None or task.get('keyword') != query['keyword']
            or task.get('meme_ids') != query['meme_ids']):
        raise ValueError('detail_task_frozen_query_mismatch')
    tid = task.get('thread_id')
    if (not isinstance(tid, str) or not _native_id(tid)
            or tid not in plan['threads'] or tid not in query['candidate_threads']
            or task['query_id'] not in plan['threads'][tid]['discovered_by']):
        raise ValueError('detail_task_thread_mismatch')
    if type(task.get('page')) is not int or task['page'] < 1:
        raise ValueError('detail_task_page_invalid')
    view = {field: deepcopy(task[field]) for field in TASK_FIELDS}
    if task['kind'] == 'preview':
        if (any(field not in task for field in PREVIEW_FIELDS)
                or not isinstance(task['preview_key'], str)
                or task['preview_key'] not in plan.get('previews', {})):
            raise ValueError('preview_task_binding_mismatch')
        if not imported:
            stream = progress._task_stream(plan, task)
            if any(task[field] != stream.get(field) for field in PREVIEW_FIELDS):
                raise ValueError('preview_task_binding_mismatch')
        bindings = task['original_bindings']
        if (not isinstance(bindings, list) or not bindings
                or any(not isinstance(binding, dict) or set(binding) != {'original_task_id', 'original_receipt'}
                       or not isinstance(binding['original_task_id'], str) for binding in bindings)
                or [b['original_task_id'] for b in bindings] != sorted({b['original_task_id'] for b in bindings})
                or bindings[0] != {field: task[field] for field in ('original_task_id', 'original_receipt')}):
            raise ValueError('preview_original_bindings_invalid')
        view.update({field: deepcopy(task[field]) for field in PREVIEW_FIELDS})
    return view


def _acknowledged(plan, item):
    task, ref = item['task'], item['receipt']
    expected, report = item.get('expected_receipt_count'), item.get('import_report')
    if (type(expected) is not int or expected < 1 or not isinstance(report, dict)
            or report.get('mode') != 'apply' or report.get('window') != progress.WINDOW
            or report.get('timezone') != progress.TIMEZONE or report.get('catalog_count') != 150
            or type(report.get('receipt_count')) is not int or report['receipt_count'] != expected):
        raise ValueError('detail_requires_successful_import_acknowledgement')
    stream = (plan['previews'][task['preview_key']] if task['kind'] == 'preview'
              else progress._task_stream(plan, task))
    pages = [page for page in stream['read_pages']
             if page['task_id'] == task['task_id']]
    if (len(pages) != 1 or type(pages[0]['page']) is not int or pages[0]['page'] != task['page']
            or pages[0]['receipt_sha256'] != ref['sha256']
            or pages[0]['fingerprint'] != item['outcome']['fingerprint']):
        raise ValueError('detail_acknowledged_page_mismatch')
    if task['kind'] == 'preview':
        # Historical ACKs bind their immutable receipt/task snapshot, which may
        # be a subset of a registry extended by later offline registration.
        progress._acknowledged_preview(plan, task['task_id'])


def _read_receipt(folder, item):
    task, ref = item['task'], item['receipt']
    if (not isinstance(ref, dict) or not isinstance(ref.get('path'), str)
            or not ref['path'] or not isinstance(ref.get('sha256'), str)
            or not re.fullmatch(r'[0-9a-f]{64}', ref['sha256'])):
        raise ValueError('invalid_original_receipt_reference')
    receipt_root = folder / 'receipts'
    # Refuse a directory symlink/junction that silently redirects the receipt root.
    if receipt_root.resolve() != receipt_root:
        raise ValueError('receipt_directory_redirected')
    path = (folder / ref['path']).resolve()
    if not path.is_relative_to(receipt_root):
        raise ValueError('receipt_path_outside_campaign_receipts')
    if not path.is_file():
        raise ValueError('acknowledged_receipt_file_missing')
    raw = path.read_bytes()
    if _sha(raw) != ref['sha256']:
        raise ValueError('original_receipt_sha_mismatch')
    receipt = json.loads(raw)
    if not isinstance(receipt, dict):
        raise ValueError('detail_receipt_requires_object')
    provenance = receipt.get('provenance')
    if (receipt.get('schema') != 'memescope.tieba.receipt.v1' or receipt.get('platform') != 'tieba'
            or receipt.get('batch') != CAMPAIGN or receipt.get('query') != task['keyword']
            or not isinstance(provenance, dict) or provenance.get('request_kind') != 'api_detail'
            or provenance.get('route') != '/c/f/pb/page_pc'
            or type(provenance.get('page')) is not int or provenance['page'] != task['page']):
        raise ValueError('detail_receipt_batch_query_page_identity_mismatch')
    pagination = receipt.get('pagination', {})
    current = pagination.get('current_page') if isinstance(pagination, dict) else None
    if _native_id(current) and int(current) != task['page']:
        raise ValueError('detail_receipt_actual_page_mismatch')
    records = receipt.get('records')
    if (not isinstance(records, list) or not records
            or any(not isinstance(row, dict) or not _native_id(row.get('thread_id'))
                   or str(row['thread_id']) != task['thread_id'] for row in records)
            or not any(row.get('kind') == 'post' and _native_id(row.get('source_id'))
                       and str(row['source_id']) == task['thread_id'] for row in records)):
        raise ValueError('detail_receipt_thread_identity_mismatch')
    if progress._outcome(receipt.get('page_outcome'), task) != item['outcome']:
        raise ValueError('detail_receipt_page_outcome_mismatch')
    if task['kind'] == 'preview':
        if not _native_id(current):
            raise ValueError('preview_receipt_actual_page_unverifiable')
        if receipt.get('preview_backfill') != {field: task[field] for field in PREVIEW_FIELDS}:
            raise ValueError('preview_receipt_binding_mismatch')
        scope = receipt.get('collection_scope')
        if (not isinstance(scope, dict) or scope.get('embedded_previews_checked') is not True
                or scope.get('nested_replies_complete') is not False):
            raise ValueError('preview_receipt_scope_unverified')
        if receipt.get('navigation', []) != []:
            raise ValueError('preview_receipt_navigation_forbidden')
    return receipt


def _verified_page(receipt, task):
    pagination = receipt.get('pagination')
    current = pagination.get('current_page') if isinstance(pagination, dict) else None
    return task['page'] if _native_id(current) and int(current) == task['page'] else None


def _source_error(plan, thread_id):
    return progress._blocked_source(plan, thread_id)


def build_backfill_plan(folder, catalog_path):
    """Read frozen state and imported detail receipts; return a plan, never run it."""
    folder = Path(folder).resolve()
    checkpoint_path = folder / 'state.json'
    checkpoint_raw = checkpoint_path.read_bytes()
    checkpoint = json.loads(checkpoint_raw)
    catalog_raw = Path(catalog_path).read_bytes()
    catalog = json.loads(catalog_raw)
    plan = checkpoint['plan']
    progress.validate_frozen(plan, catalog, progress._original_plan(catalog),
                             catalog_sha256=_sha(catalog_raw))
    tasks, unacknowledged = [], {'detail': {}, 'preview': {}}
    details, previews = {}, {}
    for key, item in sorted(plan['receipts'].items()):
        task = item['task']
        if task['kind'] == 'search':
            continue  # Search cards are navigation, not detail-preview evidence.
        view = _detail_task(plan, key, task, imported=item['status'] == 'imported')
        if item['status'] == 'quarantined':
            unacknowledged[task['kind']][key] = {**view, 'status': 'quarantined_not_imported',
                'receipt': deepcopy(item['receipt']), 'quarantine': deepcopy(item['quarantine'])}
            continue  # Preserve the gap and refs; neither imported detail nor successful preview evidence.
        if item['status'] == 'saved':
            unacknowledged[task['kind']][key] = {**view, 'status': 'saved_not_imported'}
            continue  # Never open or hash a saved-but-unacknowledged receipt.
        if item['status'] != 'imported':
            raise ValueError('unknown_detail_receipt_status')
        _acknowledged(plan, item)
        receipt = _read_receipt(folder, item)
        target = details if task['kind'] == 'detail' else previews
        target[key] = (item, view, receipt)

    # All original bytes and ACKs are checked before any preview can suppress a
    # historical row. Even a state stream labelled done is not sufficient.
    successful_pages = set()
    for item, view, receipt in previews.values():
        for binding in view['original_bindings']:
            original = details.get(binding['original_task_id'])
            if original is None or original[0]['receipt'] != binding['original_receipt']:
                raise ValueError('preview_original_receipt_binding_mismatch')
            original_task = original[0]['task']
            if (original_task['thread_id'], original_task['page']) != (view['thread_id'], view['page']):
                raise ValueError('preview_original_page_identity_mismatch')
            if _verified_page(original[2], original_task) is None:
                raise ValueError('preview_original_page_unverifiable')
        if not item['outcome']['truncated']:
            successful_pages.add((view['thread_id'], view['page']))
    for stream in plan.get('previews', {}).values():
        if (stream['status'] == 'done'
                and (stream['thread_id'], stream['page']) not in successful_pages):
            raise ValueError('preview_done_without_verified_ack')

    already_checked = 0
    for item, view, receipt in details.values():
        verified = _verified_page(receipt, item['task'])
        scope = receipt.get('collection_scope')
        checked_here = isinstance(scope, dict) and scope.get('embedded_previews_checked') is True
        if verified is not None and (checked_here or (view['thread_id'], view['page']) in successful_pages):
            already_checked += 1
            continue
        blocked = _source_error(plan, view['thread_id'])
        status, reason = ('error', blocked) if blocked else (
            ('limited', 'original_page_unverifiable') if verified is None else
            ('pending', 'embedded_preview_check_not_recorded'))
        tasks.append({**view, 'original_receipt': deepcopy(item['receipt']),
                      'verified_current_page': verified, 'status': status, 'reason': reason})

    in_flight = plan.get('in_flight')
    if in_flight and in_flight.get('kind') in {'detail', 'preview'}:
        key = in_flight['task_id']
        view = _detail_task(plan, key, in_flight)
        saved = plan['receipts'].get(key)
        if saved is not None:
            if saved['status'] == 'imported':
                raise ValueError('imported_detail_still_in_flight')
            if view != _detail_task(plan, key, saved['task']):
                raise ValueError('in_flight_detail_identity_mismatch')
        else:
            unacknowledged[in_flight['kind']][key] = {**view, 'status': 'reserved_not_acknowledged'}
    return {'schema': 'memescope.tieba.preview-backfill-plan.v1', 'plan_only': True,
            'source_checkpoint': str(checkpoint_path), 'source_checkpoint_sha': _sha(checkpoint_raw),
            'frozen': deepcopy(plan['frozen']), 'frozen_sha256': plan['frozen_sha256'],
            'campaign': CAMPAIGN, 'catalog_count': len(catalog), 'query_count': len(plan['queries']),
            'checked_pages': len(details), 'already_checked_pages': already_checked,
            'checked_preview_receipts': len(previews), 'successful_preview_pages': len(successful_pages),
            'pending_pages': sum(row['status'] == 'pending' for row in tasks),
            'limited_pages': sum(row['status'] == 'limited' for row in tasks),
            'error_pages': sum(row['status'] == 'error' for row in tasks),
            'unacknowledged_details': len(unacknowledged['detail']),
            'unacknowledged_detail_tasks': list(unacknowledged['detail'].values()),
            'unacknowledged_previews': len(unacknowledged['preview']),
            'unacknowledged_preview_tasks': list(unacknowledged['preview'].values()), 'tasks': tasks,
            'network_requests': 0, 'records_imported': 0, 'execution_authorized': False,
            'backfill_complete': False, 'nested_replies_complete': False, 'window_complete': False,
            'methodology': 'All imported detail and preview receipts require real bytes, SHA, frozen identity and the corresponding stream import ACK. A preview suppresses a historical thread/page only after original bindings, its four receipt bindings, explicit current page and boolean scope are verified. Tasks retain one row per original detail ACK; registration deduplicates thread/page and accumulates all original bindings. Unknown original current pages remain limited, and source errors remain non-executable errors, rather than completion. Saved/reserved tasks are listed separately without opening their files. No execution, resume, database, nested completeness or annual completeness is authorized.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=DEFAULT_FOLDER)
    parser.add_argument('--catalog', type=Path, default=ROOT / 'data/catalog.json')
    parser.add_argument('--out', type=Path, help='Create a NEW plan file; its parent directory must already exist')
    args = parser.parse_args(argv)
    try:
        plan = build_backfill_plan(args.folder, args.catalog)
        encoded = json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False)
        if args.out is not None:
            with args.out.open('x', encoding='utf-8') as handle:
                handle.write(encoded + '\n')
        print(encoded)
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'plan_only': True, 'error': str(exc), 'network_requests': 0,
                          'records_imported': 0, 'nested_replies_complete': False,
                          'window_complete': False}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
