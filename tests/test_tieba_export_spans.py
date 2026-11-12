from __future__ import annotations

import hashlib
import json
from pathlib import Path
import socket
import sqlite3

import pytest

from scripts import audit_tieba_export_spans as audit
from backend import store


@pytest.fixture(autouse=True)
def tmp_only(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    original_open, original_read = Path.open, Path.read_bytes

    def check(path):
        assert Path(path).resolve().is_relative_to(root), 'nonfixture file access'

    def guarded_open(path, *args, **kwargs):
        check(path)
        return original_open(path, *args, **kwargs)

    def guarded_read(path, *args, **kwargs):
        check(path)
        return original_read(path, *args, **kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError('production SQL/store/network forbidden')

    monkeypatch.setattr(Path, 'open', guarded_open)
    monkeypatch.setattr(Path, 'read_bytes', guarded_read)
    monkeypatch.setattr(sqlite3, 'connect', forbidden)
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    for name in ('connect', 'init_db', 'import_records', 'load_catalog', 'insert_records', 'insert_hits'):
        if hasattr(store, name):
            monkeypatch.setattr(store, name, forbidden)


def packed(row):
    types = {key: 'null' if value is None else 'integer' if type(value) is int else 'text'
             for key, value in row.items()}
    return row, types


def fixture_export(tmp_path):
    source = tmp_path / 'fake-export'
    source.mkdir()
    records = []
    for ident, body in [('fake-r1', '你好呀 人机'), ('fake-r2', 'AßB'), ('fake-r3', None)]:
        row, types = packed({'id': ident, 'text': body, 'kind': 'comment', 'batch': 'fake-campaign'})
        records.append({'record': row, 'sqlite_storage_types': types,
                        'derived': {'batch_scope': 'campaign', 'publication_date_shanghai': '2026-01-02'}})
    values = [('fake-r1', 4, 6, '人机'), ('fake-r1', 4, 6, '蚌埠'), ('fake-r1', -1, 6, '人机'),
              ('fake-r1', 'bad', 6, '人机'), ('fake-r2', 1, 2, 'ss'), ('fake-r3', 0, 1, '人机')]
    hits = []
    for ident, start, end, term in values:
        row, types = packed({'record_id': ident, 'meme_id': 'fake-m001', 'start': start, 'end': end, 'term': term})
        hits.append({'hit': row, 'sqlite_storage_types': types})
    files = {}
    for name, values in [('records.jsonl', records), ('hits.jsonl', hits)]:
        raw = ''.join(audit.encode(row) + '\n' for row in values).encode('utf-8')
        (source / name).write_bytes(raw)
        files[name] = {'bytes': len(raw), 'count': len(values), 'sha256': hashlib.sha256(raw).hexdigest()}
    manifest = {'at': '2026-01-03T00:00:00+00:00', 'synthetic_fixture': True,
                'scope': {'definitions': 150, 'distinct_names': 139, 'queries': 143,
                          'window': ['2025-10-26', '2026-10-25'], 'timezone': 'Asia/Shanghai'},
                'files': files, 'counts': {'annual_records': 3, 'literal_hit_relationships': 6,
                'annual_records_with_stored_literal_hits': 3}}
    raw = audit.encode(manifest).encode('utf-8')
    digest = hashlib.sha256(raw).hexdigest()
    (source / 'manifest.json').write_bytes(raw)
    (source / 'manifest.sha256').write_text(digest + '  manifest.json\n', encoding='ascii')
    return source, digest, hits


@pytest.mark.parametrize('body,start,end,term,expected', [
    ('人机', 0, 2, '人机', 'valid_literal_span'),
    ('AßB', 1, 2, 'ss', 'valid_literal_span'),
    ('ABC', 0, 3, 'abc', 'valid_literal_span'),
    ('人机', -1, 2, '人机', 'original_offsets_out_of_bounds'),
    ('人机', 1, 0, '人机', 'original_offsets_out_of_bounds'),
    ('人机', 0, 3, '人机', 'original_offsets_out_of_bounds'),
    ('人机', 0.0, 2, '人机', 'noninteger_original_offsets'),
    ('人机', False, 2, '人机', 'noninteger_original_offsets'),
    ('人机', 'bad', 2, '人机', 'noninteger_original_offsets'),
    ('人机', 0, 2, '', 'nontext_or_empty_original_term'),
    ('人机', 0, 2, None, 'nontext_or_empty_original_term'),
    ('人机', 0, 2, '蚌埠', 'original_term_stored_body_slice_mismatch'),
    (None, 0, 2, '人机', 'nontext_stored_body'),
])
def test_original_slice_classification(body, start, end, term, expected):
    assert audit.classify({'start': start, 'end': end, 'term': term}, body) == expected


def test_all_original_hits_preserved_and_reported(tmp_path):
    source, digest, original_hits = fixture_export(tmp_path)
    before = {path.name: path.read_bytes() for path in source.iterdir()}
    output = tmp_path / 'new-report'
    result = audit.audit_export(source, output, digest)
    assert result['records_checked'] == result['stored_literal_owner_records'] == 3
    assert result['stored_literal_relationships_checked'] == 6
    assert result['classification_counts']['valid_literal_span'] == 2
    assert result['issues'] == 4 and result['issue_owner_records'] == 2
    issues = [json.loads(line) for line in (output / 'stored-span-issues.jsonl').read_text(encoding='utf-8').splitlines()]
    assert [row['original_hit'] for row in issues] == [original_hits[i] for i in (1, 2, 3, 5)]
    assert all(row['original_hit_unchanged'] is True for row in issues)
    assert {path.name: path.read_bytes() for path in source.iterdir()} == before
    assert result['original_hits_modified'] is result['semantic_confirmation'] is False
    assert result['production_inputs_read'] is result['window_complete'] is result['nested_replies_complete'] is False
    assert result['issue_file'] == {'name': 'stored-span-issues.jsonl', **audit.file_info(output / 'stored-span-issues.jsonl')}
    assert json.loads((output / 'stored-span-quality.json').read_bytes()) == result


def test_existing_output_fence_precedes_source_access(tmp_path):
    output = tmp_path / 'existing'
    output.mkdir()
    with pytest.raises(FileExistsError):
        audit.audit_export(tmp_path / 'missing-source', output, '0' * 64)
    assert list(output.iterdir()) == []


def test_pinned_manifest_and_streamed_hash_reject_mutation(tmp_path):
    source, digest, _ = fixture_export(tmp_path)
    with pytest.raises(ValueError, match='unexpected_source_manifest'):
        audit.audit_export(source, tmp_path / 'wrong-pin', '0' * 64)
    with (source / 'hits.jsonl').open('ab') as handle:
        handle.write(b'\n')
    with pytest.raises(json.JSONDecodeError):
        audit.audit_export(source, tmp_path / 'corrupt-jsonl', digest)
    assert not (tmp_path / 'corrupt-jsonl' / 'stored-span-quality.json').exists()


def test_valid_json_mutation_fails_source_integrity(tmp_path):
    source, digest, _ = fixture_export(tmp_path)
    path = source / 'hits.jsonl'
    path.write_bytes(path.read_bytes().replace('蚌埠'.encode('utf-8'), '唐唐'.encode('utf-8')))
    with pytest.raises(ValueError, match='source_jsonl_integrity_mismatch:hits.jsonl'):
        audit.audit_export(source, tmp_path / 'mutated-jsonl', digest)
    assert not (tmp_path / 'mutated-jsonl' / 'stored-span-quality.json').exists()
