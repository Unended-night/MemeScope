"""Offline DOM fixtures and pure unit checks; never access public Weibo."""
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import io
from types import SimpleNamespace
import urllib.error
import urllib.request

import pytest
from playwright.sync_api import sync_playwright

from scripts import weibo_year_browser as subject


@pytest.fixture(scope='module')
def page():
    # launch(), unlike connect_over_cdp(), owns a fresh temporary Chrome profile.
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        context = browser.new_context()
        context.route('**/*', lambda route: route.abort())
        tab = context.new_page()
        yield tab
        context.close()
        browser.close()  # Only our isolated headless test Chrome, never existing Chrome.


def card(text='真实正文', links=None, full=None):
    links = links if links is not None else '<a href="//weibo.com/123/ABC" title="2026-10-01 12:34">10月01日 12:34</a>'
    return f'''<div class="card-wrap" mid="123"><div class="card-feed"><div class="content">
      <p class="txt">{text}</p>
      {('<p node-type="feed_list_content_full" style="display:none">' + full + '</p>') if full is not None else ''}
      <div class="from">{links}</div></div></div>
      <div class="card-act"><a action-type="feed_list_like">赞 12</a>
      <a action-type="feed_list_comment">评论 3</a><a action-type="feed_list_forward">转发 2</a></div></div>'''


def extract(page, html):
    page.set_content('<html><head><title>微博搜索</title></head><body>' + html + '</body></html>')
    return page.evaluate(subject.EXTRACT)


@pytest.mark.parametrize('text', ['访问频次过高', '访问过于频繁', '访问异常', '请输入验证码',
                                  '完成验证后继续', '安全验证', '解除账号异常'])
def test_post_mentions_are_not_challenges(page, text):
    result = extract(page, card(text) + '<div class="m-search">搜索结果</div>')
    assert result['challenge'] is False
    assert result['posts'][0]['text'] == text
    assert result['page_count'] is None
    assert result['cards'] == 1


def test_post_embedded_verification_and_quoted_content_are_not_platform_ui(page):
    result = extract(page, card('<form class="captcha">访问异常<input name="verifycode"></form>') +
                     '<div class="card-wrap" mid="456"><div class="card-comment">安全验证</div></div>')
    assert result['challenge'] is False


@pytest.mark.parametrize('html', [
    '<div role="alert">访问过于频繁，请稍后重试</div>',
    '<iframe id="captcha" srcdoc="验证"></iframe>',
    '<form action="/security/verify"><input name="code"></form>',
    '<input name="verifycode">',
    '<div id="geetest_panel" style="width:200px;height:60px"></div>',
])
def test_visible_platform_verification_stops(page, html):
    assert extract(page, card() + html)['challenge'] is True


@pytest.mark.parametrize('html', [
    '<div hidden>请输入验证码</div>',
    '<div style="display:none">访问频繁</div>',
    '<div style="visibility:hidden">安全验证</div>',
    '<div style="opacity:0"><form action="/verify"><input name="verifycode"></form></div>',
    '<iframe id="captcha" style="display:none" srcdoc="验证"></iframe>',
    '<form action="/security/verify" hidden><input></form>',
    '<iframe id="captcha" style="position:absolute;left:-10000px" srcdoc="验证"></iframe>',
    '<script type="application/json">{"message":"安全验证"}</script>',
])
def test_hidden_or_nonrendered_verification_does_not_stop(page, html):
    assert extract(page, card() + html)['challenge'] is False


@pytest.mark.parametrize('text', ['最后三个字展开全文', '我的正文收起全文', '展开全文c', '收起全文d',
                                  '<a href="https://example.invalid/">展开全文</a>'])
def test_preserve_real_words_not_ui_controls(page, text):
    result = extract(page, card(text))
    expected = '展开全文' if text.startswith('<a') else text
    assert result['posts'][0]['text'] == expected
    assert result['posts'][0]['truncated'] is False


def test_only_actual_unfold_links_are_removed_and_mark_truncation(page):
    result = extract(page, card('正文展开全文<a action-type="fl_unfold">展开全文<i>c</i></a>'))
    assert result['posts'][0]['text'] == '正文展开全文'
    assert result['posts'][0]['truncated'] is True


def test_hidden_full_text_wins_and_fold_control_only_is_removed(page):
    result = extract(page, card('短文<a action-type="fl_unfold">展开全文</a>',
                              full='完整正文收起全文<a action-type="fl_fold">收起全文<i>d</i></a>'))
    assert result['posts'][0]['text'] == '完整正文收起全文'
    assert result['posts'][0]['truncated'] is False


def test_date_link_skips_source_links_invalid_dates_and_quoted_posts(page):
    links = '''<a href="//weibo.com/">微博网页版</a>
      <a href="javascript:void(0)" title="2026-10-01 12:34">假的时间</a>
      <a href="https://example.invalid/post" title="2026-10-01 12:34">外链</a>
      <a href="//weibo.com/123/INVALID" title="2026-02-30 12:34">错误日期</a>
      <span class="card-comment"><a href="//weibo.com/123/QUOTED" title="2025-01-01 12:00">转引日期</a></span>
      <a href="https://weibo.com/123/REAL" title="2026-10-01 12:34">10月01日 12:34</a>'''
    post = extract(page, card(links=links))['posts'][0]
    assert post['date_title'] == '2026-10-01 12:34'
    assert post['date_text'] == '10月01日 12:34'
    assert post['date_href'] == 'https://weibo.com/123/REAL'
    assert post['likes'] == '赞 12' and post['comments'] == '评论 3' and post['shares'] == '转发 2'


@pytest.mark.parametrize('date', ['2026-10-01', '2026年10月01日 12:34', '10月01日 12:34', '今天 09:12', '昨天 23:59'])
def test_date_text_fallback_is_accepted(page, date):
    post = extract(page, card(links=f'<a href="https://weibo.com/123/REAL">{date}</a>'))['posts'][0]
    assert post['date_text'] == date


def test_missing_date_does_not_use_client_source(page):
    post = extract(page, card(links='<a href="https://weibo.com">微博网页版</a>'))['posts'][0]
    assert post['date_text'] == post['date_title'] == post['date_href'] == ''


def test_no_pagination_evidence_remains_unknown_even_with_next(page):
    result = extract(page, card() + '<a class="next" href="?page=2">下一页</a>')
    assert result['page_count'] is None
    assert result['next'] == '?page=2'


def test_page_count_requires_positive_numeric_pagination_and_keeps_next(page):
    result = extract(page, card() + '''<ul class="s-scroll"><li>第1页</li><li>第 2 页</li>
      <li>10</li><li>下一页</li><li>0</li><li>99条搜索结果</li></ul><a class="next" href="?page=3">下一页</a>''')
    assert result['page_count'] == 10 and result['next'] == '?page=3'


def test_post_pagination_does_not_establish_search_pagination(page):
    result = extract(page, card('<ul class="s-scroll"><li>999</li></ul><a class="next" href="bad">next</a>'))
    assert result['page_count'] is None and result['next'] is None


def test_visible_no_results(page):
    result = extract(page, '<div class="card-no-result">没有找到相关结果</div>')
    assert result['no_results'] is True and result['cards'] == 0 and result['posts'] == []
    assert result['page_count'] is None


def run_async(coro):
    # The module-scoped sync Playwright fixture owns this thread's event loop.
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coro).result()


class FakePage:
    url = 'https://s.weibo.com/weibo?q=offline&typeall=1&suball=1&timescope=custom:2026-03-03-0:2026-03-04-0&page=1'

    def __init__(self, result, status=200):
        self.result, self.status = result, status

    async def goto(self, *_args, **_kwargs):
        return SimpleNamespace(status=self.status)

    async def wait_for_selector(self, *_args, **_kwargs):
        return None

    async def evaluate(self, _script):
        return dict(self.result)


def test_fetch_page_contract_without_network():
    result = dict(posts=[{'id': '123'}], no_results=False, cards=1, next='?page=2',
                  page_count=None, challenge=False, login=False)
    actual = run_async(subject.fetch_page(FakePage(result), FakePage.url))
    assert actual == {**result, 'http_status': 200, 'final_url': FakePage.url, 'final_scope_verified': True}


@pytest.mark.parametrize('flag', ['challenge', 'login'])
def test_fetch_page_refuses_challenge_without_network(flag):
    result = dict(posts=[], no_results=False, challenge=False, login=False)
    result[flag] = True
    with pytest.raises(RuntimeError, match='platform_verification_or_login_required'):
        run_async(subject.fetch_page(FakePage(result), FakePage.url))


@pytest.mark.parametrize('status', [401, 403, 418, 429])
def test_fetch_page_refuses_http_denials_without_network(status):
    with pytest.raises(RuntimeError, match=f'platform_http_{status}'):
        run_async(subject.fetch_page(FakePage({}, status), FakePage.url))


@pytest.mark.parametrize('final_url', [
    FakePage.url.replace('q=offline', 'q=different'),
    FakePage.url.replace('page=1', 'page=2'),
    FakePage.url.replace('2026-03-03-0', '2026-03-02-0'),
    FakePage.url + '&q=second',
    FakePage.url + '&ticket=not-for-receipts',
    FakePage.url.replace('https:', 'http:'),
    FakePage.url.replace('s.weibo.com/', 's.weibo.com:80/'),
    FakePage.url.replace('s.weibo.com/', 'user@s.weibo.com/'),
    FakePage.url.replace('/weibo?', '/weibo/other?'),
])
def test_fetch_page_refuses_changed_final_scope(final_url):
    fixture = FakePage(dict(posts=[{'id': '123'}], no_results=False, challenge=False, login=False))
    fixture.url = final_url
    with pytest.raises(RuntimeError, match='unrecognized_final_search_scope'):
        run_async(subject.fetch_page(fixture, FakePage.url))


def test_final_scope_allows_parameter_reordering_and_default_first_page():
    params = FakePage.url.split('?', 1)[1].split('&')
    changed = 'https://s.weibo.com/weibo?' + '&'.join(reversed([p for p in params if p != 'page=1']))
    assert subject.search_scope(changed) == subject.search_scope(FakePage.url)


def test_cim_query_checks_owner_profile_and_only_returns_boolean(monkeypatch):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        script = base64.b64decode(argv[-1]).decode('utf-16-le')
        assert 'MSFT_NetTCPConnection' in script and 'OwningProcess' in script
        assert 'Win32_Process' in script and 'ProcessId = ' in script
        assert "'chrome.exe'" in script and str(subject.PROFILE.resolve()) in script
        assert "Substring(16)" in script and "[Console]::Write('true')" in script
        assert kwargs['stderr'] == subject.subprocess.DEVNULL
        return SimpleNamespace(returncode=0, stdout=b'true')

    monkeypatch.setattr(subject.subprocess, 'run', run)
    assert subject._owned_cdp_listener() is True
    assert len(calls) == 1


@pytest.mark.parametrize('stdout,code', [(b'false', 0), (b'true', 1), (b'command line\ntrue', 0), (b'', 0)])
def test_cim_unrecognized_output_fails_closed(monkeypatch, stdout, code):
    monkeypatch.setattr(subject.subprocess, 'run', lambda *_a, **_k: SimpleNamespace(returncode=code, stdout=stdout))
    assert subject._owned_cdp_listener() is False


def test_unowned_listener_never_gets_http_request_or_cdp_connection(monkeypatch):
    monkeypatch.setattr(subject, '_owned_cdp_listener', lambda: False)
    monkeypatch.setattr(subject.urllib.request, 'build_opener', lambda *_a: pytest.fail('HTTP attempted'))
    monkeypatch.setattr(subject, '_cdp_port_in_use', lambda: True)
    monkeypatch.setattr(subject.subprocess, 'Popen', lambda *_a, **_k: pytest.fail('Chrome launched'))
    assert subject._cdp_ready() is False
    with pytest.raises(RuntimeError, match='owner_or_endpoint_not_verified'):
        run_async(subject.owned_browser(SimpleNamespace()))


def test_cdp_opener_disables_proxies_and_redirects(monkeypatch):
    monkeypatch.setattr(subject, '_owned_cdp_listener', lambda: True)

    class Response(io.BytesIO):
        status = 200

    def build(*handlers):
        proxy = next(h for h in handlers if isinstance(h, urllib.request.ProxyHandler))
        redirect = next(h for h in handlers if isinstance(h, subject._NoRedirect))
        assert proxy.proxies == {}
        assert redirect.redirect_request(None, None, 302, '', {}, 'https://external.invalid') is None
        def open_url(url, timeout):
            assert url == 'http://127.0.0.1:9235/json/version' and timeout == 2
            return Response(b'{"Browser":"Chrome/130","webSocketDebuggerUrl":"ws://127.0.0.1:9235/devtools/browser/test"}')
        return SimpleNamespace(open=open_url)

    monkeypatch.setattr(subject.urllib.request, 'build_opener', build)
    assert subject._cdp_ready() is True


def test_redirect_response_is_not_followed():
    handler = subject._NoRedirect()
    request = urllib.request.Request('http://127.0.0.1:9235/json/version')
    # Returning None makes the opener invoke its default HTTP error handler;
    # it must not invoke a follow-up open() or touch the redirect target.
    assert handler.http_error_302(request, io.BytesIO(), 302, 'Found',
                                  {'location': 'https://external.invalid'}) is None
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.HTTPDefaultErrorHandler().http_error_default(
            request, io.BytesIO(), 302, 'Found', {})


def test_owned_browser_reuses_without_launching_or_closing(monkeypatch):
    monkeypatch.setattr(subject, '_cdp_ready', lambda: True)
    monkeypatch.setattr(subject.subprocess, 'Popen', lambda *_a, **_k: pytest.fail('Chrome launched'))
    marker = object()
    async def connect(endpoint):
        assert endpoint == subject.CDP
        return marker
    pw = SimpleNamespace(chromium=SimpleNamespace(connect_over_cdp=connect))
    assert run_async(subject.owned_browser(pw)) is marker
