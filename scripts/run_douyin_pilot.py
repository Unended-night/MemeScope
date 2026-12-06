"""Bounded normal-website Douyin pilot; never sign or replay private API requests.

Run with the native venv Python and an absolute --job. One original-profile
browser, one worker, twelve first-page searches at most, 100 eligible candidates.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import parse_qs, quote, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts import douyin_year as year
from scripts.xhs_year import load_original_catalog, keyword_plan, WINDOW, ORIGINAL_CATALOG_SHA256

PROFILE = ROOT / 'data/crawler_profiles/douyin-year'
PORT = 9238
SEARCH_PATHS = {'/aweme/v1/web/search/item/', '/aweme/v1/web/general/search/single/'}
MAX_QUERIES = 12
INTERVAL = 15


def now():
    return datetime.now(timezone.utc)


def write_json(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


def build_plan(catalog):
    originals = {row['keyword'] for row in keyword_plan(catalog)}
    preferred = ['草台班子', '显眼包', '破防', '牛马', '红温', '偷感', '松弛感',
                 '班味', '遥遥领先', '尊嘟假嘟', '老六', '人机']
    return [word for word in preferred if word in originals][:MAX_QUERIES]


class PlatformStop(Exception):
    """A structured refusal, authentication or verification stop; never retry."""


class RecoverableNetwork(Exception):
    """Only an observed browser transport failure, not guessed response text."""


def project_response(payload, query, response_sha256, *, collection_method=year.METHOD):
    if not isinstance(payload, dict) or type(payload.get('status_code')) is not int:
        raise PlatformStop('unclassified_search_response')
    if payload['status_code'] != 0:
        raise PlatformStop('api_status_nonzero')
    if not isinstance(payload.get('data'), list):
        raise PlatformStop('unexpected_search_shape')
    rows = []
    for item in payload['data']:
        own = item.get('aweme_info') if isinstance(item, dict) else None
        if not isinstance(own, dict):
            continue
        ident, desc, stamp = own.get('aweme_id'), own.get('desc'), own.get('create_time')
        if not isinstance(ident, str) or not ident.isdigit() or not isinstance(desc, str) or type(stamp) is not int:
            continue
        rows.append(dict(aweme_id=ident, desc=desc, create_time=stamp,
                         source_keyword=query, collection_method=collection_method,
                         response_sha256=response_sha256))
    return rows


def process_snapshot(job):
    """Parse real argv privately; return sanitized facts only."""
    import ctypes
    from ctypes import wintypes as w
    norm = lambda s: s.casefold().replace(chr(92), '/')
    parse = ctypes.windll.shell32.CommandLineToArgvW
    parse.argtypes = [w.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    parse.restype = ctypes.POINTER(w.LPWSTR)
    free = ctypes.windll.kernel32.LocalFree
    free.argtypes = [ctypes.c_void_p]
    def argv(text):
        count = ctypes.c_int()
        values = parse(text, ctypes.byref(count))
        if not values:
            return []
        try:
            return [norm(values[i]) for i in range(count.value)]
        finally:
            free(values)
    ps = "[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false);[pscustomobject]@{processes=@(Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,CreationDate,ExecutablePath,CommandLine);listeners=@(Get-NetTCPConnection -State Listen -LocalPort 9238 -ErrorAction SilentlyContinue | Select-Object OwningProcess,LocalAddress)}|ConvertTo-Json -Depth 4 -Compress"
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps],
        stdin=subprocess.DEVNULL, capture_output=True, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW, timeout=25)
    raw = json.loads(result.stdout.decode('utf-8-sig'))
    browsers, workers, importers, processes = [], [], [], []
    for item in raw['processes']:
        args = argv(item.get('CommandLine') or '')
        fact = dict(pid=item['ProcessId'], parent_pid=item['ParentProcessId'],
                    creation_date=item['CreationDate'], name=item['Name'])
        processes.append(fact)
        if item['Name'] == 'chrome.exe' and not any(v.startswith('--type=') for v in args) and '--user-data-dir=' + norm(str(PROFILE)) in args:
            browsers.append(dict(fact, exact_profile_verified=True,
                cdp_argument_verified='--remote-debugging-port=9238' in args,
                exact_executable_verified=norm(item.get('ExecutablePath') or '') ==
                    norm('C:/Program Files/Google/Chrome/Application/chrome.exe'),
                headed_mode_verified=not any(value.startswith('--headless') for value in args)))
        if item['Name'] in ('python.exe', 'pythonw.exe'):
            runner_names = ('run_douyin_pilot.py', 'run_douyin_campaign.py')
            matched = [name for name in runner_names if any(Path(v).name == name for v in args)]
            if matched:
                exact = any(v == '--job' and i + 1 < len(args) and args[i+1] == norm(str(job)) for i, v in enumerate(args))
                workers.append(dict(fact, exact_job_verified=exact,
                    exact_script_verified=len(matched) == 1 and
                    norm(str(ROOT / 'scripts' / matched[0])) in args))
            if any(Path(v).name == 'douyin_year.py' or v == 'scripts.douyin_year' for v in args):
                importers.append(fact)
    listeners = raw['listeners']
    valid = (len(browsers) == 1 and browsers[0]['cdp_argument_verified']
             and browsers[0]['exact_executable_verified'] and browsers[0]['headed_mode_verified']
             and bool(listeners)) and all(
        x['OwningProcess'] == browsers[0]['pid'] and x['LocalAddress'] in ('127.0.0.1', '::1') for x in listeners)
    return dict(checked_at_utc=now().isoformat(), browsers=browsers, workers=workers,
                importers=importers, listeners=listeners, browser_verified=bool(valid), processes=processes)


def background_windows(snapshot, *, allow_hide):
    """Touch only freshly proven dedicated windows; never shared terminal PIDs."""
    import ctypes
    from ctypes import wintypes as w
    u = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.EnumWindows.argtypes = [callback_type, w.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    u.GetWindowTextLengthW.argtypes = [w.HWND]
    u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    u.IsWindowVisible.argtypes = [w.HWND]
    u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
    by = {p['pid']: p for p in snapshot['processes']}
    browser_pid = snapshot['browsers'][0]['pid'] if snapshot['browser_verified'] else None
    title = str(ROOT / 'external/MediaCrawler/.venv/Scripts/python.exe').casefold().replace(chr(92), '/')
    def windows():
        values = []
        @callback_type
        def callback(hwnd, _):
            pid = w.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            cls = ctypes.create_unicode_buffer(256)
            u.GetClassNameW(hwnd, cls, 256)
            name = by.get(pid.value, {}).get('name')
            if cls.value == 'PseudoConsoleWindow' or name not in ('chrome.exe', 'WindowsTerminal.exe'):
                return True
            text = ctypes.create_unicode_buffer(u.GetWindowTextLengthW(hwnd) + 1)
            u.GetWindowTextW(hwnd, text, len(text))
            values.append(dict(hwnd=int(hwnd), pid=pid.value, name=name, window_class=cls.value,
                visible=bool(u.IsWindowVisible(hwnd)),
                exact_project_title=text.value.casefold().replace(chr(92), '/') == title))
            return True
        u.EnumWindows(callback, 0)
        return values
    before = windows()
    terminals = [v for v in before if v['name'] == 'WindowsTerminal.exe'
                 and v['window_class'] == 'CASCADIA_HOSTING_WINDOW_CLASS' and v['exact_project_title']]
    owned = [v for v in before if v['pid'] == browser_pid and v['window_class'] == 'Chrome_WidgetWin_1']
    # A matching terminal title alone does not prove ownership of a shared tab.
    # CREATE_NO_WINDOW avoids creating a console; leave all terminal windows alone.
    hide = owned if allow_hide else []
    hidden = []
    for v in hide:
        current = w.DWORD()
        u.GetWindowThreadProcessId(v['hwnd'], ctypes.byref(current))
        if current.value == v['pid'] and v['visible']:
            u.ShowWindow(v['hwnd'], 0)
            hidden.append(v['hwnd'])
    after = windows()
    other = lambda entries: {v['hwnd']: v['visible'] for v in entries if v['hwnd'] not in hidden}
    return dict(checked_at_utc=now().isoformat(), pseudo_console_excluded=True,
        dedicated_browser_windows=[v for v in after if v['pid'] == browser_pid and v['window_class'] == 'Chrome_WidgetWin_1'],
        matching_project_terminals=[v for v in after if v['name'] == 'WindowsTerminal.exe' and v['exact_project_title']],
        hidden_this_check=hidden, unrelated_visibility_unchanged=other(before) == other(after),
        normal_headed_profile_preserved=True)


@contextmanager
def worker_lock():
    import msvcrt
    path = ROOT / 'artifacts/douyin-year/worker.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as stream:
        if not path.stat().st_size:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def single_worker(snapshot, expected_pid):
    workers = snapshot['workers']
    if not workers or any(not w['exact_job_verified'] or not w['exact_script_verified'] for w in workers):
        return False
    by = {w['pid']: w for w in workers}
    leaves = [w for w in workers if not any(x['parent_pid'] == w['pid'] for x in workers)]
    if len(leaves) != 1 or leaves[0]['pid'] != expected_pid:
        return False
    seen, current = set(), leaves[0]
    while current['pid'] not in seen:
        seen.add(current['pid'])
        if current['parent_pid'] not in by:
            break
        parent = by[current['parent_pid']]
        creation = lambda value: int(re.search(r'/Date\((\d+)\)/', value).group(1))
        if creation(parent['creation_date']) > creation(current['creation_date']):
            return False
        current = parent
    return len(seen) == len(workers)


async def login_ok(page, context):
    # Read credential flags locally, never serialize cookies or account details.
    local = await page.evaluate("() => localStorage.getItem('HasUserLogin') === '1'")
    cookies = await context.cookies(['https://www.douyin.com'])
    logged_in = local or any(c['name'] == 'LOGIN_STATUS' and c['value'] == '1' for c in cookies)
    for frame in page.frames:
        parsed = urlparse(frame.url)
        if frame != page.main_frame and ('captcha' in parsed.path or 'verifycenter' in (parsed.hostname or '')):
            element = await frame.frame_element()
            if await element.is_visible():
                raise PlatformStop('normal_user_verification_required')
    for text in ('请完成下列验证', '请完成安全验证', '拖动滑块完成拼图'):
        match = page.get_by_text(text, exact=True)
        for i in range(await match.count()):
            if await match.nth(i).is_visible():
                raise PlatformStop('normal_user_verification_required')
    if not logged_in:
        raise PlatformStop('normal_user_login_required')
    return True


async def browser_search(page, context, query, *, advance=False,
                         expected_cursor=None, collection_method=year.METHOD):
    """Observe one website-generated page after normal navigation or scrolling."""
    if collection_method not in (year.METHOD, year.CAMPAIGN_METHOD):
        raise ValueError('unsupported_browser_collection_method')
    await login_ok(page, context)
    if advance:
        current = urlparse(page.url)
        from urllib.parse import unquote
        if current.hostname != 'www.douyin.com' or unquote(current.path) != '/search/' + query:
            raise PlatformStop('existing_search_page_does_not_match_resume_cursor')
    captured = asyncio.get_running_loop().create_future()
    tasks, failures = set(), []
    request_count = 0
    def is_search(url):
        parsed = urlparse(url)
        return parsed.hostname == 'www.douyin.com' and parsed.path in SEARCH_PATHS and parse_qs(parsed.query).get('keyword') == [query]
    async def route(handle):
        nonlocal request_count
        request = handle.request
        if request.resource_type == 'media' or re.search(r'\.(?:mp4|m3u8|flv|mp3|m4a)(?:\?|$)', request.url, re.I):
            await handle.abort()
        elif is_search(request.url):
            request_count += 1
            if captured.done() or request_count > 1:
                await handle.abort()
            else:
                params = parse_qs(urlparse(request.url).query)
                values = params.get('offset', params.get('cursor', []))
                observed = int(values[0]) if len(values) == 1 and values[0].isdigit() else None
                if expected_cursor is not None and observed != expected_cursor and not (
                        expected_cursor == 0 and not advance and not values):
                    captured.set_exception(PlatformStop('website_request_cursor_mismatch'))
                    await handle.abort()
                else:
                    await handle.continue_()
        else:
            await handle.continue_()
    async def response_seen(response):
        if not is_search(response.url) or captured.done():
            return
        try:
            if response.status in (401, 403, 429):
                raise PlatformStop('http_' + str(response.status))
            if response.status in (500, 502, 503, 504):
                raise RecoverableNetwork('http_' + str(response.status))
            if response.status != 200:
                raise PlatformStop('unexpected_search_http_status')
            body = await response.body()
            sha = hashlib.sha256(body).hexdigest()
            payload = json.loads(body)
            rows = project_response(payload, query, sha, collection_method=collection_method)
            more, cursor = payload.get('has_more'), payload.get('cursor')
            if not captured.done():
                captured.set_result((rows, dict(http_status=response.status, api_status=0,
                    endpoint_path=urlparse(response.url).path, response_sha256=sha,
                    own_caption_rows=len(rows), website_search_requests=request_count,
                    has_more=more if type(more) is int and more in (0, 1) else None,
                    cursor=cursor if type(cursor) is int and cursor >= 0 else None)))
        except Exception as error:
            # Do not log private response bodies or credentialed request URLs.
            if not captured.done():
                captured.set_exception(error if isinstance(error, (PlatformStop, RecoverableNetwork)) else PlatformStop('search_response_parse_error'))
    def listener(response):
        if is_search(response.url):
            task = asyncio.create_task(response_seen(response))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
    def failed(request):
        if is_search(request.url):
            failure = request.failure
            if failure in {'net::ERR_CONNECTION_RESET', 'net::ERR_CONNECTION_CLOSED',
                           'net::ERR_CONNECTION_TIMED_OUT', 'net::ERR_TIMED_OUT',
                           'net::ERR_INTERNET_DISCONNECTED', 'net::ERR_NAME_NOT_RESOLVED'}:
                failures.append(failure)
    await page.route('**/*', route)
    page.on('response', listener)
    page.on('requestfailed', failed)
    try:
        navigation_error = None
        try:
            if advance:
                viewport = await page.evaluate('() => ({width: innerWidth, height: innerHeight})')
                await page.mouse.move(viewport['width'] * 0.5, viewport['height'] * 0.65)
                await page.mouse.wheel(0, 2000)
            else:
                await page.goto('https://www.douyin.com/search/' + quote(query, safe='') + '?type=video',
                                wait_until='domcontentloaded', timeout=45000)
        except Exception as error:
            navigation_error = type(error).__name__
        try:
            result = await asyncio.wait_for(asyncio.shield(captured), timeout=35)
        except asyncio.TimeoutError:
            await login_ok(page, context)
            if failures:
                raise RecoverableNetwork(failures[-1]) from None
            raise PlatformStop('missing_search_response_needs_diagnosis') from None
        result[1]['navigation_error_type'] = navigation_error
        await login_ok(page, context)
        return result
    finally:
        page.remove_listener('response', listener)
        page.remove_listener('requestfailed', failed)
        await page.unroute('**/*', route)
        for task in list(tasks):
            task.cancel()
        if tasks:
            await asyncio.gather(*list(tasks), return_exceptions=True)
        if not captured.done():
            captured.cancel()
        elif not captured.cancelled():
            captured.exception()  # Consume failures even when navigation itself errored.


async def collect_plan(manifest, state, *, fetch, save, checkpoint, pause=asyncio.sleep):
    plan = manifest['plan']
    while state['query_index'] < len(plan):
        if state.get('database_qualified_records', 0) >= manifest['target']:
            break
        if state.get('last_search_at_utc'):
            wait = INTERVAL - (now() - datetime.fromisoformat(state['last_search_at_utc'])).total_seconds()
            if wait > 0:
                await pause(wait)
        query = plan[state['query_index']]
        state.update(status='collecting', last_search_at_utc=now().isoformat(),
                     updated_at_utc=now().isoformat(), current_query=query,
                     attempts_for_current_query=state.get('attempts_for_current_query', 0) + 1)
        checkpoint(state)
        try:
            rows, diagnostic = await fetch(query)
        except RecoverableNetwork as error:
            attempts = state['attempts_for_current_query']
            delay = min(300, 15 * 2 ** min(attempts - 1, 5))
            state.update(status='recovering_network', network_error_type=type(error).__name__,
                         retry_at_utc=(now() + timedelta(seconds=delay)).isoformat(),
                         retry_delay_seconds=delay, updated_at_utc=now().isoformat())
            checkpoint(state)
            if attempts >= 3:
                state.update(status='network_recovery_exhausted', updated_at_utc=now().isoformat())
                checkpoint(state)
                return
            await pause(delay)
            continue
        except PlatformStop as error:
            state.update(status='stopped_access_or_diagnosis', stop_reason=str(error), updated_at_utc=now().isoformat())
            checkpoint(state)
            return
        report = save(state['query_index'], query, rows, diagnostic)
        state.update(query_index=state['query_index'] + 1, attempts_for_current_query=0,
                     status='collecting', database_qualified_records=report['database_qualified_records'],
                     last_import=report, updated_at_utc=now().isoformat())
        for key in ('network_error_type', 'retry_at_utc', 'retry_delay_seconds'):
            state.pop(key, None)
        checkpoint(state)
    state.update(status='target_reached' if state.get('database_qualified_records', 0) >= manifest['target']
                 else 'plan_exhausted', updated_at_utc=now().isoformat())
    checkpoint(state)


async def run(args):
    job = args.job.resolve()
    year.source_files([job])  # Validate ownership before creating or writing anything.
    job.mkdir(parents=True, exist_ok=True)
    catalog = load_original_catalog()
    manifest_path, state_path = job / 'manifest.json', job / 'state.json'
    if manifest_path.exists():
        if not args.resume:
            raise RuntimeError('existing_job_requires_resume')
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        state = json.loads(state_path.read_text(encoding='utf-8'))
        if manifest['catalog_sha256'] != ORIGINAL_CATALOG_SHA256 or manifest['window'] != WINDOW or manifest['target'] != year.MAX_TARGET or manifest['plan'] != build_plan(catalog):
            raise RuntimeError('manifest_scope_mismatch')
    else:
        if state_path.exists():
            write_json(job / 'pre-collector-pilot-state.json', json.loads(state_path.read_text(encoding='utf-8')))
        manifest = dict(created_at_utc=now().isoformat(), plan=build_plan(catalog),
                        max_queries=MAX_QUERIES, max_pages_per_query=1, interval_seconds=INTERVAL,
                        target=year.MAX_TARGET, window=WINDOW, catalog_sha256=ORIGINAL_CATALOG_SHA256,
                        profile='data/crawler_profiles/douyin-year', cdp_port=PORT,
                        transport='normal_chrome_website_only', production_campaign=False)
        state = dict(status='starting', query_index=0, database_qualified_records=0)
        write_json(manifest_path, manifest)
    if not manifest['plan']:
        raise RuntimeError('no_original_aliases_in_plan')
    def checkpoint(value):
        value['worker_pid'] = os.getpid()
        write_json(state_path, value)
    def reconcile():
        jobs = sorted((ROOT / 'data/crawler').glob('douyin-browser-pilot-*'))
        return year.import_files(year.source_files(jobs), db_path=store.DB_PATH, catalog=catalog)
    report = reconcile()  # Recover durable exports before touching the website.
    state.update(database_qualified_records=report['database_qualified_records'], last_import=report)
    for i, query in enumerate(manifest['plan']):
        path = job / f'page-{i:03d}.json'
        if not path.exists():
            break
        saved = json.loads(path.read_text(encoding='utf-8'))
        source = job / saved['source_filename']
        if saved['query'] != query or hashlib.sha256(source.read_bytes()).hexdigest() != saved['source_file_sha256']:
            raise RuntimeError('page_provenance_mismatch')
        state['query_index'] = max(state['query_index'], i + 1)
    if state['query_index'] >= len(manifest['plan']) or state['database_qualified_records'] >= manifest['target']:
        state['status'] = 'target_reached' if state['database_qualified_records'] >= manifest['target'] else 'plan_exhausted'
        checkpoint(state)
        return
    if state.get('status') == 'stopped_access_or_diagnosis':
        raise RuntimeError('access_or_diagnosis_stop_requires_review_not_blind_resume')
    snapshot = process_snapshot(job)
    if not snapshot['browser_verified'] or snapshot['importers'] or not single_worker(snapshot, os.getpid()):
        raise RuntimeError('dedicated_browser_or_single_worker_verification_failed')
    state['browser'] = snapshot['browsers'][0]
    state['window_check'] = background_windows(snapshot, allow_hide=True)
    checkpoint(state)
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp(f'http://127.0.0.1:{PORT}', timeout=20000)
        context = browser.contexts[0]
        pages = [p for p in context.pages if urlparse(p.url).hostname == 'www.douyin.com']
        if len(pages) != 1:
            raise RuntimeError('expected_unique_existing_douyin_page')
        page = pages[0]
        def save(index, query, rows, diagnostic):
            source = job / f'search-{index:03d}.jsonl'
            if source.exists():
                raise RuntimeError('refusing_to_overwrite_projection')
            content = b''.join((json.dumps(row, ensure_ascii=False) + '\n').encode('utf-8') for row in rows)
            with source.open('xb') as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            write_json(job / f'page-{index:03d}.json', dict(query_index=index, query=query,
                checked_at_utc=now().isoformat(), source_filename=source.name,
                source_file_sha256=hashlib.sha256(content).hexdigest(), **diagnostic))
            return reconcile()
        await collect_plan(manifest, state, fetch=lambda query: browser_search(page, context, query),
                           save=save, checkpoint=checkpoint)
    # Keep the verified normal Chrome/profile intact. Only the worker exits.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', type=Path, required=True)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    try:
        with worker_lock():
            asyncio.run(run(args))
    except Exception as error:
        # No potentially credential-bearing Playwright traceback or private URLs.
        print(json.dumps(dict(checked_at_utc=now().isoformat(), status='worker_failed', error_type=type(error).__name__)), flush=True)
        path = args.job.resolve() / 'state.json'
        if path.exists():
            state = json.loads(path.read_text(encoding='utf-8'))
            if state.get('worker_pid') == os.getpid():
                state.update(status='worker_failed', error_type=type(error).__name__, updated_at_utc=now().isoformat())
                write_json(path, state)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
