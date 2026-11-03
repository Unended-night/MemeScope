"""Synthetic request -> REAL static parser -> pure receipt checks, never live I/O."""
import asyncio
import builtins
import hashlib
import json
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import urllib.request
import webbrowser
from urllib.parse import urlencode

import pytest
from lxml import etree  # Required existing dependency; never install or skip it.

from scripts import weibo_http_candidate as subject
from scripts import weibo_static_html as parser
from scripts.weibo_candidate_receipt import static_metadata

ROOT = Path(__file__).resolve().parents[1]
CTYPE = 'text/html; charset=utf-8'
SECRET = 'PRIVATE_COOKIE_CALLLOG_CANARY'
URL = 'https://s.weibo.com/weibo?' + urlencode(dict(
    q='人机', typeall='1', suball='1',
    timescope='custom:2026-08-02-0:2026-08-03-0', page='1'))
OPTIONS = dict(max_redirects=0, max_retries=0, fail_on_status_code=False, timeout=15000)
POST = ('<div class="card-wrap" mid="123"><div class="card-feed"><div class="content">'
        '<p class="txt">人机正文<script>window.open("https://invalid.example/")</script></p>'
        '<div class="from"><a href="//weibo.com/123/ABC" title="2026-08-02 12:34">'
        '08月02日 12:34</a></div></div></div></div>')


def html(fragment):
    return ('<!doctype html><html><head><title>微博搜索</title></head><body>'
            + fragment + '</body></html>').encode('utf-8')


class FakeResponse:
    def __init__(self, body=None, *, status=200, url=URL, content_type=CTYPE, fail=None):
        self._body = html(POST) if body is None else body
        self._status, self._url = status, url
        self._headers = {'content-type': content_type, 'set-cookie': SECRET}
        self.fail = fail
        self.body_calls = self.dispose_calls = 0

    @property
    def status(self):
        if self.fail == 'status':
            raise RuntimeError(SECRET)
        return self._status

    @property
    def url(self):
        if self.fail == 'url':
            raise RuntimeError(SECRET)
        return self._url

    @property
    def headers(self):
        if self.fail == 'headers':
            raise RuntimeError(SECRET)
        return self._headers

    async def body(self):
        self.body_calls += 1
        if self.fail == 'body':
            raise RuntimeError(SECRET)
        if self.fail == 'cancel':
            raise asyncio.CancelledError(SECRET)
        return self._body

    async def dispose(self):
        self.dispose_calls += 1
        if self.fail == 'dispose':
            raise RuntimeError(SECRET)


class FakeRequest:
    def __init__(self, response=None, *, error=None):
        self.response = response if response is not None else FakeResponse()
        self.error = error
        self.calls = []

    async def get(self, url, **options):
        self.calls.append((url, options))
        if self.error:
            raise self.error
        return self.response

    def __getattr__(self, name):
        raise AssertionError('unexpected capability: ' + name)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    # Create asyncio's local wakeup socketpair before blocking network APIs.
    loop = asyncio.new_event_loop()
    original_popen = subprocess.Popen
    original_import = builtins.__import__
    def forbidden(*args, **kwargs):
        raise AssertionError('external operation forbidden')
    def checked_import(name, *args, **kwargs):
        if name.startswith('playwright') or name in {
            'scripts.weibo_year_browser', 'scripts.probe_weibo_missing_days'}:
            forbidden()
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', checked_import)
    for name in ('create_connection', 'getaddrinfo'):
        monkeypatch.setattr(socket, name, forbidden)
    for name in ('connect', 'connect_ex', 'sendto'):
        monkeypatch.setattr(socket.socket, name, forbidden)
    monkeypatch.setattr(urllib.request, 'urlopen', forbidden)
    monkeypatch.setattr(sqlite3, 'connect', forbidden)
    monkeypatch.setattr(webbrowser, 'open', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    yield loop.run_until_complete, original_popen
    monkeypatch.undo()
    loop.close()


def candidate(ctx, url=URL):
    return subject.candidate_for_test(fake_request_context=ctx, intended_url=url)


def check_halt(result, reason):
    assert result['should_halt'] is True
    assert result['posts'] == [] and result['no_results'] is None
    assert result['status'] in {'unknown', 'blocked'}
    assert result['reason'] == reason
    assert re.fullmatch(r'[a-z][a-z0-9_]{0,100}', result['reason'])
    assert static_metadata(result)


def test_real_parser_metadata_and_exact_get(offline):
    run, _ = offline
    response = FakeResponse()
    ctx = FakeRequest(response)
    result = run(candidate(ctx)())
    expected = parser.parse_html(response._body, content_type=CTYPE)
    assert result == dict(expected, http_status=200, final_url=URL)
    assert result['posts'][0]['text'] == '人机正文'
    assert result['no_results'] is False and result['should_halt'] is False
    assert result['status'] == 'posts'
    assert result['response_body_sha256'] == hashlib.sha256(response._body).hexdigest()
    assert result['response_body_bytes'] == len(response._body)
    assert result['live_enabled'] is False and result['integrated'] is False
    assert static_metadata(result)
    assert ctx.calls == [(URL, OPTIONS)]
    assert response.body_calls == response.dispose_calls == 1
    assert not {'body', 'html', 'headers', 'cookies', 'call_log'} & result.keys()
    assert SECRET not in json.dumps(result)


@pytest.mark.parametrize('status', [201, 204, 302, 307, 401, 403, 418, 429, 500])
def test_http_failures_never_authorize_posts(offline, status):
    run, _ = offline
    response = FakeResponse(status=status)
    ctx = FakeRequest(response)
    result = run(candidate(ctx)())
    reason = ('http_access_blocked' if status in {401, 403, 418, 429}
              else 'http_redirect_not_followed' if 300 <= status < 400 else 'http_status_not_ok')
    check_halt(result, reason)
    assert result['http_status'] == status and result['final_url'] == URL
    assert len(ctx.calls) == response.body_calls == response.dispose_calls == 1


@pytest.mark.parametrize('body,ctype,reason', [
    (html('<div>unknown</div>'), CTYPE, 'unrecognized_static_html'),
    (html('<div class="card-no-result">没有找到</div>' + POST), CTYPE, 'no_results_visibility_unverified'),
    (html('<div>请先登录</div>' + POST), CTYPE, 'static_auth_or_challenge_markup'),
    (html('<div>请输入验证码</div>' + POST), CTYPE, 'static_auth_or_challenge_markup'),
    (html(POST), 'text/html', 'content_type_requires_html_utf8'),
    (b'\xff', CTYPE, 'invalid_utf8'),
    (b'', CTYPE, 'body_size_limit'),
    (b'x' * (parser.MAX_BODY_BYTES + 1), CTYPE, 'body_size_limit'),
    (html('<p>broken'), CTYPE, 'malformed_html'),
    (html('<meta http-equiv="refresh" content="0;url=https://invalid.example/">'), CTYPE, 'meta_refresh_not_followed'),
] , ids=['unknown', 'no_result', 'login', 'challenge', 'content_type',
         'invalid_utf8', 'empty', 'oversized', 'malformed', 'meta_refresh'])
def test_real_static_rejections_without_fallback(offline, body, ctype, reason):
    run, _ = offline
    response = FakeResponse(body, content_type=ctype)
    ctx = FakeRequest(response)
    result = run(candidate(ctx)())
    check_halt(result, reason)
    assert result['response_body_bytes'] == len(body)
    assert result['response_body_sha256'] == hashlib.sha256(body).hexdigest()
    assert len(ctx.calls) == response.dispose_calls == 1


@pytest.mark.parametrize('url', [
    None, 1, '', URL.replace('https:', 'http:'), URL.replace('s.weibo.com', 'evil.example'),
    URL.replace('s.weibo.com', 'user:password@s.weibo.com'),
    URL.replace('s.weibo.com', 's.weibo.com:443'), URL.replace('/weibo?', '/weibo/?'),
    URL + '#fragment', URL + '&q=x', URL + '&headers=x', URL + '&page=1',
    URL.replace('page=1', 'page=2'), URL.replace('2026-08-02', '2026-08-01'),
    URL.replace('2026-08-03', '2026-08-04'), URL.replace('q=%E4%BA%BA%E6%9C%BA', 'q=other'),
    '\n' + URL, URL + '\x00', URL.replace('https://', 'https:\\\\'),
    URL.replace('typeall=1', 'typeall=%31'), URL.replace('q=', 'Q='),
])
def test_intent_url_guards_before_io(url):
    ctx = FakeRequest()
    with pytest.raises(subject.CandidateError, match='^intent_url_outside_pilot$'):
        candidate(ctx, url)
    assert ctx.calls == []


@pytest.mark.parametrize('url', [URL + '#x', URL.replace('page=1', 'page=2'),
                                'https://user:' + SECRET + '@evil.example/', None])
def test_unexpected_final_url_disposes_without_echo(offline, url):
    run, _ = offline
    response = FakeResponse(url=url)
    ctx = FakeRequest(response)
    with pytest.raises(subject.CandidateError, match='^unexpected_final_url$') as error:
        run(candidate(ctx)())
    assert SECRET not in str(error.value)
    assert response.dispose_calls == 1 and response.body_calls == 0
    assert len(ctx.calls) == 1


@pytest.mark.parametrize('status', [True, None, '200', 99, 600])
def test_invalid_status_never_fabricates_receipt(offline, status):
    run, _ = offline
    response = FakeResponse(status=status)
    with pytest.raises(subject.CandidateError, match='^invalid_http_status$'):
        run(candidate(FakeRequest(response))())
    assert response.dispose_calls == 1


@pytest.mark.parametrize('stage', ['status', 'url', 'headers', 'body', 'dispose'])
def test_response_failures_sanitized_and_disposed_once(offline, stage, capsys):
    run, _ = offline
    response = FakeResponse(fail=stage)
    ctx = FakeRequest(response)
    fetch = candidate(ctx)
    code = 'response_dispose_failed' if stage == 'dispose' else 'candidate_request_failed'
    with pytest.raises(subject.CandidateError, match='^' + code + '$') as error:
        run(fetch())
    assert error.value.__suppress_context__
    assert SECRET not in str(error.value)
    assert response.dispose_calls == 1
    with pytest.raises(subject.CandidateError, match='^request_intent_already_consumed$'):
        run(fetch())
    assert len(ctx.calls) == 1
    assert capsys.readouterr() == ('', '')


@pytest.mark.parametrize('error', [RuntimeError(SECRET), subject.CandidateError(SECRET)])
def test_get_failure_spends_budget_and_hides_calllog(offline, error):
    run, _ = offline
    ctx = FakeRequest(error=error)
    fetch = candidate(ctx)
    with pytest.raises(subject.CandidateError, match='^candidate_request_failed$'):
        run(fetch())
    with pytest.raises(subject.CandidateError, match='^request_intent_already_consumed$'):
        run(fetch())
    assert len(ctx.calls) == 1 and ctx.response.dispose_calls == 0


def test_cancellation_disposes_and_consumes_intent(offline):
    run, _ = offline
    response = FakeResponse(fail='cancel')
    fetch = candidate(FakeRequest(response))
    with pytest.raises(asyncio.CancelledError, match='^candidate_cancelled$'):
        run(fetch())
    assert response.dispose_calls == 1
    with pytest.raises(subject.CandidateError, match='request_intent_already_consumed'):
        run(fetch())


def test_reentrant_concurrent_and_later_calls_have_no_capability(offline):
    run, _ = offline
    class Reentrant(FakeRequest):
        async def get(self, url, **options):
            with pytest.raises(subject.CandidateError, match='request_intent_already_consumed'):
                await fetch()
            await asyncio.sleep(0)  # Scheduling only, not a retry or delay policy.
            return await super().get(url, **options)
    ctx = Reentrant()
    fetch = candidate(ctx)
    async def concurrent():
        return await asyncio.gather(fetch(), fetch(), return_exceptions=True)
    results = run(concurrent())
    assert results[0]['status'] == 'posts'
    assert str(results[1]) == 'request_intent_already_consumed'
    with pytest.raises(subject.CandidateError, match='request_intent_already_consumed'):
        run(fetch())
    assert len(ctx.calls) == ctx.response.dispose_calls == 1
    assert not hasattr(fetch, 'request') and not hasattr(fetch, 'get')


def test_no_arbitrary_kwargs_or_url_override(offline):
    run, _ = offline
    ctx = FakeRequest()
    fetch = candidate(ctx)
    with pytest.raises(TypeError):
        fetch(headers={'cookie': SECRET})
    with pytest.raises(TypeError):
        fetch(URL)
    with pytest.raises(TypeError):
        subject.candidate_for_test(fake_request_context=ctx, intended_url=URL, timeout=1)
    assert not ctx.calls
    assert run(fetch())['status'] == 'posts'


def test_known_live_context_rejected_without_dependency_import():
    Live = type('APIRequestContext', (), {'__module__': 'playwright.async_api._generated'})
    with pytest.raises(subject.CandidateError, match='test_seam_requires_fake_context'):
        candidate(Live())


@pytest.mark.parametrize('body', ['not bytes', bytearray(b'x'), None])
def test_bad_body_type_still_disposes(offline, body):
    run, _ = offline
    response = FakeResponse()
    response._body = body
    with pytest.raises(subject.CandidateError, match='response_body_must_be_bytes'):
        run(candidate(FakeRequest(response))())
    assert response.dispose_calls == 1


def test_all_frozen_scopes_match_pilot_contract():
    # Import is intentionally forbidden in pipeline tests; reference its pure
    # make_url/task contract without loading runner/state dependencies.
    from datetime import date, timedelta
    expected = set()
    for day in ('2026-08-02', '2026-03-03', '2026-06-02'):
        for query in ('人机', '牛马'):
            url = 'https://s.weibo.com/weibo?' + urlencode(dict(
                q=query, typeall='1', suball='1',
                timescope=f'custom:{day}-0:{date.fromisoformat(day) + timedelta(days=1)}-0', page='1'))
            expected.add(url)
            candidate(FakeRequest(), url)
    assert subject._ALLOWED_URLS == expected


def test_production_gate_ignores_flags_environment_and_bad_url(offline, monkeypatch):
    run, _ = offline
    monkeypatch.setattr(subject, 'LIVE_ENABLED', True)
    for name in ('LIVE_ENABLED', 'WEIBO_HTTP_ENABLED', 'ALLOW_UNSAFE_PILOT'):
        monkeypatch.setenv(name, '1')
    async def visit():
        async with subject.fresh_driver_factory(intended_url='not even a URL'):
            pytest.fail('production factory yielded')
    with pytest.raises(subject.CandidateError, match='^live_http_candidate_disabled_pending_containment$'):
        run(visit())


OPTIMIZED_CHILD = r'''
import asyncio, builtins, os, socket, sqlite3, subprocess, sys, urllib.request, webbrowser
sys.path.insert(0, sys.argv[1])
loop = asyncio.new_event_loop()
def forbidden(*args, **kwargs):
    raise RuntimeError('forbidden operation after gate')
original_import = builtins.__import__
def checked_import(name, *args, **kwargs):
    if name.startswith('playwright') or name in ('scripts.weibo_year_browser', 'scripts.probe_weibo_missing_days'):
        forbidden()
    return original_import(name, *args, **kwargs)
builtins.__import__ = checked_import
socket.create_connection = socket.getaddrinfo = forbidden
socket.socket.connect = socket.socket.connect_ex = socket.socket.sendto = forbidden
sqlite3.connect = subprocess.Popen = urllib.request.urlopen = webbrowser.open = forbidden
os.environ['WEIBO_HTTP_ENABLED'] = '1'
from scripts import weibo_http_candidate as candidate
candidate.LIVE_ENABLED = True
async def visit():
    async with candidate.fresh_driver_factory(intended_url='https://s.weibo.com/weibo'):
        forbidden()
try:
    loop.run_until_complete(visit())
except candidate.CandidateError as error:
    if str(error) != 'live_http_candidate_disabled_pending_containment':
        raise RuntimeError('wrong gate code') from None
else:
    raise RuntimeError('gate disappeared under -O')
finally:
    loop.close()
print('unconditional gate verified under -O')
'''


def test_hardgate_under_optimized_python(offline, monkeypatch, tmp_path):
    _, original_popen = offline
    # Permit only this explicit offline interpreter child; never a browser.
    with monkeypatch.context() as child:
        child.setattr(subprocess, 'Popen', original_popen)
        log = tmp_path / 'optimized.log'
        with log.open('xb') as output:
            result = subprocess.run(
                [sys.executable, '-B', '-O', '-c', OPTIMIZED_CHILD, str(ROOT)],
                cwd=tmp_path, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                timeout=30, check=False)
    assert result.returncode == 0, log.read_text(encoding='utf-8')
    assert 'unconditional gate verified' in log.read_text(encoding='utf-8')
