"""Resume the COMPLETE 150-entry Tieba plan using our independent public-API adapter.

No MediaCrawler import, copied SDK implementation, stealth, proxy/account rotation,
or challenge automation. The yearly window filters actual detail publication dates;
visible-search exhaustion never proves all-platform annual completeness.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import re
import os
from pathlib import Path
import sqlite3
import sys
import time
import traceback
from urllib.parse import urlencode, urlsplit
import uuid
from playwright.async_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeoutError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts import tieba_campaign_state as progress
from scripts import tieba_public_api as api
from scripts import plan_tieba_preview_backfill as backfill
from scripts import tieba_receipt_quarantine as quarantine
from scripts.import_tieba_year import import_receipts

FOLDER = ROOT / 'data/tieba_year/campaign-20251026-20261025'
# Reuse only the user's already-verified Chrome session, not SDK code or settings.
PROFILE = ROOT / 'external/MediaCrawler/browser_data/memescope_tieba_year_user_data_dir'
ORIGIN = 'https://tieba.baidu.com'
ROUTES = {('/mo/q/search/multsearch', 'GET'), ('/c/s/pc/sync', 'GET'), ('/c/f/pb/page_pc', 'POST')}
CAMPAIGN = 'tieba-year-20251026-20261025'


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def atomic_json(path, value):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp').resolve()
    if temp.parent != path.parent or temp == path:
        raise ValueError('invalid_checkpoint_replacement_target')
    with temp.open('w', encoding='utf-8') as handle:
        # Encode once: streamed dump performs many tiny writes on a large checkpoint.
        handle.write(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False))
        handle.flush()
        os.fsync(handle.fileno())
    # Both absolute source and destination are verified same-directory checkpoints.
    for attempt in range(5):
        try:
            os.replace(temp, path)
            return
        except PermissionError as exc:
            winerror = getattr(exc, 'winerror', None)
            if os.name != 'nt' or type(winerror) is not int or winerror not in {5, 32, 33} or attempt == 4:
                raise
            time.sleep(0.1 * 2 ** attempt)


@contextmanager
def single_writer(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / 'writer.lock').open('a+b') as handle:
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == 'nt':
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


class Stop(RuntimeError):
    def __init__(self, reason, *, platform=False):
        super().__init__(reason)
        self.reason = reason
        self.platform = platform


def same_origin(url):
    parts = urlsplit(url)
    return parts.scheme == 'https' and parts.netloc in {'tieba.baidu.com', 'tieba.baidu.com:443'}


def challenge(status, text=''):
    if status in (401, 403, 429):
        return 'platform_http_' + str(status)
    if any(term in text for term in ('百度安全验证', '访问过于频繁', '请完成安全验证', '请输入验证码后继续', '请通过验证后继续')):
        return 'manual_verification_required'
    return None


def unsafe_api_message(message):
    """Inspect only top-level API error fields, never user post content."""
    text = message.casefold()
    return (any(word in text for word in ('安全', '风控', '认证', '授权', '限流', '频繁', '登录',
            '登陆', '验证', '权限', '禁止', '拒绝', '过期', '无效', '失效', '签名', '参数',
            '系统', '稍后', '超时', 'tbs', 'token', 'session', '令牌', '会话'))
            or re.search(r'login|log[ _-]?in|sign[ _-]?in|captcha|verif|security|permission|forbidden|denied|'
                         r'unauthori|rate[ _-]?limit|too many|throttl|\b(?:tbs|token|session|signature|'
                         r'parameter|system|server|service|internal|expired|invalid|timeout|maintenance)\b', text) is not None)


def checked_json(status, text, *, protect_failure_skips=False, detail_response=False):
    reason = challenge(status)
    if reason:
        raise Stop(reason, platform=True)
    if status != 200:
        raise Stop('unexpected_http_status_' + str(status), platform=True)
    try:
        data = json.loads(text)
    except ValueError:
        raise Stop(challenge(status, text) or 'non_json_api_response', platform=True) from None
    if not isinstance(data, dict):
        raise Stop('unexpected_api_shape')
    message = ' '.join(data[key] for key in ('error', 'error_msg') if isinstance(data.get(key), str))
    reason = challenge(status, message)
    if reason:
        raise Stop(reason, platform=True)
    if protect_failure_skips and unsafe_api_message(message):
        raise Stop('unsafe_api_error_message', platform=True)
    code = data.get('error_code', data.get('no', 0))
    if str(code) not in {'0', 'None'}:
        # Code 28 alone is ambiguous: only this observed, exact missing-topic
        # message is a source gap. Safety messages take precedence in both modes.
        deleted = not unsafe_api_message(message) and (
            any(term in message for term in ('该贴已被删除', '该帖已被删除', '帖子不存在',
                '贴子不存在', '该帖不存在', '该贴不存在', '贴子已不存在', '帖子已经被删除'))
            or (detail_response and str(code) == '28' and message == '您浏览的主题已不存在，去看看其他贴子吧'))
        reason = 'manual_login_required' if '登录' in message else 'source_deleted' if deleted else 'platform_api_error'
        stop = Stop(reason, platform=reason != 'source_deleted')
        stop.api_error_code = str(code) if str(code).isascii() and str(code).lstrip('-').isdigit() and len(str(code)) <= 32 else 'non_numeric'
        # Fixed labels only: retain useful error clues without copying arbitrary
        # error text, which may echo account identifiers or session tokens.
        stop.api_error_markers = [label for label, term in (
            ('not_found', '不存在'), ('deleted', '删除'), ('hidden', '隐藏'),
            ('unavailable', '无法显示'), ('permission', '权限'), ('forbidden', '禁止'),
            ('login', '登录'), ('verification', '验证'), ('frequent', '频繁'),
            ('expired', '过期'), ('invalid', '无效'), ('invalidated', '失效'),
            ('tbs', 'tbs'), ('signature', '签名'), ('parameter', '参数'),
            ('system', '系统'), ('retry_later', '稍后'), ('timeout', '超时'))
            if term in message.casefold()]
        raise stop
    return data


# Only named validation failures from the independent page parsers are skippable.
# Transport, storage, receipt validation and imports are outside this phase.
SEARCH_PAGE_ERRORS = {'search_card_list_required', 'invalid_search_card',
                      'invalid_source_id', 'invalid_has_more', 'invalid_current_page',
                      'search_current_page_mismatch'}
DETAIL_PAGE_ERRORS = {'invalid_source_id', 'thread_identity_not_verified',
                      'invalid_thread_title', 'invalid_post_list', 'comment_thread_id_mismatch',
                      'invalid_preview_wrapper', 'preview_parent_is_thread_id', 'preview_wrapper_pid_mismatch',
                      'preview_wrapper_tid_mismatch', 'invalid_preview_child_list', 'preview_wrapper_pid_required',
                      'invalid_preview_child', 'preview_child_id_conflict', 'preview_child_tid_mismatch',
                      'preview_child_parent_mismatch', 'response_thread_id_mismatch', 'detail_current_page_mismatch',
                      'detail_page_exceeds_reported_total'}
PREVIEW_PAGE_ERRORS = DETAIL_PAGE_ERRORS | {'preview_primary_evidence_missing'}
FAILURE_TASK_FIELDS = ('task_id', 'kind', 'query_id', 'page', 'thread_id')
FAILURE_FIELDS = {'task', 'route', 'http_status', 'api_error_code', 'reason', 'response_sha256'}


def failure_task(task):
    return {key: task.get(key) for key in FAILURE_TASK_FIELDS}


def failure_path(folder, task):
    if not re.fullmatch(r'[0-9a-f]{16}-[0-9]{10,}', task['task_id']):
        raise ValueError('invalid_failure_task_id')
    return folder / 'failures' / (task['task_id'] + '.json')


def failure_proof(exc, task, transport, *, enabled):
    """Return safe proof only for a just-observed, allowlisted page failure."""
    if not enabled or not isinstance(exc, (Stop, ValueError)):
        return None
    event = transport.last_event or {}
    route = '/mo/q/search/multsearch' if task['kind'] == 'search' else '/c/f/pb/page_pc'
    method = 'GET' if task['kind'] == 'search' else 'POST'
    if (event.get('route') != route or event.get('method') != method
            or type(event.get('http_status')) is not int or event['http_status'] != 200
            or not re.fullmatch(r'[0-9a-f]{64}', event.get('body_sha256', ''))):
        return None
    reason = None
    code = None
    if isinstance(exc, Stop) and not getattr(exc, 'page_parse_failure', False):
        markers = event.get('api_error_markers')
        if (task['kind'] in DETAIL_KINDS and type(markers) is list
                and set(markers) <= {'deleted', 'not_found', 'unavailable'}
                and event.get('stop_reason') == exc.reason):
            code = event.get('api_error_code')
            if exc.reason == 'source_deleted':
                reason = 'source_deleted'
            elif exc.reason == 'platform_api_error' and code in {'4', '1989002'}:
                reason = progress.UNATTENDED_INCONSISTENT
    elif getattr(exc, 'page_parse_failure', False) and not getattr(exc, 'platform', False):
        allowed = (SEARCH_PAGE_ERRORS if task['kind'] == 'search' else
                   PREVIEW_PAGE_ERRORS if task['kind'] == 'preview' else DETAIL_PAGE_ERRORS)
        name = exc.reason if isinstance(exc, Stop) else str(exc)
        if name in allowed and not event.get('error_type'):
            reason = 'page_data_error:' + name
    if reason is None:
        return None
    proof = {'task': failure_task(task), 'route': route, 'http_status': 200,
             'api_error_code': code, 'reason': reason, 'response_sha256': event['body_sha256']}
    validate_failure_proof(proof, task)
    return proof


def validate_failure_proof(proof, task):
    if (type(proof) is not dict or set(proof) != FAILURE_FIELDS or proof['task'] != failure_task(task)
            or type(proof['task']) is not dict or type(proof['task'].get('page')) is not int
            or type(proof['http_status']) is not int or proof['http_status'] != 200
            or not isinstance(proof['response_sha256'], str)
            or not re.fullmatch(r'[0-9a-f]{64}', proof['response_sha256'])):
        raise ValueError('invalid_failure_proof')
    route = '/mo/q/search/multsearch' if task['kind'] == 'search' else '/c/f/pb/page_pc'
    if proof['route'] != route:
        raise ValueError('failure_proof_route_mismatch')
    reason, code = proof['reason'], proof['api_error_code']
    if reason == progress.UNATTENDED_INCONSISTENT:
        valid = task['kind'] in DETAIL_KINDS and code in {'4', '1989002'}
    elif reason == 'source_deleted':
        valid = (task['kind'] in DETAIL_KINDS and isinstance(code, str)
                 and (code == 'non_numeric' or re.fullmatch(r'-?[0-9]{1,32}', code)))
    else:
        allowed = (SEARCH_PAGE_ERRORS if task['kind'] == 'search' else
                   PREVIEW_PAGE_ERRORS if task['kind'] == 'preview' else DETAIL_PAGE_ERRORS)
        valid = reason in {'page_data_error:' + name for name in allowed} and code is None
    if not valid:
        raise ValueError('failure_proof_reason_mismatch')


def persist_failure_proof(folder, plan, task, proof):
    validate_failure_proof(proof, task)
    if (plan['in_flight'] is None or failure_task(plan['in_flight']) != failure_task(task)
            or task['task_id'] in plan['receipts']
            or (folder / 'receipts' / (task['task_id'] + '.json')).exists()
            or (folder / 'events' / (task['task_id'] + '.json')).exists()):
        raise ValueError('failure_requires_unsaved_reserved_task')
    path = failure_path(folder, task)
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        with path.open('r+b') as handle:
            if json.loads(handle.read()) != proof:
                raise ValueError('conflicting_failure_proof')
            os.fsync(handle.fileno())
    else:
        # Exclusive creation + fsync precedes task_failed/checkpoint. A torn file
        # is an honest local stop on recovery, NEVER permission to refetch.
        exclusive_json(path, proof)


def unknown_failure_sources(runtime):
    if 'unknown_page_failure_streak' not in runtime:
        return []
    streak = runtime['unknown_page_failure_streak']
    if (type(streak) is not dict or set(streak) != {'sources', 'last_task_id'}
            or type(streak['sources']) is not list or not 1 <= len(streak['sources']) <= 3
            or any(not isinstance(source, str) or re.fullmatch(r'(?:thread:[1-9][0-9]{0,31}|query:q[0-9]{4})', source) is None
                   for source in streak['sources'])
            or len(set(streak['sources'])) != len(streak['sources'])
            or not isinstance(streak['last_task_id'], str)
            or re.fullmatch(r'[0-9a-f]{16}-[0-9]{10,}', streak['last_task_id']) is None):
        raise ValueError('invalid_unknown_page_failure_streak')
    return list(streak['sources'])


def record_unknown_failure(runtime, task, reason):
    if reason == 'source_deleted':
        return
    sources = unknown_failure_sources(runtime)
    source = 'query:' + task['query_id'] if task['kind'] == 'search' else 'thread:' + task['thread_id']
    if source not in sources:
        sources.append(source)
    runtime['unknown_page_failure_streak'] = {'sources': sources, 'last_task_id': task['task_id']}


def stop_for_unknown_failure_streak(runtime):
    if len(unknown_failure_sources(runtime)) >= 3:
        raise Stop('consecutive_unknown_page_failures', platform=True)


def replay_failure_proof(folder, plan):
    task = plan['in_flight']
    if task is None or task['task_id'] in plan['receipts']:
        return plan
    if any((folder / name / (task['task_id'] + '.json')).exists() for name in ('receipts', 'events')):
        return plan  # Validated durable receipts have priority, including banned sources.
    path = failure_path(folder, task)
    if not path.exists():
        return plan
    with path.open('r+b') as handle:
        proof = json.loads(handle.read())
        validate_failure_proof(proof, task)
        if task['kind'] in DETAIL_KINDS and progress._blocked_source(plan, task['thread_id']):
            raise ValueError('failure_proof_conflicts_with_source_block')
        os.fsync(handle.fileno())
    return progress.state_transition(plan, {'type': 'task_failed', 'task_id': task['task_id'], 'reason': proof['reason']})


async def fetch_page(transport, task):
    if task['kind'] == 'search':
        data = await transport.request('/mo/q/search/multsearch', 'GET', api.build_search_params(task['keyword'], task['page']))
    else:
        data = await transport.detail(task['thread_id'], task['page'])
    try:
        if task['kind'] == 'search':
            parsed = api.parse_search(data)
            outcome = search_outcome(parsed, task['page'])
            records, navigation, pagination = [], parsed['navigation'], parsed['pagination']
        else:
            records = api.records_from_detail(data)
            if any(row['thread_id'] != task['thread_id'] for row in records):
                raise Stop('response_thread_id_mismatch')
            outcome = detail_outcome(data, records, task['page'])
            previews = api.preview_records_from_detail(data)
            records.extend(previews)
            if task['kind'] == 'preview':
                if outcome['parsed_count'] == 0:
                    raise Stop('preview_primary_evidence_missing')
                outcome.update(embedded_previews_checked=True, preview_count=len(previews))
            navigation, pagination = [], data.get('page')
    except (Stop, ValueError) as exc:
        exc.page_parse_failure = True
        raise
    return data, records, navigation, outcome, pagination


def boolean(value):
    if isinstance(value, bool):
        return value
    if type(value) is int and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value in ('0', '1'):
        return value == '1'
    return None


def positive_int(value):
    if isinstance(value, bool):
        return None
    text = str(value)
    return int(text) if text.isascii() and text.isdigit() and int(text) > 0 else None


def detail_outcome(data, records, requested_page):
    page = data.get('page') if isinstance(data.get('page'), dict) else {}
    current = positive_int(page.get('current_page'))
    total = positive_int(page.get('total_page'))
    if current is not None and current != requested_page:
        raise Stop('detail_current_page_mismatch')
    more = None
    if total is not None:
        if requested_page > total:
            raise Stop('detail_page_exceeds_reported_total')
        more = requested_page < total
    identities = [(row['kind'], row['source_id']) for row in records if row['kind'] == 'comment']
    if not identities:
        identities = [(row['kind'], row['source_id']) for row in records]
    return {'fingerprint': digest(identities), 'parsed_count': sum(bool(row.get('text') or row.get('title')) for row in records),
            'has_more': more, 'thread_ids': [], 'truncated': False, 'empty_confirmed': False}


def search_outcome(parsed, requested_page):
    pagination = parsed['pagination']
    current = positive_int(pagination.get('current_page'))
    if current is not None and current != requested_page:
        raise Stop('search_current_page_mismatch')
    more = boolean(pagination.get('has_more'))
    return {'fingerprint': digest(parsed['navigation']), 'parsed_count': len(parsed['navigation']),
            'has_more': more, 'thread_ids': parsed['thread_ids'], 'truncated': False,
            'empty_confirmed': (not parsed['navigation'] and more is False
                                and parsed.get('thread_card_count') == 0 and parsed.get('unknown_card_count') == 0)}


def page_evidence(value):
    if not isinstance(value, dict):
        return {}
    return {key: item for key, item in value.items()
            if key in {'current_page', 'total_page', 'has_more', 'page_size', 'total_count'}
            and (type(item) in (int, bool) or
                 (isinstance(item, str) and len(item) <= 32 and item.isascii() and item.isdigit()))}


PREVIEW_BINDING_FIELDS = ('preview_key', 'original_task_id', 'original_receipt', 'original_bindings')
DETAIL_KINDS = {'detail', 'preview'}


def preview_binding(task):
    return {field: task[field] for field in PREVIEW_BINDING_FIELDS}


def receipt_task_outcome(receipt, task):
    """Bind a saved v1 receipt to its reserved request before adoption/import."""
    routes = {'search': ('api_search', '/mo/q/search/multsearch'),
              'detail': ('api_detail', '/c/f/pb/page_pc'),
              'preview': ('api_detail', '/c/f/pb/page_pc')}
    expected = routes.get(task['kind'])
    if not isinstance(receipt, dict) or expected is None:
        raise ValueError('receipt_task_identity_mismatch')
    provenance = receipt.get('provenance')
    if (receipt.get('schema') != 'memescope.tieba.receipt.v1' or receipt.get('platform') != 'tieba'
            or receipt.get('batch') != CAMPAIGN or receipt.get('query') != task['keyword']
            or not isinstance(provenance, dict) or type(provenance.get('page')) is not int
            or provenance['page'] != task['page']
            or (provenance.get('request_kind'), provenance.get('route')) != expected):
        raise ValueError('receipt_task_identity_mismatch')
    records, navigation = receipt.get('records'), receipt.get('navigation')
    if not isinstance(records, list) or not isinstance(navigation, list):
        raise ValueError('receipt_task_content_kind_mismatch')
    if task['kind'] == 'search':
        if records:
            raise ValueError('search_receipt_contains_body_records')
    elif (navigation or not records
          or any(not isinstance(row, dict) or row.get('thread_id') != task['thread_id'] for row in records)
          or not any(row.get('kind') == 'post' and row.get('source_id') == task['thread_id'] for row in records)):
        raise ValueError('detail_receipt_thread_identity_mismatch')
    pagination = receipt.get('pagination')
    if not isinstance(pagination, dict):
        raise ValueError('receipt_pagination_required')
    current = positive_int(pagination.get('current_page'))
    if current is not None and current != task['page']:
        raise ValueError('receipt_actual_page_mismatch')
    outcome = progress._outcome(receipt.get('page_outcome'), task)
    if task['kind'] == 'preview':
        if not backfill._native_id(pagination.get('current_page')) or current != task['page']:
            raise ValueError('preview_receipt_requires_verified_page')
        if receipt.get('preview_backfill') != preview_binding(task):
            raise ValueError('preview_receipt_original_binding_mismatch')
        scope = receipt.get('collection_scope')
        if (not isinstance(scope, dict) or scope.get('embedded_previews_checked') is not True
                or scope.get('nested_replies_complete') is not False):
            raise ValueError('preview_receipt_scope_mismatch')
        previews = [row for row in records if row.get('body_source') == 'embedded_preview']
        primary = [row for row in records if row.get('body_source') != 'embedded_preview']
        if (outcome['preview_count'] != len(previews)
                or outcome['parsed_count'] != sum(bool(row.get('text') or row.get('title')) for row in primary)):
            raise ValueError('preview_receipt_parsed_count_mismatch')
    return outcome


def validate_preview_sources(folder, plan, task):
    """Revalidate old receipt bytes before fetch or replay; never trust a stale plan alone."""
    if task['kind'] != 'preview':
        return
    for binding in task['original_bindings']:
        original = plan['receipts'].get(binding['original_task_id'])
        if (not isinstance(original, dict) or original.get('status') != 'imported'
                or original.get('receipt') != binding['original_receipt']):
            raise ValueError('preview_original_ack_mismatch')
        old_task = progress._original_binding(plan, binding['original_task_id'], binding['original_receipt'])
        if (old_task['kind'] != 'detail' or old_task['thread_id'] != task['thread_id']
                or old_task['page'] != task['page']):
            raise ValueError('preview_original_task_mismatch')
        path = resolve_receipt(folder, binding['original_receipt'])
        receipt = json.loads(path.read_text(encoding='utf-8'))
        if receipt_task_outcome(receipt, old_task) != progress._outcome(original['outcome'], old_task):
            raise ValueError('preview_original_outcome_mismatch')
        current = receipt['pagination'].get('current_page')
        if not backfill._native_id(current) or positive_int(current) != task['page']:
            raise ValueError('preview_original_page_unverifiable')


def ensure_source_allowed(plan, runtime, task):
    if task['kind'] not in DETAIL_KINDS:
        return
    if progress._blocked_source(plan, task['thread_id']):
        raise ValueError('blocked_source_must_not_be_fetched')
    for entry in runtime.get('manual_source_deferrals', []):
        if entry['thread_id'] == task['thread_id']:
            raise ValueError('manually_deferred_source_must_not_be_fetched')


def preview_shapes(posts):
    """Observe candidate preview fields; do not assume PB and PC JSON coincide."""
    def native(value):
        return str(value) if type(value) in (int, str) and re.fullmatch(r'[1-9][0-9]{0,31}', str(value)) else None
    def epoch(value):
        return value if type(value) in (int, str) and re.fullmatch(r'[0-9]{10}|[0-9]{13}', str(value)) else None
    kinds, samples, entry_count, timed_count = Counter(), [], 0, 0
    for post in posts:
        if not isinstance(post, dict) or 'sub_post_list' not in post:
            continue
        container = post['sub_post_list']
        kinds[type(container).__name__] += 1
        entries = container.get('sub_post_list') if isinstance(container, dict) else container
        if not isinstance(entries, list):
            entries = []
        entry_count += len(entries)
        timed_count += sum(isinstance(item, dict) and epoch(item.get('time')) is not None for item in entries)
        if len(samples) >= 3 or not entries:
            continue
        sample = {'parent_pid': native(post.get('id')), 'container_type': type(container).__name__,
                  'wrapper_pid': native(container.get('pid')) if isinstance(container, dict) else None,
                  'entries_count': len(entries), 'entries': []}
        for item in entries[:3]:
            if not isinstance(item, dict):
                sample['entries'].append({'type': type(item).__name__})
                continue
            content = item.get('content')
            sample['entries'].append({'id': native(item.get('id')), 'time': epoch(item.get('time')),
                'time_type': type(item.get('time')).__name__, 'content_type': type(content).__name__,
                'type0_text_present': bool(api._text(content))})
        samples.append(sample)
    return {'container_types': dict(kinds), 'observed_entries': entry_count,
            'entries_with_epoch_shaped_time': timed_count, 'samples': samples}


def safe_shape(data):
    inner = data.get('data') if isinstance(data.get('data'), dict) else {}
    result = {'keys': sorted(data), 'data_keys': sorted(inner),
              'search_page': page_evidence(inner), 'detail_page': page_evidence(data.get('page'))}
    def content_shape(row):
        content = row.get('content')
        parts = content if isinstance(content, list) else []
        return {'content_type': type(content).__name__,
                'plain_text_chars': len(api._text(content)),
                'fragment_types': dict(Counter(str(part.get('type')) if str(part.get('type', '')).isascii()
                                              and str(part.get('type', '')).isdigit() else 'unknown'
                                              for part in parts if isinstance(part, dict)))}
    first = data.get('first_floor') if isinstance(data.get('first_floor'), dict) else {}
    if 'first_floor' in data or 'post_list' in data:
        result['first_floor'] = content_shape(first)
        posts = data.get('post_list') if isinstance(data.get('post_list'), list) else []
        result['first_floor_in_post_list'] = [content_shape(row) for row in posts if isinstance(row, dict)
            and (str(row.get('floor')) == '1' or (first.get('id') is not None and str(row.get('id')) == str(first['id'])))]
        result['preview_shape'] = preview_shapes(posts)
        result['nested_reply_floors'] = sum(bool(positive_int(row.get('sub_post_number'))) for row in posts if isinstance(row, dict))
        result['has_fold_comment'] = boolean(data.get('has_fold_comment'))
        result['partial_visibility_message_present'] = bool(data.get('partial_visible_toast'))
    return result


def browser_error_diagnostic(exc):
    """Fixed diagnostic values only; never exception text or recovery eligibility."""
    if not isinstance(exc, PlaywrightError):
        return None
    if isinstance(exc, PlaywrightTimeoutError):
        return {'category': 'browser_timeout'}
    lines = str(exc).splitlines()
    text = re.split(r'https?://', lines[0] if lines else '', maxsplit=1)[0]
    codes = ('ERR_NAME_NOT_RESOLVED', 'ERR_ABORTED', 'ERR_CONNECTION_CLOSED',
             'ERR_CONNECTION_RESET', 'ERR_CONNECTION_REFUSED', 'ERR_TIMED_OUT',
             'ERR_CONNECTION_TIMED_OUT', 'ERR_NETWORK_CHANGED',
             'ERR_INTERNET_DISCONNECTED', 'ERR_FAILED')
    match = re.search(r'\bnet::(' + '|'.join(codes) + r')\b', text)
    if match:
        return {'category': 'network_error', 'code': match.group(1)}
    if 'net::ERR_' in text:
        return {'category': 'network_error_other'}
    for marker, category in (
        ('Execution context was destroyed', 'execution_context_destroyed'),
        ('Failed to fetch', 'fetch_failed'),
        ('Target page, context or browser has been closed', 'target_closed'),
        ('Target crashed', 'page_crashed'),
        ('Page crashed', 'page_crashed'),
        ('TimeoutError', 'timeout_marker_observed'),
        ('timed out', 'timeout_marker_observed'),
    ):
        if marker in text:
            return {'category': category}
    return {'category': 'unclassified_browser_error'}


class Transport:
    def __init__(self, page, runtime, audit, checkpoint, *, interval, max_requests, skip_failed_pages=False):
        self.page, self.runtime, self.audit, self.checkpoint = page, runtime, audit, checkpoint
        self.interval, self.max_requests = interval, max_requests
        self.requests = 0
        self.ready_at = 0.0
        self.tbs = None  # in-memory only; never part of a receipt, audit, or checkpoint
        self.last_event = None
        self.skip_failed_pages = skip_failed_pages

    async def request(self, route, method, fields):
        self.last_event = None  # Never classify a sync/transport failure using an earlier detail response.
        if (route, method) not in ROUTES:
            raise Stop('unexpected_api_route')
        if self.max_requests and self.requests >= self.max_requests:
            raise Stop('batch_request_budget')
        if not same_origin(self.page.url):
            raise Stop('browser_left_tieba_origin', platform=True)
        delay = self.ready_at - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        self.requests += 1
        self.runtime['api_requests'] += 1
        event = {'attempt': self.runtime['api_requests'], 'route': route, 'method': method, 'started_at': now()}
        self.checkpoint()
        url = ORIGIN + route + ('?' + urlencode(fields) if method == 'GET' else '')
        try:
            response = await self.page.evaluate('''async ({url, method, body}) => {
              const options = {method, credentials:'include', redirect:'manual', signal:AbortSignal.timeout(30000),
                headers:{Accept:'application/json, text/plain, */*'}};
              if(method==='POST'){options.headers['Content-Type']='application/x-www-form-urlencoded;charset=UTF-8';options.body=body;}
              const response = await fetch(url, options);
              return {status:response.status, text:await response.text()};
            }''', {'url': url, 'method': method, 'body': urlencode(fields) if method == 'POST' else ''})
            event.update(http_status=response['status'], body_sha256=hashlib.sha256(response['text'].encode()).hexdigest())
            if self.skip_failed_pages and not same_origin(self.page.url):
                raise Stop('browser_left_tieba_origin', platform=True)
            data = checked_json(response['status'], response['text'], protect_failure_skips=self.skip_failed_pages,
                                detail_response=(route, method) == ('/c/f/pb/page_pc', 'POST'))
            event['shape'] = safe_shape(data)
            self.last_event = event
            return data
        except BaseException as exc:
            self.last_event = event
            event['error_type'] = type(exc).__name__
            diagnostic = browser_error_diagnostic(exc)
            if diagnostic is not None:
                event['browser_error'] = diagnostic
            if isinstance(exc, Stop):
                event['stop_reason'] = exc.reason
                if hasattr(exc, 'api_error_code'):
                    event['api_error_code'] = exc.api_error_code
                    event['api_error_markers'] = exc.api_error_markers
            raise
        finally:
            self.ready_at = time.monotonic() + self.interval
            event['finished_at'] = now()
            self.audit.write(json.dumps(event, ensure_ascii=False, separators=(',', ':')) + '\n')
            self.audit.flush()
            os.fsync(self.audit.fileno())

    async def detail(self, thread_id, page):
        if self.tbs is None:
            data = await self.request('/c/s/pc/sync', 'GET', api.build_sync_params())
            self.tbs = (data.get('data') or {}).get('anti', {}).get('tbs')
            if not isinstance(self.tbs, str) or not self.tbs:
                raise Stop('missing_session_tbs', platform=True)
        return await self.request('/c/f/pb/page_pc', 'POST', api.build_detail_params(thread_id, page, self.tbs))


def resolve_receipt(folder, ref):
    path = (folder / ref['path']).resolve()
    if not path.is_relative_to((folder / 'receipts').resolve()):
        raise ValueError('receipt_path_outside_campaign')
    if hashlib.sha256(path.read_bytes()).hexdigest() != ref['sha256']:
        raise ValueError('saved_receipt_digest_mismatch')
    return path


def import_saved(folder, plan, task, catalog, database, *, skip_failed_pages=False):
    saved = plan['receipts'][task['task_id']]
    if saved['status'] == 'quarantined':
        raise ValueError('quarantined_receipt_cannot_be_imported')
    validate_preview_sources(folder, plan, task)
    items = [saved]
    if task['kind'] in DETAIL_KINDS:
        items += [item for key, item in plan['receipts'].items()
                  if key != task['task_id'] and item['task']['kind'] in DETAIL_KINDS
                  and item['task']['thread_id'] == task['thread_id'] and item['status'] != 'quarantined']
    paths, input_refs = [], []
    for item in items:
        if item is not saved:
            if item['task']['kind'] == 'preview':
                progress._acknowledged_preview(plan, item['task']['task_id'])
                validate_preview_sources(folder, plan, item['task'])
            else:
                progress._original_binding(plan, item['task']['task_id'], item['receipt'])
        path = resolve_receipt(folder, item['receipt'])
        receipt = json.loads(path.read_text(encoding='utf-8'))
        if receipt_task_outcome(receipt, item['task']) != progress._outcome(item['outcome'], item['task']):
            raise ValueError('import_receipt_outcome_mismatch')
        if path not in paths:
            paths.append(path)
            input_refs.append(item['receipt'])
    event = None
    if saved['status'] == 'saved':
        event = quarantine.quarantine_receipt(folder, saved=saved, input_refs=input_refs, catalog=catalog,
                                              enabled=skip_failed_pages)
    if event is not None:
        return progress.state_transition(plan, event)
    try:
        report = import_receipts(paths, db_path=database, apply=True, catalog=catalog)
    except ValueError as exc:
        if not skip_failed_pages or str(exc) not in progress.QUARANTINE_REASONS:
            raise
        event = quarantine.quarantine_receipt(folder, saved=saved, input_refs=input_refs, catalog=catalog,
                                              reason=str(exc), enabled=True)
        if event is None:
            raise
        return progress.state_transition(plan, event)
    # Full per-page reports live separately; do not grow the progress JSON with rejection lists.
    atomic_json(folder / 'reports' / (task['task_id'] + '.json'), report)
    brief = {key: value for key, value in report.items() if key not in {'rejected'}}
    return progress.state_transition(plan, {'type': 'receipt_imported', 'task_id': task['task_id'],
                                          'receipt_sha256': saved['receipt']['sha256'],
                                          'expected_receipt_count': len(paths), 'report': brief})


def reopen_observed_tails(folder, plan):
    if plan['schema'] != progress.SCHEMA_V2:
        return plan
    tails = progress.completion_summary(plan)['observed_unread_tails']
    for tail in tails.values():
        if tail['status'] == 'error':
            continue
        item = plan['receipts'][tail['preview_task_id']]
        validate_preview_sources(folder, plan, item['task'])
        path = resolve_receipt(folder, item['receipt'])
        receipt = json.loads(path.read_text(encoding='utf-8'))
        if receipt_task_outcome(receipt, item['task']) != progress._outcome(item['outcome'], item['task']):
            raise ValueError('tail_receipt_outcome_mismatch')
        plan = progress.reopen_observed_detail_tail(plan, tail['preview_task_id'])
    return plan


def database_summary(database, catalog):
    con = sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        con.execute('BEGIN')
        counts = con.execute("SELECT kind,COUNT(*) FROM records WHERE platform='tieba' AND data_mode='real' GROUP BY kind").fetchall()
        campaign_counts = con.execute("SELECT kind,COUNT(*) FROM records WHERE platform='tieba' AND data_mode='real' AND batch=? GROUP BY kind", (CAMPAIGN,)).fetchall()
        dates = con.execute("SELECT json_extract(metadata,'$.published_date_shanghai'),COUNT(*) FROM records WHERE platform='tieba' AND data_mode='real' GROUP BY 1 ORDER BY 1").fetchall()
        per_meme = dict(con.execute("SELECT h.meme_id,COUNT(DISTINCT h.record_id) FROM hits h JOIN records r ON r.id=h.record_id WHERE r.platform='tieba' AND r.data_mode='real' GROUP BY h.meme_id"))
        return {'real_tieba_by_kind': dict(counts), 'campaign_new_records_by_kind': dict(campaign_counts),
                'publication_days': dict(dates), 'sampled_days': len(dates),
                'literal_candidates_by_meme': {
            item['id']: {'name': item['name'], 'records': per_meme.get(item['id'], 0)} for item in catalog}}
    finally:
        con.close()


def summary(plan, runtime, database, catalog):
    result = progress.completion_summary(plan)
    result['runtime'] = runtime
    result['progress_counts'] = {
        'queries_searched': sum(bool(row['search']['read_pages']) for row in plan['queries'].values()),
        'queries_at_visible_end': sum(row['search']['visible_end'] for row in plan['queries'].values()),
        'discovered_threads': len(plan['threads']),
        'thread_statuses': dict(Counter(row['status'] for row in plan['threads'].values())),
        'saved_receipts': len(plan['receipts']),
        'quarantined_receipts': sum(item['status'] == 'quarantined' for item in plan['receipts'].values())}
    result['database'] = database_summary(database, catalog)
    return result


def request_pause(folder):
    checkpoint = json.loads((folder / 'state.json').read_text(encoding='utf-8'))
    runtime = checkpoint['runtime']
    if runtime['status'] not in {'starting', 'running'} or not runtime.get('runs'):
        return {'requested': False, 'status': runtime['status']}
    run_id = runtime['runs'][-1]['id']
    atomic_json(folder / 'pause-request.json', {'target_run_id': run_id, 'requested_at': now()})
    return {'requested': True, 'target_run_id': run_id}


def pause_requested(folder, run_id):
    path = folder / 'pause-request.json'
    return path.exists() and json.loads(path.read_text(encoding='utf-8')).get('target_run_id') == run_id


async def run(args):
    launch_id = os.environ.get('MEMESCOPE_TIEBA_SUPERVISOR_LAUNCH_ID')
    if launch_id is not None and re.fullmatch(r'[0-9a-f]{32}', launch_id) is None:
        raise ValueError('invalid_supervisor_launch_id')
    from playwright.async_api import async_playwright
    folder = FOLDER
    catalog_bytes = (ROOT / 'data/catalog.json').read_bytes()
    catalog = json.loads(catalog_bytes)
    catalog_sha = hashlib.sha256(catalog_bytes).hexdigest()
    query_plan = progress._original_plan(catalog)
    state_path = folder / 'state.json'
    if state_path.exists():
        checkpoint = json.loads(state_path.read_text(encoding='utf-8'))
        plan, runtime = checkpoint['plan'], checkpoint['runtime']
        progress.validate_frozen(plan, catalog, query_plan, catalog_sha256=catalog_sha)
    else:
        plan = progress.initial_state(catalog, query_plan, catalog_sha256=catalog_sha)
        runtime = {'campaign': CAMPAIGN, 'created_at': now(), 'api_requests': 0,
                   'status': 'ready', 'platform_stop': None, 'runs': []}
    if args.status:
        print(json.dumps(summary(plan, runtime, args.db, catalog), ensure_ascii=False, indent=2))
        return 0
    legacy_stop = ROOT / 'data/tieba_year/PLATFORM_STOP.json'
    legacy_sha = hashlib.sha256(legacy_stop.read_bytes()).hexdigest() if legacy_stop.exists() else None
    acknowledged_sha = (runtime.get('manual_review') or {}).get('legacy_stop_sha256')
    if (runtime.get('platform_stop') or (legacy_sha is not None and acknowledged_sha != legacy_sha)) and not args.resume_after_manual:
        raise Stop('manual_review_required_before_resume', platform=True)
    if args.resume_after_manual:
        runtime['manual_review'] = {'requested_at': now(), 'legacy_stop_sha256': legacy_sha}
    if runtime['runs'] and not runtime['runs'][-1].get('finished_at'):
        runtime['runs'][-1].update({'status': 'interrupted_before_resume', 'interruption_observed_at': now()})
    runtime['status'] = 'starting'
    for key in ('reason', 'error_type', 'error_trace', 'error_errno', 'error_winerror', 'browser_error', 'cleanup_error_type'):
        runtime.pop(key, None)
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid.uuid4().hex[:8]
    runtime['runs'].append({'id': run_id, 'started_at': now(), 'max_api_requests': args.max_api_requests,
                            'pid': os.getpid(), 'headless': True, **({'supervisor_launch_id': launch_id} if launch_id is not None else {})})
    plan = progress.state_transition(plan, {'type': 'resume'})

    def save():
        runtime['updated_at'] = now()
        atomic_json(state_path, {'plan': plan, 'runtime': runtime})

    save()
    try:
        reopened = reopen_observed_tails(folder, plan)
        if reopened is not plan:
            plan = reopened
            save()
        # A task-sidecar is committed before its checkpoint. Bind either recovery
        # form to the reserved kind/thread/page before adopting or importing it.
        if plan['in_flight']:
            task = plan['in_flight']
            validate_preview_sources(folder, plan, task)
            event_path = folder / 'events' / (task['task_id'] + '.json')
            receipt_path = folder / 'receipts' / (task['task_id'] + '.json')
            if (task['task_id'] not in plan['receipts']
                    and not event_path.exists() and not receipt_path.exists()):
                recovered = replay_failure_proof(folder, plan)
                if recovered is not plan:
                    record_unknown_failure(runtime, task, progress._task_stream(recovered, task)['reason'])
                    plan = recovered
                    save()
                else:
                    ensure_source_allowed(plan, runtime, task)
            if not event_path.exists() and receipt_path.exists():
                payload = receipt_path.read_bytes()
                receipt = json.loads(payload)
                outcome = receipt_task_outcome(receipt, task)
                event = {'type': 'receipt_saved', 'task_id': task['task_id'], 'durable': True,
                         'receipt': {'path': str(receipt_path.relative_to(folder)),
                                     'sha256': hashlib.sha256(payload).hexdigest()},
                         'outcome': outcome}
                atomic_json(event_path, event)
            if event_path.exists():
                event = json.loads(event_path.read_text(encoding='utf-8'))
                if (not isinstance(event, dict) or event.get('type') != 'receipt_saved'
                        or event.get('task_id') != task['task_id']):
                    raise ValueError('receipt_sidecar_task_mismatch')
                path = resolve_receipt(folder, event['receipt'])
                receipt = json.loads(path.read_text(encoding='utf-8'))
                if receipt_task_outcome(receipt, task) != progress._outcome(event['outcome'], task):
                    raise ValueError('receipt_sidecar_outcome_mismatch')
                plan = progress.state_transition(plan, event)
                save()
        stop_for_unknown_failure_streak(runtime)
        with (folder / 'responses.jsonl').open('a', encoding='utf-8') as audit:
            async with async_playwright() as pw:
                context = await pw.chromium.launch_persistent_context(str(PROFILE), channel='chrome', headless=True)
                try:
                    page = context.pages[0] if context.pages else await context.new_page()
                    response = await page.goto(ORIGIN, wait_until='domcontentloaded', timeout=45000)
                    title = await page.title()
                    visible = await page.locator('body').inner_text(timeout=10000)
                    status = response.status if response else None
                    reason = challenge(status, title + '\n' + visible)
                    runtime['homepage'] = {'http_status': status, 'same_origin': same_origin(page.url),
                                           'verification': bool(reason), 'observed_at': now()}
                    if reason or status != 200 or not same_origin(page.url):
                        raise Stop(reason or 'homepage_not_verified', platform=True)
                    runtime['platform_stop'] = None
                    runtime['status'] = 'running'
                    transport = Transport(page, runtime, audit, save, interval=args.interval, max_requests=args.max_api_requests,
                                          skip_failed_pages=getattr(args, 'skip_failed_pages', False))
                    while True:
                        if pause_requested(folder, run_id):
                            raise Stop('operator_checkpoint_pause')
                        plan, task = progress.next_task(plan)
                        save()
                        if task is None:
                            report = progress.completion_summary(plan)
                            runtime['status'] = 'visible_scope_finished' if report['visible_work_done'] else 'requires_coverage_review'
                            break
                        if task['action'] == 'fetch':
                            ensure_source_allowed(plan, runtime, task)
                            validate_preview_sources(folder, plan, task)
                            try:
                                data, records, navigation, outcome, pagination = await fetch_page(transport, task)
                            except (Stop, ValueError) as exc:
                                proof = failure_proof(exc, task, transport,
                                                      enabled=getattr(args, 'skip_failed_pages', False))
                                if proof is not None:
                                    persist_failure_proof(folder, plan, task, proof)
                                    record_unknown_failure(runtime, task, proof['reason'])
                                    plan = progress.state_transition(plan, {'type': 'task_failed',
                                        'task_id': task['task_id'], 'reason': proof['reason']})
                                    save()
                                    stop_for_unknown_failure_streak(runtime)
                                    print(json.dumps({'task': task['task_id'], 'kind': task['kind'],
                                                      'page': task['page'], 'status': 'failed_page_gap',
                                                      'reason': proof['reason']}, ensure_ascii=False), flush=True)
                                    continue
                                if (isinstance(exc, Stop) and exc.reason == 'source_deleted'
                                        and task['kind'] in DETAIL_KINDS and not getattr(args, 'skip_failed_pages', False)
                                        and failure_proof(exc, task, transport, enabled=True) is not None):
                                    plan = progress.state_transition(plan, {'type': 'task_failed', 'task_id': task['task_id'], 'reason': 'source_deleted'})
                                    save()
                                    print(json.dumps({'task': task['task_id'], 'kind': task['kind'], 'status': 'source_deleted',
                                                      'thread_id': task['thread_id']}, ensure_ascii=False), flush=True)
                                    continue
                                raise
                            receipt = {'schema': 'memescope.tieba.receipt.v1', 'platform': 'tieba',
                                       'batch': CAMPAIGN, 'query': task['keyword'], 'collected_at': now(),
                                       'records': records, 'navigation': navigation, 'page_outcome': outcome,
                                       'collection_scope': {'embedded_previews_checked': task['kind'] in DETAIL_KINDS,
                                                            'nested_replies_complete': False},
                                       'pagination': page_evidence(pagination),
                                       'provenance': {'collector': 'MemeScope independent public API',
                                                      'request_kind': 'api_detail' if task['kind'] in DETAIL_KINDS else 'api_search',
                                                      'route': transport.last_event['route'], 'page': task['page'],
                                                      'response_sha256': transport.last_event['body_sha256']}}
                            if task['kind'] == 'preview':
                                receipt['preview_backfill'] = preview_binding(task)
                            receipt_task_outcome(receipt, task)
                            receipt_path = folder / 'receipts' / (task['task_id'] + '.json')
                            atomic_json(receipt_path, receipt)
                            event = {'type': 'receipt_saved', 'task_id': task['task_id'], 'durable': True,
                                     'receipt': {'path': str(receipt_path.relative_to(folder)),
                                                 'sha256': hashlib.sha256(receipt_path.read_bytes()).hexdigest()},
                                     'outcome': outcome}
                            atomic_json(folder / 'events' / (task['task_id'] + '.json'), event)
                            plan = progress.state_transition(plan, event)
                            save()
                        imported = import_saved(folder, plan, task, catalog, args.db,
                                                **({'skip_failed_pages': True} if getattr(args, 'skip_failed_pages', False) else {}))
                        if imported['receipts'][task['task_id']]['status'] == 'quarantined':
                            reason = imported['receipts'][task['task_id']]['quarantine']['reason']
                            record_unknown_failure(runtime, task, reason)
                            plan = imported
                            save()
                            stop_for_unknown_failure_streak(runtime)
                            print(json.dumps({'task': task['task_id'], 'kind': task['kind'], 'page': task['page'],
                                              'status': 'receipt_quarantined', 'reason': reason}, ensure_ascii=False), flush=True)
                            continue
                        if task['kind'] == 'preview':
                            imported = progress.reopen_observed_detail_tail(imported, task['task_id'])
                        runtime.pop('unknown_page_failure_streak', None)
                        plan = imported
                        save()
                        print(json.dumps({'task': task['task_id'], 'kind': task['kind'], 'query': task['keyword'],
                                          'page': task['page'], 'api_requests': runtime['api_requests'],
                                          'threads': len(plan['threads'])}, ensure_ascii=False), flush=True)
                        if plan['task_sequence'] % 25 == 0:
                            atomic_json(folder / 'summary.json', summary(plan, runtime, args.db, catalog))
                finally:
                    try:
                        await context.close()
                    except Exception as exc:
                        runtime['cleanup_error_type'] = type(exc).__name__
    except Stop as exc:
        runtime['status'] = 'stopped_requires_manual' if exc.platform else 'paused'
        runtime['reason'] = exc.reason
        if exc.platform:
            runtime['platform_stop'] = {'reason': exc.reason, 'at': now(), 'run': run_id}
            atomic_json(folder / ('platform-stop-' + run_id + '.json'), runtime['platform_stop'])
        plan = progress.state_transition(plan, {'type': 'pause', 'reason': exc.reason})
    except (Exception, KeyboardInterrupt) as exc:
        runtime['status'] = 'paused_local_error' if not isinstance(exc, KeyboardInterrupt) else 'paused_interrupted'
        runtime['error_type'] = type(exc).__name__
        diagnostic = browser_error_diagnostic(exc)
        if diagnostic is not None:
            runtime['browser_error'] = diagnostic
        for name in ('errno', 'winerror'):
            value = getattr(exc, name, None)
            if type(value) is int:
                runtime['error_' + name] = value
        runtime['error_trace'] = [{'file': Path(frame.f_code.co_filename).name, 'function': frame.f_code.co_name, 'line': line}
                                  for frame, line in traceback.walk_tb(exc.__traceback__)]
        plan = progress.state_transition(plan, {'type': 'pause', 'reason': runtime['status']})
    finally:
        runtime['runs'][-1].update({'finished_at': now(), 'status': runtime['status'],
                                  **{key: runtime[key] for key in ('reason', 'error_type', 'error_trace', 'error_errno', 'error_winerror', 'browser_error') if key in runtime}})
        save()
        result = summary(plan, runtime, args.db, catalog)
        atomic_json(folder / 'summary.json', result)
        print(json.dumps({'state': str(state_path.relative_to(ROOT)), 'status': runtime['status'],
                          'api_requests': runtime['api_requests'], 'visible_work_done': result['visible_work_done'],
                          'window_complete': False}, ensure_ascii=False), flush=True)
    return 2 if runtime['status'] in {'stopped_requires_manual', 'paused_local_error'} else 0


def exclusive_json(path, value):
    with path.open('xb') as handle:
        handle.write(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8'))
        handle.flush()
        os.fsync(handle.fileno())


def register_campaign_preview_backfill(folder, catalog_path):
    """Explicit offline v1/v2 registration: single writer, fresh verified ledger, no DB/browser."""
    folder = Path(folder).resolve()
    with single_writer(folder):
        state_path = folder / 'state.json'
        before = state_path.read_bytes()
        before_sha = hashlib.sha256(before).hexdigest()
        envelope = json.loads(before)
        catalog_bytes = Path(catalog_path).read_bytes()
        catalog = json.loads(catalog_bytes)
        progress.validate_frozen(envelope['plan'], catalog, progress._original_plan(catalog),
                                 catalog_sha256=hashlib.sha256(catalog_bytes).hexdigest())
        if envelope['plan']['in_flight'] is not None:
            raise ValueError('preview_registration_requires_no_in_flight')
        ledger = backfill.build_backfill_plan(folder, Path(catalog_path))
        if ledger['source_checkpoint_sha'] != before_sha:
            raise ValueError('preview_registration_checkpoint_changed')
        upgraded = progress.register_preview_backfill(envelope['plan'], ledger)
        registration_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid.uuid4().hex[:8]
        evidence = folder / 'registrations'
        evidence.mkdir(exist_ok=True)
        before_path = evidence / (registration_id + '.before.json')
        plan_path = evidence / (registration_id + '.plan.json')
        journal_path = evidence / (registration_id + '.journal.json')
        applied_path = evidence / (registration_id + '.applied.json')
        with before_path.open('xb') as handle:
            handle.write(before)
            handle.flush()
            os.fsync(handle.fileno())
        exclusive_json(plan_path, ledger)
        runtime = envelope['runtime']
        runtime.setdefault('preview_backfill_registrations', []).append({
            'id': registration_id, 'at': now(), 'journal': str(journal_path.relative_to(folder)),
            'source_checkpoint_sha': before_sha, 'plan_sha256': hashlib.sha256(plan_path.read_bytes()).hexdigest()})
        after = {'plan': upgraded, 'runtime': runtime}
        after_bytes = json.dumps(after, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
        after_sha = hashlib.sha256(after_bytes).hexdigest()
        journal = {'schema': 'memescope.tieba.preview-registration.v1', 'id': registration_id,
                   'prepared_at': now(), 'before_sha256': before_sha, 'after_sha256': after_sha,
                   'before_state': str(before_path.relative_to(folder)), 'plan': str(plan_path.relative_to(folder)),
                   'from_schema': envelope['plan']['schema'], 'to_schema': upgraded['schema'],
                   'pending_pages': ledger['pending_pages'], 'limited_pages': ledger['limited_pages'],
                   'error_pages': ledger['error_pages'], 'registered_pages': len(upgraded['previews']),
                   'network_requests': 0, 'database_connections': 0,
                   'collection_executed': False, 'backfill_complete': False,
                   'nested_replies_complete': False, 'window_complete': False}
        exclusive_json(journal_path, journal)
        if hashlib.sha256(state_path.read_bytes()).hexdigest() != before_sha:
            raise ValueError('preview_registration_checkpoint_changed')
        atomic_json(state_path, after)
        if hashlib.sha256(state_path.read_bytes()).hexdigest() != after_sha:
            raise ValueError('preview_registration_persisted_state_mismatch')
        result = {'registration_id': registration_id, 'applied_at': now(), 'applied': True,
                  'journal': str(journal_path.relative_to(folder)), 'state_sha256': after_sha,
                  'pending_pages': ledger['pending_pages'], 'limited_pages': ledger['limited_pages'],
                  'error_pages': ledger['error_pages'], 'network_requests': 0, 'database_connections': 0,
                  'collection_executed': False, 'window_complete': False}
        exclusive_json(applied_path, result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=ROOT / 'data/memescope.sqlite3')
    parser.add_argument('--max-api-requests', type=int, default=1200, help='Per-invocation budget; 0 continues until visible scope ends or a real stop.')
    parser.add_argument('--interval', type=float, default=3)
    parser.add_argument('--resume-after-manual', action='store_true')
    parser.add_argument('--skip-failed-pages', action='store_true', help='Record allowlisted page failures as durable gaps; never bypass access/session/platform stops.')
    control = parser.add_mutually_exclusive_group()
    control.add_argument('--status', action='store_true')
    control.add_argument('--pause', action='store_true', help='Request current run to stop after its current page is committed.')
    control.add_argument('--register-preview-backfill', action='store_true', help='Offline only: verify old receipts and register the v2 preview queue under the writer lock.')
    args = parser.parse_args()
    if args.max_api_requests < 0 or not math.isfinite(args.interval) or args.interval < 2 or not args.db.is_file():
        parser.error('existing database, nonnegative budget and finite interval >=2 required')
    if args.register_preview_backfill:
        try:
            result = register_campaign_preview_backfill(FOLDER, ROOT / 'data/catalog.json')
        except (Exception, KeyboardInterrupt) as exc:
            result = {'status': 'preview_registration_error', 'error_type': type(exc).__name__,
                      'error_trace': [{'file': Path(frame.f_code.co_filename).name, 'function': frame.f_code.co_name, 'line': line}
                                      for frame, line in traceback.walk_tb(exc.__traceback__)]}
            if isinstance(exc, Stop):
                result['reason'] = exc.reason
            print(json.dumps(result, ensure_ascii=False))
            return 2
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.pause:
        print(json.dumps(request_pause(FOLDER), ensure_ascii=False))
        return 0
    if args.status:
        return asyncio.run(run(args))
    with single_writer(FOLDER):
        try:
            return asyncio.run(run(args))
        except Stop as exc:
            print(json.dumps({'status': 'stopped_requires_manual', 'reason': exc.reason}, ensure_ascii=False))
            return 2


if __name__ == '__main__':
    raise SystemExit(main())
