"""Owned, five-worker XHS annual-window campaign with a hard qualified-post cap.

Native SDK signing and discovery/detail methods; guarded transport has no retry,
proxy, comment, media or verification-bypass path. One synchronous writer commits
credential-free receipts before append-only imports. A separate stop marker and
request journal survive abnormal exits. No automatic process restart is installed.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from urllib.parse import urlsplit
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts import xhs_year as model

FOLDER = ROOT / 'data/xhs_year/campaign-20251026-20261025'
PROFILE = ROOT / 'data/crawler_profiles/xhs-year'
SDK = ROOT / 'external/MediaCrawler'
ORIGIN = 'https://www.xiaohongshu.com'
ALLOWED = {('GET', '/api/sns/web/v1/user/selfinfo'),
           ('POST', '/api/sns/web/v1/search/notes'), ('POST', '/api/sns/web/v1/feed')}
SCHEMA = 'memescope.xhs.campaign.v1'


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path, value):
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    with temp.open('x', encoding='utf-8') as output:
        json.dump(value, output, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temp, path)


def append_event(path, value):
    with path.open('a', encoding='utf-8') as output:
        output.write(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n')
        output.flush()
        os.fsync(output.fileno())


@contextmanager
def singleton():
    FOLDER.mkdir(parents=True, exist_ok=True)
    with (FOLDER / 'writer.lock').open('a+b') as handle:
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
        yield


class Stop(RuntimeError):
    pass


class SourceUnavailable(RuntimeError):
    pass


def reviewed_resume(args, state_raw):
    """One explicit, hash-bound recovery after manual site and API checks.

    Historical stop evidence is never removed. This is NOT a timer/retry path;
    a new refusal/checkpoint invalidates the old review and proof automatically.
    """
    path = Path(args.reviewed_resume).resolve()
    if path.parent != (FOLDER / 'reviews').resolve():
        raise Stop('review_requires_owned_reviews_directory')
    raw = path.read_bytes()
    approval = json.loads(raw)
    state = json.loads(state_raw)
    gate = FOLDER / 'PLATFORM_STOP.json'
    gate_sha = hashlib.sha256(gate.read_bytes()).hexdigest()
    state_sha = hashlib.sha256(state_raw).hexdigest()
    interrupted_start = state.get('status') == 'starting'
    prior_review = (state.get('manual_reviews') or [{}])[-1]
    if interrupted_start:
        latest = (state.get('runs') or [{}])[-1]
        ledger = FOLDER / 'requests.jsonl'
        if (state.get('stop_reason') is not None or state.get('active_api_requests') != 0
                or state.get('in_flight_requests') or state.get('in_flight_pages')
                or state.get('request_sequence') != state.get('counts', {}).get('api_attempts')
                or latest.get('id') != state.get('run_id') or latest.get('finished_at')
                or latest.get('pid') != state.get('pid')
                or any(json.loads(line).get('run_id') == state.get('run_id')
                       for line in ledger.read_text(encoding='utf-8').splitlines() if line.strip())
                or prior_review.get('run_id') != state.get('run_id')
                or prior_review.get('gate_sha256') != gate_sha):
            raise Stop('interrupted_start_has_unconfirmed_work')
    expected_proof_checkpoint = prior_review.get('checkpoint_sha256') if interrupted_start else state_sha
    if (approval.get('schema') != 'memescope.xhs.reviewed-resume.v1'
            or approval.get('authorization') != 'user_explicit_resume_after_manual_site_check'
            or approval.get('previous_run_id') != state.get('run_id')
            or approval.get('checkpoint_sha256') != state_sha
            or approval.get('gate_sha256') != gate_sha or approval.get('target') != args.target
            or (not interrupted_start and (state.get('status') != 'stopped_requires_review'
                or state.get('stop_reason') != 'platform_http_461' or not state.get('finished_at')))
            or args.global_interval < 5 or args.interval < 5):
        raise Stop('review_does_not_bind_current_stop_and_safe_configuration')
    proof_path = (ROOT / approval['proof_path']).resolve()
    if not proof_path.is_relative_to(ROOT.resolve()):
        raise Stop('review_proof_outside_workspace')
    proof_raw = proof_path.read_bytes()
    proof = json.loads(proof_raw)
    responses = proof.get('responses', [])
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(proof['finished_at'])).total_seconds()
    except (ValueError, KeyError, TypeError):
        raise Stop('review_proof_missing_aware_time') from None
    if (hashlib.sha256(proof_raw).hexdigest() != approval.get('proof_sha256')
            or proof.get('status') != 'bounded_access_check_passed_not_campaign_recovery'
            or not all(proof.get(k) is True for k in ('manual_site_search_and_note_confirmed',
                'login_confirmed', 'detail_identity_verified', 'gate_unchanged', 'checkpoint_unchanged'))
            or proof.get('gate_sha256') != gate_sha or proof.get('checkpoint_sha256') != expected_proof_checkpoint
            or (interrupted_start and (proof.get('checkpoint_sha256') != prior_review.get('checkpoint_sha256')
                or proof.get('gate_sha256') != prior_review.get('gate_sha256')
                or proof.get('status') != 'bounded_access_check_passed_not_campaign_recovery'))
            or len(responses) != 3 or not all(r.get('http_status') == 200 and r.get('success') is True for r in responses)
            or not 0 <= age <= 86400):
        raise Stop('review_proof_invalid_or_stale')
    digest = hashlib.sha256(raw).hexdigest()
    claims = FOLDER / 'recovery-claims'
    claims.mkdir(exist_ok=True)
    claim = claims / (digest + '.json')
    if claim.exists():
        raise Stop('review_already_consumed')
    return {'approval_sha256': digest, 'previous_run_id': state['run_id'],
            'checkpoint_sha256': state_sha, 'gate_sha256': gate_sha,
            'proof_sha256': approval['proof_sha256'], 'claimed_at': now()}, claim


class Campaign:
    def __init__(self, args):
        self.args = args
        self.catalog = model.load_original_catalog()
        self.plan = model.keyword_plan(self.catalog)
        self.state_path = FOLDER / 'state.json'
        self.run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
        self.stop = asyncio.Event()
        self.rate_lock = asyncio.Lock()
        self.last_global_request = None
        self.active_queries = set()
        self.active_requests = 0
        self.seen_pairs = set()
        self.existing, self.total = model.existing_sources(store.DB_PATH)
        self.started_mono = time.monotonic()
        self.started_count = self.total
        self.stop_reason = None
        review = None
        if (FOLDER.parent / 'PLATFORM_STOP.json').exists():
            raise Stop('platform_stop_requires_manual_review')
        has_gate = (FOLDER / 'PLATFORM_STOP.json').exists()
        review_requested = bool(getattr(args, 'reviewed_resume', None))
        if has_gate and not review_requested:
            raise Stop('platform_stop_requires_manual_review')
        if self.state_path.exists():
            state_raw = self.state_path.read_bytes()
            self.state = json.loads(state_raw)
            if not review_requested and (not args.resume or self.state.get('status') != 'operator_paused'):
                raise Stop('existing_campaign_requires_explicit_reviewed_resume')
            if (self.state.get('schema') != SCHEMA or self.state.get('catalog_sha256') != model.ORIGINAL_CATALOG_SHA256
                    or self.state.get('window') != model.WINDOW or self.state.get('query_plan') != self.plan
                    or self.state.get('target') != args.target):
                raise Stop('frozen_campaign_changed')
            if self.state.get('in_flight_requests'):
                raise Stop('unconfirmed_api_request_requires_review')
            if review_requested:
                review, claim = reviewed_resume(args, state_raw)
            # Keep discovered unread identities (never security tokens). Search
            # rediscovery must reconcile them or explicitly report missing tails.
            for task in self.state['in_flight_pages'].values():
                row = self.state['queries'][task['query_index']]
                if row['page'] != task['page']:
                    raise Stop('interrupted_page_checkpoint_mismatch')
                row['unread_ids'] = task.get('unread_ids', [])
            self.state['in_flight_pages'] = {}
            self.seen_pairs = {tuple(p) for p in self.state.get('seen_pairs', [])}
        else:
            if review_requested:
                raise Stop('review_requires_existing_campaign')
            self.state = {'schema': SCHEMA, 'created_at': now(), 'catalog_sha256': model.ORIGINAL_CATALOG_SHA256,
                          'catalog_definitions': 150, 'window': model.WINDOW, 'timezone': 'Asia/Shanghai',
                          'target': args.target, 'initial_qualified_records': self.total,
                          'query_plan': self.plan, 'queries': [{'keyword': p['keyword'], 'page': 1,
                              'status': 'pending', 'fingerprints': []} for p in self.plan],
                          'cursor': 0, 'request_sequence': 0, 'task_sequence': 0,
                          'in_flight_pages': {}, 'in_flight_requests': {}, 'counts': {}, 'seen_pairs': [],
                          'headless': True, 'comments_enabled': False, 'media_enabled': False,
                          'window_complete': False, 'global_frequency': None, 'runs': []}
        if review is not None:
            with claim.open('x', encoding='utf-8') as handle:
                json.dump({**review, 'run_id': self.run_id}, handle, ensure_ascii=True)
                handle.flush()
                os.fsync(handle.fileno())
            self.state.setdefault('manual_reviews', []).append({**review, 'run_id': self.run_id})
        self.counts = Counter(self.state['counts'])
        self.state.update(status='starting', run_id=self.run_id, pid=os.getpid(),
                          concurrency=args.concurrency, per_worker_interval_seconds=args.interval,
                          global_start_interval_seconds=args.global_interval, max_search_pages=args.max_search_pages,
                          run_started_at=now(), stop_reason=None, current_platform_stop=None)
        self.state['runs'].append({'id': self.run_id, 'pid': os.getpid(), 'started_at': now()})
        self.receipts = FOLDER / 'receipts'
        self.receipts.mkdir(exist_ok=True)
        self.save()

    def save(self):
        self.state.update(updated_at=now(), qualified_records=self.total, counts=dict(self.counts),
                          active_api_requests=self.active_requests, seen_pairs=sorted(self.seen_pairs),
                          run_elapsed_seconds=round(time.monotonic() - self.started_mono, 3),
                          run_added_records=self.total - self.started_count)
        atomic_json(self.state_path, self.state)

    def request_stop(self, reason, *, platform=True):
        gate = FOLDER / 'PLATFORM_STOP.json'
        if platform and self.state.get('current_platform_stop') is None:
            event = {'at': now(), 'run_id': self.run_id, 'reason': reason}
            if self.state.get('last_refusal'):
                event['diagnostic'] = self.state['last_refusal']
            stops = FOLDER / 'stop-events'
            stops.mkdir(exist_ok=True)
            stop_path = stops / (self.run_id + '.json')
            atomic_json(stop_path, event)
            self.state['current_platform_stop'] = {'path': str(stop_path.relative_to(FOLDER)),
                                                   'sha256': hashlib.sha256(stop_path.read_bytes()).hexdigest()}
            if not gate.exists():
                atomic_json(gate, event)
        if self.stop_reason is None or platform and self.stop_reason in {
                'operator_pause', 'target_reached', 'visible_search_exhausted_or_limited'}:
            self.stop_reason = reason
            self.state['stop_reason'] = reason
        self.stop.set()
        self.save()

    def check_stop(self):
        pause_path = FOLDER / 'pause-request.json'
        if pause_path.exists():
            pause = json.loads(pause_path.read_bytes())
            if pause.get('run_id') == self.run_id:
                self.request_stop('operator_pause', platform=False)
        if self.total >= self.args.target:
            self.request_stop('target_reached', platform=False)
        if self.stop.is_set():
            raise Stop(self.stop_reason or 'stopped')

    async def pace(self, client):
        self.check_stop()
        if client.last_started is not None:
            await asyncio.sleep(max(0, self.args.interval - (time.monotonic() - client.last_started)))
        async with self.rate_lock:
            self.check_stop()
            if self.last_global_request is not None:
                await asyncio.sleep(max(0, self.args.global_interval - (time.monotonic() - self.last_global_request)))
            self.check_stop()
            client.last_started = self.last_global_request = time.monotonic()

    def next_page(self, worker):
        self.check_stop()
        rows = self.state['queries']
        for offset in range(len(rows)):
            index = (self.state['cursor'] + offset) % len(rows)
            row = rows[index]
            if row['status'] != 'pending' or index in self.active_queries:
                continue
            self.state['cursor'] = (index + 1) % len(rows)
            self.state['task_sequence'] += 1
            task = {'id': self.state['task_sequence'], 'query_index': index, 'keyword': row['keyword'],
                    'page': row['page'], 'worker': worker, 'started_at': now(),
                    'unread_ids': list(row.get('unread_ids', []))}
            self.active_queries.add(index)
            self.state['in_flight_pages'][str(task['id'])] = task
            self.save()
            return task
        return None

    def accept(self, receipt):
        ident = receipt['record']['note_id']
        if ident in self.existing:
            self.counts['duplicate_qualified'] += 1
            return
        if self.total >= self.args.target:
            self.counts['qualified_after_target_not_imported'] += 1
            return
        path = self.receipts / (ident + '.json')
        if path.exists():
            previous = json.loads(path.read_bytes())
            if previous['text_sha256'] != receipt['text_sha256']:
                raise Stop('durable_receipt_text_conflict')
            receipt = previous
        else:
            atomic_json(path, receipt)
        outcome = model.import_receipt(receipt, db_path=store.DB_PATH, catalog=self.catalog, target=self.args.target)
        if outcome == 'inserted':
            self.total += 1
            self.counts['inserted_records'] += 1
            self.state['last_progress_at'] = now()
        elif outcome == 'target_reached':
            self.total = self.args.target
        self.existing.add(ident)
        self.save()

    def replay_receipts(self):
        # Local-only recovery is always done before any network request.
        for path in sorted(self.receipts.glob('*.json')):
            receipt = json.loads(path.read_bytes())
            if receipt['record']['note_id'] not in self.existing:
                self.accept(receipt)

    async def heartbeat(self):
        while not self.stop.is_set():
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=10)
            except TimeoutError:
                try:
                    self.check_stop()
                except Stop:
                    return
                self.save()

    async def worker(self, worker, client):
        from media_platform.xhs.field import SearchNoteType, SearchSortType
        from media_platform.xhs.help import get_search_id
        search_ids = {}
        try:
            while not self.stop.is_set():
                task = self.next_page(worker)
                if task is None:
                    return
                client.task_id = task['id']
                index, query = task['query_index'], task['keyword']
                row = self.state['queries'][index]
                try:
                    result = await client.get_note_by_keyword(query, search_id=search_ids.setdefault(index, get_search_id()),
                        page=task['page'], sort=SearchSortType.GENERAL, note_type=SearchNoteType.IMAGE)
                    items = result.get('items')
                    if not isinstance(items, list):
                        raise Stop('unexpected_search_items')
                    candidates = [i for i in items if isinstance(i, dict) and i.get('model_type') == 'note']
                    discovered = {i.get('id') for i in candidates if isinstance(i.get('id'), str)}
                    missing_tail = set(task['unread_ids']) - discovered - self.existing
                    if missing_tail:
                        row['missing_unread_ids'] = sorted(missing_tail)
                        self.counts['unread_candidates_missing_on_rediscovery'] += len(missing_tail)
                    task['unread_ids'] = sorted(discovered - self.existing)
                    self.save()
                    fingerprint = hashlib.sha256(json.dumps([i.get('id') for i in candidates], sort_keys=True).encode()).hexdigest()
                    self.counts['search_pages'] += 1
                    repeated = bool(candidates) and fingerprint in row['fingerprints']
                    if not repeated:
                        for item in candidates:
                            self.check_stop()
                            ident, token = item.get('id'), item.get('xsec_token')
                            if not isinstance(ident, str) or not re.fullmatch(r'[0-9a-f]{24}', ident) or not isinstance(token, str) or not token:
                                self.counts['invalid_search_candidate'] += 1
                                continue
                            pair = (ident, query)
                            if ident in self.existing or pair in self.seen_pairs:
                                self.counts['duplicate_candidate'] += 1
                                if ident in task['unread_ids']:
                                    task['unread_ids'].remove(ident)
                                continue
                            try:
                                note = await client.get_note_by_id(ident, 'pc_search', token)
                            except SourceUnavailable:
                                self.counts['source_unavailable'] += 1
                                self.seen_pairs.add(pair)
                                task['unread_ids'].remove(ident)
                                self.save()
                                continue
                            self.counts['details'] += 1
                            if not note:
                                self.counts['empty_detail'] += 1
                                self.seen_pairs.add(pair)
                                task['unread_ids'].remove(ident)
                                continue
                            if note.get('note_id') != ident:
                                raise Stop('detail_identity_mismatch')
                            receipt, reason = model.prepare_note(note, query, self.catalog,
                                batch='xhs-year-20251026-20261025', collected_at=now(),
                                response_sha256=client.last_response_sha256)
                            if receipt:
                                self.accept(receipt)
                            else:
                                self.counts[reason] += 1
                            self.seen_pairs.add(pair)
                            task['unread_ids'].remove(ident)
                            self.save()
                        # A fingerprint acknowledges a fully processed page only.
                        # Otherwise an operator pause would discard its unread tail.
                        row['fingerprints'].append(fingerprint)
                    if missing_tail:
                        row.update(status='limited', reason='unread_candidates_missing_on_rediscovery')
                    elif repeated:
                        row.update(status='limited', reason='repeated_visible_page')
                    elif result.get('has_more') is False:
                        row.update(status='visible_end', reason='platform_has_more_false')
                    elif not candidates:
                        row.update(status='limited', reason='empty_candidates_without_explicit_end')
                    elif task['page'] >= self.args.max_search_pages:
                        row.update(status='limited', reason='configured_page_limit')
                    else:
                        row['page'] += 1
                    append_event(FOLDER / 'pages.jsonl', {**task, 'finished_at': now(), 'candidates': len(candidates),
                        'status': row['status'], 'next_page': row['page'], 'qualified_records': self.total})
                    self.state['in_flight_pages'].pop(str(task['id']))
                    row.pop('unread_ids', None)
                    self.save()
                finally:
                    self.active_queries.discard(index)
        except Stop as exc:
            if not self.stop.is_set() or str(exc) != self.stop_reason:
                self.request_stop(str(exc))
        except Exception as exc:
            self.record_error(exc)
            self.request_stop('local_or_transport_error_requires_review')

    def record_error(self, exc):
        error = {'type': type(exc).__name__, 'at': now(), 'frames': []}
        code = re.search(r'net::(ERR_[A-Z0-9_]+)', str(exc))
        if code:
            error['network_code'] = code.group(1)
        tb = exc.__traceback__
        while tb:
            error['frames'].append({'file': Path(tb.tb_frame.f_code.co_filename).name,
                                    'function': tb.tb_frame.f_code.co_name, 'line': tb.tb_lineno})
            tb = tb.tb_next
        self.state['last_error'] = error

    async def run(self):
        import httpx
        from playwright.async_api import async_playwright
        sys.path.insert(0, str(SDK))
        import config
        from media_platform.xhs.client import XiaoHongShuClient
        from tools import utils
        utils.logger.disabled = True
        config.XHS_INTERNATIONAL = False
        config.ENABLE_IP_PROXY = config.ENABLE_GET_COMMENTS = config.ENABLE_GET_MEDIA = False
        config.ENABLE_GET_SUB_COMMENTS = config.DISABLE_SSL_VERIFY = False
        expected = (SDK / 'media_platform/xhs/client.py').resolve()
        if Path(inspect.getsourcefile(XiaoHongShuClient.get_note_by_keyword)).resolve() != expected:
            raise Stop('unexpected_native_binding')
        self.state['native_client_sha256'] = hashlib.sha256(expected.read_bytes()).hexdigest()
        owner = self

        class Client(XiaoHongShuClient):
            last_started = None
            task_id = None
            last_response_sha256 = None
            headers_ready_after_pacing = False

            async def _pre_headers(self, url, params=None, payload=None):
                # Rate waiting happens BEFORE the native timestamp/signature is
                # produced. Slower global pacing must not age queued signatures.
                await owner.pace(self)
                headers = await super()._pre_headers(url, params=params, payload=payload)
                self.headers_ready_after_pacing = True
                return headers

            async def request(self, method, url, **kwargs):
                parts = urlsplit(url)
                if parts.scheme != 'https' or parts.netloc != 'edith.xiaohongshu.com' or (method, parts.path) not in ALLOWED:
                    raise Stop('unexpected_api_route')
                if not self.headers_ready_after_pacing:
                    raise Stop('request_missing_paced_native_headers')
                self.headers_ready_after_pacing = False
                owner.check_stop()
                owner.active_requests += 1
                if owner.active_requests > owner.args.concurrency:
                    raise Stop('concurrency_ceiling_violated')
                owner.state['request_sequence'] += 1
                attempt = owner.state['request_sequence']
                event = {'type': 'request_started', 'attempt': attempt, 'run_id': owner.run_id,
                         'task_id': self.task_id, 'method': method, 'route': parts.path, 'at': now()}
                owner.state['in_flight_requests'][str(attempt)] = event
                append_event(FOLDER / 'requests.jsonl', event)
                owner.counts['api_attempts'] += 1
                owner.save()
                began = time.monotonic()
                try:
                    response = await http.request(method, url, **kwargs)
                    self.last_response_sha256 = hashlib.sha256(response.content).hexdigest()
                    result = {'type': 'response_received', 'attempt': attempt, 'run_id': owner.run_id,
                              'at': now(), 'http_status': response.status_code, 'body_sha256': self.last_response_sha256,
                              'seconds': round(time.monotonic() - began, 3)}
                    try:
                        payload = response.json()
                    except ValueError:
                        payload = None
                    if response.status_code != 200 or not isinstance(payload, dict) or payload.get('success') is not True:
                        result['diagnostic'] = model.response_diagnostic(response.status_code, response.headers, payload)
                        owner.state['last_refusal'] = {'attempt': attempt, 'at': result['at'], 'route': parts.path,
                                                       'diagnostic': result['diagnostic']}
                    append_event(FOLDER / 'requests.jsonl', result)
                    owner.state['in_flight_requests'].pop(str(attempt))
                    owner.counts['api_responses'] += 1
                    owner.state['last_api_response_at'] = now()
                    if response.status_code in {401, 403, 429, 461, 471}:
                        raise Stop('platform_http_' + str(response.status_code))
                    if response.status_code != 200:
                        raise Stop('unexpected_http_' + str(response.status_code))
                    if payload is None:
                        raise Stop('non_json_response')
                    if not isinstance(payload, dict):
                        raise Stop('unexpected_response_shape')
                    code = payload.get('code')
                    if str(code) in {'300011', '300012'}:
                        raise Stop('platform_restriction_' + str(code))
                    if str(code) in {'-510000', '-510001'} and parts.path == '/api/sns/web/v1/feed':
                        raise SourceUnavailable()
                    if payload.get('success') is not True:
                        raise Stop('unsuccessful_api_response')
                    if not isinstance(payload.get('data'), dict):
                        raise Stop('unexpected_data_shape')
                    return payload['data']
                except SourceUnavailable:
                    raise
                except Stop as exc:
                    owner.request_stop(str(exc))
                    raise
                except Exception as exc:
                    owner.record_error(exc)
                    owner.request_stop('unconfirmed_request_requires_review')
                    raise Stop('unconfirmed_request_requires_review') from None
                finally:
                    owner.active_requests -= 1
                    owner.save()

        heartbeat = None
        context = None
        try:
            self.replay_receipts()
            self.check_stop()
            async with async_playwright() as pw:
                context = await pw.chromium.launch_persistent_context(str(PROFILE),
                    executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe', headless=True,
                    viewport={'width': 1280, 'height': 800}, locale='zh-CN', timezone_id='Asia/Shanghai', ignore_https_errors=False)
                try:
                    self.state['browser_started'] = True
                    self.state['browser_version'] = context.browser.version
                    page = context.pages[0] if context.pages else await context.new_page()
                    home = await page.goto(ORIGIN + '/explore', wait_until='domcontentloaded', timeout=45000)
                    if home is None or home.status != 200:
                        raise Stop('homepage_status_' + str(home.status if home else None))
                    await page.wait_for_timeout(2000)
                    if urlsplit(page.url).hostname != 'www.xiaohongshu.com' or urlsplit(page.url).path.startswith('/website-login/error'):
                        raise Stop('homepage_redirect_requires_review')
                    body = await page.locator('body').inner_text(timeout=10000)
                    if any(t in body for t in ('请通过验证', '安全验证', '访问过于频繁', '网络环境存在风险')):
                        raise Stop('manual_verification_required')
                    cookie_str, cookie_dict = await utils.convert_browser_context_cookies(context, urls=[ORIGIN])
                    if not cookie_dict.get('web_session'):
                        raise Stop('login_required')
                    headers = {'accept': 'application/json, text/plain, */*', 'content-type': 'application/json;charset=UTF-8',
                               'origin': ORIGIN, 'referer': ORIGIN + '/', 'Cookie': cookie_str,
                               'user-agent': await page.evaluate('navigator.userAgent')}
                    async with httpx.AsyncClient(timeout=30, follow_redirects=False, trust_env=False,
                            limits=httpx.Limits(max_connections=self.args.concurrency, max_keepalive_connections=self.args.concurrency)) as http:
                        # Each worker gets its OWN mutable signature/header dictionary.
                        clients = [Client(headers=dict(headers), playwright_page=page, cookie_dict=dict(cookie_dict))
                                   for _ in range(self.args.concurrency)]
                        auth = await clients[0].get('/api/sns/web/v1/user/selfinfo', params={})
                        if not isinstance(auth.get('result'), dict) or auth['result'].get('success') is not True:
                            raise Stop('login_not_confirmed_by_api')
                        self.state.update(status='running', login_confirmed=True)
                        self.save()
                        heartbeat = asyncio.create_task(self.heartbeat())
                        await asyncio.gather(*(self.worker(i + 1, c) for i, c in enumerate(clients)))
                        if not self.stop.is_set():
                            self.request_stop('visible_search_exhausted_or_limited', platform=False)
                finally:
                    if context is not None:
                        await context.close()
                        self.state['owned_browser_closed'] = True
                        context = None
        except Stop as exc:
            if not self.stop.is_set():
                self.request_stop(str(exc))
        except Exception as exc:
            self.record_error(exc)
            self.request_stop('local_or_transport_error_requires_review')
        finally:
            self.stop.set()
            if heartbeat is not None:
                heartbeat.cancel()
                try:
                    await heartbeat
                except asyncio.CancelledError:
                    pass
            if self.stop_reason == 'target_reached':
                status = 'target_reached'
            elif self.stop_reason == 'operator_pause':
                status = 'operator_paused'
            elif self.stop_reason == 'visible_search_exhausted_or_limited':
                status = 'search_limited_below_target'
            else:
                status = 'stopped_requires_review'
            self.state.update(status=status, finished_at=now())
            self.state['runs'][-1].update(finished_at=now(), status=status)
            self.save()
            print(json.dumps({'status': status, 'reason': self.stop_reason, 'qualified_records': self.total,
                              'target': self.args.target, 'state': str(self.state_path.relative_to(ROOT))}, ensure_ascii=True), flush=True)
        return 0 if self.state['status'] in {'target_reached', 'operator_paused'} else 2


def status():
    data = json.loads((FOLDER / 'state.json').read_bytes())
    _, count = model.existing_sources(store.DB_PATH)
    return {k: data.get(k) for k in ('schema', 'status', 'run_id', 'pid', 'run_started_at', 'updated_at', 'last_progress_at',
            'last_api_response_at', 'target', 'concurrency', 'qualified_records', 'counts', 'stop_reason',
            'run_added_records', 'run_elapsed_seconds', 'active_api_requests', 'last_error', 'last_refusal',
            'current_platform_stop', 'manual_reviews')} | {
        'database_qualified_records': count, 'in_flight_requests': len(data['in_flight_requests']),
        'in_flight_pages': len(data['in_flight_pages']),
        'queries_by_status': dict(Counter(q['status'] for q in data['queries'])),
        'platform_stop_present': (FOLDER / 'PLATFORM_STOP.json').exists() or (FOLDER.parent / 'PLATFORM_STOP.json').exists(),
        'catalog_unchanged': hashlib.sha256(store.CATALOG_PATH.read_bytes()).hexdigest() == data['catalog_sha256']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=int, default=10000)
    parser.add_argument('--concurrency', type=int, default=5)
    parser.add_argument('--interval', type=float, default=5)
    parser.add_argument('--global-interval', type=float, default=5)
    parser.add_argument('--max-search-pages', type=int, default=200)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--reviewed-resume', help='One-use approval file binding the current stop and successful manual/API review')
    parser.add_argument('--status', action='store_true')
    parser.add_argument('--pause', action='store_true')
    parser.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 5 or not 1 <= args.target <= 10000 or args.interval < 5 or args.global_interval < 1 or not 1 <= args.max_search_pages <= 200:
        parser.error('concurrency 1..5, target 1..10000, worker interval >=5s, global interval >=1s, pages 1..200')
    if args.status:
        print(json.dumps(status(), ensure_ascii=True))
        return 0
    if args.pause:
        current = json.loads((FOLDER / 'state.json').read_bytes())
        atomic_json(FOLDER / 'pause-request.json', {'at': now(), 'run_id': current['run_id'], 'reason': 'operator_request'})
        print('pause_requested')
        return 0
    if args.plan:
        catalog = model.load_original_catalog()
        print(json.dumps({'catalog_count': len(catalog), 'queries': len(model.keyword_plan(catalog)),
                          'window': model.WINDOW, 'target': args.target, 'concurrency': args.concurrency,
                          'global_start_interval_seconds': args.global_interval,
                          'per_worker_interval_seconds': args.interval,
                          'comments': False, 'window_complete': False}, ensure_ascii=True))
        return 0
    with singleton():
        return asyncio.run(Campaign(args).run())


if __name__ == '__main__':
    raise SystemExit(main())
