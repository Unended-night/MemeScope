"""Validate a completed annual export and package it; read exported files only."""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import audit_tieba_campaign as audit
from scripts import export_tieba_campaign_data as exporter


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def write_new(path, value):
    with Path(path).open('x', encoding='utf-8', newline='') as handle:
        handle.write(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + '\n')
        handle.flush()
        os.fsync(handle.fileno())


def rows(path):
    with Path(path).open(encoding='utf-8') as handle:
        for line in handle:
            yield json.loads(line)


def typed(row, storage):
    require(set(row) == set(storage), 'original_column_storage_map_mismatch')
    decoded = {}
    for column, value in row.items():
        kind = storage[column]
        if kind == 'blob':
            require(isinstance(value, dict) and set(value) == {'sqlite_blob_base64'}, 'blob_encoding_mismatch')
            value = base64.b64decode(value['sqlite_blob_base64'], validate=True)
        elif kind == 'text':
            require(type(value) is str, 'sqlite_text_type_mismatch')
        elif kind == 'integer':
            require(type(value) is int, 'sqlite_integer_type_mismatch')
        elif kind == 'real':
            require(type(value) is float and math.isfinite(value), 'sqlite_real_type_mismatch')
        elif kind == 'null':
            require(value is None, 'sqlite_null_type_mismatch')
        else:
            raise ValueError('unknown_sqlite_storage_type')
        decoded[column] = value
    return decoded


def validate(directory):
    directory = Path(directory).resolve()
    manifest_path = directory / 'manifest.json'
    manifest_hash = sha(manifest_path)
    require((directory / 'manifest.sha256').read_text(encoding='ascii').split()[0] == manifest_hash,
            'manifest_sha_mismatch')
    manifest = json.loads(manifest_path.read_bytes())
    scope = manifest['scope']
    require((scope['definitions'], scope['distinct_names'], scope['queries']) == (150, 139, 143), 'scope_count_mismatch')
    require(scope['window'] == ['2025-10-26', '2026-10-25'] and scope['timezone'] == 'Asia/Shanghai', 'window_mismatch')
    require(all(manifest[key] is False for key in ('window_complete', 'nested_replies_complete', 'semantic_confirmation')),
            'unsupported_completeness_claim')
    require(manifest['export_artifacts_complete'] is True and manifest['checkpoint_not_atomic_with_database'] is True,
            'export_capture_status_mismatch')
    require(manifest['database_snapshot']['backup_pages_per_step'] == 128, 'backup_step_mismatch')
    names = set(manifest['files']) | {'manifest.json', 'manifest.sha256'}
    require({path.name for path in directory.iterdir()} == names, 'unexpected_or_missing_export_file')
    for name, info in manifest['files'].items():
        require(Path(name).name == name and name not in ('.', '..'), 'nonflat_artifact_reference')
        path = directory / name
        require(path.is_file() and not path.is_symlink(), 'nonregular_artifact')
        require(path.stat().st_size == info['bytes'] and sha(path) == info['sha256'], 'artifact_hash_or_size_mismatch:' + name)
        if info['format'] == 'jsonl':
            require(sum(1 for _ in rows(path)) == info['count'], 'jsonl_count_mismatch:' + name)
        elif info['format'] == 'csv_reading_view':
            old_limit = csv.field_size_limit()
            try:
                csv.field_size_limit(2**31 - 1)
                with path.open(encoding='utf-8-sig', newline='') as handle:
                    require(sum(1 for _ in csv.DictReader(handle)) == info['count'], 'csv_count_mismatch:' + name)
            finally:
                csv.field_size_limit(old_limit)
    catalog = json.loads((directory / 'catalog.json').read_bytes())
    require(len(catalog) == 150 and len({row['id'] for row in catalog}) == 150, 'catalog_ids_mismatch')
    require(sha(directory / 'catalog.json') == scope['catalog_sha256'], 'captured_catalog_sha_mismatch')
    definitions = list(rows(directory / 'definitions.jsonl'))
    queries = list(rows(directory / 'queries.jsonl'))
    ids = {row['id'] for row in catalog}
    query_ids = {row['query_id'] for row in queries}
    require(len(definitions) == 150 and {row['meme_id'] for row in definitions} == ids, 'definition_identity_mismatch')
    require(len(queries) == len(query_ids) == 143, 'query_identity_mismatch')
    records, csv_ids, by_date = set(), set(), Counter()
    kinds = Counter({'post': 0, 'comment': 0})
    batches = Counter({'campaign': 0, 'legacy_non_campaign': 0})
    for entry in rows(directory / 'records.jsonl'):
        record = typed(entry['record'], entry['sqlite_storage_types'])
        derived = entry['derived']
        ident = record['id']
        require(ident not in records, 'duplicate_raw_record_id')
        require(record['platform'] == 'tieba' and record['data_mode'] == 'real', 'nonreal_or_foreign_record')
        day = audit._publication_day(record['kind'], record['published_at'], record['metadata'])
        require(day is not None and scope['window'][0] <= day <= scope['window'][1], 'untrusted_or_outside_publication')
        require(day == derived['publication_date_shanghai'], 'derived_publication_mismatch')
        batch = 'campaign' if record['batch'] == manifest['batch'] else 'legacy_non_campaign'
        require(batch == derived['batch_scope'], 'batch_scope_mismatch')
        require(set(derived['recorded_query_ids_lower_bound']) <= query_ids, 'unknown_query_attribution')
        records.add(ident)
        csv_ids.add(str(exporter.csv_text(ident)))
        by_date[day] += 1
        kinds[record['kind']] += 1
        batches[batch] += 1
    counts = manifest['counts']
    require(len(records) == counts['annual_records'], 'annual_record_count_mismatch')
    require(dict(by_date) == manifest['records_by_date_by_batch_scope']['all'], 'own_publication_histogram_mismatch')
    require(dict(kinds) == counts['records_by_kind'] and dict(batches) == counts['records_by_batch_scope'], 'record_population_mismatch')
    old_limit = csv.field_size_limit()
    try:
        csv.field_size_limit(2**31 - 1)
        with (directory / 'records.csv').open(encoding='utf-8-sig', newline='') as handle:
            csv_records = [row['id'] for row in csv.DictReader(handle)]
        require(len(csv_records) == len(records) and set(csv_records) == csv_ids, 'csv_record_identity_mismatch')
    finally:
        csv.field_size_limit(old_limit)
    hit_count, with_hits = 0, set()
    membership = Counter({'in_original_catalog': 0, 'outside_original_catalog': 0})
    literal = defaultdict(set)
    for entry in rows(directory / 'hits.jsonl'):
        hit = typed(entry['hit'], entry['sqlite_storage_types'])
        require(hit['record_id'] in records, 'orphan_exported_hit')
        hit_count += 1
        with_hits.add(hit['record_id'])
        membership['in_original_catalog' if hit['meme_id'] in ids else 'outside_original_catalog'] += 1
        literal[hit['meme_id']].add(hit['record_id'])
    require(hit_count == counts['literal_hit_relationships'], 'literal_relationship_count_mismatch')
    require(len(with_hits) == counts['annual_records_with_stored_literal_hits'], 'literal_owner_count_mismatch')
    require(len(records) - len(with_hits) == counts['annual_records_without_stored_literal_hits'], 'context_population_mismatch')
    require(dict(membership) == counts['hits_catalog_membership'], 'hit_catalog_membership_mismatch')
    for definition in definitions:
        require(definition['annual_literal_candidate_records'] == len(literal[definition['meme_id']]), 'definition_literal_population_mismatch')
    coverage = json.loads((directory / 'coverage.json').read_bytes())
    require(coverage['publication_distribution']['within_window_records'] == len(records), 'same_snapshot_coverage_mismatch')
    file_hashes = {name: info['sha256'] for name, info in manifest['files'].items()}
    file_hashes.update({'manifest.json': manifest_hash, 'manifest.sha256': sha(directory / 'manifest.sha256')})
    return {'at': audit._now(), 'snapshot_at': manifest['at'], 'scope': scope, 'counts': counts,
            'source_manifest_sha256': manifest_hash, 'source_files_validated': len(names),
            'source_file_sha256': file_hashes,
            'source_gaps': len(list(rows(directory / 'source-gaps.jsonl'))), 'observed_publication_days': len(by_date),
            'validation_scope': 'exported artifacts only; no production SQLite/checkpoint/profile/API reads; original hit spans preserved, not reinterpreted as semantic confirmation',
            'window_complete': False, 'nested_replies_complete': False}, names


def package(directory, output):
    output = Path(output).resolve()
    require(not output.exists(), 'existing_delivery_directory')
    result, names = validate(directory)
    directory = Path(directory).resolve()
    output.mkdir(parents=True, exist_ok=False)
    proof = output / 'validation.json'
    write_new(proof, result)
    archive = output / 'tieba-year-20251026-20261025-snapshot.zip'
    with archive.open('xb') as handle:
        with zipfile.ZipFile(handle, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as bundle:
            for name in sorted(names):
                bundle.write(directory / name, arcname=name)
            bundle.write(proof, arcname='artifact-validation.json')
        handle.flush()
        os.fsync(handle.fileno())
    expected_hashes = {**result['source_file_sha256'], 'artifact-validation.json': sha(proof)}
    with zipfile.ZipFile(archive) as bundle:
        require(set(bundle.namelist()) == names | {'artifact-validation.json'}, 'zip_member_mismatch')
        for name, expected_hash in expected_hashes.items():
            member_hash = hashlib.sha256()
            with bundle.open(name) as member:
                for chunk in iter(lambda: member.read(1024 * 1024), b''):
                    member_hash.update(chunk)
            require(member_hash.hexdigest() == expected_hash, 'zip_member_sha_mismatch:' + name)
    digest = sha(archive)
    with (output / (archive.name + '.sha256')).open('x', encoding='ascii') as handle:
        handle.write(digest + '  ' + archive.name + '\n')
        handle.flush()
        os.fsync(handle.fileno())
    package_info = {'at': audit._now(), 'zip': str(archive), 'bytes': archive.stat().st_size,
                    'sha256': digest, 'zip_crc_verified': True, 'snapshot_directory': str(directory),
                    'validation_sha256': sha(proof), 'snapshot_manifest_sha256': result['source_manifest_sha256']}
    write_new(output / 'package-manifest.json', package_info)
    return package_info


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot-dir', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.snapshot_dir, args.out_dir), ensure_ascii=False, allow_nan=False))
