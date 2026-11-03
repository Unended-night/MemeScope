"""Offline tests for annual QA diagnostics; no browser/server/collector access."""
import json
import socket
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import browser_weibo_year as subject


class Request:
    def __init__(self, url='/api/annual?cohort=all', failure=None):
        self.url = subject.URL + url
        self.method = 'GET'
        self.failure = failure


@pytest.fixture(autouse=True)
def no_network_or_process(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Offline diagnostic tests must not access network or launch processes')
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)


def test_tracks_start_response_finish_and_pending_without_mutation():
    clock = [10.0]
    diagnostic = subject.Diagnostics(clock=lambda: clock[0])
    diagnostic.mark('initial_real_load')
    request = Request()
    diagnostic.start(request)
    clock[0] = 12.0
    diagnostic.response(SimpleNamespace(request=request, status=200))
    clock[0] = 13.0
    diagnostic.end(request)
    pending = Request('/api/annual?cohort=campaign')
    diagnostic.start(pending)
    clock[0] = 17.0
    snapshot = diagnostic.snapshot()
    first, second = snapshot['api_request_timings']
    assert first['status'] == 'finished' and first['http_status'] == 200
    assert first['response_elapsed_seconds'] == 2 and first['browser_observed_elapsed_seconds'] == 3
    assert second['status'] == 'pending' and second['browser_observed_elapsed_seconds'] == 4
    assert [event['event'] for event in snapshot['api_events']] == ['start', 'response', 'finish', 'start']
    assert 'browser_observed_elapsed_seconds' not in diagnostic.tracked[pending][0]


def test_near_deadline_aborts_exclude_short_and_teardown_cancellations():
    clock = [0.0]
    diagnostic = subject.Diagnostics(clock=lambda: clock[0])
    for elapsed, teardown in [(19.5, False), (0.5, False), (21.0, True)]:
        diagnostic.tearing_down = teardown
        request = Request(f'/api/annual?n={elapsed}', failure='net::ERR_ABORTED')
        diagnostic.start(request)
        clock[0] += elapsed
        diagnostic.end(request, True)
    snapshot = diagnostic.snapshot()
    assert len(snapshot['near_deadline_aborts']) == 1
    assert snapshot['near_deadline_aborts'][0]['browser_observed_elapsed_seconds'] == 19.5
    assert len(snapshot['failed_requests']) == 3
    assert snapshot['non_abort_failed_requests'] == []
    assert 'not proven cause' in snapshot['abort_classification']


def test_nonabort_failure_and_http_error_are_retained():
    diagnostic = subject.Diagnostics()
    request = Request(failure='net::ERR_CONNECTION_RESET')
    diagnostic.start(request)
    diagnostic.response(SimpleNamespace(request=request, status=503, url=request.url))
    diagnostic.end(request, True)
    snapshot = diagnostic.snapshot()
    assert snapshot['http_errors'][0]['status'] == 503
    assert snapshot['non_abort_failed_requests'][0]['error'] == 'net::ERR_CONNECTION_RESET'


class Page:
    url = subject.URL

    def __init__(self, events, screenshot_error=False):
        self.events = events
        self.screenshot_error = screenshot_error

    def on(self, *_):
        pass

    def evaluate(self, _):
        self.events.append('visible_dom')
        return {'annual_selector_count': 0, 'visible_errors': ['请求超时或已取消，请稍后重试。']}

    def screenshot(self, path, **_):
        self.events.append('screenshot')
        if self.screenshot_error:
            raise RuntimeError('screenshot unavailable')
        Path(path).write_bytes(b'offline-fixture')


def install_owned_browser(monkeypatch, events, cleanup_error=False, screenshot_error=False):
    page = Page(events, screenshot_error)

    def close_context():
        events.append('context_close')
        if cleanup_error:
            raise RuntimeError('context close failed')

    context = SimpleNamespace(new_page=lambda: page, close=close_context)
    browser = SimpleNamespace(new_context=lambda **_: context,
                              close=lambda: events.append('browser_close'))
    playwright = SimpleNamespace(chromium=SimpleNamespace(launch=lambda **_: browser))

    class Manager:
        def __enter__(self):
            return playwright

        def __exit__(self, *_):
            events.append('playwright_exit')

    monkeypatch.setattr(subject, 'sync_playwright', Manager)


def test_primary_assertion_persists_evidence_before_cleanup(monkeypatch, tmp_path):
    events = []
    install_owned_browser(monkeypatch, events, cleanup_error=True, screenshot_error=True)

    def fail(_page, diagnostic, _output):
        diagnostic.mark('demo_to_real')
        diagnostic.partial_checks['mobile_overflow'] = False
        raise AssertionError('150 expected, 0 received')

    monkeypatch.setattr(subject, 'run_checks', fail)
    output = tmp_path/'failed-run'
    with pytest.raises(AssertionError, match='150 expected'):
        subject.main(output)
    report = json.loads((output/'weibo-year-browser-report.json').read_text(encoding='utf-8'))
    failure = json.loads((output/'weibo-year-failure.json').read_text(encoding='utf-8'))
    assert report['success'] is False and report['stage'] == 'demo_to_real'
    assert report['cleanup_errors'][0]['resource'] == 'context'
    assert failure['visible_dom']['annual_selector_count'] == 0
    assert failure['partial_checks']['mobile_overflow'] is False
    assert failure['diagnostic_errors'][0]['operation'] == 'screenshot'
    assert events == ['visible_dom', 'screenshot', 'context_close', 'browser_close', 'playwright_exit']


def test_success_path_still_fails_for_near_deadline_abort(monkeypatch, tmp_path):
    events = []
    install_owned_browser(monkeypatch, events)

    def checks(_page, diagnostic, _output):
        request = Request(failure='net::ERR_ABORTED')
        diagnostic.start(request)
        entry, _ = diagnostic.tracked[request]
        diagnostic.tracked[request] = (entry, diagnostic.clock()-20)
        diagnostic.end(request, True)
        return {'checks': ['offline-stub']}

    monkeypatch.setattr(subject, 'run_checks', checks)
    output = tmp_path/'aborted-run'
    with pytest.raises(AssertionError):
        subject.main(output)
    report = json.loads((output/'weibo-year-browser-report.json').read_text(encoding='utf-8'))
    assert report['success'] is False and len(report['near_deadline_aborts']) == 1
    assert events.index('screenshot') < events.index('context_close')


def test_cleanup_failure_cannot_become_a_passing_report(monkeypatch, tmp_path):
    events = []
    install_owned_browser(monkeypatch, events, cleanup_error=True)
    monkeypatch.setattr(subject, 'run_checks', lambda *_: {'checks': ['offline-stub']})
    output = tmp_path/'cleanup-failure'
    with pytest.raises(RuntimeError, match='cleanup failed'):
        subject.main(output)
    report = json.loads((output/'weibo-year-browser-report.json').read_text(encoding='utf-8'))
    assert report['success'] is False and 'browser_close' in events


def test_success_report_and_explicit_output_collision(monkeypatch, tmp_path):
    events = []
    install_owned_browser(monkeypatch, events)
    monkeypatch.setattr(subject, 'run_checks', lambda *_: {'checks': ['offline-stub']})
    output = tmp_path/'success'
    subject.main(output)
    report_path = output/'weibo-year-browser-report.json'
    original = report_path.read_bytes()
    assert json.loads(original)['success'] is True
    with pytest.raises(FileExistsError):
        subject.main(output)
    assert report_path.read_bytes() == original
