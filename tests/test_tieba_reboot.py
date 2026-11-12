"""Explicit post-reboot recovery stays gated and preserves old ACKs; offline only."""
import asyncio
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sqlite3

import pytest
from scripts import run_tieba_campaign as runner
from scripts import supervise_tieba_campaign as supervisor

SPEC = importlib.util.spec_from_file_location('reboot_legacy_fixture', Path(__file__).with_name('test_tieba_campaign_runner.py'))
legacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(legacy)
isolated = legacy.isolated


def stale_checkpoint(args, monkeypatch):
    args.max_api_requests = 1
    legacy.browser(monkeypatch, deepcopy(legacy.PAYLOADS))
    assert asyncio.run(runner.run(args)) == 0
    path = runner.FOLDER / 'state.json'
    data = json.loads(path.read_bytes())
    data['runtime']['status'] = 'running'
    for key in ('reason', 'error_type'):
        data['runtime'].pop(key, None)
    for key in ('finished_at', 'status', 'reason', 'error_type'):
        data['runtime']['runs'][-1].pop(key, None)
    runner.atomic_json(path, data)
    return path, data


def test_explicit_reboot_resume_keeps_old_history_and_imports_original_reservation(isolated, monkeypatch):
    path, before = stale_checkpoint(isolated, monkeypatch)
    old_receipts = deepcopy(before['plan']['receipts'])
    old_task = deepcopy(before['plan']['in_flight'])
    old_run = deepcopy(before['runtime']['runs'][-1])
    isolated.max_api_requests = 0
    page, _ = legacy.browser(monkeypatch, deepcopy(legacy.PAYLOADS[1:]))
    assert asyncio.run(runner.run(isolated)) == 0
    after = json.loads(path.read_bytes())
    assert page.requests == 2
    assert all(after['plan']['receipts'][key] == item for key, item in old_receipts.items())
    assert after['plan']['receipts'][old_task['task_id']]['task'] == old_task
    assert after['plan']['receipts'][old_task['task_id']]['status'] == 'imported'
    assert all(after['runtime']['runs'][-2][key] == value for key, value in old_run.items())
    assert after['runtime']['runs'][-2]['status'] == 'interrupted_before_resume'
    assert 'finished_at' not in after['runtime']['runs'][-2]
    assert after['runtime']['platform_stop'] is None
    assert not after['plan']['window_complete']
    with sqlite3.connect(isolated.db) as con:
        assert con.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 2
        assert con.execute('SELECT payload FROM existing_state').fetchone() == ('unchanged',)


def test_reboot_resume_never_overrides_active_platform_gate(isolated, monkeypatch):
    path, data = stale_checkpoint(isolated, monkeypatch)
    data['runtime']['platform_stop'] = {'reason': 'captcha_or_verification_required'}
    runner.atomic_json(path, data)
    raw = path.read_bytes()
    page, _ = legacy.browser(monkeypatch, [])
    with pytest.raises(runner.Stop, match='manual_review_required_before_resume'):
        asyncio.run(runner.run(isolated))
    assert page.requests == 0
    assert path.read_bytes() == raw


def test_supervisor_still_refuses_stale_running_checkpoint(isolated, monkeypatch):
    _, data = stale_checkpoint(isolated, monkeypatch)
    (runner.ROOT / 'data/tieba_year').mkdir()
    actual_folder = runner.ROOT / 'data/tieba_year' / supervisor.CAMPAIGN
    actual_folder.mkdir()
    runner.atomic_json(actual_folder / 'state.json', data)
    def forbidden(*args, **kwargs):
        raise AssertionError('stale_supervisor_must_not_spawn')
    monkeypatch.setattr(supervisor.subprocess, 'Popen', forbidden)
    assert supervisor.supervise(supervisor.Paths(runner.ROOT)) == 2
    metadata = json.loads((actual_folder / 'supervisor/status.json').read_bytes())
    assert metadata['reason'] == 'existing_or_stale_unfinished_runner'
    assert metadata['launches'] == 0
