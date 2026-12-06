"""Finite full-catalog Douyin website campaign, separate from the finished pilot.

Only normal original-profile Chrome navigation/scrolling generates requests.
No direct API, signing, access bypass, media export or other-platform recovery.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts import douyin_year as year
from scripts import run_douyin_pilot as browser
from scripts.xhs_year import load_original_catalog, ORIGINAL_CATALOG_SHA256, WINDOW

MAX_PAGES = 10
INTERVAL = 15


def build_plan(catalog, *, completed_queries=()):
    aliases = {}
    for item in catalog:
        for alias in item['aliases']:
            if alias.strip():
                aliases.setdefault(alias.casefold(), alias)
    completed = {query.casefold() for query in completed_queries}
    if not completed <= aliases.keys():
        raise ValueError('completed_query_not_in_original_catalog')
    return [alias for key, alias in aliases.items() if key not in completed]


def advance_checkpoint(manifest, state, diagnostic):
    more, cursor = diagnostic.get('has_more'), diagnostic.get('cursor')
    if type(more) is not int or more not in (0, 1):
        raise browser.PlatformStop('pagination_shape_needs_diagnosis')
    if more == 0 or state['page_index'] + 1 >= manifest['max_pages_per_query']:
        state.update(query_index=state['query_index'] + 1, page_index=0, next_cursor=0)
    else:
        if type(cursor) is not int or cursor <= state['next_cursor']:
            raise browser.PlatformStop('pagination_cursor_not_advancing')
        state.update(page_index=state['page_index'] + 1, next_cursor=cursor)


async def collect_campaign(manifest, state, *, fetch, save, checkpoint, pause=asyncio.sleep):
    while state['query_index'] < len(manifest['plan']):
        if state.get('last_search_at_utc'):
            wait = manifest['interval_seconds'] - (browser.now() - datetime.fromisoformat(
                state['last_search_at_utc'])).total_seconds()
            if wait > 0:
                await pause(wait)
        query = manifest['plan'][state['query_index']]
        state.update(status='collecting', current_query=query,
                     last_search_at_utc=browser.now().isoformat(),
                     updated_at_utc=browser.now().isoformat(),
                     attempts_for_current_page=state.get('attempts_for_current_page', 0) + 1)
        checkpoint(state)
        try:
            rows, diagnostic = await fetch(query, state['page_index'], state['next_cursor'])
            report = save(state['query_index'], state['page_index'], query, rows, diagnostic)
            state.update(database_qualified_records=report['database_qualified_records'],
                         last_import=report)
            advance_checkpoint(manifest, state, diagnostic)
        except browser.RecoverableNetwork as error:
            attempts = state['attempts_for_current_page']
            delay = 15 * 2 ** (attempts - 1)
            state.update(status='recovering_network' if attempts < 3 else 'network_recovery_exhausted',
                         network_error_type=type(error).__name__,
                         retry_at_utc=(browser.now() + timedelta(seconds=delay)).isoformat()
                         if attempts < 3 else None,
                         retry_delay_seconds=delay, updated_at_utc=browser.now().isoformat())
            checkpoint(state)
            if attempts >= 3:
                return
            await pause(delay)
            continue
        except browser.PlatformStop as error:
            state.update(status='stopped_access_or_diagnosis', stop_reason=str(error),
                         retry_at_utc=None, updated_at_utc=browser.now().isoformat())
            checkpoint(state)
            return
        state.update(attempts_for_current_page=0, updated_at_utc=browser.now().isoformat())
        for key in ('network_error_type', 'retry_at_utc', 'retry_delay_seconds'):
            state.pop(key, None)
        checkpoint(state)
    state.update(status='plan_exhausted', updated_at_utc=browser.now().isoformat())
    checkpoint(state)


def verified_pilot_seed(job):
    year.source_files([job])
    manifest = json.loads((job / 'manifest.json').read_text(encoding='utf-8'))
    state = json.loads((job / 'state.json').read_text(encoding='utf-8'))
    if (state['status'] != 'plan_exhausted' or state['query_index'] != len(manifest['plan'])
            or manifest['catalog_sha256'] != ORIGINAL_CATALOG_SHA256
            or manifest['window'] != WINDOW
            or manifest['plan'] != browser.build_plan(load_original_catalog())
            or manifest['max_pages_per_query'] != 1 or manifest['target'] != 100
            or manifest['transport'] != 'normal_chrome_website_only'):
        raise ValueError('pilot_seed_not_verified_completed_original_plan')
    for index, query in enumerate(manifest['plan']):
        receipt = json.loads((job / f'page-{index:03d}.json').read_text(encoding='utf-8'))
        path = job / f'search-{index:03d}.jsonl'
        if (receipt['query'] != query or receipt['query_index'] != index
                or receipt['source_filename'] != path.name
                or hashlib.sha256(path.read_bytes()).hexdigest() != receipt['source_file_sha256']
                or receipt['http_status'] != 200 or receipt['api_status'] != 0):
            raise ValueError('pilot_seed_page_provenance_mismatch')
    return manifest['plan']


def reconcile_saved_pages(job, manifest, state):
    """Recover committed page pairs before any website action; never overwrite."""
    position = dict(query_index=0, page_index=0, next_cursor=0)
    while position['query_index'] < len(manifest['plan']):
        index, page = position['query_index'], position['page_index']
        stem = f'q{index:03d}-p{page:03d}'
        receipt_path, source = job / f'page-{stem}.json', job / f'search-{stem}.jsonl'
        if not receipt_path.exists():
            if source.exists():
                raise browser.PlatformStop('orphan_projection_requires_offline_receipt_diagnosis')
            break
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        content = source.read_bytes()
        if (receipt['query_index'] != index or receipt['page_index'] != page
                or receipt['query'] != manifest['plan'][index]
                or receipt['source_filename'] != source.name
                or hashlib.sha256(content).hexdigest() != receipt['source_file_sha256']
                or receipt['http_status'] != 200 or receipt['api_status'] != 0
                or receipt['endpoint_path'] not in browser.SEARCH_PATHS
                or receipt['own_caption_rows'] != len(content.splitlines())):
            raise browser.PlatformStop('saved_page_provenance_mismatch')
        for line in content.splitlines(keepends=True):
            raw = json.loads(line)
            if (not line.endswith(b'\n') or raw.get('source_keyword') != receipt['query']
                    or raw.get('collection_method') != year.CAMPAIGN_METHOD
                    or raw.get('response_sha256') != receipt['response_sha256']):
                raise browser.PlatformStop('saved_projection_provenance_mismatch')
        advance_checkpoint(manifest, position, receipt)
    state.update(position)


@contextmanager
def import_lock():
    """Serialize collector and scheduled reconciliation without stopping collection."""
    import msvcrt
    path = ROOT / 'artifacts/douyin-year/importer.lock'
    with path.open('a+b') as stream:
        if not path.stat().st_size:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def reconcile_sources(catalog):
    with import_lock():
        return _reconcile_sources(catalog)


def _reconcile_sources(catalog):
    jobs = sorted(path for path in (ROOT / 'data/crawler').iterdir()
                  if path.is_dir() and path.name.startswith(
                      ('douyin-browser-pilot-', 'douyin-browser-campaign-')))
    files = year.source_files(jobs, campaign=True)
    report = year.import_files(files, db_path=store.DB_PATH, catalog=catalog,
                               target=None, campaign=True)
    return dict(report, completed_at_utc=browser.now().isoformat(),
                jobs_read=len(jobs), files_read=len(files), network_requests_sent=0)


async def run(args):
    job = args.job.resolve()
    year.source_files([job], campaign=True)
    if not job.name.startswith('douyin-browser-campaign-'):
        raise ValueError('formal_campaign_requires_new_separate_job')
    snapshot = browser.process_snapshot(job)
    if (not snapshot['browser_verified'] or snapshot['importers']
            or not browser.single_worker(snapshot, os.getpid())):
        raise RuntimeError('dedicated_browser_or_single_worker_verification_failed')
    catalog = load_original_catalog()
    path = job / 'manifest.json'
    if path.exists():
        if not args.resume:
            raise ValueError('existing_campaign_requires_resume')
        manifest = json.loads(path.read_text(encoding='utf-8'))
        state = json.loads((job / 'state.json').read_text(encoding='utf-8'))
        seed_job = (ROOT / manifest['pilot_seed_job']).resolve()
    else:
        if args.pilot_job is None:
            raise ValueError('initial_campaign_requires_verified_pilot_seed')
        seed_job = args.pilot_job.resolve()
        manifest = None
    completed = verified_pilot_seed(seed_job)
    expected = dict(plan=build_plan(catalog, completed_queries=completed),
                    completed_pilot_queries=completed,
                    pilot_seed_job=seed_job.relative_to(ROOT).as_posix(),
                    max_pages_per_query=MAX_PAGES, interval_seconds=INTERVAL,
                    record_target=None, window=WINDOW, catalog_sha256=ORIGINAL_CATALOG_SHA256,
                    profile='data/crawler_profiles/douyin-year', cdp_port=9238,
                    transport='normal_chrome_website_only', production_campaign=True,
                    collection_method=year.CAMPAIGN_METHOD,
                    authorization='user_requested_formal_collection_after_completed_pilot')
    if manifest is not None:
        if any(manifest.get(key) != value for key, value in expected.items()):
            raise ValueError('formal_campaign_manifest_scope_mismatch')
    else:
        if job.exists() and any(path.name not in ('stdout.log', 'stderr.log') for path in job.iterdir()):
            raise ValueError('refusing_to_initialize_nonempty_campaign_job')
        job.mkdir(parents=True, exist_ok=True)
        manifest = dict(created_at_utc=browser.now().isoformat(), **expected)
        browser.write_json(path, manifest)
        state = dict(status='starting', query_index=0, page_index=0, next_cursor=0)
    def checkpoint(value):
        value['worker_pid'] = os.getpid()
        browser.write_json(job / 'state.json', value)
    state.update(browser=snapshot['browsers'][0],
                 window_check=browser.background_windows(snapshot, allow_hide=True),
                 production_campaign=True)
    checkpoint(state)
    report = reconcile_sources(catalog)
    state.update(database_qualified_records=report['database_qualified_records'], last_import=report)
    if state.get('status') in ('stopped_access_or_diagnosis', 'network_recovery_exhausted'):
        raise RuntimeError('access_or_exhausted_network_stop_requires_diagnosis')
    try:
        reconcile_saved_pages(job, manifest, state)
    except browser.PlatformStop as error:
        state.update(status='stopped_access_or_diagnosis', stop_reason=str(error),
                     updated_at_utc=browser.now().isoformat())
        checkpoint(state)
        return
    if state['query_index'] >= len(manifest['plan']):
        state.update(status='plan_exhausted', updated_at_utc=browser.now().isoformat())
        checkpoint(state)
        return
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        connection = await pw.chromium.connect_over_cdp('http://127.0.0.1:9238', timeout=20000)
        contexts = connection.contexts
        if len(contexts) != 1:
            raise RuntimeError('expected_unique_original_browser_context')
        context = contexts[0]
        pages = [page for page in context.pages if urlparse(page.url).hostname == 'www.douyin.com']
        if len(pages) != 1:
            raise RuntimeError('expected_unique_existing_douyin_page')
        page = pages[0]
        async def fetch(query, page_index, cursor):
            return await browser.browser_search(page, context, query,
                advance=page_index > 0, expected_cursor=cursor,
                collection_method=year.CAMPAIGN_METHOD)
        def save(index, page_index, query, rows, diagnostic):
            stem = f'q{index:03d}-p{page_index:03d}'
            source, receipt = job / f'search-{stem}.jsonl', job / f'page-{stem}.json'
            if source.exists() or receipt.exists():
                raise RuntimeError('refusing_to_overwrite_campaign_evidence')
            if page_index:
                previous = json.loads((job / f'page-q{index:03d}-p{page_index - 1:03d}.json').read_text(encoding='utf-8'))
                if previous['response_sha256'] == diagnostic['response_sha256']:
                    raise browser.PlatformStop('repeated_website_page_needs_diagnosis')
            with import_lock():
                content = b''.join((json.dumps(row, ensure_ascii=False) + '\n').encode('utf-8') for row in rows)
                with source.open('xb') as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                browser.write_json(receipt, dict(query_index=index, page_index=page_index,
                    query=query, checked_at_utc=browser.now().isoformat(),
                    source_filename=source.name, source_file_sha256=hashlib.sha256(content).hexdigest(),
                    **diagnostic))
                return _reconcile_sources(catalog)
        await collect_campaign(manifest, state, fetch=fetch, save=save, checkpoint=checkpoint)
    # Do not close the user's original dedicated normal Chrome.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', required=True, type=Path)
    parser.add_argument('--pilot-job', type=Path)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    try:
        with browser.worker_lock():
            asyncio.run(run(args))
    except Exception as error:
        print(json.dumps(dict(checked_at_utc=browser.now().isoformat(),
                              status='worker_failed', error_type=type(error).__name__)), flush=True)
        path = args.job.resolve() / 'state.json'
        if path.exists():
            state = json.loads(path.read_text(encoding='utf-8'))
            if state.get('worker_pid') == os.getpid() and state.get('status') not in (
                    'stopped_access_or_diagnosis', 'network_recovery_exhausted'):
                state.update(status='worker_failed', error_type=type(error).__name__,
                             updated_at_utc=browser.now().isoformat())
                browser.write_json(path, state)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
