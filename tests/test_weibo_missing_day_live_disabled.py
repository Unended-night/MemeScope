"""Offline-only regression for the unconditionally disabled live pilot."""
import asyncio
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import probe_weibo_missing_days as pilot

ERROR = 'live_pilot_disabled_pending_redirect_safe_adapter'
ROOT = Path(__file__).resolve().parents[1]


def forbidden(*args, **kwargs):
    raise AssertionError('live-disabled gate allowed an operation')


def test_default_execute_rejects_before_plan_state_or_browser(tmp_path, monkeypatch):
    for name in ('load_plan', 'main_guard', 'save_state', 'existing_browser_page', 'report'):
        monkeypatch.setattr(pilot, name, forbidden)
    target = tmp_path / 'nonexistent-root'
    with pytest.raises(pilot.SafetyError, match=ERROR):
        asyncio.run(pilot.execute(target, 'mdp-disabled', '0' * 64))
    assert not target.exists()


def test_cli_rejects_before_paths_or_lock(monkeypatch):
    monkeypatch.setattr(pilot, 'run_folder', forbidden)
    monkeypatch.setattr(pilot, 'campaign_lock', forbidden)
    with pytest.raises(pilot.SafetyError, match=ERROR):
        pilot.main(['execute', '--run-id', 'mdp-disabled', '--plan-sha256', '0' * 64])


def test_adapter_rejects_before_playwright_import(monkeypatch):
    import builtins
    original = builtins.__import__

    def checked_import(name, *args, **kwargs):
        if name in ('playwright.async_api', 'scripts.weibo_year_browser'):
            forbidden()
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', checked_import)

    async def visit():
        async with pilot.existing_browser_page():
            forbidden()

    with pytest.raises(pilot.SafetyError, match=ERROR):
        asyncio.run(visit())


def test_environment_has_no_enable_override(monkeypatch):
    for name in ('LIVE_PILOT_ENABLED', 'ALLOW_UNSAFE_PILOT', 'LIVE_EXECUTION_APPROVED'):
        monkeypatch.setenv(name, '1')
    with pytest.raises(pilot.SafetyError, match=ERROR):
        pilot.require_reviewed_live_adapter()


OPTIMIZED_CHILD = r'''
import asyncio, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from scripts import probe_weibo_missing_days as pilot

def forbidden(*args, **kwargs):
    raise RuntimeError('operation reached after disabled gate')
for name in ('load_plan', 'main_guard', 'save_state', 'report', 'run_folder', 'campaign_lock'):
    setattr(pilot, name, forbidden)

async def visit():
    async with pilot.existing_browser_page():
        forbidden()

calls = [
    lambda: pilot.main(['execute', '--run-id', 'mdp-disabled', '--plan-sha256', '0'*64]),
    lambda: asyncio.run(pilot.execute(Path(sys.argv[2])/'absent', 'mdp-disabled', '0'*64)),
    lambda: asyncio.run(visit()),
]
for call in calls:
    try:
        call()
    except pilot.SafetyError as error:
        if str(error) != 'live_pilot_disabled_pending_redirect_safe_adapter':
            raise RuntimeError('unexpected gate error') from error
    else:
        raise RuntimeError('gate disappeared under optimization')
if (Path(sys.argv[2])/'absent').exists():
    raise RuntimeError('unexpected directory mutation')
print('all three live entries reject under -O before plan, lock or browser')
'''


def test_all_live_entries_remain_disabled_under_optimization(tmp_path):
    log = tmp_path / 'optimized-gate.log'
    with log.open('xb') as output:
        result = subprocess.run(
            [sys.executable, '-B', '-O', '-c', OPTIMIZED_CHILD, str(ROOT), str(tmp_path)],
            cwd=tmp_path, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
            timeout=30, check=False,
        )
    assert result.returncode == 0, log.read_text(encoding='utf-8')
