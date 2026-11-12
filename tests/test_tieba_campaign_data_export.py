"""Pure tmp/fake exporter tests. No production state/DB/profile or collection API."""
import base64
from contextlib import contextmanager
import csv
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import sys

import pytest

from backend import store
from scripts import export_tieba_campaign_data as data
from scripts import report_tieba_campaign as report
from scripts import tieba_campaign_state as progress


def own_metadata(value, kind='post', *, source=None, overrides=None):
    source = source or ('first_floor.time' if kind == 'post' else 'comment.time')
    pub = data.audit.publication({'value': value, 'source': source, 'timezone': 'Asia/Shanghai'}, kind)
    meta = {**(pub or {}), 'time_original': value, 'time_source': source,
            'source_timezone': (pub or {}).get('source_timezone', 'Asia/Shanghai'),
            'time_missing': pub is None,
            'observations': [{'batch': report.CAMPAIGN, 'query': 'term1'}],
            'original_extra': {'public_text': '原始 Unicode / 候选不是语义确认'}}
    meta.update(overrides or {})
    return (pub or {}).get('published_at'), json.dumps(meta, ensure_ascii=False, indent=2)


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('production/global store or network access forbidden')
    for name in ('connect', 'init_db', 'import_records', 'load_catalog'):
        monkeypatch.setattr(store, name, forbidden)
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    catalog = [{'id': f'm{i:03}', 'name': f'name{i if i <= 139 else i-139}',
                'aliases': [f'term{i if i <= 143 else i-143}']} for i in range(1, 151)]
    raw = json.dumps(catalog, ensure_ascii=False).encode()
    cp = tmp_path / 'catalog.json'
    cp.write_bytes(raw)
    plan = progress.initial_state(catalog, progress._original_plan(catalog),
                                  catalog_sha256=hashlib.sha256(raw).hexdigest())
    sp = tmp_path / 'state.json'
    sp.write_text(json.dumps({'plan': plan, 'runtime': {'status': 'running', 'updated_at': 'fake-only'}}), encoding='utf-8')
    db = tmp_path / 'fake.sqlite3'
    con = sqlite3.connect(db)
    con.executescript('''
        CREATE TABLE records(id TEXT PRIMARY KEY,platform TEXT,kind TEXT,source_id TEXT,
          post_id TEXT,parent_id TEXT,text TEXT,context TEXT,url TEXT,published_at TEXT,
          collected_at TEXT,likes INTEGER,comments INTEGER,shares INTEGER,views INTEGER,
          data_mode TEXT,query TEXT,batch TEXT,metadata TEXT,extension BLOB);
        CREATE TABLE hits(record_id TEXT,meme_id TEXT,term TEXT,start INTEGER,end INTEGER,
          PRIMARY KEY(record_id,meme_id,start,end));
        CREATE TABLE analysis_runs(id TEXT PRIMARY KEY,result TEXT);
        INSERT INTO analysis_runs VALUES ('old','untouched');
    ''')
    samples = [
        ('first', 'post', '2025-10-26', {}),
        ('last', 'comment', '2026-10-25', {}),
        ('legacy', 'post', '2026-01-14', {}),
        ('legacy-null', 'comment', '2026-02-07', {'overrides': {'observations': [{'batch': report.CAMPAIGN, 'query': 'term2'}]}}),
        ('utc-first', 'post', '2025-10-25T16:00:00Z', {}),
        ('utc-last', 'comment', '2026-10-25T15:59:59Z', {}),
        ('csv-text', 'comment', '2026-03-13', {}),
        ('apostrophe', 'post', '2026-07-04', {}),
        ('before', 'post', '2025-10-25', {}),
        ('after', 'comment', '2026-10-26', {}),
        ('utc-after', 'post', '2026-10-25T16:00:00Z', {}),
        ('unknown', 'post', '2026-01-01', {'overrides': {'time_missing': True}}),
        ('collection', 'comment', '2026-01-01', {'source': 'collected_at'}),
        ('parent', 'comment', '2026-01-01', {'source': 'first_floor.time'}),
        ('quote', 'comment', '2026-01-01', {'source': 'quoted_comment.time'}),
        ('quoted-outside', 'comment', '2024-01-01', {'overrides': {'quoted_at': '2026-01-01'}}),
        ('mismatch', 'post', '2026-01-01', {}),
        ('demo', 'post', '2026-01-01', {}),
        ('other-platform', 'post', '2026-01-01', {}),
    ]
    original = {}
    for ident, kind, day, options in samples:
        stamp, meta = own_metadata(day, kind, **options)
        if ident == 'mismatch':
            stamp = '2026-01-02T00:00:00+00:00'
        batch = 'old-batch' if ident == 'legacy' else None if ident == 'legacy-null' else report.CAMPAIGN
        text = '=HYPERLINK("https://example.invalid")\r\n@formula' if ident == 'csv-text' else "'already quoted" if ident == 'apostrophe' else 'term1 候选'
        row = (ident, 'wb' if ident == 'other-platform' else 'tieba', kind,
               '12345678901234567890', '10000000000000000000', '90000000000000000001',
               text, '\t父帖引用日期2026-01-01不是本条日期', '+public-source-url', stamp,
               '2026-03-10T00:00:00+00:00', 2.5, 0, None, 4,
               'demo' if ident == 'demo' else 'real', 'term1', batch, meta, b'\x00\xffblob')
        con.execute('INSERT INTO records VALUES (' + ','.join('?' * len(row)) + ')', row)
        if ident != 'legacy-null':
            con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (ident, 'm001', 'term1', 0, 5))
        original[ident] = row
    con.execute("INSERT INTO hits VALUES ('first','m001','term1',6,11)")
    con.execute("INSERT INTO hits VALUES ('first','m144','term1',0,5)")
    con.commit()
    con.close()
    # Guard every tested content read and SQL connection, not just exported IDs.
    connect = sqlite3.connect
    connections = []
    def tmp_connect(path, *args, **kwargs):
        value = str(path)
        assert value in {':memory:', str(db), db.as_uri() + '?mode=ro'}, 'non-fake SQLite access'
        connections.append(value)
        return connect(path, *args, **kwargs)
    monkeypatch.setattr(sqlite3, 'connect', tmp_connect)
    read = Path.read_bytes
    reads = []
    def tmp_read(path):
        assert path.resolve().is_relative_to(tmp_path.resolve()), 'production content read'
        reads.append(path.resolve())
        return read(path)
    monkeypatch.setattr(Path, 'read_bytes', tmp_read)
    original_open = Path.open
    def tmp_open(path, *args, **kwargs):
        assert path.resolve().is_relative_to(tmp_path.resolve()), 'non-tmp file IO forbidden'
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', tmp_open)
    snapshot = data.audit.memory_snapshot
    backups = []
    @contextmanager
    def tmp_snapshot(path):
        assert Path(path).resolve() == db.resolve()
        backups.append(str(path))
        with snapshot(path) as (memory, info):
            assert memory.execute('PRAGMA query_only').fetchone()[0] == 1
            assert info['backup_pages_per_step'] == 128
            yield memory, info
    monkeypatch.setattr(data.audit, 'memory_snapshot', tmp_snapshot)
    return {'database': db, 'state_path': sp, 'catalog_path': cp, 'root': tmp_path,
            'original': original, 'backups': backups, 'reads': reads, 'connections': connections,
            'raw': raw, 'raw_checkpoint': read(sp)}


def run(fixture, label='export'):
    return data.export_data(**{key: fixture[key] for key in ('database', 'state_path', 'catalog_path')},
                            directory=fixture['root'] / label)


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def test_own_publication_and_relationships_same_snapshot(fixture):
    before = fixture['database'].read_bytes()
    modules = set(sys.modules)
    manifest = run(fixture)
    out = Path(manifest['output_directory'])
    rows = jsonl(out / 'records.jsonl')
    expected = {'first', 'last', 'legacy', 'legacy-null', 'utc-first', 'utc-last', 'csv-text', 'apostrophe'}
    assert {row['record']['id'] for row in rows} == expected
    assert len(rows) == manifest['counts']['annual_records'] == 8
    assert manifest['counts']['records_by_batch_scope'] == {'campaign': 6, 'legacy_non_campaign': 2}
    assert manifest['annual_publication_distribution']['within_window_records'] == 8
    assert manifest['annual_publication_distribution']['records_by_date']['2025-10-26'] == 2
    assert manifest['annual_publication_distribution']['records_by_date']['2026-10-25'] == 2
    assert sum(manifest['records_by_date_by_batch_scope']['all'].values()) == 8
    assert manifest['all_real_tieba_publication_distribution']['unknown_or_inconsistent_publication_records'] == 5
    assert manifest['all_real_tieba_publication_distribution']['outside_window_records'] == 4
    hits = jsonl(out / 'hits.jsonl')
    assert len(hits) == manifest['counts']['literal_hit_relationships'] == 9
    assert manifest['counts']['annual_records_with_stored_literal_hits'] == 7
    assert manifest['counts']['annual_records_without_stored_literal_hits'] == 1
    assert all(row['hit']['record_id'] in expected for row in hits)
    assert len(fixture['backups']) == 1
    assert fixture['connections'] == [':memory:', fixture['database'].as_uri() + '?mode=ro']
    assert fixture['reads'].count(fixture['catalog_path'].resolve()) == 1
    assert fixture['reads'].count(fixture['state_path'].resolve()) == 1
    report_data = json.loads((out / 'coverage.json').read_bytes())
    assert report_data['database_snapshot'] == manifest['database_snapshot']
    assert report_data['publication_distribution']['within_window_records'] == 8
    assert report_data['scope'] == manifest['scope']
    assert manifest['scope']['definitions'] == 150 and manifest['scope']['distinct_names'] == 139
    assert manifest['scope']['queries'] == 143
    assert not manifest['window_complete'] and not manifest['nested_replies_complete']
    assert not manifest['semantic_confirmation']
    assert manifest['checkpoint_not_atomic_with_database']
    assert manifest['database_snapshot']['backup_pages_per_step'] == 128
    assert manifest['at'] == manifest['database_snapshot']['finished_at']
    assert manifest['input_capture']['checkpoint_sha256'] == hashlib.sha256(fixture['raw_checkpoint']).hexdigest()
    assert fixture['database'].read_bytes() == before
    assert not any(name.startswith(('playwright', 'requests')) for name in set(sys.modules) - modules)


def test_original_values_metadata_blob_types_and_safe_csv(fixture):
    manifest = run(fixture)
    out = Path(manifest['output_directory'])
    columns = ('id','platform','kind','source_id','post_id','parent_id','text','context','url','published_at',
               'collected_at','likes','comments','shares','views','data_mode','query','batch','metadata','extension')
    for item in jsonl(out / 'records.jsonl'):
        record = dict(item['record'])
        record['extension'] = base64.b64decode(record['extension']['sqlite_blob_base64'])
        assert record == dict(zip(columns, fixture['original'][record['id']]))
        assert item['sqlite_storage_types']['extension'] == 'blob'
        assert item['sqlite_storage_types']['likes'] == 'real'
        assert item['sqlite_storage_types']['source_id'] == 'text'
        assert item['sqlite_storage_types']['shares'] == 'null'
    with (out / 'records.csv').open(encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        ident = row['id'][1:]
        assert row['source_id'] == "'12345678901234567890"
        for field in ('text', 'context', 'url', 'metadata'):
            assert row[field].startswith("'")
            assert row[field][1:] == fixture['original'][ident][columns.index(field)]
    assert next(row for row in rows if row['id'] == "'apostrophe")['text'] == "''already quoted"
    readme = (out / 'README.md').read_text(encoding='utf-8')
    assert '所有字符串' in readme and 'TEXT' in readme and 'JSONL' in readme


@pytest.mark.parametrize('value', ['=1+1', '+SUM(1)', '-42', '@cmd', '\t=1', '\r=1', "'literal", '', '普通正文', '12345678901234567890'])
def test_csv_escape_is_safe_and_reversible(value):
    escaped = data.csv_text(value)
    assert escaped.startswith("'") and escaped[1:] == value
    assert data.csv_text(None) == ''


def test_150_ids_duplicate_names_and_query_lower_bound(fixture):
    manifest = run(fixture)
    out = Path(manifest['output_directory'])
    definitions = jsonl(out / 'definitions.jsonl')
    assert len(definitions) == 150 and len({row['meme_id'] for row in definitions}) == 150
    first = next(row for row in definitions if row['meme_id'] == 'm001')
    duplicate = next(row for row in definitions if row['meme_id'] == 'm140')
    assert first['name'] == duplicate['name']
    assert first['annual_literal_candidate_records'] == 7
    assert duplicate['annual_literal_candidate_records'] == 0
    assert next(row for row in definitions if row['meme_id'] == 'm144')['annual_literal_candidate_records'] == 1
    queries = jsonl(out / 'queries.jsonl')
    assert len(queries) == 143 and len({row['query_id'] for row in queries}) == 143
    second = next(row for row in queries if row['query_id'] == 'q0002')
    assert second['recorded_query_observation_records_lower_bound'] == 1
    assert second['annual_exact_keyword_literal_candidate_records'] == 0
    row = next(row for row in jsonl(out / 'records.jsonl') if row['record']['id'] == 'legacy-null')
    assert row['derived']['batch_scope'] == 'legacy_non_campaign'
    assert row['derived']['recorded_query_ids_lower_bound'] == ['q0002']
    for name, expected in (('definitions', 150), ('queries', 143), ('source-gaps', 0)):
        with (out / (name + '.csv')).open(encoding='utf-8-sig', newline='') as handle:
            csv_rows = list(csv.DictReader(handle))
        assert len(csv_rows) == expected == manifest['files'][name + '.csv']['count']
        if name == 'definitions':
            assert {item['meme_id'][1:] for item in csv_rows} == {item['meme_id'] for item in definitions}
            assert csv_rows[0]['name'].startswith("'")
            assert json.loads(csv_rows[0]['query_ids'][1:]) == definitions[0]['query_ids']
        if name == 'queries':
            assert csv_rows[0]['keyword'] == "'term1"
    assert '| q0143 |' in (out / 'README.md').read_text(encoding='utf-8')


def test_manifest_hashes_counts_exclusive_fencing(fixture, monkeypatch):
    manifest = run(fixture)
    out = Path(manifest['output_directory'])
    for name, info in manifest['files'].items():
        raw = (out / name).read_bytes()
        assert len(raw) == info['bytes']
        assert hashlib.sha256(raw).hexdigest() == info['sha256']
        if info['format'] == 'jsonl':
            assert len(raw.decode().splitlines()) == info['count']
        if info['format'] == 'csv_reading_view':
            with (out / name).open(encoding='utf-8-sig', newline='') as handle:
                assert len(list(csv.DictReader(handle))) == info['count']
    raw = (out / 'manifest.json').read_bytes()
    assert (out / 'manifest.sha256').read_text().split()[0] == hashlib.sha256(raw).hexdigest()
    def forbidden(*args, **kwargs):
        raise AssertionError('existing output must fence before any source capture')
    monkeypatch.setattr(Path, 'read_bytes', forbidden)
    monkeypatch.setattr(data.audit, 'memory_snapshot', forbidden)
    with pytest.raises(FileExistsError):
        run(fixture)


def test_private_snapshot_has_no_reads_backup_or_connection_close(fixture, monkeypatch):
    original_snapshot = data.audit.memory_snapshot
    def forbidden(*args, **kwargs):
        raise AssertionError('pure internal report entry must not open input or rebackup')
    with original_snapshot(fixture['database']) as (con, info):
        monkeypatch.setattr(Path, 'read_bytes', forbidden)
        monkeypatch.setattr(data.audit, 'memory_snapshot', forbidden)
        result = report.coverage_report(database=fixture['database'], state_path=fixture['state_path'],
             catalog_path=fixture['catalog_path'], _snapshot=(con, info),
             _input_bytes=(fixture['raw'], fixture['raw_checkpoint']))
        assert result['publication_distribution']['within_window_records'] == 8
        assert con.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 19
        assert result['database_snapshot'] is info
        with pytest.raises(sqlite3.OperationalError, match='readonly'):
            con.execute("INSERT INTO analysis_runs VALUES ('bad','bad')")


@pytest.mark.parametrize('which', ['snapshot', 'inputs'])
def test_unpaired_private_capture_rejected_before_io(fixture, monkeypatch, which):
    def forbidden(*args, **kwargs):
        raise AssertionError('must reject before IO')
    monkeypatch.setattr(Path, 'read_bytes', forbidden)
    monkeypatch.setattr(data.audit, 'memory_snapshot', forbidden)
    kwargs = {'_snapshot': ('fake', {})} if which == 'snapshot' else {'_input_bytes': (b'{}', b'{}')}
    with pytest.raises(ValueError, match='provided_together'):
        report.coverage_report(database=fixture['database'], state_path=fixture['state_path'],
                               catalog_path=fixture['catalog_path'], **kwargs)


def test_empty_eligible_dataset_not_fake_completeness(fixture):
    con = sqlite3.connect(fixture['database'])
    con.execute("DELETE FROM records WHERE id IN ('first','last','legacy','legacy-null','utc-first','utc-last','csv-text','apostrophe')")
    con.commit()
    con.close()
    manifest = run(fixture)
    assert manifest['counts']['annual_records'] == manifest['counts']['literal_hit_relationships'] == 0
    assert manifest['counts']['records_by_batch_scope'] == {'campaign': 0, 'legacy_non_campaign': 0}
    assert manifest['counts']['annual_records_with_stored_literal_hits'] == 0
    assert manifest['counts']['annual_records_without_stored_literal_hits'] == 0
    assert manifest['records_by_date_by_batch_scope'] == {'all': {}, 'campaign': {}, 'legacy_non_campaign': {}}
    assert not manifest['window_complete'] and not manifest['nested_replies_complete']
    assert (fixture['root'] / 'export' / 'records.jsonl').read_bytes() == b''


def test_changed_scope_rejected_without_sql_and_partial_fence(fixture):
    catalog = json.loads(fixture['raw'])
    catalog[-1]['name'] = 'new-name'
    raw = json.dumps(catalog).encode()
    fixture['catalog_path'].write_bytes(raw)
    plan = progress.initial_state(catalog, progress._original_plan(catalog), catalog_sha256=hashlib.sha256(raw).hexdigest())
    fixture['state_path'].write_text(json.dumps({'plan': plan, 'runtime': {}}), encoding='utf-8')
    with pytest.raises(ValueError, match='139_names_143_queries'):
        run(fixture)
    assert fixture['backups'] == []
    assert not (fixture['root'] / 'export' / 'manifest.json').exists()
    with pytest.raises(FileExistsError):
        run(fixture)


def test_protected_gap_csv_jsonl_and_public_url_are_consistent(fixture):
    checkpoint = json.loads(fixture['raw_checkpoint'])
    plan = checkpoint['plan']
    plan['queries']['q0001']['candidate_threads'] = ['9']
    plan['threads']['9'] = {**progress._stream(), 'status': 'done', 'visible_end': True,
                           'reason': 'source_deleted'}
    checkpoint['runtime']['manual_source_deferrals'] = [{'thread_id': '9',
        'reason': progress.MANUAL_DEFERRED, 'automatic_retry_allowed': False,
        'note': '=untrusted public reason'}]
    fixture['state_path'].write_text(json.dumps(checkpoint), encoding='utf-8')
    before = fixture['state_path'].read_bytes()
    manifest = run(fixture)
    out = Path(manifest['output_directory'])
    gap, = jsonl(out / 'source-gaps.jsonl')
    with (out / 'source-gaps.csv').open(encoding='utf-8-sig', newline='') as handle:
        row, = list(csv.DictReader(handle))
    assert manifest['files']['source-gaps.csv']['count'] == manifest['files']['source-gaps.jsonl']['count'] == 1
    assert row['source_url'] == "'https://tieba.baidu.com/p/9"
    assert row['thread_id'] == "'9" and row['automatic_retry_allowed'] == 'False'
    assert json.loads(row['runtime_manual_deferrals'][1:]) == gap['runtime_manual_deferrals']
    assert gap['thread_id'] == '9' and gap['status'] == 'protected'
    assert gap['automatic_retry_allowed'] is False
    assert 'API28' not in row['reason']
    assert fixture['state_path'].read_bytes() == before


def test_source_changes_after_backup_do_not_split_dataset_and_coverage(fixture, monkeypatch):
    original = data.audit.memory_snapshot
    @contextmanager
    def changed_source(path):
        with original(path) as pair:
            source = sqlite3.connect(fixture['database'])
            row = list(fixture['original']['first'])
            row[0] = 'late-source-write'
            source.execute('INSERT INTO records VALUES (' + ','.join('?' * len(row)) + ')', row)
            source.execute('INSERT INTO hits VALUES (?,?,?,?,?)', ('late-source-write', 'm001', 'term1', 0, 5))
            source.commit()
            source.close()
            yield pair
    monkeypatch.setattr(data.audit, 'memory_snapshot', changed_source)
    manifest = run(fixture)
    out = Path(manifest['output_directory'])
    assert manifest['counts']['annual_records'] == 8
    assert manifest['counts']['literal_hit_relationships'] == 9
    assert manifest['counts']['database_tables_all_sources']['records'] == 19
    assert len(fixture['backups']) == 1
    assert 'late-source-write' not in {row['record']['id'] for row in jsonl(out / 'records.jsonl')}
    assert json.loads((out / 'coverage.json').read_bytes())['publication_distribution']['within_window_records'] == 8
    source = sqlite3.connect(fixture['database'])
    assert source.execute('SELECT COUNT(*) FROM records').fetchone()[0] == 20
    source.close()


def test_every_output_file_is_fsynced(fixture, monkeypatch):
    calls = []
    original = data.os.fsync
    def synced(fd):
        calls.append(fd)
        original(fd)
    monkeypatch.setattr(data.os, 'fsync', synced)
    manifest = run(fixture)
    assert len(calls) == len(list(Path(manifest['output_directory']).iterdir()))


def test_nonfinite_record_rejects_partial_export(fixture):
    source = sqlite3.connect(fixture['database'])
    source.execute('UPDATE records SET likes=? WHERE id=?', (float('inf'), 'first'))
    source.commit()
    source.close()
    with pytest.raises(ValueError):
        run(fixture)
    assert not (fixture['root'] / 'export' / 'manifest.json').exists()
    with pytest.raises(FileExistsError):
        run(fixture)


def test_nonfinite_json_is_rejected():
    with pytest.raises(ValueError):
        data._json({'invalid': float('inf')})


def test_default_report_parses_catalog_before_reading_checkpoint(fixture, monkeypatch):
    fixture['catalog_path'].write_bytes(b'{broken json')
    missing = fixture['root'] / 'missing-state.json'
    original_read = Path.read_bytes
    def checked_read(path):
        assert path != missing, 'bad catalog must be parsed before checkpoint read'
        return original_read(path)
    monkeypatch.setattr(Path, 'read_bytes', checked_read)
    with pytest.raises(json.JSONDecodeError):
        report.coverage_report(database=fixture['database'], state_path=missing,
                               catalog_path=fixture['catalog_path'])
    assert fixture['backups'] == []


def test_cli_requires_explicit_inputs_without_io(capsys):
    with pytest.raises(SystemExit) as result:
        data.main([])
    assert result.value.code == 2
