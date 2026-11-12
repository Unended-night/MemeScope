"""Synthetic temporary DB audits only; no production writes, network or SDK."""
import hashlib
import json
import sqlite3

import pytest

from backend import store
from scripts import audit_tieba_campaign as audit
from scripts import tieba_campaign_state as progress


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def metadata(day='2026-03-01', source='first_floor.time'):
    return json.dumps({'published_date_shanghai': day, 'published_precision': 'day',
                       'time_missing': False, 'time_original': day, 'time_source': source,
                       'source_timezone': 'Asia/Shanghai'})


def add_record(con, ident='new', *, platform='tieba', mode='real', day='2026-04-02', source='first_floor.time'):
    con.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?)',
                (ident, platform, mode, 'post', 'alpha body', None, metadata(day, source), b'\x00untouched\xff'))


@pytest.fixture(autouse=True)
def forbid_production_helpers(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Global store helpers are forbidden during an audit')
    for name in ('connect', 'init_db', 'import_records'):
        monkeypatch.setattr(store, name, forbidden)


@pytest.fixture
def workspace(tmp_path):
    catalog = [{'id': f'm{i:03d}', 'name': f'name-{i:03d}', 'aliases': ['alpha']} for i in range(1, 151)]
    catalog[0]['aliases'].append('beta')
    raw = json.dumps(catalog, ensure_ascii=False).encode()
    catalog_path = tmp_path / 'catalog.json'
    catalog_path.write_bytes(raw)
    plan = progress.initial_state(catalog, progress._original_plan(catalog), catalog_sha256=sha(raw))
    state_path = tmp_path / 'state.json'
    state_path.write_text(json.dumps({'plan': plan, 'runtime': {'updated_at': 'synthetic-snapshot'}}), encoding='utf-8')
    sentinel = tmp_path / 'protected.txt'
    sentinel.write_text('protected original', encoding='utf-8')
    manifest = tmp_path / 'protected.json'
    manifest.write_text(json.dumps({'files': {'protected.txt': sha(sentinel.read_bytes()),
                                              'catalog.json': sha(raw)}}), encoding='utf-8')
    db = tmp_path / 'live.sqlite3'
    baseline = tmp_path / 'before.sqlite3'
    with sqlite3.connect(db) as con:
        con.executescript('''
            CREATE TABLE records(id TEXT PRIMARY KEY,platform TEXT,data_mode TEXT,kind TEXT,
                                 text TEXT,published_at TEXT,metadata TEXT,opaque BLOB);
            CREATE TABLE hits(record_id TEXT NOT NULL,meme_id TEXT NOT NULL,term TEXT,start INTEGER,end INTEGER,
                              PRIMARY KEY(record_id,meme_id,start,end));
            CREATE TABLE analysis_runs(id TEXT PRIMARY KEY,result TEXT);
            CREATE INDEX record_platform ON records(platform);
            INSERT INTO analysis_runs VALUES ('old-run','{"keep":"verbatim"}');
        ''')
        add_record(con, 'old-wb', platform='wb')
        add_record(con, 'old-demo', mode='demo')
        add_record(con, 'old-tieba', day='2026-03-01')
        con.execute("INSERT INTO hits VALUES ('old-tieba','m001','alpha',0,5)")
        con.execute("INSERT INTO hits VALUES ('old-wb','m001','alpha',0,5)")
    with sqlite3.connect(db) as source, sqlite3.connect(baseline) as dest:
        source.backup(dest)
    return {'database': db, 'baseline': baseline, 'catalog_path': catalog_path,
            'state_path': state_path, 'protections_path': manifest, 'root': tmp_path}


def test_preserves_every_baseline_row_and_counts_new_real_tieba_without_writes(workspace):
    with sqlite3.connect(workspace['database']) as con:
        add_record(con)
        con.execute("INSERT INTO hits VALUES ('new','m001','alpha',0,5)")
        con.execute("INSERT INTO hits VALUES ('new','m001','alpha',11,16)")
        con.execute("INSERT INTO hits VALUES ('new','m002','alpha',0,5)")
    files = {path: sha(path.read_bytes()) for path in workspace['root'].iterdir()}
    result = audit.audit_campaign(**workspace)
    assert result['passed'] is True
    assert result['schema_preserved'] is True
    assert result['tables']['records']['baseline_rows'] == 3
    assert result['tables']['records']['unchanged_rows'] == 3
    assert result['tables']['records']['added_rows'] == 1
    assert result['tables']['hits']['added_rows'] == 3
    assert result['tables']['analysis_runs']['unchanged_rows'] == 1
    assert result['protected_files']['unchanged'] is True
    assert result['new_real_tieba_records'] == 1
    assert result['new_annual_import_valid'] is True
    assert result['new_real_tieba_publication_coverage']['records_by_date'] == {'2026-04-02': 1}
    assert result['window_complete'] is False and result['visible_work_done'] is False
    assert len(result['memes']) == 150
    assert len(result['memes'][0]['queries']) == 2
    first, second, untouched = result['memes'][:3]
    assert first['literal_candidates'] == 2 and first['new_literal_candidates'] == 1
    assert second['literal_candidates'] == 1
    assert untouched['literal_candidates'] == 0
    coverage = first['publication_coverage']
    assert coverage['records_by_date'] == {'2026-03-01': 1, '2026-04-02': 1}
    assert coverage['annual_calendar_days'] == 365
    assert coverage['window_complete'] is False
    assert result['catalog']['frozen_plan_verified'] is True
    assert result['checkpoint_snapshot']['not_atomic_with_database'] is True
    assert {path: sha(path.read_bytes()) for path in workspace['root'].iterdir()} == files


@pytest.mark.parametrize('sql,table,label', [
    ("UPDATE records SET text='silently rewritten' WHERE id='old-wb'", 'records', 'changed_rows'),
    ("UPDATE records SET opaque=X'01FF' WHERE id='old-tieba'", 'records', 'changed_rows'),
    ("DELETE FROM records WHERE id='old-demo'", 'records', 'missing_rows'),
    ("UPDATE hits SET term='changed' WHERE record_id='old-wb'", 'hits', 'changed_rows'),
    ("DELETE FROM hits WHERE record_id='old-tieba'", 'hits', 'missing_rows'),
    ("UPDATE analysis_runs SET result='changed' WHERE id='old-run'", 'analysis_runs', 'changed_rows'),
    ("DELETE FROM analysis_runs", 'analysis_runs', 'missing_rows'),
])
def test_detects_old_row_changes_or_losses_across_all_three_tables(workspace, sql, table, label):
    with sqlite3.connect(workspace['database']) as con:
        con.execute(sql)
    result = audit.audit_campaign(**workspace)
    assert result['passed'] is False
    assert result['tables'][table][label] == 1
    assert result['tables'][table]['existing_rows_preserved'] is False


@pytest.mark.parametrize('platform,mode', [('wb', 'real'), ('tieba', 'demo')])
def test_new_records_must_be_real_tieba(workspace, platform, mode):
    with sqlite3.connect(workspace['database']) as con:
        add_record(con, platform=platform, mode=mode)
    result = audit.audit_campaign(**workspace)
    assert result['passed'] is False
    assert result['addition_scope']['new_records_not_real_tieba'] == 1


@pytest.mark.parametrize('owner,meme', [('old-wb', 'm002'), ('missing', 'm001'), ('old-tieba', 'new-id')])
def test_new_hits_require_real_tieba_owner_and_original_meme_id(workspace, owner, meme):
    with sqlite3.connect(workspace['database']) as con:
        con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (owner, meme, 'alpha', 6, 11))
    result = audit.audit_campaign(**workspace)
    assert result['passed'] is False
    assert result['addition_scope']['new_hits_without_real_tieba_original_id_owner'] == 1


def test_new_hit_with_null_meme_id_fails_nullable_composite_primary_key_scope(workspace):
    # Both synthetic snapshots use the same nullable-PK schema, isolating the
    # addition-scope check from schema preservation and historical-row checks.
    for path in (workspace['baseline'], workspace['database']):
        with sqlite3.connect(path) as con:
            rows = con.execute('SELECT * FROM hits').fetchall()
            con.execute('DROP TABLE hits')
            con.execute('CREATE TABLE hits(record_id TEXT NOT NULL,meme_id TEXT,term TEXT,'
                        'start INTEGER,end INTEGER,PRIMARY KEY(record_id,meme_id,start,end))')
            con.executemany('INSERT INTO hits VALUES (?,?,?,?,?)', rows)
    with sqlite3.connect(workspace['database']) as con:
        con.execute("INSERT INTO hits VALUES ('old-tieba',NULL,'alpha',6,11)")
    result = audit.audit_campaign(**workspace)
    assert result['schema_preserved'] is True
    assert result['tables']['hits']['existing_rows_preserved'] is True
    assert result['tables']['hits']['added_rows'] == 1
    assert result['addition_scope']['new_hits_without_real_tieba_original_id_owner'] == 1
    assert result['addition_scope']['valid'] is False and result['passed'] is False


def test_new_analysis_run_is_not_an_allowed_tieba_addition(workspace):
    with sqlite3.connect(workspace['database']) as con:
        con.execute("INSERT INTO analysis_runs VALUES ('new-run','new')")
    result = audit.audit_campaign(**workspace)
    assert result['tables']['analysis_runs']['existing_rows_preserved'] is True
    assert result['addition_scope']['analysis_runs_added'] == 1
    assert result['passed'] is False


@pytest.mark.parametrize('sql', ['CREATE INDEX unexpected ON records(kind)',
                                'ALTER TABLE records ADD COLUMN extra TEXT', 'DROP TABLE analysis_runs',
                                'PRAGMA user_version=7'])
def test_schema_changes_fail_even_when_existing_shared_columns_are_preserved(workspace, sql):
    with sqlite3.connect(workspace['database']) as con:
        con.execute(sql)
    result = audit.audit_campaign(**workspace)
    assert result['schema_preserved'] is False
    assert result['passed'] is False


def test_protection_hash_change_fails_independently_of_database(workspace):
    (workspace['root'] / 'protected.txt').write_text('changed', encoding='utf-8')
    result = audit.audit_campaign(**workspace)
    assert result['tables']['records']['existing_rows_preserved'] is True
    assert result['protected_files']['unchanged'] is False and result['passed'] is False


def test_invalid_protection_digest_cannot_make_a_missing_file_pass(workspace):
    workspace['protections_path'].write_text(json.dumps({'files': {'missing.txt': None}}), encoding='utf-8')
    with pytest.raises(ValueError, match='valid_sha256'):
        audit.audit_campaign(**workspace)


def test_memory_snapshot_includes_committed_wal_without_changing_journal_mode(workspace):
    writer = sqlite3.connect(workspace['database'])
    try:
        assert writer.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
        writer.execute('PRAGMA wal_autocheckpoint=0')
        add_record(writer)
        writer.commit()
        with audit.memory_snapshot(workspace['database']) as (snapshot, info):
            assert info['source_journal_mode'] == 'wal'
            assert snapshot.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 4
        assert writer.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    finally:
        writer.close()


def test_catalog_bytes_and_frozen_query_plan_are_verified(workspace):
    original = workspace['catalog_path'].read_bytes()
    workspace['catalog_path'].write_bytes(original + b'\n')
    with pytest.raises(ValueError, match='resume_requires'):
        audit.audit_campaign(**workspace)
    workspace['catalog_path'].write_bytes(original)
    checkpoint = json.loads(workspace['state_path'].read_text(encoding='utf-8'))
    checkpoint['plan']['queries']['q0001']['meme_ids'].pop()
    workspace['state_path'].write_text(json.dumps(checkpoint), encoding='utf-8')
    with pytest.raises(ValueError, match='mapping_changed'):
        audit.audit_campaign(**workspace)


def test_publication_coverage_never_borrows_search_dates_or_inconsistent_metadata(workspace):
    with sqlite3.connect(workspace['database']) as con:
        add_record(con, 'search-date', source='search.time')
        add_record(con, 'outside-year', day='2025-10-25')
        add_record(con, 'inconsistent')
        con.execute("UPDATE records SET published_at='2026-04-02T00:00:00Z' WHERE id='inconsistent'")
        for ident in ('search-date', 'outside-year', 'inconsistent'):
            con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (ident, 'm002', 'alpha', 0, 5))
    result = audit.audit_campaign(**workspace)
    coverage = result['memes'][1]['publication_coverage']
    assert coverage['records'] == 3
    assert coverage['trusted_publication_records'] == 1
    assert coverage['unknown_or_inconsistent_publication_records'] == 2
    assert coverage['outside_window_records'] == 1 and coverage['within_window_records'] == 0
    assert coverage['min_date'] is None and coverage['max_date'] is None


@pytest.mark.parametrize('day', ['2025-10-25', '2026-10-26'])
def test_new_record_outside_annual_window_fails_even_without_literal_hits(workspace, day):
    with sqlite3.connect(workspace['database']) as con:
        add_record(con, day=day)
    result = audit.audit_campaign(**workspace)
    coverage = result['new_real_tieba_publication_coverage']
    assert coverage['records'] == 1
    assert coverage['outside_window_records'] == 1
    assert coverage['unknown_or_inconsistent_publication_records'] == 0
    assert result['addition_scope']['valid'] is True
    assert result['new_annual_import_valid'] is False and result['passed'] is False
    assert result['tables']['records']['existing_rows_preserved'] is True


@pytest.mark.parametrize('patch', [
    "UPDATE records SET metadata='{}' WHERE id='new'",
    "UPDATE records SET published_at='2026-04-02T00:00:00Z' WHERE id='new'",
    "UPDATE records SET metadata=replace(metadata,'first_floor.time','search.time') WHERE id='new'",
])
def test_new_unknown_or_inconsistent_own_publication_fails(workspace, patch):
    with sqlite3.connect(workspace['database']) as con:
        add_record(con)
        con.execute(patch)
    result = audit.audit_campaign(**workspace)
    coverage = result['new_real_tieba_publication_coverage']
    assert coverage['records'] == 1
    assert coverage['unknown_or_inconsistent_publication_records'] == 1
    assert coverage['outside_window_records'] == 0
    assert result['new_annual_import_valid'] is False and result['passed'] is False
    assert result['window_complete'] is False


@pytest.mark.parametrize('bad_metadata,unknown,outside', [
    ('{}', 1, 0),
    (metadata('2025-10-25'), 0, 1),
])
def test_existing_baseline_bad_dates_are_preserved_not_blamed_on_new_imports(workspace, bad_metadata, unknown, outside):
    # Reconstruct a synthetic pre-campaign fixture that already had this defect.
    for path in (workspace['baseline'], workspace['database']):
        with sqlite3.connect(path) as con:
            con.execute("UPDATE records SET metadata=? WHERE id='old-tieba'", (bad_metadata,))
    with sqlite3.connect(workspace['database']) as con:
        add_record(con)
    baseline_before = workspace['baseline'].read_bytes()
    result = audit.audit_campaign(**workspace)
    overall = result['real_tieba_publication_coverage']
    assert overall['unknown_or_inconsistent_publication_records'] == unknown
    assert overall['outside_window_records'] == outside
    new = result['new_real_tieba_publication_coverage']
    assert new['records'] == new['within_window_records'] == 1
    assert new['unknown_or_inconsistent_publication_records'] == new['outside_window_records'] == 0
    assert result['new_annual_import_valid'] is True and result['passed'] is True
    assert result['tables']['records']['existing_rows_preserved'] is True
    assert workspace['baseline'].read_bytes() == baseline_before
    with sqlite3.connect(workspace['database']) as con:
        assert con.execute("SELECT metadata FROM records WHERE id='old-tieba'").fetchone()[0] == bad_metadata


def test_zero_additions_pass_new_annual_rule_without_claiming_completion(workspace):
    result = audit.audit_campaign(**workspace)
    assert result['new_real_tieba_records'] == 0
    new = result['new_real_tieba_publication_coverage']
    assert new['records'] == new['within_window_records'] == 0
    assert new['unknown_or_inconsistent_publication_records'] == new['outside_window_records'] == 0
    assert new['records_by_date'] == {}
    assert result['new_annual_import_valid'] is True and result['passed'] is True
    assert result['visible_work_done'] is False and result['window_complete'] is False


def test_timestamp_coverage_uses_shanghai_boundaries():
    stamp = '2025-10-25T16:00:00+00:00'
    meta = {'published_date_shanghai': '2025-10-26', 'time_missing': False,
            'time_original': stamp, 'time_source': 'comment.time', 'source_timezone': '+00:00'}
    assert audit._publication_day('comment', stamp, json.dumps(meta)) == '2025-10-26'
    assert audit._publication_day('post', stamp, json.dumps(meta)) is None


def test_visible_search_finished_is_never_annual_completeness(workspace):
    checkpoint = json.loads(workspace['state_path'].read_text(encoding='utf-8'))
    plan = checkpoint['plan']
    for _ in range(len(plan['queries'])):
        plan, task = progress.next_task(plan)
        digest = sha(task['task_id'].encode())
        event = {'type': 'receipt_saved', 'task_id': task['task_id'], 'durable': True,
                 'receipt': {'path': 'synthetic.json', 'sha256': digest},
                 'outcome': {'fingerprint': digest, 'parsed_count': 0, 'thread_ids': [],
                             'has_more': False, 'empty_confirmed': True}}
        plan = progress.state_transition(plan, event)
        plan = progress.state_transition(plan, {'type': 'receipt_imported', 'task_id': task['task_id'],
                'receipt_sha256': digest, 'expected_receipt_count': 1,
                'report': {'mode': 'apply', 'window': progress.WINDOW, 'timezone': progress.TIMEZONE,
                           'catalog_count': 150, 'receipt_count': 1}})
    checkpoint['plan'] = plan
    workspace['state_path'].write_text(json.dumps(checkpoint), encoding='utf-8')
    result = audit.audit_campaign(**workspace)
    assert result['visible_work_done'] is True and result['search_visible_end'] is True
    assert result['window_complete'] is False
    assert all(row['window_complete'] is False for row in result['memes'])


def test_paged_memory_snapshot_releases_source_before_auditing_delete_mode(workspace):
    with audit.memory_snapshot(workspace['database']) as (snapshot, info):
        assert info['source_journal_mode'] == 'delete'
        assert info['backup_pages_per_step'] == 128
        with sqlite3.connect(workspace['database'], timeout=0.05) as writer:
            add_record(writer)
        assert snapshot.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 3
        with pytest.raises(sqlite3.OperationalError, match='readonly'):
            snapshot.execute('DELETE FROM records')
    with sqlite3.connect(workspace['database']) as con:
        assert con.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 4


def cli_args(workspace):
    return [str(value) for pair in [('--db', workspace['database']), ('--baseline', workspace['baseline']),
             ('--state', workspace['state_path']), ('--catalog', workspace['catalog_path']),
             ('--protections', workspace['protections_path']), ('--root', workspace['root'])] for value in pair]


def test_cli_prints_only_by_default_and_out_requires_new_file(workspace, capsys):
    existing = {path: sha(path.read_bytes()) for path in workspace['root'].iterdir()}
    assert audit.main(cli_args(workspace)) == 0
    assert json.loads(capsys.readouterr().out)['passed'] is True
    assert {path: sha(path.read_bytes()) for path in workspace['root'].iterdir()} == existing
    output = workspace['root'] / 'independent-audit.json'
    assert audit.main(cli_args(workspace) + ['--out', str(output)]) == 0
    capsys.readouterr()
    before = output.read_bytes()
    assert json.loads(before)['passed'] is True
    assert audit.main(cli_args(workspace) + ['--out', str(output)]) == 2
    assert json.loads(capsys.readouterr().out)['passed'] is False
    assert output.read_bytes() == before


def test_missing_database_is_never_created(workspace):
    missing = workspace['root'] / 'missing.sqlite3'
    with pytest.raises(ValueError, match='existing_file'):
        audit.audit_campaign(**{**workspace, 'database': missing})
    assert not missing.exists()
