"""Empty preview responses remain auditable gaps; all I/O is synthetic tmp_path."""
import asyncio
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sqlite3

import pytest
from scripts import run_tieba_campaign as runner

SPEC = importlib.util.spec_from_file_location('empty_preview_legacy', Path(__file__).with_name('test_tieba_campaign_runner.py'))
legacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(legacy)
isolated = legacy.isolated


def checkpoint():
    return json.loads((runner.FOLDER / 'state.json').read_bytes())


def seed_preview_pages(args, monkeypatch):
    payloads = deepcopy(legacy.PAYLOADS)
    payloads[2]['page']['total_page'] = 2
    second = deepcopy(payloads[2])
    second['page']['current_page'] = 2
    second['post_list'][1]['id'] = 127
    payloads.append(second)
    atomic = runner.atomic_json

    def unchecked_receipt(path, value):
        if Path(path).parent.name == 'receipts' and value.get('provenance', {}).get('request_kind') == 'api_detail':
            value = deepcopy(value)
            value.pop('collection_scope')
        atomic(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(runner, 'atomic_json', unchecked_receipt)
        page, _ = legacy.browser(patch, payloads)
        assert asyncio.run(runner.run(args)) == 0
        assert page.requests == 4
    runner.register_campaign_preview_backfill(runner.FOLDER, runner.ROOT / 'data/catalog.json')
    return second


def database_rows(args):
    with sqlite3.connect(args.db) as con:
        return {table: con.execute('SELECT * FROM ' + table + ' ORDER BY 1').fetchall()
                for table in ('records', 'hits', 'existing_state')}


def empty_payload(page=1):
    return {'error_code': 0, 'thread': {'id': 123},
            'page': {'current_page': page, 'total_page': 2, 'has_more': int(page < 2)}}


@pytest.mark.parametrize('skip', [False, True])
def test_empty_preview_keeps_gap_and_never_acknowledges_it(isolated, monkeypatch, skip):
    second = seed_preview_pages(isolated, monkeypatch)
    before = checkpoint()
    old_rows = database_rows(isolated)
    old_files = {path: path.read_bytes() for parent in ('receipts', 'events')
                 for path in (runner.FOLDER / parent).glob('*.json')}
    isolated.skip_failed_pages = skip
    page, _ = legacy.browser(monkeypatch, [deepcopy(legacy.PAYLOADS[1]), empty_payload(), second])
    assert asyncio.run(runner.run(isolated)) == 0
    after = checkpoint()
    assert after['runtime']['platform_stop'] is None
    assert not after['plan']['window_complete']
    for ident, saved in before['plan']['receipts'].items():
        assert after['plan']['receipts'][ident] == saved
    assert all(path.read_bytes() == value for path, value in old_files.items())
    assert database_rows(isolated) == old_rows
    failures = list((runner.FOLDER / 'failures').glob('*.json'))
    failed = after['plan']['previews']['123:1']
    assert failed['read_pages'] == [] and not failed['visible_end']
    if skip:
        assert page.requests == 3 and len(failures) == 1
        proof = json.loads(failures[0].read_bytes())
        assert proof['reason'] == 'page_data_error:preview_primary_evidence_missing'
        assert proof['http_status'] == 200 and proof['api_error_code'] is None
        assert failed['status'] == 'error' and failed['next_page'] == 1
        assert after['plan']['previews']['123:2']['status'] == 'done'
        assert len(after['plan']['receipts']) == len(before['plan']['receipts']) + 1
        assert all(saved['status'] == 'imported' for saved in after['plan']['receipts'].values())
        task_id = proof['task']['task_id']
        assert task_id not in after['plan']['receipts']
        assert not (runner.FOLDER / 'receipts' / (task_id + '.json')).exists()
        assert not (runner.FOLDER / 'events' / (task_id + '.json')).exists()
    else:
        assert page.requests == 2 and not failures
        assert after['runtime']['reason'] == 'preview_primary_evidence_missing'
        assert after['plan']['in_flight']['preview_key'] == '123:1'
        assert after['plan']['receipts'] == before['plan']['receipts']


def test_empty_preview_proof_replays_after_crash_without_refetch(isolated, monkeypatch):
    second = seed_preview_pages(isolated, monkeypatch)
    isolated.skip_failed_pages = True
    original = runner.progress.state_transition

    def crash_after_durable_proof(plan, event):
        if event['type'] == 'task_failed':
            raise KeyboardInterrupt()
        return original(plan, event)

    with monkeypatch.context() as patch:
        patch.setattr(runner.progress, 'state_transition', crash_after_durable_proof)
        page, _ = legacy.browser(patch, [deepcopy(legacy.PAYLOADS[1]), empty_payload()])
        assert asyncio.run(runner.run(isolated)) == 0
        assert checkpoint()['runtime']['status'] == 'paused_interrupted'
        assert page.requests == 2
    before = checkpoint()
    proof = next((runner.FOLDER / 'failures').glob('*.json'))
    proof_bytes = proof.read_bytes()
    assert before['plan']['in_flight']['preview_key'] == '123:1'
    isolated.skip_failed_pages = False
    page, _ = legacy.browser(monkeypatch, [deepcopy(legacy.PAYLOADS[1]), second])
    assert asyncio.run(runner.run(isolated)) == 0
    assert page.requests == 2 and proof.read_bytes() == proof_bytes
    after = checkpoint()
    assert after['plan']['previews']['123:1']['status'] == 'error'
    assert after['plan']['previews']['123:2']['status'] == 'done'
    assert not after['plan']['window_complete']


@pytest.mark.parametrize('kind', ['detail', 'search'])
def test_preview_empty_reason_cannot_be_replayed_for_other_task_kinds(kind):
    task = {'task_id': 'a' * 16 + '-0000000001', 'kind': kind, 'query_id': 'q0001',
            'keyword': '人机', 'page': 2, 'thread_id': '123' if kind == 'detail' else None}
    proof = {'task': runner.failure_task(task), 'route': '/c/f/pb/page_pc' if kind == 'detail' else '/mo/q/search/multsearch',
             'http_status': 200, 'api_error_code': None, 'reason': 'page_data_error:preview_primary_evidence_missing',
             'response_sha256': 'a' * 64}
    with pytest.raises(ValueError, match='failure_proof_reason_mismatch'):
        runner.validate_failure_proof(proof, task)


@pytest.mark.parametrize('page', [1, 2])
def test_parser_rejects_empty_primary_before_receipt_validation(page):
    class Transport:
        tbs = 'synthetic'
        async def detail(self, *args):
            return empty_payload(page)
    task = {'kind': 'preview', 'thread_id': '123', 'page': page}
    with pytest.raises(runner.Stop, match='preview_primary_evidence_missing') as error:
        asyncio.run(runner.fetch_page(Transport(), task))
    assert error.value.page_parse_failure and not error.value.platform


def test_empty_preview_outcome_guard_is_not_relaxed():
    raw = {'fingerprint': 'a' * 64, 'parsed_count': 0, 'has_more': False,
           'thread_ids': [], 'embedded_previews_checked': True, 'preview_count': 0}
    with pytest.raises(ValueError, match='preview_requires_checked_previews_and_nonempty_primary_evidence'):
        runner.progress._outcome(raw, {'kind': 'preview'})
