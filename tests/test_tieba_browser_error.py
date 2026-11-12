"""Fixed browser-error evidence; synthetic requests and isolated runner only."""
import asyncio
import importlib.util
import json
from pathlib import Path

import pytest
from playwright.async_api import Error, TimeoutError
from scripts import run_tieba_campaign as runner

SPEC = importlib.util.spec_from_file_location('browser_error_support', Path(__file__).with_name('test_tieba_campaign_runner.py'))
support = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(support)
assert support.runner is runner
isolated = support.isolated


@pytest.mark.parametrize('message,expected', [
    ('Page.evaluate: TypeError: Failed to fetch', {'category': 'fetch_failed'}),
    ('Page.goto: net::ERR_NAME_NOT_RESOLVED at https://tieba.baidu.com/?tbs=SECRET', {'category': 'network_error', 'code': 'ERR_NAME_NOT_RESOLVED'}),
    ('Page.evaluate: net::ERR_CONNECTION_RESET', {'category': 'network_error', 'code': 'ERR_CONNECTION_RESET'}),
    ('Page.evaluate: net::ERR_PRIVATE_TOKEN', {'category': 'network_error_other'}),
    ('Page.evaluate: Execution context was destroyed, most likely because of a navigation', {'category': 'execution_context_destroyed'}),
    ('Page.evaluate: Target page, context or browser has been closed', {'category': 'target_closed'}),
    ('Page.evaluate: Target crashed', {'category': 'page_crashed'}),
    ('Page.evaluate: TimeoutError: signal timed out', {'category': 'timeout_marker_observed'}),
    ('Page.evaluate: secret content\nCall log: net::ERR_FAILED', {'category': 'unclassified_browser_error'}),
    ('Page.goto: https://tieba.baidu.com/?tbs=SECRET&net::ERR_FAILED', {'category': 'unclassified_browser_error'}),
    ('Page.goto: https://tieba.baidu.com/?x=Failed to fetch', {'category': 'unclassified_browser_error'}),
    ('Page.evaluate: COOKIE=SECRET', {'category': 'unclassified_browser_error'}),
    ('', {'category': 'unclassified_browser_error'}),
])
def test_fixed_classification_never_serializes_secret(message, expected):
    result = runner.browser_error_diagnostic(Error(message))
    assert result == expected
    assert 'SECRET' not in json.dumps(result)
    assert 'PRIVATE_TOKEN' not in json.dumps(result)


def test_actual_playwright_timeout_type_is_browser_operation_timeout():
    assert runner.browser_error_diagnostic(TimeoutError('Page.goto: Timeout 45000ms exceeded.')) == {'category': 'browser_timeout'}


@pytest.mark.parametrize('error', [runner.Stop('platform_api_error', platform=True), PermissionError('net::ERR_FAILED'), ValueError('Failed to fetch'), KeyboardInterrupt()])
def test_non_playwright_errors_remain_unclassified(error):
    assert runner.browser_error_diagnostic(error) is None


def test_transport_failure_bound_to_attempt_without_fake_response_or_retry(tmp_path):
    class Page:
        url = runner.ORIGIN
        calls = 0
        async def evaluate(self, *args, **kwargs):
            self.calls += 1
            raise Error('Page.evaluate: TypeError: Failed to fetch\nCOOKIE=SECRET')
    page = Page()
    runtime = {'api_requests': 0}
    checkpoints = []
    path = tmp_path / 'audit.jsonl'
    with path.open('w', encoding='utf-8') as audit:
        transport = runner.Transport(page, runtime, audit, lambda: checkpoints.append(runtime['api_requests']), interval=3, max_requests=8)
        with pytest.raises(Error):
            asyncio.run(transport.request('/c/f/pb/page_pc', 'POST', {'tbs': 'SECRET'}))
    event = json.loads(path.read_text())
    assert event['route'] == '/c/f/pb/page_pc' and event['method'] == 'POST'
    assert event['attempt'] == 1 and event['error_type'] == 'Error'
    assert event['browser_error'] == {'category': 'fetch_failed'}
    assert 'http_status' not in event and 'body_sha256' not in event
    assert 'SECRET' not in path.read_text()
    assert page.calls == 1 and checkpoints == [1] and runtime['api_requests'] == 1


def test_runner_persists_diagnostic_but_does_not_widen_recovery(isolated, monkeypatch):
    page, _ = support.browser(monkeypatch, [])
    async def fail(*args, **kwargs):
        raise Error('Page.evaluate: Execution context was destroyed\nSECRET')
    monkeypatch.setattr(page, 'evaluate', fail)
    assert asyncio.run(runner.run(isolated)) == 2
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    runtime = state['runtime']
    assert runtime['status'] == 'paused_local_error' and runtime['error_type'] == 'Error'
    assert runtime['browser_error'] == {'category': 'execution_context_destroyed'}
    assert runtime['runs'][-1]['browser_error'] == runtime['browser_error']
    assert not runtime['platform_stop'] and not state['plan']['receipts']
    assert 'SECRET' not in json.dumps(state)
    # The genuine old diagnostic remains in its finished run, not current state.
    old_run = dict(runtime['runs'][-1])
    support.browser(monkeypatch, support.PAYLOADS.copy())
    isolated.max_api_requests = 1
    assert asyncio.run(runner.run(isolated)) == 0
    after = json.loads((runner.FOLDER / 'state.json').read_bytes())
    assert 'browser_error' not in after['runtime']
    assert after['runtime']['runs'][-2] == old_run
