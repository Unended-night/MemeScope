"""Offline temporary-file tests; no production reads, network, or database use."""
import hashlib
import json
import sqlite3
from pathlib import Path
import socket

import pytest

from scripts import plan_tieba_preview_backfill as backfill
from scripts import tieba_campaign_state as progress


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(case):
    case['state'].write_text(json.dumps({'plan': case['plan'], 'runtime': {'status': 'stopped_requires_manual'}}), encoding='utf-8')


def acknowledge(plan, task, ref, outcome):
    plan = progress.state_transition(plan, {'type': 'receipt_saved', 'task_id': task['task_id'],
                                          'durable': True, 'receipt': ref, 'outcome': outcome})
    return progress.state_transition(plan, {'type': 'receipt_imported', 'task_id': task['task_id'],
        'receipt_sha256': ref['sha256'], 'expected_receipt_count': 1,
        'report': {'mode': 'apply', 'window': progress.WINDOW, 'timezone': progress.TIMEZONE,
                   'catalog_count': 150, 'receipt_count': 1}})


def detail_receipt(task, scope=None):
    outcome = {'fingerprint': sha(str(task['page']).encode()), 'parsed_count': 2,
               'has_more': True, 'thread_ids': [], 'truncated': False, 'empty_confirmed': False}
    receipt = {'schema': 'memescope.tieba.receipt.v1', 'platform': 'tieba',
               'batch': backfill.CAMPAIGN, 'query': task['keyword'], 'page_outcome': outcome,
               'provenance': {'request_kind': 'api_detail', 'route': '/c/f/pb/page_pc', 'page': task['page']},
               'pagination': {'current_page': task['page'], 'total_page': 9},
               'records': [{'kind': 'post', 'source_id': task['thread_id'], 'thread_id': task['thread_id']},
                           {'kind': 'comment', 'source_id': str(40000 + task['page']), 'thread_id': task['thread_id']}]}
    if scope is not None:
        receipt['collection_scope'] = scope
    return receipt


@pytest.fixture(autouse=True)
def forbid_network_and_database(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('No network or database use during offline planning')
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(sqlite3, 'connect', forbidden)


@pytest.fixture
def case(tmp_path):
    folder = tmp_path / 'campaign'
    folder.mkdir()
    (folder / 'receipts').mkdir()
    catalog = [{'id': f'm{i:03d}', 'name': f'meme{i}', 'aliases': ['alpha']} for i in range(1, 151)]
    raw = json.dumps(catalog).encode()
    catalog_path = tmp_path / 'catalog.json'
    catalog_path.write_bytes(raw)
    plan = progress.initial_state(catalog, progress._original_plan(catalog), catalog_sha256=sha(raw))
    plan, task = progress.next_task(plan)
    plan = acknowledge(plan, task, {'path': 'receipts/search-file-not-opened.json', 'sha256': 'a' * 64},
                       {'fingerprint': 'b' * 64, 'parsed_count': 1, 'has_more': False, 'thread_ids': ['123']})
    keys = []
    for scope in (None, {'embedded_previews_checked': True, 'nested_replies_complete': False}):
        plan, task = progress.next_task(plan)
        assert task['kind'] == 'detail'
        receipt = detail_receipt(task, scope)
        relative = 'receipts/' + task['task_id'] + '.json'
        payload = json.dumps(receipt).encode()
        (folder / relative).write_bytes(payload)
        plan = acknowledge(plan, task, {'path': relative, 'sha256': sha(payload)}, receipt['page_outcome'])
        keys.append(task['task_id'])
    data = {'folder': folder, 'catalog': catalog_path, 'plan': plan, 'keys': keys, 'state': folder / 'state.json'}
    save(data)
    return data


def build(case):
    return backfill.build_backfill_plan(case['folder'], case['catalog'])


def rewrite_receipt(case, key, mutate):
    item = case['plan']['receipts'][key]
    path = case['folder'] / item['receipt']['path']
    receipt = json.loads(path.read_bytes())
    mutate(receipt)
    raw = json.dumps(receipt).encode()
    path.write_bytes(raw)
    digest = sha(raw)
    item['receipt']['sha256'] = digest
    for page in case['plan']['threads'][item['task']['thread_id']]['read_pages']:
        if page['task_id'] == key:
            page['receipt_sha256'] = digest
    save(case)


def test_old_page_registered_new_marker_skipped_and_all_sources_unchanged(case):
    files = {path: path.read_bytes() for path in case['folder'].rglob('*') if path.is_file()}
    result = build(case)
    assert result['checked_pages'] == 2 and result['pending_pages'] == 1
    assert result['already_checked_pages'] == 1 and result['unacknowledged_details'] == 0
    assert result['source_checkpoint_sha'] == sha(case['state'].read_bytes())
    assert result['frozen'] == case['plan']['frozen'] and result['catalog_count'] == 150
    task = result['tasks'][0]
    original = case['plan']['receipts'][case['keys'][0]]
    assert {key: task[key] for key in backfill.TASK_FIELDS} == {key: original['task'][key] for key in backfill.TASK_FIELDS}
    assert len(task['meme_ids']) == 150
    assert task['original_receipt'] == original['receipt']
    assert result['network_requests'] == result['records_imported'] == 0
    assert result['plan_only'] is True and result['execution_authorized'] is False
    assert result['nested_replies_complete'] is result['window_complete'] is result['backfill_complete'] is False
    assert {path: path.read_bytes() for path in case['folder'].rglob('*') if path.is_file()} == files


@pytest.mark.parametrize('marker', [False, 1, 'true', None])
def test_only_literal_boolean_true_skips_embedded_preview_registration(case, marker):
    rewrite_receipt(case, case['keys'][1], lambda receipt: receipt.update(collection_scope={'embedded_previews_checked': marker}))
    assert build(case)['pending_pages'] == 2


def test_changed_receipt_sha_rejected_before_any_plan_is_returned(case):
    path = case['folder'] / case['plan']['receipts'][case['keys'][0]]['receipt']['path']
    path.write_bytes(path.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='sha_mismatch'):
        build(case)


@pytest.mark.parametrize('path', ['../outside.json', 'receipts/../../outside.json', 'state.json'])
def test_acknowledged_receipt_paths_cannot_escape_receipts(case, path):
    case['plan']['receipts'][case['keys'][0]]['receipt']['path'] = path
    save(case)
    with pytest.raises(ValueError, match='outside_campaign_receipts'):
        build(case)


@pytest.mark.parametrize('field,value', [('batch', 'wrong-batch'), ('query', 'wrong-keyword'), ('platform', 'wb')])
def test_receipt_batch_query_platform_must_match_even_with_recomputed_sha(case, field, value):
    rewrite_receipt(case, case['keys'][1], lambda receipt: receipt.update({field: value}))
    with pytest.raises(ValueError, match='identity_mismatch'):
        build(case)


@pytest.mark.parametrize('field,value', [('page', 2), ('page', True), ('request_kind', 'api_search'), ('route', '/wrong')])
def test_receipt_provenance_identity_must_match_task(case, field, value):
    rewrite_receipt(case, case['keys'][0], lambda receipt: receipt['provenance'].update({field: value}))
    with pytest.raises(ValueError, match='identity_mismatch'):
        build(case)


def test_receipt_reported_actual_page_cannot_conflict_with_task(case):
    rewrite_receipt(case, case['keys'][0], lambda receipt: receipt['pagination'].update(current_page='2'))
    with pytest.raises(ValueError, match='actual_page_mismatch'):
        build(case)


@pytest.mark.parametrize('index', [0, 1])
def test_every_record_must_belong_to_the_requested_thread(case, index):
    rewrite_receipt(case, case['keys'][0], lambda receipt: receipt['records'][index].update(thread_id='999'))
    with pytest.raises(ValueError, match='thread_identity_mismatch'):
        build(case)


@pytest.mark.parametrize('field,value', [('keyword', 'other'), ('query_id', 'q0999'), ('meme_ids', ['m001']),
                                        ('thread_id', '999'), ('page', True), ('task_id', 'different')])
def test_detail_task_identity_cannot_escape_frozen_mapping(case, field, value):
    case['plan']['receipts'][case['keys'][0]]['task'][field] = value
    save(case)
    with pytest.raises(ValueError, match='mismatch|invalid'):
        build(case)


@pytest.mark.parametrize('patch', ['mode', 'missing_read_page', 'page_sha'])
def test_imported_label_requires_actual_acknowledgement_and_page_binding(case, patch):
    if patch == 'mode':
        case['plan']['receipts'][case['keys'][0]]['import_report']['mode'] = 'dry-run'
    elif patch == 'missing_read_page':
        case['plan']['threads']['123']['read_pages'].pop(0)
    else:
        case['plan']['threads']['123']['read_pages'][0]['receipt_sha256'] = 'f' * 64
    save(case)
    with pytest.raises(ValueError, match='acknowledg'):
        build(case)


@pytest.mark.parametrize('saved', [False, True])
def test_unacknowledged_details_are_counted_once_never_opened_or_registered(case, saved, monkeypatch):
    plan, task = progress.next_task(case['plan'])
    if saved:
        plan = progress.state_transition(plan, {'type': 'receipt_saved', 'task_id': task['task_id'], 'durable': True,
               'receipt': {'path': 'receipts/unacknowledged-missing.json', 'sha256': 'c' * 64},
               'outcome': detail_receipt(task)['page_outcome']})
    case['plan'] = plan
    save(case)
    original = Path.read_bytes
    def read_only_acknowledged(path):
        if path.name == 'unacknowledged-missing.json':
            raise AssertionError('Unacknowledged files must not be read')
        return original(path)
    monkeypatch.setattr(Path, 'read_bytes', read_only_acknowledged)
    result = build(case)
    assert result['checked_pages'] == 2 and result['pending_pages'] == 1
    assert result['unacknowledged_details'] == 1
    assert result['unacknowledged_detail_tasks'][0]['task_id'] == task['task_id']
    assert all(row['task_id'] != task['task_id'] for row in result['tasks'])


@pytest.mark.parametrize('change', ['catalog_bytes', 'catalog_count', 'window', 'query_plan'])
def test_original_catalog_window_and_query_plan_are_frozen(case, change):
    if change == 'catalog_bytes':
        case['catalog'].write_bytes(case['catalog'].read_bytes() + b'\n')
    elif change == 'catalog_count':
        catalog = json.loads(case['catalog'].read_bytes())[:-1]
        case['catalog'].write_text(json.dumps(catalog), encoding='utf-8')
    elif change == 'window':
        case['plan']['frozen']['window'][0] = '2025-11-01'
        save(case)
    else:
        case['plan']['queries']['q0001']['meme_ids'].pop()
        save(case)
    with pytest.raises(ValueError, match='frozen|150|mapping_changed'):
        build(case)


def test_cli_only_prints_by_default_and_requires_new_output_with_existing_parent(case, capsys):
    args = ['--folder', str(case['folder']), '--catalog', str(case['catalog'])]
    before = {path: path.read_bytes() for path in case['folder'].rglob('*') if path.is_file()}
    assert backfill.main(args) == 0
    assert json.loads(capsys.readouterr().out)['pending_pages'] == 1
    assert {path: path.read_bytes() for path in case['folder'].rglob('*') if path.is_file()} == before
    output = case['folder'] / 'independent-plan.json'
    assert backfill.main(args + ['--out', str(output)]) == 0
    capsys.readouterr()
    payload = output.read_bytes()
    assert backfill.main(args + ['--out', str(output)]) == 2
    capsys.readouterr()
    assert output.read_bytes() == payload
    missing = case['folder'] / 'missing-parent'
    assert backfill.main(args + ['--out', str(missing / 'plan.json')]) == 2
    capsys.readouterr()
    assert not missing.exists()
