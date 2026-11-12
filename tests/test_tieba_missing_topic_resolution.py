"""Incident reconciliation tests on copied evidence in tmp_path, never live state."""
import importlib.util
import json
from pathlib import Path
import shutil

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'artifacts/tieba-year/repair-api28-20261106'


@pytest.fixture
def resolution(tmp_path, monkeypatch):
    if not SOURCE.exists():
        pytest.skip('私有历史事故夹具未随仓库分发；需要完整本地repair-api28-20261106材料。')
    spec = importlib.util.spec_from_file_location('missing_topic_resolution_test', SOURCE / 'resolve_source_stop.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = tmp_path / 'artifacts/tieba-year/repair-api28-20261106'
    out.mkdir(parents=True)
    folder = tmp_path / 'data/tieba_year/campaign-20251026-20261025'
    folder.mkdir(parents=True)
    for name in ('state.before.json', 'diagnostic.json'):
        shutil.copyfile(SOURCE / name, out / name)
    shutil.copyfile(SOURCE / 'state.before.json', folder / 'state.json')
    shutil.copyfile(SOURCE / 'responses.before.jsonl', folder / 'responses.jsonl')
    shutil.copyfile(SOURCE / 'platform-stop.before.json', folder / 'platform-stop-20261105T224715-01775350.json')
    shutil.copyfile(SOURCE / 'catalog.before.json', tmp_path / 'data/catalog.json')
    monkeypatch.setattr(module, 'OUT', out)
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    monkeypatch.setattr(module.runner, 'FOLDER', folder)
    return module


def state(module):
    return json.loads((module.runner.FOLDER / 'state.json').read_bytes())


def test_prepare_does_not_change_checkpoint_or_make_ack(resolution):
    module = resolution
    before = (module.runner.FOLDER / 'state.json').read_bytes()
    module.main()
    assert (module.runner.FOLDER / 'state.json').read_bytes() == before
    assert state(module)['runtime']['platform_stop']
    assert not module.runner.failure_path(module.runner.FOLDER, state(module)['plan']['in_flight']).exists()
    journal = json.loads((module.OUT / 'resolution.prepared.json').read_bytes())
    assert journal['resolution']['original_response_sha256'] != journal['failure_proof']['response_sha256']
    assert journal['network_requests'] == journal['database_connections'] == 0


def test_apply_is_idempotent_and_preserves_history(resolution):
    module = resolution
    before = state(module)
    original_stop = (module.runner.FOLDER / ('platform-stop-' + module.RUN + '.json')).read_bytes()
    module.main(apply=True)
    after = state(module)
    assert after['runtime']['platform_stop'] is None
    assert after['runtime']['runs'] == before['runtime']['runs']
    assert after['plan']['receipts'] == before['plan']['receipts']
    assert after['plan']['task_sequence'] == before['plan']['task_sequence']
    assert after['plan']['source_blocks']['3553901119'] == 'source_deleted'
    assert after['plan']['threads']['3553901119']['status'] == 'error'
    assert not after['plan']['threads']['3553901119']['visible_end']
    assert not after['plan']['window_complete'] and after['plan']['in_flight'] is None
    assert after['runtime']['manual_source_deferrals'] == before['runtime']['manual_source_deferrals']
    assert (module.runner.FOLDER / ('platform-stop-' + module.RUN + '.json')).read_bytes() == original_stop
    after_bytes = (module.runner.FOLDER / 'state.json').read_bytes()
    proof = module.runner.failure_path(module.runner.FOLDER, before['plan']['in_flight'])
    proof_bytes = proof.read_bytes()
    module.main(apply=True)
    assert (module.runner.FOLDER / 'state.json').read_bytes() == after_bytes
    assert proof.read_bytes() == proof_bytes


@pytest.mark.parametrize('failure', ['checkpoint', 'diagnostic', 'response', 'receipt', 'event', 'conflicting_proof'])
def test_changed_or_saved_evidence_cannot_clear_gate(resolution, failure):
    module = resolution
    module.main()
    folder = module.runner.FOLDER
    if failure == 'checkpoint':
        payload = state(module)
        payload['runtime']['updated_at'] = 'changed'
        (folder / 'state.json').write_text(json.dumps(payload), encoding='utf-8')
    elif failure == 'diagnostic':
        (module.OUT / 'diagnostic.json').write_text('{}', encoding='utf-8')
    elif failure == 'response':
        with (folder / 'responses.jsonl').open('a', encoding='utf-8') as handle:
            handle.write('{}\n')
    else:
        directory = {'receipt': 'receipts', 'event': 'events', 'conflicting_proof': 'failures'}[failure]
        (folder / directory).mkdir()
        (folder / directory / (module.TASK + '.json')).write_text('{}', encoding='utf-8')
    before = (folder / 'state.json').read_bytes()
    with pytest.raises((AssertionError, ValueError, KeyError)):
        module.main(apply=True)
    assert (folder / 'state.json').read_bytes() == before
    assert state(module)['runtime']['platform_stop']


@pytest.mark.parametrize('after_checkpoint', [False, True])
def test_checkpoint_boundary_crash_replays_without_new_ack(resolution, monkeypatch, after_checkpoint):
    module = resolution
    original = module.runner.atomic_json
    before = state(module)
    def crash(path, value):
        if after_checkpoint:
            original(path, value)
        raise RuntimeError('synthetic crash')
    with monkeypatch.context() as patch:
        patch.setattr(module.runner, 'atomic_json', crash)
        with pytest.raises(RuntimeError, match='synthetic crash'):
            module.main(apply=True)
    assert module.runner.failure_path(module.runner.FOLDER, before['plan']['in_flight']).is_file()
    assert bool(state(module)['runtime']['platform_stop']) is not after_checkpoint
    module.main(apply=True)
    assert state(module)['runtime']['platform_stop'] is None
    assert state(module)['plan']['receipts'] == before['plan']['receipts']
    assert len(state(module)['runtime']['source_stop_resolutions']) == 1
