"""Single-worker Zhihu continuation using MediaCrawler's existing search filters.

Native browser/session/login/request/signing/extraction implementations are reused,
not replaced. Only the bounded search scheduling and private export metadata live
here. Only transient transport failures receive capped-backoff recovery;
refusals and unknown failures still propagate. Offline import retains the
original catalog, annual window, own-body matching, typed identity and 100000 cap.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts.import_zhihu_year import MAX_TARGET, import_files
from scripts.xhs_year import ORIGINAL_CATALOG_SHA256, WINDOW, load_original_catalog

NATIVE = ROOT / 'external/MediaCrawler'
TARGET = MAX_TARGET


def build_plan(catalog):
    """Exact original aliases only; no invented synonyms or composite queries."""
    queries = {}
    for item in catalog:
        for alias in item['aliases']:
            alias = alias.strip()
            if not alias or any(c in alias for c in ',/／（）()'):
                continue
            row = queries.setdefault(alias.casefold(), {'keyword': alias, 'meme_ids': []})
            if item['id'] not in row['meme_ids']:
                row['meme_ids'].append(item['id'])
    return [{**row, 'sort': sort, 'type': kind, 'time': 'a_year'}
            for sort in ('', 'upvoted_count', 'created_time')
            for kind in ('answer', 'article') for row in queries.values()]


def transport_error_type(error):
    """Unwrap native tenacity failures, never infer retryability from messages."""
    if type(error).__module__ == 'tenacity' and type(error).__name__ == 'RetryError':
        error = error.__cause__
    if isinstance(error, (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)):
        return type(error).__name__
    return None


async def collect_pages(plan, state, *, fetch, save, checkpoint, stop, pause,
                        interval, max_pages):
    """Recover transport failures in place; only persisted pages advance."""
    failures = 0
    while state['task_index'] < len(plan):
        if stop():
            return 'target_reached'
        task = plan[state['task_index']]
        page = state['next_page']
        await pause(interval)  # Empty/new queries must also respect the interval.
        if stop():
            return 'target_reached'
        try:
            rows = await fetch(task, page)
        except Exception as error:
            error_type = transport_error_type(error)
            if error_type is None:
                raise
            failures += 1
            delay = min(15 * 2 ** min(failures - 1, 5), 300)
            state.update(status='recovering_network', network_consecutive_failures=failures,
                network_recovery_attempts=state.get('network_recovery_attempts', 0) + 1,
                last_network_error_type=error_type, network_retry_delay_seconds=delay,
                network_retry_at_utc=(datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat())
            checkpoint()  # Preserve this task/page, not an imagined successful result.
            await pause(delay)
            continue
        if rows:
            await save(rows, task)
        if failures:
            state.update(status='collecting', network_consecutive_failures=0,
                         network_recovered_at_utc=datetime.now(timezone.utc).isoformat())
            state.pop('network_retry_at_utc', None)
            state.pop('network_retry_delay_seconds', None)
            failures = 0
        if not rows or page >= max_pages:
            state.update(task_index=state['task_index'] + 1, next_page=1)
        else:
            state['next_page'] = page + 1
        checkpoint()
    return 'target_reached' if stop() else 'plan_exhausted'


def write_json(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def recover_exports(job, catalog):
    """Before resuming, isolate interrupted tails and import already-saved pages.

    Only append a missing newline; keep every existing byte and complete line.
    The saved cursor replays the interrupted page, so its first row cannot become
    glued to a previous partial JSON value. Caller must hold the worker lock.
    """
    files = sorted((job / 'output/zhihu/jsonl').glob('search_contents_*.jsonl'))
    for path in files:
        with path.open('r+b') as handle:
            handle.seek(0, 2)
            if not handle.tell():
                continue
            handle.seek(-1, 2)
            if handle.read(1) != b'\n':
                handle.seek(0, 2)
                handle.write(b'\n')
    return import_files(files, db_path=store.DB_PATH, catalog=catalog, target=TARGET)


@contextmanager
def worker_lock():
    """OS-owned lock is released on exit/crash; never steal a stale PID lock."""
    path = ROOT / 'artifacts/zhihu-year/filtered-worker.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as handle:
        if not path.stat().st_size:
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == 'nt':
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def run(job, *, interval=3, max_pages=10, resume=False):
    job = Path(job).resolve()
    if job.parent != (ROOT / 'data/crawler').resolve() or not job.name.startswith('zhihu-native-filtered-'):
        raise ValueError('expected_owned_zhihu_native_filtered_job')
    if interval < 2 or not 1 <= max_pages <= 10:
        raise ValueError('requires_interval_at_least_2s_and_1_to_10_pages')
    catalog = load_original_catalog()
    plan = build_plan(catalog)
    state_path = job / 'state.json'
    manifest_path = job / 'launch.json'
    if state_path.exists() and not resume:
        raise ValueError('existing_job_requires_explicit_resume')
    job.mkdir(parents=True, exist_ok=True)
    with worker_lock():
        if resume:
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            if manifest['query_plan'] != plan or manifest['max_pages'] != max_pages:
                raise ValueError('resume_plan_changed')
            state = json.loads(state_path.read_text(encoding='utf-8'))
        else:
            manifest = {'started_at': datetime.now(timezone.utc).isoformat(),
                'mode': 'native-filtered-search-v1', 'entrypoint': 'scripts/run_zhihu_filtered.py',
                'native_client': 'ZhiHuClient.get_note_by_keyword', 'query_plan': plan,
                'max_pages': max_pages, 'interval_seconds': interval, 'concurrency': 1,
                'cdp_debug_port': 9237, 'profile': 'data/crawler_profiles/zhihu-year',
                'comments': False, 'media': False, 'proxy': False,
                'catalog_sha256': ORIGINAL_CATALOG_SHA256, 'window': WINDOW,
                'time_filter_note': 'Native rolling a_year is for recall only; fixed original annual eligibility remains offline.',
                'window_complete': False, 'target_qualified_records': TARGET,
                'custom_request_signing_login_overrides': False}
            state = {'task_index': 0, 'next_page': 1}
        manifest['worker_pid'] = os.getpid()
        manifest['target_qualified_records'] = TARGET
        manifest['interval_seconds'] = interval
        manifest['transport_recovery'] = {'enabled': True, 'initial_delay_seconds': 15,
                                          'max_delay_seconds': 300, 'refusals_retried': False}
        write_json(manifest_path, manifest)
        recovered = recover_exports(job, catalog)
        state.pop('error_type', None)  # A previous exited session's error is not current.
        state.update(status='starting_native_session', worker_pid=os.getpid(),
                     target_qualified_records=TARGET,
                     database_qualified_records=recovered['database_qualified_records'],
                     offline_import=recovered)

        def checkpoint():
            state['checked_at_utc'] = datetime.now(timezone.utc).isoformat()
            write_json(state_path, state)

        checkpoint()
        if state['database_qualified_records'] >= TARGET:
            state['status'] = 'target_reached'
            checkpoint()
            return state
        previous_cwd, previous_path = Path.cwd(), list(sys.path)
        try:
            os.chdir(NATIVE)
            sys.path.insert(0, str(NATIVE))
            import config
            config.PLATFORM = 'zhihu'
            config.CRAWLER_TYPE = 'search'
            config.LOGIN_TYPE = 'qrcode'
            config.ENABLE_CDP_MODE = True
            config.CDP_CONNECT_EXISTING = True
            config.CDP_DEBUG_PORT = 9237
            config.AUTO_CLOSE_BROWSER = False
            config.HEADLESS = config.CDP_HEADLESS = False
            config.ENABLE_IP_PROXY = False
            config.ENABLE_GET_COMMENTS = config.ENABLE_GET_SUB_COMMENTS = config.ENABLE_GET_MEDIA = False
            config.ENABLE_GET_WORDCLOUD = False
            config.MAX_CONCURRENCY_NUM = 1
            config.SAVE_DATA_OPTION = 'jsonl'
            config.SAVE_DATA_PATH = str(job / 'output')
            from media_platform.zhihu.core import ZhihuCrawler
            from media_platform.zhihu.field import SearchSort, SearchTime, SearchType
            from store.zhihu import ZhihuStoreFactory
            from var import source_keyword_var

            class FilteredCrawler(ZhihuCrawler):
                async def launch_browser(self, *args, **kwargs):
                    # Do not silently fall back to a different profile after CDP failure.
                    raise RuntimeError('dedicated_cdp_connection_required')

                async def search(self):
                    state['status'] = 'collecting'
                    checkpoint()

                    async def fetch(task, page):
                        source_keyword_var.set(task['keyword'])
                        state.update(current_keyword=task['keyword'], current_sort=task['sort'],
                                     current_type=task['type'], attempted_page=page)
                        checkpoint()
                        return await self.zhihu_client.get_note_by_keyword(
                            keyword=task['keyword'], page=page, sort=SearchSort(task['sort']),
                            note_type=SearchType(task['type']), search_time=SearchTime(task['time']))

                    async def save(rows, task):
                        for content in rows:
                            payload = content.model_dump()
                            payload.update(source_keyword=task['keyword'],
                                collection_method='native-filtered-search-v1',
                                search_sort=task['sort'], search_type=task['type'], search_time=task['time'])
                            await ZhihuStoreFactory.create_store().store_content(payload)
                        files = sorted((job / 'output/zhihu/jsonl').glob('search_contents_*.jsonl'))
                        report = await asyncio.to_thread(import_files, files, db_path=store.DB_PATH,
                                                        catalog=catalog, target=TARGET)
                        state['offline_import'] = report
                        state['database_qualified_records'] = report['database_qualified_records']

                    state['status'] = await collect_pages(plan, state, fetch=fetch, save=save,
                        checkpoint=checkpoint, stop=lambda: state['database_qualified_records'] >= TARGET,
                        pause=asyncio.sleep, interval=interval, max_pages=max_pages)
                    checkpoint()

            async def collect():
                crawler = FilteredCrawler()
                try:
                    await crawler.start()
                finally:
                    if crawler.cdp_manager:
                        await crawler.cdp_manager.cleanup()

            asyncio.run(collect())
        except BaseException as error:
            state.update(status='blocked_native_or_local_error', error_type=type(error).__name__)
            checkpoint()
            raise
        finally:
            os.chdir(previous_cwd)
            sys.path[:] = previous_path
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', type=Path, required=True)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--interval', type=float, default=3)
    parser.add_argument('--max-pages', type=int, default=10)
    args = parser.parse_args()
    state = run(args.job, interval=args.interval, max_pages=args.max_pages, resume=args.resume)
    print(json.dumps({'status': state['status'], 'database_qualified_records': state['database_qualified_records']}, ensure_ascii=True))


if __name__ == '__main__':
    main()
