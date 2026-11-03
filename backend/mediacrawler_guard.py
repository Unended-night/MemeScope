"""Runtime guard around official MediaCrawler's Weibo client/store.

No upstream tracked files are patched. One keyword, one search response page,
strict selected-post/comment limits, no API retries/proxies or challenge bypass.
Login-only never calls a search/comment endpoint. Limits do not make an account
safe; native browser resources and login navigation are NOT in the API budget.
"""
from __future__ import annotations
import asyncio
import json
import time
from pathlib import Path
from urllib.parse import urlparse

from .collector_safety import redact_log_line, verified_transport_exception


class RiskStopped(BaseException):
    """Escape upstream broad Exception handlers; app_runner still cleans up."""


class TransportInterrupted(BaseException):
    """A no-response transport failure; requires a new explicit human review."""

    def __init__(self, message, metadata):
        super().__init__(message)
        self.metadata = dict(metadata)


LOGIN_COOKIE_URLS = ('https://weibo.com', 'https://www.weibo.com',
                     'https://passport.weibo.com', 'https://m.weibo.cn')


def has_login_hint(cookies):
    """Local hint only, never proof of login; values are not logged/persisted."""
    for cookie in cookies:
        domain = str(cookie.get('domain') or '').lstrip('.').lower()
        trusted = any(domain == host or domain.endswith('.' + host) for host in ('weibo.com', 'weibo.cn'))
        if trusted and cookie.get('name') in {'SSOLoginState', 'SUB'} and cookie.get('value') not in {None, '', '0'}:
            return True
    return False


class Guard:
    def __init__(self, folder, purpose, max_posts=1, max_comments=3, interval=15,
                 request_budget=12, clock=time.monotonic, sleep=asyncio.sleep, campaign_id=None):
        if purpose not in {'login', 'crawl', 'window'} or not 1 <= max_posts <= 3 or not 0 <= max_comments <= 3:
            raise ValueError('Invalid guarded collection limits')
        if interval < 15 or not isinstance(request_budget, int) or isinstance(request_budget, bool) or not 1 <= request_budget <= 12:
            raise ValueError('Guard requires >=15-second spacing and 1—12 requests')
        self.folder = Path(folder)
        self.campaign_id = campaign_id
        self.purpose, self.max_posts, self.max_comments = purpose, max_posts, max_comments
        self.interval, self.request_budget = interval, request_budget
        self.clock, self.sleep = clock, sleep
        self.last_request = None
        self.requests = self.posts = self.comments = self.search_pages = 0
        self.lock = asyncio.Lock()

    def signal(self, status, message, transport_error=None):
        self.folder.mkdir(parents=True, exist_ok=True)
        payload = {'status': status, 'message': message, 'purpose': self.purpose,
                   'requests': self.requests, 'posts': self.posts, 'comments': self.comments,
                   'search_pages': self.search_pages}
        if transport_error is not None:
            payload['transport_error'] = dict(transport_error)
        target = self.folder / 'guard-state.json'
        temporary = self.folder / 'guard-state.tmp'
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        temporary.replace(target)

    def stop(self, message):
        self.signal('risk_stopped', message)
        raise RiskStopped(message)

    async def request(self, client, transport, method, url, **kwargs):
        parsed = urlparse(url)
        allowed = {'/api/config'} if self.purpose == 'login' else {'/api/config', '/api/container/getIndex'}
        if self.purpose == 'crawl':
            allowed.add('/comments/hotflow')
        if parsed.scheme != 'https' or parsed.hostname != 'm.weibo.cn' or parsed.username or parsed.password or parsed.path not in allowed or method.upper() != 'GET':
            self.stop('请求超出本次试采许可范围，已停止。')
        if kwargs.pop('return_response', False):
            self.stop('试采不允许未经校验的原始响应请求。')
        async with self.lock:
            if self.requests >= self.request_budget:
                self.stop('达到本任务API请求预算，已停止；不自动续采。')
            if self.last_request is not None:
                await self.sleep(max(0, self.interval - (self.clock() - self.last_request)))
            self.last_request = self.clock()
            self.requests += 1
            self.signal('running', 'API低频请求中；无自动重试。')
            response = None
            try:
                # Uses the official project's transport factory, TLS verification unchanged.
                async with transport(proxy=None) as http:
                    response = await http.request(method, url, timeout=min(client.timeout, 30), follow_redirects=False, **kwargs)
            except Exception as error:
                error_class = verified_transport_exception(error) if response is None else None
                if error_class:
                    metadata = {'version': 1, 'kind': 'transport_interrupted',
                                'error_class': error_class, 'http_response_received': False,
                                'job_id': self.folder.name, 'campaign_id': self.campaign_id,
                                'request_number': self.requests}
                    message = '传输中断，未收到HTTP响应；已停止，无自动重试。续采需对本次失败单独人工复核。'
                    self.signal('transport_interrupted', message, metadata)
                    raise TransportInterrupted(message, metadata) from None
                self.stop('网络请求失败，已停止，不自动重试；请人工检查平台状态。')
            if response.status_code != 200:
                self.stop(f'平台返回HTTP {response.status_code}，已停止；请人工检查登录、验证码或访问限制。')
            final = urlparse(str(response.url))
            if final.hostname != parsed.hostname or final.path != parsed.path:
                self.stop('平台要求跳转或额外验证，已停止，不自动跟随验证流程。')
            try:
                data = response.json()
            except (ValueError, TypeError):
                self.stop('平台返回非预期页面，可能要求验证；已停止，不刷新凭据或重试。')
            if not isinstance(data, dict) or data.get('ok') != 1:
                self.stop('平台返回失败或非预期状态，已停止；请在普通浏览器人工确认，不自动重试。')
            result = data.get('data')
            if not isinstance(result, dict):
                self.stop('平台响应结构不符合预期，已停止。')
            return result

    async def collect_page(self, crawler, config, filter_cards, weibo_store, keyword_var, pong, search_type=None):
        if not await pong():
            self.stop('移动端登录状态未确认，已停止；请先完成独立登录任务。')
        if self.purpose == 'login':
            self.signal('login_ready', '微博移动端登录已验证。未搜索或采集任何帖子/评论；登录状态有效期由平台决定。')
            return
        keyword = config.KEYWORDS.strip()
        if not keyword or any(x in keyword for x in ',，\n\r'):
            self.stop('每个试采任务只接受一个关键词，已停止。')
        keyword_var.set(keyword)
        if self.search_pages:
            self.stop('试采只允许一个搜索响应页，已停止。')
        self.search_pages += 1
        # Retain upstream search implementation/client and field enum, not a replacement crawler.
        result = await crawler.wb_client.get_note_by_keyword(keyword, page=1, search_type=search_type)
        cards = filter_cards(result.get('cards') or [])
        selected, seen = [], set()
        for card in cards:
            blog = (card or {}).get('mblog') or {}
            ident = str(blog.get('id') or '')
            if ident and ident not in seen and isinstance(blog.get('text'), str) and blog['text'].strip():
                seen.add(ident)
                selected.append(card)
                if len(selected) >= self.max_posts:
                    break
        # A single server response may contain more cards than retained; no detail or
        # comment requests are issued for those discarded cards. No pagination/fulltext.
        for card in selected:
            blog = card['mblog']
            await weibo_store.update_weibo_note(card)
            self.posts += 1
            if self.max_comments:
                response = await crawler.wb_client.get_note_comments(str(blog['id']), max_id=0)
                comments = response.get('data') or []
                if not isinstance(comments, list):
                    self.stop('评论结构异常，已停止。')
                comments = [c for c in comments if isinstance(c, dict) and c.get('id') is not None and isinstance(c.get('text'), str) and c['text'].strip()][:self.max_comments]
                await weibo_store.batch_update_weibo_note_comments(str(blog['id']), comments)
                self.comments += len(comments)
        self.signal('completed', f'单页试采结束：保留{self.posts}帖、{self.comments}条一级评论；未自动继续下一个关键词。')


    async def collect_window(self, crawler, filter_cards, weibo_store, keyword_var, pong, window_id, search_type):
        from . import window_sampling as windows
        state = windows.load(window_id)
        if state.get('inflight') or state['status'] in {'review', 'risk_stopped', 'transport_interrupted'}:
            raise RuntimeError('批次状态未确认或已暂停，不能自动重新请求。')
        if not await pong():
            self.stop('移动端登录已失效；窗口采集未搜索，不自动重新登录或重试。')
        written = set()
        while self.requests < self.request_budget:
            index = windows.next_query(state)
            if index is None:
                break
            query = state['queries'][index]
            keyword_var.set(query['keyword'])
            windows.begin_page(state, index)
            self.search_pages += 1
            result = await crawler.wb_client.get_note_by_keyword(query['keyword'], page=query['next_page'], search_type=search_type)
            try:
                if not isinstance(result.get('cards'), list):
                    raise ValueError('cards not list')
                cards = filter_cards(result['cards'])
                selected, observations, signature, candidates, outcome = windows.inspect_page(state, index, result, cards)
            except Exception:
                self.stop('窗口搜索页结构异常，已停止，不把异常当作空页或零频率。')
            for card in selected:
                await weibo_store.update_weibo_note(card)
                written.add(str(card['mblog']['id']))
                self.posts = len(written)  # All valid in-window page posts; no 20/50 post cap.
            windows.finish_page(state, index, observations, signature, candidates, outcome)
        if windows.next_query(state) is None:
            state['status'] = 'visible_results_ended' if all(q['status'] == 'visible_end' for q in state['queries']) else 'review'
        else:
            state['status'] = 'budget_paused'
        windows.save(state)
        self.signal('completed', f'本批{self.search_pages}搜索页、{self.posts}帖；时间窗状态{state["status"]}，不是全站覆盖，不自动续批。')


async def owned_loopback_websocket_url(debug_port):
    """Only the owned loopback debugging endpoint; no proxy or HTTP redirects."""
    import httpx
    if debug_port != 9235:
        raise RuntimeError('Owned CDP discovery port does not match')
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as client:
        response = await client.get('http://127.0.0.1:9235/json/version', timeout=10)
    if response.status_code != 200:
        raise RuntimeError(f'Owned CDP discovery HTTP {response.status_code}')
    data = response.json()
    ws_url = data.get('webSocketDebuggerUrl') if isinstance(data, dict) else None
    parsed = urlparse(ws_url) if isinstance(ws_url, str) else None
    if (parsed is None or parsed.scheme not in {'ws', 'wss'}
            or parsed.hostname not in {'127.0.0.1', 'localhost', '::1'} or parsed.port != 9235
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or not parsed.path.startswith('/devtools/browser/')):
        raise RuntimeError('Invalid owned loopback CDP endpoint')
    return ws_url


async def owned_cdp_discovery(manager, guard, discover, debug_port, sleep=asyncio.sleep):
    """Three local SDK discovery attempts, never platform HTTP retry/fallback.

    Installed only on this task's fresh owned CDP manager. Its debugging GET
    stays on direct loopback; no platform retry, host settings or profile change.
    """
    import httpx
    eligible = (debug_port == 9235 and manager.debug_port == 9235
                and manager.launcher.browser_process is not None
                and guard.requests == guard.search_pages == guard.posts == guard.comments == 0)
    if not eligible:
        return await discover(debug_port)
    for attempt in range(3):
        try:
            return await discover(debug_port)
        except httpx.ConnectError as error:
            if (type(error) is not httpx.ConnectError
                    or verified_transport_exception(error) != 'httpx.ConnectError'
                    or guard.requests or guard.search_pages or guard.posts or guard.comments
                    or attempt == 2):
                raise
            await sleep(0.5 * (attempt + 1))


def install(folder, purpose='crawl', max_posts=1, max_comments=3, window_id=None, request_budget=12):
    """Called inside the dedicated upstream environment BEFORE official main()."""
    import sys
    import config
    from tools import utils
    from tools.httpx_util import make_async_client
    from media_platform.weibo.client import WeiboClient
    from media_platform.weibo.core import WeiboCrawler
    from media_platform.weibo.login import WeiboLogin
    from media_platform.weibo.help import filter_search_result_card
    from media_platform.weibo.field import SearchType
    from store import weibo as weibo_store
    from var import source_keyword_var

    guard = Guard(folder, purpose, max_posts, max_comments, request_budget=request_budget, campaign_id=window_id)

    import logging
    class SafeFormatter(logging.Formatter):
        def format(self, record):
            rendered = super().format(record)
            return '\n'.join(redact_log_line(line) for line in rendered.splitlines())
    # The installed upstream uses stdlib logging, not loguru. Format at each
    # root sink so substituted arguments and exception lines are redacted too.
    for handler in logging.getLogger().handlers:
        handler.setFormatter(SafeFormatter('%(asctime)s | %(levelname)s | %(message)s'))

    async def request(client, method, url, **kwargs):
        return await guard.request(client, make_async_client, method, url, **kwargs)

    async def manual_login(login):
        if purpose != 'login':
            guard.stop('独立登录状态已失效；本采集任务不自动重登录，请人工登录后另行确认。')
        guard.signal('waiting_login', '请在新打开的独立浏览器正常登录微博；此任务只登录，不搜索或采集。')
        await login.context_page.goto(login.weibo_sso_login_url)
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            if login.context_page.is_closed():
                raise RuntimeError('登录窗口已关闭')
            # Local cookie presence only; no values are persisted or logged by MemeScope.
            cookies = await login.browser_context.cookies(list(LOGIN_COOKIE_URLS))
            if has_login_hint(cookies):
                return
            await asyncio.sleep(2)
        raise RuntimeError('登录等待超时；未获取帖子或评论')

    async def search(crawler):
        if purpose == 'window':
            await guard.collect_window(crawler, filter_search_result_card, weibo_store, source_keyword_var,
                                       crawler.wb_client.pong, window_id, SearchType.REAL_TIME)
        else:
            await guard.collect_page(crawler, config, filter_search_result_card, weibo_store,
                                     source_keyword_var, crawler.wb_client.pong, SearchType.DEFAULT)

    # Fail closed rather than entering upstream browser fallback/stealth injection.
    async def launch(crawler, *args, **kwargs):
        from tools.cdp_browser import CDPBrowserManager
        crawler.cdp_manager = CDPBrowserManager()
        if config.CDP_CONNECT_EXISTING:
            guard.stop('本任务不允许连接其他现有浏览器；不会刷新凭据或绕过验证。')
        manager = crawler.cdp_manager
        original_discover = manager._get_browser_websocket_url
        async def discover(debug_port):
            import httpx
            target = owned_loopback_websocket_url if debug_port == 9235 else original_discover
            try:
                return await owned_cdp_discovery(manager, guard, target, debug_port)
            except httpx.ConnectError as error:
                if debug_port == 9235 and str(error) == 'All connection attempts failed':
                    utils.logger.error('[CDPBrowserManager] Failed to get WebSocket URL: All connection attempts failed')
                raise
        manager._get_browser_websocket_url = discover
        return await manager.launch_and_connect(*args, **kwargs)

    async def login_start(crawler):
        from playwright.async_api import async_playwright
        from var import crawler_type_var
        async with async_playwright() as playwright:
            crawler.browser_context = await crawler.launch_browser_with_cdp(playwright, None, None, headless=False)
            crawler.context_page = await crawler.browser_context.new_page()
            login = WeiboLogin(login_type='qrcode', browser_context=crawler.browser_context,
                               context_page=crawler.context_page, login_phone='', cookie_str='')
            await manual_login(login)
            await crawler.context_page.goto(crawler.mobile_index_url)
            await asyncio.sleep(3)
            crawler.wb_client = await crawler.create_weibo_client(None)
            crawler_type_var.set('search')
            await search(crawler)  # purpose=login branch only verifies /api/config.

    async def window_start(crawler):
        from playwright.async_api import async_playwright
        from var import crawler_type_var
        async with async_playwright() as playwright:
            crawler.browser_context = await crawler.launch_browser_with_cdp(playwright, None, None, headless=False)
            crawler.context_page = await crawler.browser_context.new_page()
            await crawler.context_page.goto(crawler.mobile_index_url)
            await asyncio.sleep(3)
            crawler.wb_client = await crawler.create_weibo_client(None)
            crawler_type_var.set('search')
            await search(crawler)

    WeiboClient.request = request  # No upstream tenacity retry or cookie-refresh branch.
    if purpose == 'login':
        WeiboCrawler.start = login_start
    elif purpose == 'window':
        WeiboCrawler.start = window_start
    WeiboLogin.login_by_qrcode = manual_login
    WeiboCrawler.search = search
    WeiboCrawler.launch_browser_with_cdp = launch
    config.ENABLE_WEIBO_FULL_TEXT = False
    guard.signal('starting', '微博受控任务启动：独立浏览器、无代理、无API重试。')
    return guard
