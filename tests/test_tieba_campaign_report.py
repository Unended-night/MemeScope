"""Report tests use only explicit temporary files/SQLite; no production or API."""
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from backend import store
from scripts import report_tieba_campaign as report
from scripts import tieba_campaign_state as progress


def metadata(day, kind='post', *, missing=False, observations=None, source=None):
    return json.dumps({'published_date_shanghai': day, 'published_precision': 'day',
                       'time_missing': missing, 'time_original': day,
                       'time_source': source or ('first_floor.time' if kind == 'post' else 'comment.time'),
                       'source_timezone': 'Asia/Shanghai', 'observations': observations or []})


@pytest.fixture(autouse=True)
def forbidden_global_store(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('report must not use global store helpers')
    for name in ('connect', 'init_db', 'import_records', 'load_catalog'):
        monkeypatch.setattr(store, name, forbidden)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    original_snapshot = report.audit.memory_snapshot
    def temporary_only(path):
        assert Path(path).resolve().is_relative_to(tmp_path.resolve())
        return original_snapshot(path)
    monkeypatch.setattr(report.audit, 'memory_snapshot', temporary_only)
    catalog = [{'id': f'm{i:03d}', 'name': f'name-{i}', 'aliases': ['alpha']} for i in range(1, 151)]
    catalog[0]['aliases'].append('beta')
    catalog[1]['name'] = catalog[0]['name']
    catalog_path = tmp_path / 'catalog.json'
    raw = json.dumps(catalog).encode()
    catalog_path.write_bytes(raw)
    plan = progress.initial_state(catalog, progress._original_plan(catalog),
                                  catalog_sha256=hashlib.sha256(raw).hexdigest())
    state_path = tmp_path / 'state.json'
    state_path.write_text(json.dumps({'plan': plan, 'runtime': {'status': 'running', 'updated_at': 'synthetic'}}), encoding='utf-8')
    database = tmp_path / 'fixture.sqlite3'
    con = sqlite3.connect(database)
    con.executescript('''
        CREATE TABLE records(id TEXT PRIMARY KEY,platform TEXT,data_mode TEXT,kind TEXT,published_at TEXT,metadata TEXT);
        CREATE TABLE hits(record_id TEXT,meme_id TEXT,term TEXT,start INTEGER,end INTEGER,PRIMARY KEY(record_id,meme_id,start,end));
        CREATE TABLE analysis_runs(id TEXT PRIMARY KEY,result TEXT);
        INSERT INTO analysis_runs VALUES ('old','do not change');
    ''')
    obs = lambda query: {'batch': report.CAMPAIGN, 'query': query}
    values = [
        ('start', 'post', '2025-10-26', {}),
        ('end', 'comment', '2026-10-25', {'observations': [obs('beta')]}),
        ('outside', 'post', '2026-10-26', {}),
        ('earlier', 'post', '2025-10-25', {}),
        ('unknown', 'post', '2026-03-01', {'missing': True}),
        ('parent-time', 'comment', '2026-03-01', {'source': 'first_floor.time'}),
        ('other-context', 'post', '2026-03-01', {'observations': [obs('alpha')]}),
    ]
    for ident, kind, day, options in values:
        if ident == 'start':
            options = {'observations': [obs('alpha'), obs('alpha'), {'batch': 'another-campaign', 'query': 'beta'}]}
        con.execute('INSERT INTO records VALUES (?,?,?,?,?,?)',
                    (ident, 'tieba', 'real', kind, None, metadata(day, kind, **options)))
        if ident != 'other-context':
            con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (ident, 'm001', 'BETA' if ident == 'end' else 'alpha', 0, 5))
    con.execute("INSERT INTO hits VALUES ('start','m001','alpha',6,11)")
    con.execute("INSERT INTO hits VALUES ('start','m002','alpha',0,5)")
    for ident, platform, mode in [('wb', 'wb', 'real'), ('demo', 'tieba', 'demo')]:
        con.execute('INSERT INTO records VALUES (?,?,?,?,?,?)',
                    (ident, platform, mode, 'post', None, metadata('2026-03-01')))
        con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (ident, 'm001', 'alpha', 0, 5))
    con.commit()
    con.close()
    return {'database': database, 'state_path': state_path, 'catalog_path': catalog_path}


def test_annual_own_publication_distinct_identity_and_mapping_without_input_writes(workspace, tmp_path):
    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in workspace.values()}
    result = report.coverage_report(**workspace)
    assert result['scope']['definitions'] == 150
    assert result['scope']['distinct_names'] == 149
    assert result['scope']['queries'] == 2
    pub = result['publication_distribution']
    assert pub['within_window_records'] == 3
    assert pub['outside_window_records'] == 2
    assert pub['unknown_or_inconsistent_publication_records'] == 2
    assert pub['annual_calendar_days'] == 365
    for row in result['queries'] + result['definitions']:
        assert row['publication_distribution_population'] == 'annual_eligible_literal_candidates_only'
        distribution = row.get('literal_publication_distribution', row.get('publication_distribution'))
        assert distribution['unknown_or_inconsistent_publication_records'] == 0
        assert distribution['outside_window_records'] == 0
    assert result['definitions'][0]['annual_literal_candidate_records'] == 2
    assert result['definitions'][1]['annual_literal_candidate_records'] == 1
    alpha, beta = result['queries']
    assert alpha['annual_exact_keyword_literal_candidate_records'] == 1
    assert beta['annual_exact_keyword_literal_candidate_records'] == 1
    assert alpha['recorded_query_observation_records_lower_bound'] == 2
    assert beta['recorded_query_observation_records_lower_bound'] == 1
    assert len(alpha['meme_ids']) == 150 and beta['meme_ids'] == ['m001']
    assert result['queue']['visible_work_done'] is False
    assert result['checkpoint_snapshot']['not_atomic_with_database'] is True
    assert result['nested_replies_complete'] is False and result['window_complete'] is False
    assert {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in workspace.values()} == before


def test_source_protection_is_listed_not_reopened_or_mislabeled_as_completion(workspace):
    path = workspace['state_path']
    checkpoint = json.loads(path.read_bytes())
    plan = checkpoint['plan']
    plan['schema'] = progress.SCHEMA_V2
    plan['previews'] = {}
    for query in plan['queries'].values():
        query['preview_cursor'] = 0
    plan['queries']['q0001']['candidate_threads'] = ['9']
    plan['threads']['9'] = {**progress._stream(), 'status': 'error', 'reason': progress.MANUAL_DEFERRED}
    plan['source_blocks'] = {'9': progress.MANUAL_DEFERRED}
    path.write_text(json.dumps(checkpoint), encoding='utf-8')
    before = path.read_bytes()
    result = report.coverage_report(**workspace)
    assert result['source_protections'] == {'9': progress.MANUAL_DEFERRED}
    assert result['source_gaps'][0]['automatic_retry_allowed'] is False
    assert result['source_gaps'][0]['query_ids'] == ['q0001']
    assert result['source_gaps'][0]['source_block_reason'] == progress.MANUAL_DEFERRED
    assert result['window_complete'] is False and path.read_bytes() == before


def test_protected_completed_detail_keeps_source_gap_without_inventing_missing_detail(workspace):
    path = workspace['state_path']
    checkpoint = json.loads(path.read_bytes())
    plan = checkpoint['plan']
    plan['schema'] = progress.SCHEMA_V2
    plan['previews'] = {}
    for query in plan['queries'].values():
        query['preview_cursor'] = 0
    plan['queries']['q0001']['candidate_threads'] = ['9']
    plan['threads']['9'] = {**progress._stream(), 'status': 'done', 'visible_end': True}
    plan['source_blocks'] = {'9': 'source_deleted'}
    path.write_text(json.dumps(checkpoint), encoding='utf-8')
    before = path.read_bytes()
    result = report.coverage_report(**workspace)
    gap = result['source_gaps'][0]
    assert gap['scope'] == 'source_block' and gap['status'] == 'protected'
    assert gap['detail_status'] == 'done' and gap['reason'] == 'source_deleted'
    assert gap['automatic_retry_allowed'] is False
    assert path.read_bytes() == before


def test_exports_exclusively_and_csv_json_agree(workspace, tmp_path):
    result = report.coverage_report(**workspace)
    out = tmp_path / 'new-report'
    report.export_report(result, out)
    saved = json.loads((out / 'report.json').read_bytes())
    assert saved == result
    with (out / 'queries.csv').open(encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert rows[0]['keyword'] == 'alpha'
    assert int(rows[0]['annual_exact_keyword_literal_candidate_records']) == 1
    assert rows[0]['window_complete'] == 'False'
    with (out / 'definitions.csv').open(encoding='utf-8-sig', newline='') as handle:
        definitions = list(csv.DictReader(handle))
    assert len(definitions) == 150
    before = (out / 'report.json').read_bytes()
    with pytest.raises(FileExistsError):
        report.export_report(result, out)
    assert (out / 'report.json').read_bytes() == before


def test_independent_manual_and_thread_reason_protections_remain_visible(workspace):
    path = workspace['state_path']
    checkpoint = json.loads(path.read_bytes())
    plan = checkpoint['plan']
    plan['queries']['q0001']['candidate_threads'] = ['9', '10']
    plan['threads']['9'] = {**progress._stream(), 'status': 'done', 'visible_end': True,
                            'reason': 'source_deleted'}
    plan['threads']['10'] = progress._stream()
    manual = [{'thread_id': '10', 'task_id': 'synthetic-held-task', 'page': 1,
               'reason': progress.MANUAL_DEFERRED, 'automatic_retry_allowed': False},
              {'thread_id': '99', 'automatic_retry_allowed': False}]
    checkpoint['runtime']['manual_source_deferrals'] = manual
    path.write_text(json.dumps(checkpoint), encoding='utf-8')
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in workspace.values()}
    result = report.coverage_report(**workspace)
    assert result['source_protections'] == {}
    assert result['source_protections_scope'] == 'plan.source_blocks_only'
    assert result['runtime_manual_source_deferrals'] == manual
    protections = result['effective_source_protections']
    assert set(protections) == {'9', '10', '99'}
    assert protections['9']['protection_sources'] == ['plan.threads.reason']
    assert protections['10']['protection_sources'] == ['runtime.manual_source_deferrals']
    assert protections['10']['runtime_manual_deferrals'] == [manual[0]]
    gaps = {x['thread_id']: x for x in result['source_gaps']}
    assert gaps['9']['detail_status'] == 'done' and gaps['9']['scope'] == 'source_block'
    assert gaps['10']['detail_status'] == 'pending' and gaps['10']['status'] == 'protected'
    assert gaps['99']['reason'] is None and gaps['99']['query_ids'] == []
    assert all(x['automatic_retry_allowed'] is False for x in gaps.values())
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in workspace.values()} == before


def test_observed_unread_tail_csv_retains_original_preview_binding(workspace, monkeypatch, tmp_path):
    path = workspace['state_path']
    checkpoint = json.loads(path.read_bytes())
    plan = checkpoint['plan']
    plan['queries']['q0001']['candidate_threads'] = ['9']
    plan['threads']['9'] = {**progress._stream(), 'status': 'done', 'visible_end': True}
    path.write_text(json.dumps(checkpoint), encoding='utf-8')
    original_summary = progress.completion_summary
    tail = {'thread_id': '9', 'page': 1, 'next_page': 2, 'preview_task_id': 'synthetic-preview',
            'preview_key': '9:1', 'receipt': {'path': 'synthetic-tail.json', 'sha256': '0' * 64},
            'status': 'pending', 'reason': 'observed_more_after_primary_end'}
    def summary_with_fake_tail(state):
        value = original_summary(state)
        value['observed_unread_tails'] = {'9': tail}
        value['visible_work_done'] = False
        for meme in value['memes']:
            for query in meme['queries']:
                if query['query_id'] == 'q0001':
                    query['observed_unread_tails'] = {'9': tail}
        return value
    monkeypatch.setattr(report.progress, 'completion_summary', summary_with_fake_tail)
    result = report.coverage_report(**workspace)
    gap, = result['source_gaps']
    assert gap['scope'] == 'observed_unread_tail' and gap['detail_status'] == 'done'
    assert gap['query_ids'] == ['q0001'] and gap['receipt'] == tail['receipt']
    assert result['queue']['visible_work_done'] is False
    out = tmp_path / 'tail-report'
    report.export_report(result, out)
    with (out / 'source-gaps.csv').open(encoding='utf-8-sig', newline='') as handle:
        row, = list(csv.DictReader(handle))
    assert row['preview_task_id'] == tail['preview_task_id']
    assert row['page'] == '1' and row['next_page'] == '2'
    assert json.loads(row['receipt']) == tail['receipt']
    assert row['automatic_retry_allowed'] == 'False'


def test_changed_frozen_catalog_rejected_before_sql(workspace, monkeypatch):
    path = workspace['catalog_path']
    catalog = json.loads(path.read_bytes())
    catalog[0]['name'] = 'changed'
    path.write_text(json.dumps(catalog), encoding='utf-8')
    def forbidden(*args, **kwargs):
        raise AssertionError('must reject mismatched catalog before opening database')
    monkeypatch.setattr(report.audit, 'memory_snapshot', forbidden)
    with pytest.raises(ValueError, match='resume_requires_original_frozen_catalog_and_plan'):
        report.coverage_report(**workspace)
