"""Finite user-authorized 100000-body-candidate KS campaign, quiet normal Chrome."""
from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts import kuaishou_browser as browser, kuaishou_year as year
from scripts import own_text_policy as policy
from scripts.xhs_year import load_original_catalog, ORIGINAL_CATALOG_SHA256, WINDOW

INTERVAL = 20
MAX_PAGES = 500
TERMINAL = {'target_reached', 'plan_exhausted', 'stopped_access_or_diagnosis'}
RESUMABLE_LOCAL_STOPS = {'verified_local_ui_scroll_fix'}


def prepare_resume(state, *, resume):
    if state.get('browser_ui_position_invalidated_by_normal_reload'):
        return False
    if state.get('status') in {'target_reached', 'plan_exhausted'}:
        return False
    if state.get('status') != 'stopped_access_or_diagnosis':
        return True
    if not resume or state.get('stop_reason') not in RESUMABLE_LOCAL_STOPS:
        return False
    state['verified_local_repair'] = 'mouse wheel was at viewport origin outside the scrollable results panel; moved pointer into result viewport'
    state['repaired_stop_reason'] = state.pop('stop_reason')
    state['status'] = 'resuming_after_verified_local_repair'
    state['currently_collecting'] = False
    return True


@contextmanager
def worker_lock():
    import msvcrt
    browser.OUT.mkdir(parents=True, exist_ok=True)
    with (browser.OUT / 'worker.lock').open('a+b') as stream:
        if not stream.tell():
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def build_plan(catalog):
    aliases = {a.casefold(): a for r in reversed(catalog) for a in r['aliases'] if a.strip()}
    preferred = ['草台班子', '破防', '红温', '牛马', '内卷', '摸鱼', '人机', '偷感', '显眼包', '老六']
    result = []
    for a in preferred + [a for r in catalog for a in r['aliases']]:
        key = a.casefold()
        if key in aliases and key not in {x.casefold() for x in result}:
            result.append(aliases[key])
    return result


def expected_manifest(catalog):
    return dict(plan=build_plan(catalog), record_target=year.TARGET, max_pages_per_query=MAX_PAGES,
        interval_seconds=INTERVAL, catalog_sha256=ORIGINAL_CATALOG_SHA256, window=WINDOW,
        matching_policy=policy.VERSION, original_query_match_required=False,
        profile='data/crawler_profiles/kuaishou-year', cdp_port=browser.PORT,
        transport='normal_chrome_website_ui_only', collection_method=year.METHOD,
        own_caption_only=True, comments_enabled=False, raw_responses_archived=False,
        authorization='user_requested_100000_body_matches_and_30_minute_monitor')


def advance_checkpoint(manifest, state, receipt):
    cursor = receipt.get('request_cursor')
    if not isinstance(cursor, str):
        raise browser.Stop('saved_request_cursor_unknown')
    if state['page_index'] and (not cursor or cursor != state['previous_cursor']):
        raise browser.Stop('saved_pagination_not_advancing')
    if type(receipt.get('query_exhausted')) is not bool:
        raise browser.Stop('saved_exhaustion_flag_unknown')
    if receipt['query_exhausted'] or state['page_index'] + 1 >= manifest['max_pages_per_query']:
        state.update(query_index=state['query_index'] + 1, page_index=0, previous_cursor=None,
                     previous_identity_sha256=None)
    else:
        next_cursor = receipt.get('response_cursor')
        if not next_cursor or next_cursor == cursor:
            raise browser.Stop('missing_or_repeated_next_cursor')
        state.update(page_index=state['page_index'] + 1, previous_cursor=next_cursor,
                     previous_identity_sha256=receipt['identity_sha256'])


def save_page(job, state, query, rows, diagnostic):
    stem = f"q{state['query_index']:03d}-p{state['page_index']:03d}"
    source, receipt = job / f'search-{stem}.jsonl', job / f'page-{stem}.json'
    if source.exists() or receipt.exists():
        raise browser.Stop('refusing_to_overwrite_durable_page')
    identity_sha = hashlib.sha256(json.dumps([r['photo_id'] for r in rows], separators=(',', ':')).encode()).hexdigest()
    if rows and state.get('previous_identity_sha256') == identity_sha:
        raise browser.Stop('repeated_website_page_requires_diagnosis')
    content = b''.join((json.dumps(r, ensure_ascii=False) + '\n').encode('utf-8') for r in rows)
    with source.open('xb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    value = dict(diagnostic, query=query, query_index=state['query_index'], page_index=state['page_index'],
        identity_sha256=identity_sha, source_filename=source.name,
        source_projection_sha256=hashlib.sha256(content).hexdigest(), checked_at_utc=browser.now().isoformat())
    browser.write_json(receipt, value)
    return source, content, value


def reconcile_saved(job, manifest, state, catalog):
    position = dict(query_index=0, page_index=0, previous_cursor=None, previous_identity_sha256=None)
    seen = set()
    while position['query_index'] < len(manifest['plan']):
        stem = f"q{position['query_index']:03d}-p{position['page_index']:03d}"
        source, receipt = job / f'search-{stem}.jsonl', job / f'page-{stem}.json'
        if not receipt.exists():
            if source.exists():
                raise browser.Stop('orphan_projection_requires_offline_diagnosis')
            break
        value = json.loads(receipt.read_text(encoding='utf-8'))
        if value.get('query_index') != position['query_index'] or value.get('page_index') != position['page_index']:
            raise browser.Stop('saved_page_position_mismatch')
        query = manifest['plan'][position['query_index']]
        content = year.verify_projection(source, value, query=query)
        if value.get('identity_sha256') != hashlib.sha256(json.dumps([json.loads(line)['photo_id'] for line in content.splitlines()], separators=(',', ':')).encode()).hexdigest():
            raise browser.Stop('saved_identity_hash_mismatch')
        advance_checkpoint(manifest, position, value)
        year.import_content(content, source_file=source.relative_to(ROOT).as_posix(), catalog=catalog)
        seen.update((source.name, receipt.name))
    if {p.name for p in job.glob('search-*.jsonl')} | {p.name for p in job.glob('page-*.json')} != seen:
        raise browser.Stop('unexpected_or_orphan_saved_page')
    state.update(position)


async def collect_campaign(manifest, state, *, fetch, save, checkpoint, pause=asyncio.sleep):
    while state['query_index'] < len(manifest['plan']):
        if state['database_qualified_records'] >= manifest['record_target']:
            break
        if state.get('last_search_at_utc'):
            delay = manifest['interval_seconds'] - (browser.now() - datetime.fromisoformat(state['last_search_at_utc'])).total_seconds()
            if delay > 0:
                await pause(delay)
        query = manifest['plan'][state['query_index']]
        state.update(status='collecting', current_query=query, last_search_at_utc=browser.now().isoformat(), currently_collecting=True)
        checkpoint(state)
        try:
            rows, diagnostic = await fetch(query, state['page_index'], state.get('previous_cursor'))
            receipt, report = save(state, query, rows, diagnostic)
            state.update(database_qualified_records=report['database_qualified_records'], last_import=report,
                         normal_search_or_scroll_actions=state.get('normal_search_or_scroll_actions', 0) + 1)
            advance_checkpoint(manifest, state, receipt)
        except browser.Stop as error:
            state.update(status='stopped_access_or_diagnosis', stop_reason=str(error),
                         stop_diagnostic=error.diagnostic, currently_collecting=False)
            checkpoint(state)
            return
        checkpoint(state)
    state.update(status='target_reached' if state['database_qualified_records'] >= manifest['record_target'] else 'plan_exhausted',
                 currently_collecting=False, completed_at_utc=browser.now().isoformat())
    checkpoint(state)


async def run(job, *, resume=False):
    job = job.resolve()
    if job.parent != (ROOT / 'data/crawler').resolve() or not job.name.startswith('kuaishou-browser-campaign-'):
        raise ValueError('unowned_campaign_job')
    catalog = load_original_catalog()
    expected = expected_manifest(catalog)
    manifest_path = job / 'manifest.json'
    if manifest_path.exists():
        if not resume:
            raise ValueError('existing_campaign_requires_resume')
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        state = json.loads((job / 'state.json').read_text(encoding='utf-8'))
        if any(manifest.get(k) != v for k, v in expected.items()):
            raise ValueError('campaign_scope_drift')
        if state.get('status') in TERMINAL and not prepare_resume(state, resume=resume):
            return state
    else:
        if resume or not job.exists() or any(p.name not in ('stdout.log', 'stderr.log') for p in job.iterdir()):
            raise ValueError('unsafe_campaign_initialization')
        manifest = dict(expected, created_at_utc=browser.now().isoformat())
        browser.write_json(manifest_path, manifest)
        state = dict(status='starting', query_index=0, page_index=0, previous_cursor=None,
                     previous_identity_sha256=None, normal_search_or_scroll_actions=0)
    def checkpoint(value):
        value.update(job=job.relative_to(ROOT).as_posix(), worker_pid=os.getpid(),
                     updated_at_utc=browser.now().isoformat(), record_target=year.TARGET,
                     monitor_interval_seconds=1800, comments_enabled=False,
                     direct_api_calls=0, native_client_used=False, custom_signing=False,
                     matching_policy=policy.VERSION)
        browser.write_json(job / 'state.json', value)
        browser.write_json(browser.OUT / 'formal-status.json', value)
    checkpoint(state)
    old_browser = state.get('browser')
    snap = browser.snapshot(job)
    if not snap['browser_verified'] or snap['importers'] or not browser.single_worker(snap, os.getpid()):
        raise browser.Stop('dedicated_browser_or_single_worker_not_verified')
    state['window_check'] = browser.background_windows(snap, allow_hide=True)
    if not state['window_check']['unrelated_visibility_unchanged']:
        raise browser.Stop('window_ownership_check_failed')
    reconcile_saved(job, manifest, state, catalog)
    with sqlite3.connect(store.DB_PATH.resolve().as_uri() + '?mode=ro', uri=True) as con:
        state['database_qualified_records'] = year.qualified_count(con)
    state['browser'] = snap['browsers'][0]
    checkpoint(state)
    if state['database_qualified_records'] >= year.TARGET or state['query_index'] >= len(manifest['plan']):
        state.update(status='target_reached' if state['database_qualified_records'] >= year.TARGET else 'plan_exhausted', currently_collecting=False)
        checkpoint(state)
        return state
    if state['page_index'] and (not old_browser or old_browser != snap['browsers'][0]):
        raise browser.Stop('resume_browser_ui_position_requires_diagnosis')
    from playwright.async_api import async_playwright
    async with async_playwright() as playwright:
        connection = await playwright.chromium.connect_over_cdp('http://127.0.0.1:9239', timeout=20000)
        if len(connection.contexts) != 1:
            raise browser.Stop('unique_original_browser_context_missing')
        context = connection.contexts[0]
        pages = [p for p in context.pages if urlparse(p.url).hostname == 'www.kuaishou.com']
        if len(pages) != 1:
            raise browser.Stop('unique_original_kuaishou_page_missing')
        page = pages[0]
        await browser.session_ok(page, context)
        async def idle_route(handle):
            request = handle.request
            parsed = urlparse(request.url)
            if (request.resource_type == 'media'
                    or (parsed.hostname == 'www.kuaishou.com' and parsed.path == '/rest/v/search/feed')):
                await handle.abort()
            else:
                await handle.continue_()
        await context.route('**/*', idle_route)
        async def fetch(query, page_index, cursor):
            fresh = browser.snapshot(job)
            if not fresh['browser_verified'] or fresh['browsers'] != snap['browsers'] or not browser.single_worker(fresh, os.getpid()) or fresh['importers']:
                raise browser.Stop('fresh_browser_or_worker_ownership_changed')
            state['window_check'] = browser.background_windows(fresh, allow_hide=True)
            return await browser.search(context, page, query, advance=page_index > 0, previous_cursor=cursor)
        def save(value, query, rows, diagnostic):
            advance_checkpoint(manifest, dict(value), dict(diagnostic, identity_sha256=None))
            source, content, receipt = save_page(job, value, query, rows, diagnostic)
            report = year.import_content(content, source_file=source.relative_to(ROOT).as_posix(), catalog=catalog)
            return receipt, report
        try:
            await collect_campaign(manifest, state, fetch=fetch, save=save, checkpoint=checkpoint)
        finally:
            await context.unroute('**/*', idle_route)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', type=Path, required=True)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    job = args.job.resolve()
    try:
        with worker_lock():
            state = asyncio.run(run(job, resume=args.resume))
        result = dict(status=state['status'], database_qualified_records=state.get('database_qualified_records'),
                      stop_reason=state.get('stop_reason'), checked_at_utc=browser.now().isoformat())
        print(json.dumps(result, ensure_ascii=True), flush=True)
    except Exception as error:
        path = job / 'state.json'
        if path.exists():
            state = json.loads(path.read_text(encoding='utf-8'))
            if state.get('worker_pid') == os.getpid():
                state.update(status='stopped_access_or_diagnosis' if isinstance(error, browser.Stop) else 'worker_failed',
                    error_type=type(error).__name__, currently_collecting=False, updated_at_utc=browser.now().isoformat())
                if isinstance(error, browser.Stop):
                    state['stop_reason'] = str(error)
                    state['stop_diagnostic'] = error.diagnostic
                browser.write_json(path, state)
                browser.write_json(browser.OUT / 'formal-status.json', state)
        print(json.dumps(dict(status='worker_failed', error_type=type(error).__name__, checked_at_utc=browser.now().isoformat())), flush=True)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
