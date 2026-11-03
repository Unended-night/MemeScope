"""TEMP-only shared-marker and reuse-only browser regressions; no real browser."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest
import playwright.async_api

from scripts import probe_weibo_missing_days as pilot
from scripts import run_weibo_year as year
from scripts import weibo_year_browser as browser


def forbidden(*args, **kwargs):
    raise AssertionError('Real browser/network/DB/collector activity is forbidden')


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    assert Path(os.environ.get('TEMP', '/tmp')).resolve() in tmp_path.resolve().parents
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(browser, '_owned_cdp_listener', forbidden)
    monkeypatch.setattr(browser, '_cdp_ready', forbidden)
    monkeypatch.setattr(browser, '_cdp_port_in_use', forbidden)
    monkeypatch.setattr(browser.subprocess, 'Popen', forbidden)
    monkeypatch.setattr(browser.subprocess, 'run', forbidden)
    monkeypatch.setattr(year, 'ROOT', tmp_path)
    monkeypatch.setattr(year, 'FOLDER', tmp_path / 'main')
    monkeypatch.setattr(year, 'STATE', tmp_path / 'main' / 'state.json')
    for name in ('init_db', 'connect', 'load_catalog'):
        monkeypatch.setattr(year.store, name, forbidden)
    for name in ('seed_probe', 'owned_browser', 'fetch_page', 'async_playwright'):
        monkeypatch.setattr(year, name, forbidden)
    monkeypatch.setattr(playwright.async_api, 'async_playwright', forbidden)


@pytest.mark.parametrize('through_main', [False, True])
@pytest.mark.parametrize('status', ['paused', 'running', 'needs_verification'])
@pytest.mark.parametrize('flags', [[], ['--resume-after-login'], ['--retry-interrupted'],
                                   ['--resume-after-login', '--retry-interrupted', '--initialize-only']])
def test_shared_marker_overrides_all_resume_flags_without_main_state_writes(tmp_path, monkeypatch, through_main, status, flags):
    year.FOLDER.mkdir()
    original = json.dumps(dict(status=status, tasks=[dict(status='error') for _ in range(23)],
                               task_status_counts={'error': 23}, request_count=7657,
                               arbitrary_preserved='offline'), indent=2).encode()
    year.STATE.write_bytes(original)
    marker = year.FOLDER / 'PLATFORM_STOP'
    marker.write_bytes(b'offline pilot refusal; reviewed removal required')
    args = SimpleNamespace(initialize_only='--initialize-only' in flags,
                           resume_after_login='--resume-after-login' in flags,
                           retry_interrupted='--retry-interrupted' in flags, interval=4)
    with pytest.raises(year.PlatformStopRequired, match='explicit_reviewed_marker_removal'):
        if through_main:
            monkeypatch.setattr(sys, 'argv', ['offline-main-guard'] + flags)
            year.main()
        else:
            asyncio.run(year.collect(args))
    assert year.STATE.read_bytes() == original
    assert marker.read_bytes() == b'offline pilot refusal; reviewed removal required'
    assert not (year.FOLDER / 'runner.lock').exists()


def test_dangling_platform_marker_is_fail_closed(monkeypatch):
    monkeypatch.setattr(year.os.path, 'lexists', lambda path: path == year.FOLDER / 'PLATFORM_STOP')
    with pytest.raises(year.PlatformStopRequired):
        year.require_no_platform_stop()


def test_no_marker_has_no_new_state_side_effects():
    year.require_no_platform_stop()
    assert not year.FOLDER.exists()


@pytest.mark.parametrize('ready', [False, None])
def test_reuse_only_never_launches_or_falls_back_when_endpoint_missing(monkeypatch, ready):
    monkeypatch.setattr(browser, '_cdp_ready', lambda: ready)
    with pytest.raises(RuntimeError, match='reuse_only_endpoint_not_verified'):
        asyncio.run(browser.owned_browser(SimpleNamespace(), reuse_only=True))


def test_reuse_only_success_connects_once_and_closes_nothing(monkeypatch):
    monkeypatch.setattr(browser, '_cdp_ready', lambda: True)
    calls = []
    marker = object()
    async def connect(endpoint):
        calls.append(endpoint)
        return marker
    pw = SimpleNamespace(chromium=SimpleNamespace(connect_over_cdp=connect))
    assert asyncio.run(browser.owned_browser(pw, reuse_only=True)) is marker
    assert calls == [browser.CDP]


def test_reuse_only_endpoint_disappears_no_launch_or_connect_retry(monkeypatch):
    monkeypatch.setattr(browser, '_cdp_ready', lambda: True)
    calls = []
    async def connect(endpoint):
        calls.append(endpoint)
        raise RuntimeError('offline endpoint disappeared')
    pw = SimpleNamespace(chromium=SimpleNamespace(connect_over_cdp=connect))
    with pytest.raises(RuntimeError, match='endpoint disappeared'):
        asyncio.run(browser.owned_browser(pw, reuse_only=True))
    assert calls == [browser.CDP]


def test_reuse_only_is_keyword_only():
    with pytest.raises(TypeError):
        browser.owned_browser(SimpleNamespace(), True)


def test_default_behavior_still_allows_existing_launch_branch_with_fakes(monkeypatch):
    ready = iter((False, True))
    monkeypatch.setattr(browser, '_cdp_ready', lambda: next(ready))
    monkeypatch.setattr(browser, '_cdp_port_in_use', lambda: False)
    monkeypatch.setattr(browser, 'CHROME', SimpleNamespace(is_file=lambda: True))
    monkeypatch.setattr(browser, 'PROFILE', SimpleNamespace(is_dir=lambda: True))
    calls = []
    monkeypatch.setattr(browser.subprocess, 'Popen', lambda *args, **kwargs: calls.append(args))
    marker = object()
    async def connect(endpoint):
        return marker
    pw = SimpleNamespace(chromium=SimpleNamespace(connect_over_cdp=connect))
    assert asyncio.run(browser.owned_browser(pw)) is marker
    assert len(calls) == 1


@pytest.mark.parametrize('primary', [False, True])
@pytest.mark.parametrize('close_failure,exit_failure', [(False, False), (True, False), (False, True), (True, True)])
def test_unapproved_route_prototype_fake_cleanup_only(monkeypatch, primary, close_failure, exit_failure):
    # This tests fake cleanup control flow, NOT real redirect interception.
    # Every browser capability below is replaced before the disabled prototype runs.
    monkeypatch.setattr(pilot, 'require_reviewed_live_adapter', lambda: None)
    events = []
    page = SimpleNamespace(url='about:blank', main_frame=object())
    installed_routes = []
    async def route(pattern, handler):
        installed_routes.append((pattern, handler))
    async def unroute(pattern, handler):
        assert installed_routes == [(pattern, handler)]
        installed_routes.clear()
    page.route, page.unroute = route, unroute
    async def close():
        events.append('close-own-tab')
        if close_failure:
            raise RuntimeError('offline close failed')
    page.close = close
    async def new_page():
        events.append('new-own-tab')
        return page
    context = SimpleNamespace(new_page=new_page, close=forbidden, pages=[object(), object()])
    owned = SimpleNamespace(contexts=[context], close=forbidden)
    pw = object()
    class Manager:
        async def __aenter__(self):
            events.append('enter-driver')
            return pw
        async def __aexit__(self, *_args):
            events.append('exit-driver')
            if exit_failure:
                raise RuntimeError('offline driver exit failed')
    monkeypatch.setattr(playwright.async_api, 'async_playwright', Manager)
    async def owned_browser(actual, *, reuse_only=False):
        assert actual is pw and reuse_only is True
        events.append('reuse-only')
        return owned
    monkeypatch.setattr(browser, 'owned_browser', owned_browser)
    async def visit():
        async with pilot.existing_browser_page() as (actual, _fetch):
            assert actual is page
            events.append('body')
            if primary:
                raise ValueError('offline primary refusal')
    if primary:
        with pytest.raises(ValueError, match='primary refusal'):
            asyncio.run(visit())
    elif close_failure or exit_failure:
        with pytest.raises(RuntimeError, match='offline'):
            asyncio.run(visit())
    else:
        asyncio.run(visit())
    assert events == ['enter-driver', 'reuse-only', 'new-own-tab', 'body', 'close-own-tab', 'exit-driver']
    assert len(context.pages) == 2


@pytest.mark.parametrize('raw', ['2026-08-02 12:30', '2026-08-02', '2026年08月02日 12:30',
                                  '08月02日 12:30', '今天 12:30', '昨天 00:00',
                                  '2026-08-01T16:00:00Z', '未知', '2026-02-30', '来源于2026-08-02'])
def test_pure_publication_and_slice_parity_with_existing_annual_semantics(raw):
    observed = '2026-10-26T09:00:00+08:00'
    t = pilot.task('2026-08-02', '人机')
    actual = pilot.publication(raw, datetime.fromisoformat(observed))
    original = year.publication(raw, datetime.fromisoformat(observed))
    assert (actual is None) == (original is None)
    if actual is not None:
        assert actual[0].isoformat() == original['published_date_shanghai']
    assert pilot.slice_position({'date_text': raw}, t, observed)[0] == year.slice_position({'date_text': raw}, t, observed)


@pytest.mark.parametrize('text,aliases', [('无人机', ('人机',)), ('牛马', ('牛马',)),
                                         ('woman human', ('man',)), ('这个MAN', ('man',)),
                                         ('退！退！退！', ('退！退！退！',)), ('18+11', ('8+1',))])
def test_exact_alias_parity(text, aliases):
    assert pilot.contains_alias(text, aliases) == year.contains_alias(text, aliases)
