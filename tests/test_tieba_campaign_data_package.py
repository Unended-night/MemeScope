"""Small, independently generated tmp/fake package regressions; no real corpus."""
import base64
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import zipfile

import pytest

from backend import store
from scripts import export_tieba_campaign_data as data
from scripts import package_tieba_campaign_data as package


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    calls = {'paths': [], 'sql': []}
    def check(path):
        path = Path(path).resolve()
        assert path.is_relative_to(root), 'non-tmp content access forbidden'
        calls['paths'].append(str(path))
    original_open, original_bytes, original_text = Path.open, Path.read_bytes, Path.read_text
    def tmp_open(path, *args, **kwargs):
        check(path)
        return original_open(path, *args, **kwargs)
    def tmp_bytes(path, *args, **kwargs):
        check(path)
        return original_bytes(path, *args, **kwargs)
    def tmp_text(path, *args, **kwargs):
        check(path)
        return original_text(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', tmp_open)
    monkeypatch.setattr(Path, 'read_bytes', tmp_bytes)
    monkeypatch.setattr(Path, 'read_text', tmp_text)
    connect = sqlite3.connect
    def tmp_connect(path, *args, **kwargs):
        value = str(path)
        if value != ':memory:':
            if value.startswith('file:'):
                from urllib.parse import unquote, urlparse
                check(unquote(urlparse(value).path).lstrip('/') if ':' in unquote(urlparse(value).path) else unquote(urlparse(value).path))
            else:
                check(path)
        calls['sql'].append(value)
        return connect(path, *args, **kwargs)
    monkeypatch.setattr(sqlite3, 'connect', tmp_connect)
    def forbidden(*args, **kwargs):
        raise AssertionError('global store or socket forbidden')
    for name in ('connect', 'init_db', 'import_records', 'load_catalog'):
        monkeypatch.setattr(store, name, forbidden)
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    return calls


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, allow_nan=True) + '\n', encoding='utf-8')


def jsonl(path, values):
    Path(path).write_text(''.join(json.dumps(value, ensure_ascii=False, allow_nan=True) + '\n' for value in values), encoding='utf-8')


def safe_csv(path, values, fields):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for value in values:
            writer.writerow({key: data.csv_text(value.get(key)) for key in fields})


def encoded(row):
    types = {}
    for key, value in row.items():
        types[key] = ('null' if value is None else 'blob' if type(value) is bytes else
                      'text' if type(value) is str else 'integer' if type(value) is int else 'real')
    return {key: data._json_value(value) for key, value in row.items()}, types


def record(ident, kind, date, batch):
    source = 'first_floor.time' if kind == 'post' else 'comment.time'
    pub = data.audit.publication({'value': date, 'source': source, 'timezone': 'Asia/Shanghai'}, kind)
    meta = {**pub, 'time_original': date, 'time_source': source,
            'source_timezone': pub['source_timezone'], 'time_missing': False,
            'unchanged_extra': '\tUnicode原字符串\n=不是公式执行'}
    raw, types = encoded({'id': ident, 'platform': 'tieba', 'data_mode': 'real', 'kind': kind,
        'published_at': pub['published_at'], 'metadata': json.dumps(meta, ensure_ascii=False, indent=2),
        'batch': batch, 'text': 'term1 公开文本\n', 'integer': 9007199254740993,
        'real': 1.25, 'nullable': None, 'blob': b'\x00\xffpublic\x80'})
    return {'record': raw, 'sqlite_storage_types': types, 'derived': {
        'publication_date_shanghai': pub['published_date_shanghai'],
        'publication_precision': pub['published_precision'], 'validated_original_publication': pub,
        'batch_scope': 'campaign' if batch == data.coverage.CAMPAIGN else 'legacy_non_campaign',
        'recorded_query_ids_lower_bound': ['q0001']}}


def hit(ident, meme_id, start, end):
    raw, types = encoded({'record_id': ident, 'meme_id': meme_id, 'term': 'term1', 'start': start, 'end': end})
    return {'hit': raw, 'sqlite_storage_types': types}


class Artifact:
    def __init__(self, root):
        self.root = root
        self.root.mkdir()
        self.catalog = [{'id': f'm{i:03}', 'name': f'fake-name-{i if i <= 139 else i-139}',
                         'aliases': [f'fake-term-{i if i <= 143 else i-143}']} for i in range(1, 151)]
        self.records = [record('9007199254740993', 'post', '2025-10-25T16:00:00Z', data.coverage.CAMPAIGN),
                        record("'original-id", 'comment', '2026-10-25T15:59:59Z', None)]
        # Invalid/NULL original spans are intentionally retained, not rejected or repaired.
        self.hits = [hit('9007199254740993', 'm001', -5, 999),
                     hit('9007199254740993', 'm002', 0, 2),
                     hit("'original-id", 'm001', None, None)]
        self.publish()

    def reseal(self):
        dump(self.root / 'manifest.json', self.manifest)
        (self.root / 'manifest.sha256').write_text(package.sha(self.root / 'manifest.json') + '  manifest.json\n', encoding='ascii')

    def refresh(self, name, *, count=None):
        info = self.manifest['files'][name]
        self.manifest['files'][name] = data._file_info(self.root / name,
            info['count'] if count is None else count, info['count_unit'], info['format'])
        self.reseal()

    def publish(self):
        owners = {row['hit']['record_id'] for row in self.hits}
        literal = defaultdict(set)
        for row in self.hits:
            literal[row['hit']['meme_id']].add(row['hit']['record_id'])
        self.definitions = [{'meme_id': row['id'], 'name': row['name'],
            'annual_literal_candidate_records': len(literal[row['id']])} for row in self.catalog]
        self.queries = [{'query_id': f'q{i:04}', 'keyword': f'fake-term-{i}'} for i in range(1, 144)]
        dates = Counter(row['derived']['publication_date_shanghai'] for row in self.records)
        kinds = Counter({'post': 0, 'comment': 0})
        scopes = Counter({'campaign': 0, 'legacy_non_campaign': 0})
        membership = Counter({'in_original_catalog': 0, 'outside_original_catalog': 0})
        ids = {row['id'] for row in self.catalog}
        for row in self.records:
            kinds[row['record']['kind']] += 1
            scopes[row['derived']['batch_scope']] += 1
        for row in self.hits:
            membership['in_original_catalog' if row['hit']['meme_id'] in ids else 'outside_original_catalog'] += 1
        dump(self.root / 'EXPORT-STARTED.json', {'synthetic_fixture': True})
        dump(self.root / 'catalog.json', self.catalog)
        dump(self.root / 'coverage.json', {'publication_distribution': {'within_window_records': len(self.records)}})
        (self.root / 'README.md').write_text('Synthetic artifact only; no production fixture.\n', encoding='utf-8')
        sources = {'records': self.records, 'hits': self.hits, 'definitions': self.definitions,
                   'queries': self.queries, 'source-gaps': []}
        files = {}
        for name, values in sources.items():
            jsonl(self.root / (name + '.jsonl'), values)
            fields = (data.CSV_FIELDS if name == 'records' else data.HIT_FIELDS if name == 'hits' else
                      list(values[0]) if values else ['thread_id', 'reason'])
            views = [{**row['record'], **row['derived']} for row in values] if name == 'records' else (
                    [row['hit'] for row in values] if name == 'hits' else values)
            safe_csv(self.root / (name + '.csv'), views, fields)
            files[name + '.jsonl'] = data._file_info(self.root / (name + '.jsonl'), len(values), name, 'jsonl')
            files[name + '.csv'] = data._file_info(self.root / (name + '.csv'), len(values), name, 'csv_reading_view')
        for name, count, fmt in [('EXPORT-STARTED.json', 1, 'json'), ('catalog.json', 150, 'json'),
                                 ('coverage.json', 1, 'json'), ('README.md', 1, 'markdown')]:
            files[name] = data._file_info(self.root / name, count, 'document', fmt)
        self.manifest = {'schema': data.SCHEMA, 'at': 'synthetic-not-a-production-snapshot',
            'scope': {'definitions': 150, 'distinct_names': 139, 'queries': 143,
                'window': ['2025-10-26', '2026-10-25'], 'timezone': 'Asia/Shanghai',
                'catalog_sha256': package.sha(self.root / 'catalog.json')},
            'batch': data.coverage.CAMPAIGN, 'window_complete': False, 'nested_replies_complete': False,
            'semantic_confirmation': False, 'export_artifacts_complete': True,
            'checkpoint_not_atomic_with_database': True, 'database_snapshot': {'backup_pages_per_step': 128},
            'counts': {'annual_records': len(self.records), 'literal_hit_relationships': len(self.hits),
                'annual_records_with_stored_literal_hits': len(owners),
                'annual_records_without_stored_literal_hits': len(self.records) - len(owners),
                'records_by_kind': dict(kinds), 'records_by_batch_scope': dict(scopes),
                'hits_catalog_membership': dict(membership)},
            'records_by_date_by_batch_scope': {'all': dict(dates)}, 'files': files}
        self.reseal()


@pytest.fixture
def artifact(tmp_path):
    return Artifact(tmp_path / 'fake-artifacts')


def test_sqlite_types_blob_null_and_original_metadata(isolated, tmp_path):
    con = sqlite3.connect(tmp_path / 'only-fake.sqlite3')
    try:
        con.execute('CREATE TABLE t(i INTEGER,r REAL,s TEXT,b BLOB,n)')
        con.execute('INSERT INTO t VALUES (?,?,?,?,?)', (9007199254740993, 1.25, "'=formula", b'\x00\xff', None))
        row, storage = next(data._typed_rows(con, 't'))
        decoded = package.typed({key: data._json_value(value) for key, value in row.items()}, storage)
        assert decoded == row
        assert storage == {'i': 'integer', 'r': 'real', 's': 'text', 'b': 'blob', 'n': 'null'}
    finally:
        con.close()


@pytest.mark.parametrize('value,kind', [(True, 'integer'), (1, 'text'), ('1', 'integer'),
    (1, 'real'), (False, 'real'), ('', 'null'), (None, 'text'), ({}, 'blob'),
    ({'sqlite_blob_base64': '%%%%'}, 'blob'), (1, 'unknown')])
def test_wrong_sqlite_type_rejected(value, kind):
    with pytest.raises((ValueError, TypeError)):
        package.typed({'value': value}, {'value': kind})


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf')])
def test_nonfinite_real_rejected(value):
    with pytest.raises(ValueError, match='sqlite_real_type_mismatch'):
        package.typed({'value': value}, {'value': 'real'})


def test_storage_keys_exact():
    with pytest.raises(ValueError, match='original_column_storage_map_mismatch'):
        package.typed({'original': None}, {'different': 'null'})


def test_tmp_fences(isolated, tmp_path):
    outside = tmp_path.parent / 'not-a-fixture'
    for method in ('open', 'read_bytes', 'read_text'):
        with pytest.raises(AssertionError, match='non-tmp'):
            getattr(outside, method)()
    with pytest.raises(AssertionError, match='non-tmp'):
        sqlite3.connect(outside)
    for fn in (store.connect, store.load_catalog, socket.create_connection):
        with pytest.raises(AssertionError, match='forbidden'):
            fn('not-used')
    with socket.socket() as sock:
        with pytest.raises(AssertionError, match='forbidden'):
            sock.connect(('127.0.0.1', 0))


def test_independent_valid_fixture_original_ids_hits_dates_and_types(artifact, isolated):
    before = {path.name: path.read_bytes() for path in artifact.root.iterdir()}
    result, names = package.validate(artifact.root)
    assert result['counts']['annual_records'] == 2
    assert result['observed_publication_days'] == 2
    assert result['counts']['hits_catalog_membership'] == {'in_original_catalog': 3, 'outside_original_catalog': 0}
    assert len(names) == result['source_files_validated'] == 16
    assert {row['record']['id'] for row in artifact.records} == {'9007199254740993', "'original-id"}
    assert [(row['hit']['start'], row['hit']['end']) for row in artifact.hits] == [(-5, 999), (0, 2), (None, None)]
    assert result['window_complete'] is result['nested_replies_complete'] is False
    assert isolated['sql'] == []
    assert before == {path.name: path.read_bytes() for path in artifact.root.iterdir()}


@pytest.mark.parametrize('population', ['no_hits', 'only_posts', 'only_comments', 'only_campaign', 'only_legacy', 'empty'])
def test_zero_category_population_preserved(artifact, population):
    if population in ('only_posts', 'only_comments'):
        kind = 'post' if population == 'only_posts' else 'comment'
        artifact.records = [record(row['record']['id'], kind, '2026-01-01', row['record']['batch']) for row in artifact.records]
    elif population in ('only_campaign', 'only_legacy'):
        batch = data.coverage.CAMPAIGN if population == 'only_campaign' else None
        artifact.records = [record(row['record']['id'], row['record']['kind'], '2026-01-01', batch) for row in artifact.records]
    elif population == 'no_hits':
        artifact.hits = []
    else:
        artifact.records, artifact.hits = [], []
    artifact.publish()
    result, _ = package.validate(artifact.root)
    assert result['counts'] == artifact.manifest['counts']
    assert set(result['counts']['records_by_kind']) == {'post', 'comment'}
    assert set(result['counts']['records_by_batch_scope']) == {'campaign', 'legacy_non_campaign'}
    assert set(result['counts']['hits_catalog_membership']) == {'in_original_catalog', 'outside_original_catalog'}


@pytest.mark.parametrize('issue,label', [
    ('manifest_sha', 'manifest_sha_mismatch'), ('file_bytes', 'artifact_hash_or_size_mismatch'),
    ('file_sha', 'artifact_hash_or_size_mismatch'), ('jsonl_count', 'jsonl_count_mismatch'),
    ('csv_count', 'csv_count_mismatch'), ('annual_count', 'annual_record_count_mismatch'),
    ('kind_population', 'record_population_mismatch'), ('date_population', 'own_publication_histogram_mismatch'),
    ('hit_count', 'literal_relationship_count_mismatch'), ('hit_owner_population', 'literal_owner_count_mismatch'),
    ('context_population', 'context_population_mismatch'), ('hit_membership', 'hit_catalog_membership_mismatch'),
    ('definition_population', 'definition_literal_population_mismatch'), ('same_snapshot', 'same_snapshot_coverage_mismatch'),
    ('scope', 'scope_count_mismatch'), ('window', 'window_mismatch'), ('backup', 'backup_step_mismatch'),
    ('completeness', 'unsupported_completeness_claim')])
def test_manifest_integrity_and_same_snapshot_population_rejection(artifact, issue, label):
    if issue == 'manifest_sha':
        (artifact.root / 'manifest.sha256').write_text('0' * 64, encoding='ascii')
    elif issue in ('file_bytes', 'file_sha', 'jsonl_count', 'csv_count'):
        info = artifact.manifest['files']['records.csv' if issue == 'csv_count' else 'records.jsonl']
        key = {'file_bytes': 'bytes', 'file_sha': 'sha256', 'jsonl_count': 'count', 'csv_count': 'count'}[issue]
        info[key] = '0' * 64 if key == 'sha256' else info[key] + 1
        artifact.reseal()
    elif issue == 'same_snapshot':
        dump(artifact.root / 'coverage.json', {'publication_distribution': {'within_window_records': 99}})
        artifact.refresh('coverage.json')
    elif issue == 'definition_population':
        artifact.definitions[0]['annual_literal_candidate_records'] += 1
        jsonl(artifact.root / 'definitions.jsonl', artifact.definitions)
        artifact.refresh('definitions.jsonl')
    else:
        m = artifact.manifest
        if issue == 'annual_count': m['counts']['annual_records'] += 1
        elif issue == 'kind_population': m['counts']['records_by_kind']['post'] += 1
        elif issue == 'date_population': m['records_by_date_by_batch_scope']['all']['2025-10-26'] += 1
        elif issue == 'hit_count': m['counts']['literal_hit_relationships'] += 1
        elif issue == 'hit_owner_population': m['counts']['annual_records_with_stored_literal_hits'] += 1
        elif issue == 'context_population': m['counts']['annual_records_without_stored_literal_hits'] += 1
        elif issue == 'hit_membership': m['counts']['hits_catalog_membership']['outside_original_catalog'] += 1
        elif issue == 'scope': m['scope']['queries'] = 142
        elif issue == 'window': m['scope']['window'][1] = '2026-10-26'
        elif issue == 'backup': m['database_snapshot']['backup_pages_per_step'] = 256
        elif issue == 'completeness': m['semantic_confirmation'] = True
        artifact.reseal()
    with pytest.raises(ValueError, match=label):
        package.validate(artifact.root)


@pytest.mark.parametrize('issue,label', [
    ('duplicate_record', 'duplicate_raw_record_id'), ('orphan_hit', 'orphan_exported_hit'),
    ('csv_original_id', 'csv_record_identity_mismatch'), ('unknown_query', 'unknown_query_attribution'),
    ('duplicate_definition', 'definition_identity_mismatch'), ('duplicate_query', 'query_identity_mismatch'),
    ('derived_date', 'derived_publication_mismatch'), ('before', 'untrusted_or_outside_publication'),
    ('after', 'untrusted_or_outside_publication'), ('parent_date', 'untrusted_or_outside_publication'),
    ('collected_date', 'untrusted_or_outside_publication'), ('missing_date', 'untrusted_or_outside_publication')])
def test_raw_id_hit_owner_and_own_publication_rejections(artifact, issue, label):
    if issue == 'duplicate_record':
        artifact.records[1]['record']['id'] = artifact.records[0]['record']['id']
        jsonl(artifact.root / 'records.jsonl', artifact.records)
        artifact.refresh('records.jsonl')
    elif issue == 'orphan_hit':
        artifact.hits[0]['hit']['record_id'] = 'not-an-exported-owner'
        jsonl(artifact.root / 'hits.jsonl', artifact.hits)
        artifact.refresh('hits.jsonl')
    elif issue == 'csv_original_id':
        rows = list(csv.DictReader((artifact.root / 'records.csv').open(encoding='utf-8-sig', newline='')))
        rows[0]['id'] = rows[0]['id'][1:]
        with (artifact.root / 'records.csv').open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=data.CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        artifact.refresh('records.csv')
    elif issue == 'duplicate_definition':
        artifact.definitions[1]['meme_id'] = artifact.definitions[0]['meme_id']
        jsonl(artifact.root / 'definitions.jsonl', artifact.definitions)
        artifact.refresh('definitions.jsonl')
    elif issue == 'duplicate_query':
        artifact.queries[1]['query_id'] = artifact.queries[0]['query_id']
        jsonl(artifact.root / 'queries.jsonl', artifact.queries)
        artifact.refresh('queries.jsonl')
    else:
        row = artifact.records[1]
        if issue == 'derived_date': row['derived']['publication_date_shanghai'] = '2026-01-01'
        elif issue == 'unknown_query': row['derived']['recorded_query_ids_lower_bound'] = ['q9999']
        elif issue in ('before', 'after'):
            artifact.records[1] = record(row['record']['id'], 'comment',
                '2025-10-25' if issue == 'before' else '2026-10-26', None)
        else:
            meta = json.loads(row['record']['metadata'])
            if issue == 'parent_date': meta['time_source'] = 'first_floor.time'
            elif issue == 'collected_date': meta['time_source'] = 'collected_at'
            elif issue == 'missing_date': meta['time_missing'] = True
            row['record']['metadata'] = json.dumps(meta)
        jsonl(artifact.root / 'records.jsonl', artifact.records)
        artifact.refresh('records.jsonl')
    with pytest.raises(ValueError, match=label):
        package.validate(artifact.root)


def test_existing_output_rejected_before_any_source_read(tmp_path, monkeypatch):
    existing = tmp_path / 'already-there'
    existing.mkdir()
    sentinel = existing / 'keep.txt'
    sentinel.write_text('unchanged', encoding='utf-8')
    def must_not_validate(*args):
        raise AssertionError('validation/read must not happen')
    monkeypatch.setattr(package, 'validate', must_not_validate)
    with pytest.raises(ValueError, match='existing_delivery_directory'):
        package.package(tmp_path / 'missing-source', existing)
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_package_checks_every_member_sha_and_crc_and_preserves_inputs(artifact, tmp_path, monkeypatch, isolated):
    before = {path.name: package.sha(path) for path in artifact.root.iterdir()}
    original_open = zipfile.ZipFile.open
    opened, bytes_read = [], Counter()
    class Stream:
        def __init__(self, stream, name): self.stream, self.name = stream, name
        def __enter__(self): return self
        def __exit__(self, *args): return self.stream.__exit__(*args)
        def read(self, size):
            value = self.stream.read(size)
            bytes_read[self.name] += len(value)
            return value
    def tracked_open(bundle, name, *args, **kwargs):
        stream = original_open(bundle, name, *args, **kwargs)
        if bundle.mode == 'r':
            opened.append(name)
            return Stream(stream, name)
        return stream
    monkeypatch.setattr(zipfile.ZipFile, 'open', tracked_open)
    result = package.package(artifact.root, tmp_path / 'delivery')
    expected = set(before) | {'artifact-validation.json'}
    assert set(opened) == expected and len(opened) == len(expected) == 17
    assert all(bytes_read[name] > 0 or name.startswith('source-gaps.') for name in expected)
    archive = Path(result['zip'])
    assert result['sha256'] == package.sha(archive) and result['zip_crc_verified'] is True
    assert archive.with_name(archive.name + '.sha256').read_text(encoding='ascii').split()[0] == result['sha256']
    assert before == {path.name: package.sha(path) for path in artifact.root.iterdir()}
    assert isolated['sql'] == []


def test_zip_crc_rejection_during_complete_member_read(artifact, tmp_path, monkeypatch):
    original_open = zipfile.ZipFile.open
    def crc_bad(bundle, name, *args, **kwargs):
        member = original_open(bundle, name, *args, **kwargs)
        if bundle.mode == 'r' and name == 'records.jsonl':
            member._expected_crc ^= 1
        return member
    monkeypatch.setattr(zipfile.ZipFile, 'open', crc_bad)
    output = tmp_path / 'crc-bad'
    with pytest.raises(zipfile.BadZipFile, match='CRC'):
        package.package(artifact.root, output)
    assert not (output / 'package-manifest.json').exists()


def test_source_change_after_validation_has_valid_zip_crc_but_sha_rejected(artifact, tmp_path, monkeypatch):
    original_validate = package.validate
    def changed(path):
        result = original_validate(path)
        (artifact.root / 'README.md').write_text('Changed after validation, with new valid ZIP CRC.\n', encoding='utf-8')
        return result
    monkeypatch.setattr(package, 'validate', changed)
    output = tmp_path / 'source-changed'
    with pytest.raises(ValueError, match='zip_member_sha_mismatch:README.md'):
        package.package(artifact.root, output)
    assert not (output / 'package-manifest.json').exists()
    with zipfile.ZipFile(output / 'tieba-year-20251026-20261025-snapshot.zip') as bundle:
        assert bundle.testzip() is None
