"""Observe normal dedicated Kuaishou Chrome UI; never replay/sign API calls."""
from __future__ import annotations

import asyncio
import ctypes
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse

from backend import store
from scripts import run_douyin_pilot as windows  # Generic, side-effect-free Windows helpers only.
from scripts import kuaishou_year as year

ROOT = store.ROOT
OUT = ROOT / 'artifacts/kuaishou-year'
PROFILE = ROOT / 'data/crawler_profiles/kuaishou-year'
CHROME = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
PORT = 9239
SEARCH_PATHS = ('/rest/v/search/feed', '/graphql')
now, write_json, background_windows = windows.now, windows.write_json, windows.background_windows


class Stop(Exception):
    """No automatic retry; keep only explicitly sanitized failure diagnostics."""

    def __init__(self, reason, *, diagnostic=None):
        super().__init__(reason)
        self.diagnostic = dict(diagnostic or {})


def snapshot(job=None):
    command = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);[pscustomobject]@{processes=@(Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,CreationDate,ExecutablePath,CommandLine);listeners=@(Get-NetTCPConnection -State Listen -LocalPort 9239 -ErrorAction SilentlyContinue | Select-Object OwningProcess,LocalAddress)}|ConvertTo-Json -Depth 4 -Compress"
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
        stdin=subprocess.DEVNULL, capture_output=True, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW, timeout=25)
    raw = json.loads(result.stdout.decode('utf-8-sig'))
    parse = ctypes.windll.shell32.CommandLineToArgvW
    parse.argtypes = [w.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    parse.restype = ctypes.POINTER(w.LPWSTR)
    free = ctypes.windll.kernel32.LocalFree
    free.argtypes = [ctypes.c_void_p]
    norm = lambda s: str(s).casefold().replace('\\', '/')
    browsers, workers, importers, processes = [], [], [], []
    for p in raw['processes']:
        count = ctypes.c_int()
        values = parse(p.get('CommandLine') or '', ctypes.byref(count))
        try:
            args = [norm(values[i]) for i in range(count.value)] if values else []
        finally:
            if values:
                free(values)
        fact = dict(pid=p['ProcessId'], parent_pid=p['ParentProcessId'], creation_date=p['CreationDate'], name=p['Name'])
        processes.append(fact)
        if p['Name'] == 'chrome.exe' and not any(a.startswith('--type=') for a in args) and '--user-data-dir=' + norm(PROFILE) in args:
            browsers.append(dict(fact, exact_profile_verified=True,
                exact_executable_verified=norm(p.get('ExecutablePath') or '') == norm(CHROME),
                cdp_argument_verified='--remote-debugging-port=9239' in args,
                headed_mode_verified=not any(a.startswith('--headless') for a in args)))
        if p['Name'] in ('python.exe', 'pythonw.exe'):
            matched = [a for a in args if Path(a).name in ('run_kuaishou_campaign.py', 'collect_hundred.py')]
            platform_ks = '--platform=ks' in args or any(a == '--platform' and i+1 < len(args) and args[i+1] == 'ks' for i, a in enumerate(args))
            if matched or platform_ks:
                workers.append(dict(fact,
                    exact_script_verified=len(matched) == 1 and norm(ROOT / 'scripts/run_kuaishou_campaign.py') in args,
                    exact_job_verified=job is not None and any(a == '--job' and i+1 < len(args) and args[i+1] == norm(job) for i, a in enumerate(args))))
            if any(Path(a).name == 'kuaishou_year.py' or a == 'scripts.kuaishou_year' for a in args):
                importers.append(fact)
    listeners = raw.get('listeners') or []
    valid = (len(browsers) == 1 and all(browsers[0][k] for k in
        ('exact_profile_verified', 'exact_executable_verified', 'cdp_argument_verified', 'headed_mode_verified'))
        and bool(listeners) and all(p['OwningProcess'] == browsers[0]['pid'] and
            p['LocalAddress'] in ('127.0.0.1', '::1') for p in listeners))
    return dict(checked_at_utc=now().isoformat(), browsers=browsers, workers=workers,
        importers=importers, processes=processes, listeners=listeners, browser_verified=bool(valid))


def single_worker(snap, pid):
    return windows.single_worker(snap, pid)


def launch_hidden():
    snap = snapshot()
    if snap['browsers'] or snap['listeners'] or snap['workers'] or snap['importers']:
        raise Stop('browser_launch_requires_fresh_exclusive_absence')
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    PROFILE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'browser.stdout.log').open('ab', buffering=0) as stdout, (OUT / 'browser.stderr.log').open('ab', buffering=0) as stderr:
        p = subprocess.Popen([str(CHROME), '--user-data-dir=' + str(PROFILE),
            '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=9239',
            '--no-first-run', '--no-default-browser-check', 'https://www.kuaishou.com/'],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
            creationflags=subprocess.CREATE_NO_WINDOW, startupinfo=startup, close_fds=True)
    return dict(launcher_pid=p.pid, checked_at_utc=now().isoformat(), ownership_verification_pending=True)


def cursor_key(value):
    if type(value) is int:
        value = str(value)
    if value in (None, ''):
        return ''
    if not isinstance(value, str) or len(value) > 2048 or any(not 33 <= ord(ch) <= 126 for ch in value):
        raise Stop('unknown_website_cursor')
    return hashlib.sha256(value.encode('ascii')).hexdigest()


def request_info(request, query):
    parsed = urlparse(request.url)
    if parsed.hostname != 'www.kuaishou.com' or parsed.path not in SEARCH_PATHS:
        return None
    try:
        body = request.post_data_json
    except Exception:
        return None
    if not isinstance(body, dict):
        return None
    if parsed.path == '/graphql' and body.get('operationName') != 'visionSearchPhoto':
        return None
    variables = body.get('variables') if parsed.path == '/graphql' else body
    if not isinstance(variables, dict) or variables.get('keyword') != query:
        return None
    return dict(request_cursor=cursor_key(variables.get('pcursor')), endpoint_path=parsed.path)


def project_response(payload, query, response_sha256):
    own = payload
    if isinstance(payload, dict) and isinstance(payload.get('data'), dict):
        own = payload['data'].get('visionSearchPhoto')
    if not isinstance(own, dict) or type(own.get('result')) is not int:
        raise Stop('unknown_search_response_requires_diagnosis')
    if own['result'] != 1:
        diagnostic = dict(api_result=own['result'], failure_category='unclassified_business_error')
        message = own.get('error_msg')
        if isinstance(message, str):
            diagnostic['error_message_sha256'] = hashlib.sha256(message.encode('utf-8')).hexdigest()
        # Identify the observed public denial by its message, never by 405 alone.
        # Do not archive arbitrary messages that might contain account details.
        if message == '对方不允许该操作':
            diagnostic.update(failure_category='operation_denied', website_error_message=message)
            raise Stop('platform_operation_denied', diagnostic=diagnostic)
        raise Stop('unknown_business_error_requires_diagnosis', diagnostic=diagnostic)
    if not isinstance(own.get('feeds'), list):
        raise Stop('unknown_feed_shape_requires_diagnosis')
    rows = []
    for item in own['feeds']:
        photo = item.get('photo') if isinstance(item, dict) else None
        if not isinstance(photo, dict):
            raise Stop('unknown_video_item_requires_diagnosis')
        ident, text, stamp = photo.get('id'), photo.get('caption'), photo.get('timestamp')
        if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', ident) or not isinstance(text, str):
            raise Stop('unknown_video_identity_or_text')
        rows.append(dict(photo_id=ident, desc=text, public_timestamp=stamp if type(stamp) is int else None,
            source_keyword=query, collection_method=year.METHOD, response_sha256=response_sha256))
    cursor = own.get('pcursor')
    next_key = cursor_key(cursor)
    more = own.get('has_more')
    if more is not None and (type(more) not in (bool, int) or more not in (0, 1)):
        raise Stop('unknown_has_more')
    exhausted = not rows or cursor == 'no_more' or (more is not None and not more)
    return rows, dict(api_result=1, own_caption_rows=len(rows), feed_rows=len(own['feeds']),
        response_cursor=next_key, query_exhausted=bool(exhausted))


async def session_ok(page, context):
    cookies = await context.cookies()
    if not any(c['name'] == 'passToken' and c['value'] for c in cookies):
        raise Stop('normal_user_login_required')
    for frame in page.frames:
        parsed = urlparse(frame.url)
        if frame != page.main_frame and ('captcha' in parsed.path or 'verifycenter' in (parsed.hostname or '')):
            if await (await frame.frame_element()).is_visible():
                raise Stop('normal_user_verification_required')
    for text in ('请完成下列验证', '请完成安全验证', '拖动滑块完成拼图', '访问过于频繁', '操作频繁，请稍后再试'):
        loc = page.get_by_text(text, exact=True)
        if any([await loc.nth(i).is_visible() for i in range(await loc.count())]):
            raise Stop('normal_user_verification_or_rate_limit')


async def search(context, page, query, *, advance=False, previous_cursor=None):
    await session_ok(page, context)
    future = asyncio.get_running_loop().create_future()
    tasks, routes, request_count = set(), set(), 0
    async def perform_route(handle):
        nonlocal request_count
        req = handle.request
        if req.resource_type == 'media' or re.search(r'\.(?:mp4|m3u8|flv|mp3|m4a)(?:\?|$)', req.url, re.I):
            await handle.abort()
            return
        try:
            info = request_info(req, query)
            if info is not None:
                request_count += 1
                cursor = info['request_cursor']
                if request_count > 1 or future.done():
                    await handle.abort()
                    return
                if advance and (not previous_cursor or cursor != previous_cursor):
                    raise Stop('website_pagination_not_advancing')
            await handle.continue_()
        except Stop as error:
            await handle.abort()
            if not future.done():
                future.set_exception(error)
    async def route(handle):
        task = asyncio.current_task()
        routes.add(task)
        try:
            await perform_route(handle)
        finally:
            routes.discard(task)
    async def response_seen(response):
        failure_context = {}
        try:
            info = request_info(response.request, query)
            if info is None or future.done():
                return
            failure_context.update(info, http_status=response.status,
                                   website_keyword_requests_observed=request_count)
            if response.status != 200:
                raise Stop('search_http_' + str(response.status), diagnostic={'http_status': response.status})
            body = await response.body()
            sha = hashlib.sha256(body).hexdigest()
            failure_context['response_sha256'] = sha
            rows, diagnostic = project_response(json.loads(body), query, sha)
            diagnostic.update(info, query=query, http_status=200, response_sha256=sha,
                              website_keyword_requests_observed=request_count)
            if not future.done():
                future.set_result((rows, diagnostic))
        except Exception as error:
            if not future.done():
                if not isinstance(error, Stop):
                    error = Stop('response_parse_or_transport_requires_diagnosis')
                error.diagnostic.update(failure_context)
                future.set_exception(error)
    def observed(response):
        parsed = urlparse(response.url)
        if parsed.hostname == 'www.kuaishou.com' and parsed.path in SEARCH_PATHS:
            task = asyncio.create_task(response_seen(response))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
    await context.route('**/*', route)
    context.on('response', observed)
    try:
        if advance:
            # Wheel over the central page content, not (x=0,y=0) navigation chrome.
            viewport = await page.evaluate('() => ({width: innerWidth, height: innerHeight})')
            await page.mouse.move(viewport['width'] * 0.55, viewport['height'] * 0.5)
            # Normal wheel events only, bounded to reaching the next visible batch.
            for _ in range(4):
                await page.mouse.wheel(0, 1800)
                await asyncio.sleep(0.7)
                if future.done() or request_count:
                    break
        else:
            inputs = page.get_by_placeholder(re.compile('搜索'))
            visible = [inputs.nth(i) for i in range(await inputs.count()) if await inputs.nth(i).is_visible()]
            if not visible:
                raise Stop('normal_search_input_missing')
            await visible[0].fill(query)
            await visible[0].press('Enter')
        try:
            result = await asyncio.wait_for(asyncio.shield(future), timeout=35)
        except asyncio.TimeoutError:
            await session_ok(page, context)
            raise Stop('no_keyword_response_requires_diagnosis') from None
        await session_ok(page, context)
        return result
    finally:
        context.remove_listener('response', observed)
        await context.unroute('**/*', route)
        if routes:
            await asyncio.gather(*list(routes), return_exceptions=True)
        for task in list(tasks):
            task.cancel()
        if tasks:
            await asyncio.gather(*list(tasks), return_exceptions=True)
        if future.done() and not future.cancelled():
            future.exception()
        else:
            future.cancel()
