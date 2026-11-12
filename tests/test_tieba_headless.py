"""Normal collection is windowless; operator verification stays a separate tool."""
import asyncio
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest
from scripts import run_tieba_campaign as runner

SPEC = importlib.util.spec_from_file_location('headless_support', Path(__file__).with_name('test_tieba_campaign_runner.py'))
support = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(support)
assert support.runner is runner
isolated = support.isolated


@pytest.mark.parametrize('verification', [False, True])
def test_default_headless_preserves_profile_and_challenge_gate(isolated, monkeypatch, verification):
    page, context = support.browser(monkeypatch, deepcopy(support.PAYLOADS))
    calls = []
    original = context.launch_persistent_context
    async def launch(profile, **kwargs):
        calls.append((profile, kwargs))
        return await original(profile, **kwargs)
    monkeypatch.setattr(context, 'launch_persistent_context', launch)
    if verification:
        async def body(**kwargs):
            return '请完成安全验证'
        monkeypatch.setattr(page, 'inner_text', body)
    assert asyncio.run(runner.run(isolated)) == (2 if verification else 0)
    assert calls == [(str(runner.PROFILE), {'channel': 'chrome', 'headless': True})]
    state = json.loads((runner.FOLDER / 'state.json').read_bytes())
    assert state['runtime']['runs'][-1]['headless'] is True
    assert context.closed
    if verification:
        assert state['runtime']['status'] == 'stopped_requires_manual'
        assert state['runtime']['platform_stop'] and page.requests == 0
        assert not state['plan']['receipts']
    else:
        assert not state['runtime']['platform_stop'] and page.requests == 3
        assert any(item['status'] == 'imported' for item in state['plan']['receipts'].values())
