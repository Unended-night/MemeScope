"""Owned persistent browser + safe DOM extraction for date-scoped public Weibo.
No browser credential export, profile scraping, proxy rotation or challenge bypass.
"""
from __future__ import annotations
import asyncio
import base64
import json
import socket
import subprocess
import urllib.request
from pathlib import Path
from urllib.parse import urlencode, urlsplit, parse_qs
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'external/MediaCrawler/browser_data/cdp_memescope_wb_user_data_dir'
CHROME = Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
CDP = 'http://127.0.0.1:9235'


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _owned_cdp_listener():
    """CIM checks only the listening PID; never return/log process command lines."""
    profile = str(PROFILE.resolve()).replace("'", "''")
    chrome = str(CHROME).replace("'", "''")
    script = r'''
$ErrorActionPreference = 'Stop'
$WarningPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'
try {
    $listeners = @(Get-CimInstance -Namespace root/StandardCimv2 -ClassName MSFT_NetTCPConnection -Filter 'LocalPort = 9235 AND State = 2')
    if (!$listeners.Count) { throw 'not_owned' }
    if (@($listeners | Where-Object { $_.LocalAddress -notin @('127.0.0.1', '::1') }).Count) { throw 'not_owned' }
    $owners = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
    if ($owners.Count -ne 1) { throw 'not_owned' }
    $proc = Get-CimInstance Win32_Process -Filter ('ProcessId = ' + $owners[0])
    if ($proc.Name -ine 'chrome.exe' -or $proc.ExecutablePath -ine '__CHROME__') { throw 'not_owned' }
    # Accept normal Windows argv quoting, including --user-data-dir="..." and
    # "--user-data-dir=...". Ambiguous/duplicate switches fail closed.
    $tokens = @([regex]::Matches($proc.CommandLine, '(?:[^\s"]+|"[^"]*")+') | ForEach-Object { $_.Value.Replace('"', '') })
    $profiles = @()
    $ports = @()
    for ($i = 1; $i -lt $tokens.Count; $i++) {
        if ($tokens[$i] -eq '--user-data-dir') {
            $i++; if ($i -ge $tokens.Count) { throw 'not_owned' }; $profiles += $tokens[$i]
        } elseif ($tokens[$i].StartsWith('--user-data-dir=')) {
            $profiles += $tokens[$i].Substring(16)
        } elseif ($tokens[$i] -eq '--remote-debugging-port') {
            $i++; if ($i -ge $tokens.Count) { throw 'not_owned' }; $ports += $tokens[$i]
        } elseif ($tokens[$i].StartsWith('--remote-debugging-port=')) {
            $ports += $tokens[$i].Substring(24)
        }
    }
    if ($profiles.Count -ne 1 -or $ports.Count -ne 1 -or $ports[0] -ne '9235') { throw 'not_owned' }
    if (![IO.Path]::IsPathRooted($profiles[0])) { throw 'not_owned' }
    $actual = [IO.Path]::GetFullPath($profiles[0]).TrimEnd('\', '/')
    $expected = [IO.Path]::GetFullPath('__PROFILE__').TrimEnd('\', '/')
    if (![string]::Equals($actual, $expected, [StringComparison]::OrdinalIgnoreCase)) { throw 'not_owned' }
    [Console]::Write('true')
} catch { [Console]::Write('false') }
'''.replace('__PROFILE__', profile).replace('__CHROME__', chrome)
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    try:
        result = subprocess.run(
            ['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=15, check=False)
        return result.returncode == 0 and result.stdout.strip() == b'true'
    except (OSError, subprocess.TimeoutExpired):
        return False


def _cdp_ready():
    """Only use directly owned loopback CDP; no ambient proxies or redirects."""
    if not _owned_cdp_listener():
        return False
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        with opener.open(CDP + '/json/version', timeout=2) as response:
            version = json.loads(response.read(65536))
            ws = urlsplit(version.get('webSocketDebuggerUrl', ''))
            return (response.status == 200
                    and str(version.get('Browser', '')).startswith(('Chrome/', 'HeadlessChrome/'))
                    and ws.scheme == 'ws' and ws.hostname == '127.0.0.1' and ws.port == 9235
                    and ws.path.startswith('/devtools/browser/'))
    except Exception:
        return False


def _cdp_port_in_use():
    try:
        with socket.create_connection(('127.0.0.1', 9235), timeout=1):
            return True
    except OSError:
        return False


async def owned_browser(pw, *, reuse_only=False):
    if not await asyncio.to_thread(_cdp_ready):
        if reuse_only:
            # Strict callers must never fall through into the launch/retry branch,
            # even if a previously verified endpoint has just disappeared.
            raise RuntimeError('owned_browser_reuse_only_endpoint_not_verified')
        if await asyncio.to_thread(_cdp_port_in_use):
            raise RuntimeError('owned_browser_cdp_owner_or_endpoint_not_verified')
        if not CHROME.is_file() or not PROFILE.is_dir():
            raise RuntimeError('Owned Chrome installation or dedicated Weibo profile missing')
        subprocess.Popen([str(CHROME), '--remote-debugging-port=9235',
                          '--remote-debugging-address=127.0.0.1', f'--user-data-dir={PROFILE}',
                          '--no-first-run', '--no-default-browser-check', 'about:blank'],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(40):
            if await asyncio.to_thread(_cdp_ready):
                break
            await asyncio.sleep(.5)
        else:
            raise RuntimeError('Owned browser CDP did not start or ownership could not be verified')
    return await pw.chromium.connect_over_cdp(CDP)


EXTRACT = r'''() => {
 const cards = [...document.querySelectorAll('.card-wrap[mid]')];
 const visible = (el, viewport = false) => {
   if (!el || !el.isConnected || !el.getClientRects().length) return false;
   for (let node = el; node; node = node.parentElement) {
     const style = getComputedStyle(node);
     if (node.hidden || style.display === 'none' || style.visibility === 'hidden' ||
         style.visibility === 'collapse' || Number(style.opacity) === 0) return false;
   }
   const box = el.getBoundingClientRect();
   return box.width > 0 && box.height > 0 && (!viewport ||
     (box.bottom > 0 && box.right > 0 && box.top < innerHeight && box.left < innerWidth));
 };
 const parseableDate = raw => {
   const text = (raw || '').trim().replace(/\s+/g, ' ');
   let m = text.match(/^(\d{4})[年\/-](\d{1,2})[月\/-](\d{1,2})日?(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?$/);
   let year, month, day, hour, minute, second;
   if (m) [, year, month, day, hour, minute, second] = m;
   else {
     m = text.match(/^(\d{1,2})月(\d{1,2})日(?: (\d{1,2}):(\d{2}))?$/);
     if (m) { [, month, day, hour, minute] = m; year = new Date().getFullYear(); }
     else {
       m = text.match(/^(?:今天|昨日|昨天)\s*(\d{1,2}):(\d{2})$/);
       return !!m && Number(m[1]) < 24 && Number(m[2]) < 60;
     }
   }
   const dt = new Date(Date.UTC(Number(year), Number(month)-1, Number(day)));
   return dt.getUTCFullYear() === Number(year) && dt.getUTCMonth()+1 === Number(month) &&
     dt.getUTCDate() === Number(day) && Number(hour || 0) < 24 &&
     Number(minute || 0) < 60 && Number(second || 0) < 60;
 };
 const isDateLink = a => {
   if (!a.getAttribute('href') || a.closest('.card-comment')) return false;
   try {
     const url = new URL(a.getAttribute('href'), location.href);
     if (!['http:', 'https:'].includes(url.protocol) ||
         !/^(?:(?:www|m)\.)?weibo\.(?:com|cn)$/.test(url.hostname)) return false;
   } catch { return false; }
   return parseableDate(a.getAttribute('title')) || parseableDate(a.textContent);
 };
 const expandSelector = 'a[action-type="fl_unfold"], a[action-type="feed_list_unfold"], a[node-type="feed_list_content_more"]';
 const foldSelector = 'a[action-type="fl_fold"], a[action-type="feed_list_fold"], a[node-type="feed_list_content_less"]';
 const posts = cards.map(card => {
   const feed = card.querySelector('.card-feed > .content');
   if (!feed) return null;
   const own = x => !x.closest('.card-comment') && x.closest('.card-wrap[mid]') === card;
   const full = [...feed.querySelectorAll('p[node-type="feed_list_content_full"]')].find(own);
   const short = [...feed.querySelectorAll('p.txt')].find(own);
   const body = full || short;
   const from = [...feed.querySelectorAll('div.from a')].find(x => own(x) && isDateLink(x));
   const clean = body?.cloneNode(true);
   clean?.querySelectorAll(expandSelector + ', ' + foldSelector).forEach(x => x.remove());
   const count = selector => {const el=card.querySelector(selector); return el ? el.textContent.trim() : null;};
   return {id:card.getAttribute('mid'), text:clean?.textContent.trim() || '',
     date_text:from?.textContent.trim()||'', date_title:from?.getAttribute('title')||'',
     date_href:from?.getAttribute('href')||'',
     likes:count('.card-act a[action-type="feed_list_like"]'),
     comments:count('.card-act a[action-type="feed_list_comment"]'),
     shares:count('.card-act a[action-type="feed_list_forward"]'),
     truncated:!full && !!body?.querySelector(expandSelector)};
 }).filter(Boolean);
 const next = [...document.querySelectorAll('a.next')].find(x =>
   !x.closest('.card-wrap[mid]') && !x.classList.contains('disabled') && x.getAttribute('aria-disabled') !== 'true');
 const pageLinks = [...document.querySelectorAll('.s-scroll li')]
   .filter(x => !x.closest('.card-wrap[mid]'))
   .map(x => x.textContent.trim().match(/^(?:第\s*)?(\d+)\s*页?$/))
   .filter(Boolean).map(x => Number(x[1])).filter(x => Number.isSafeInteger(x) && x > 0);
 // Work on a clone: ordinary post/quoted-post text must never trigger a platform stop.
 const ui = document.body?.cloneNode(true);
 if (ui) {
   const originals = [...document.body.querySelectorAll('*')];
   const copies = [...ui.querySelectorAll('*')];
   originals.forEach((el, i) => { if (!visible(el)) copies[i].remove(); });
   ui.querySelectorAll('.card-wrap[mid], script, style, template, noscript').forEach(x => x.remove());
 }
 const text = ui?.textContent || '';
 const challengeTerms = /访问频次过高|访问过于频繁|访问频繁|请求过于频繁|访问异常|请输入验证码|完成验证后|安全验证|解除账号异常/;
 const challengeNodes = [...document.querySelectorAll('iframe, form, input, [id], [class]')].some(el => {
   if (el.closest('.card-wrap[mid]') || !visible(el, true)) return false;
   const identity = [el.id, el.className, el.getAttribute('name')].join(' ');
   if (/captcha|geetest|verifycode|verify_code|verification|seccode/i.test(identity)) return true;
   if (el.tagName === 'IFRAME' || el.tagName === 'FORM') {
     const target = el.getAttribute('src') || el.getAttribute('action') || '';
     return /captcha|geetest|verify|verification|security|seccheck/i.test(target);
   }
   return false;
 });
 return {posts, cards:cards.length, no_results:[...document.querySelectorAll('.card-no-result')].some(el => visible(el)),
   next:next?.getAttribute('href')||null, page_count:pageLinks.length ? Math.max(...pageLinks):null,
   title:document.title, challenge:challengeTerms.test(text) || challengeNodes,
   login: /Visitor System|微博登录|登录 - 微博/.test(document.title),
   result_text:ui?.querySelector('.m-search')?.textContent.slice(0,300)||''};
}'''


def search_scope(url):
    """Normalize only a safe date-search URL; never return account/token fields."""
    try:
        parsed = urlsplit(url)
        if (parsed.scheme != 'https' or parsed.hostname != 's.weibo.com'
                or parsed.path != '/weibo' or parsed.port not in (None, 443)
                or parsed.username or parsed.password or parsed.fragment):
            return None
        params = parse_qs(parsed.query, keep_blank_values=True)
        if not set(params) <= {'q', 'timescope', 'page', 'typeall', 'suball'}:
            return None
        scope = {}
        for key in ('q', 'timescope', 'page', 'typeall', 'suball'):
            values = params.get(key, ['1'] if key == 'page' else [])
            if len(values) != 1 or not values[0]:
                return None
            scope[key] = values[0]
        return scope
    except (ValueError, TypeError):
        return None


async def fetch_page(page, url):
    intended_scope = search_scope(url)
    if intended_scope is None:
        raise RuntimeError('unrecognized_requested_search_scope')
    response = await page.goto(url, wait_until='domcontentloaded', timeout=60000)
    status = response.status if response else None
    try:
        await page.wait_for_selector('.card-wrap[mid], .card-no-result', timeout=12000)
    except PlaywrightTimeout:
        pass
    parsed = urlsplit(page.url)
    if status in {401,403,418,429}:
        raise RuntimeError(f'platform_http_{status}')
    if parsed.hostname != 's.weibo.com' or not parsed.path.startswith('/weibo'):
        raise RuntimeError('platform_login_or_redirect_required')
    result = await page.evaluate(EXTRACT)
    result['http_status'] = status
    if result['challenge'] or result['login']:
        raise RuntimeError('platform_verification_or_login_required')
    final_url = page.url
    if search_scope(final_url) != intended_scope:
        raise RuntimeError('unrecognized_final_search_scope')
    result['final_url'] = final_url
    result['final_scope_verified'] = True
    if status != 200 or (not result['posts'] and not result['no_results']):
        raise RuntimeError('unrecognized_search_response')
    return result


async def probe():
    url = 'https://s.weibo.com/weibo?' + urlencode({'q':'人机','typeall':'1','suball':'1',
                'timescope':'custom:2025-11-01-0:2025-12-01-0','page':'1'})
    async with async_playwright() as pw:
        browser = await owned_browser(pw)
        page = await browser.contexts[0].new_page()
        try:
            result = await fetch_page(page,url)
            out = {'requested_url':url, **result}
            # Only parsed public post fields, never page HTML, account names or cookies.
            path = ROOT / 'artifacts/weibo-year-probe.json'
            path.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps({k:v for k,v in out.items() if k != 'posts'},ensure_ascii=False))
            print(json.dumps([{'id':p['id'],'date_text':p['date_text'],'date_title':p['date_title'],
                               'text_length':len(p['text']),'likes':p['likes']} for p in result['posts']],ensure_ascii=False))
        finally:
            await page.close()

if __name__ == '__main__':
    asyncio.run(probe())
