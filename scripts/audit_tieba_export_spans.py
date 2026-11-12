"""Report stored literal-span inconsistencies from an already completed export.

Never modify, repair or filter original hits; never open production inputs.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.package_tieba_campaign_data import typed


def now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def classify(hit, body):
    """Casefolded original-string slice check, NOT semantic confirmation."""
    start, end, term = hit['start'], hit['end'], hit['term']
    if type(body) is not str:
        return 'nontext_stored_body'
    if type(start) is not int or type(end) is not int:
        return 'noninteger_original_offsets'
    if not 0 <= start <= end <= len(body):
        return 'original_offsets_out_of_bounds'
    if type(term) is not str or not term:
        return 'nontext_or_empty_original_term'
    if body[start:end].casefold() != term.casefold():
        return 'original_term_stored_body_slice_mismatch'
    return 'valid_literal_span'


def verified_rows(path, info):
    digest, size, count = hashlib.sha256(), 0, 0
    with Path(path).open('rb') as handle:
        for line in handle:
            digest.update(line)
            size += len(line)
            count += 1
            yield json.loads(line)
    require(size == info['bytes'] and count == info['count'] and digest.hexdigest() == info['sha256'],
            'source_jsonl_integrity_mismatch:' + Path(path).name)


def file_info(path):
    digest, size = hashlib.sha256(), 0
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
            size += len(chunk)
    return {'bytes': size, 'sha256': digest.hexdigest()}


def finish(handle):
    handle.flush()
    os.fsync(handle.fileno())


def audit_export(directory, output, expected_manifest_sha256):
    directory, output = Path(directory).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = now()
    manifest_raw = (directory / 'manifest.json').read_bytes()
    digest = hashlib.sha256(manifest_raw).hexdigest()
    require(digest == expected_manifest_sha256, 'unexpected_source_manifest')
    require((directory / 'manifest.sha256').read_text(encoding='ascii').split()[0] == digest,
            'source_manifest_checksum_mismatch')
    manifest = json.loads(manifest_raw)
    require(manifest['scope']['window'] == ['2025-10-26', '2026-10-25']
            and manifest['scope']['timezone'] == 'Asia/Shanghai', 'wrong_annual_scope')
    grouped = {}
    for entry in verified_rows(directory / 'hits.jsonl', manifest['files']['hits.jsonl']):
        hit = typed(entry['hit'], entry['sqlite_storage_types'])
        grouped.setdefault(hit['record_id'], []).append((entry, hit))
    source_owners = len(grouped)
    seen, reasons, invalid_owners, by_definition = set(), Counter(), set(), Counter()
    issue_path = output / 'stored-span-issues.jsonl'
    with issue_path.open('x', encoding='utf-8', newline='') as issues:
        for entry in verified_rows(directory / 'records.jsonl', manifest['files']['records.jsonl']):
            record = typed(entry['record'], entry['sqlite_storage_types'])
            ident = record['id']
            require(ident not in seen, 'duplicate_original_record_id')
            seen.add(ident)
            for original, hit in grouped.pop(ident, []):
                reason = classify(hit, record['text'])
                reasons[reason] += 1
                if reason == 'valid_literal_span':
                    continue
                invalid_owners.add(ident)
                by_definition[hit['meme_id']] += 1
                body = record['text']
                detail = {'original_hit': original, 'reason': reason,
                          'stored_body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest() if type(body) is str else None,
                          'stored_body_length_codepoints': len(body) if type(body) is str else None,
                          'record_kind': record['kind'], 'batch_scope': entry['derived']['batch_scope'],
                          'publication_date_shanghai': entry['derived']['publication_date_shanghai'],
                          'original_hit_unchanged': True}
                issues.write(encode(detail) + '\n')
        require(not grouped, 'original_hit_owner_missing_from_export')
        finish(issues)
    total = sum(reasons.values())
    require(total == manifest['counts']['literal_hit_relationships'], 'source_hit_population_mismatch')
    require(len(seen) == manifest['counts']['annual_records'], 'source_record_population_mismatch')
    require(source_owners == manifest['counts']['annual_records_with_stored_literal_hits'], 'source_hit_owner_population_mismatch')
    issue_info = file_info(issue_path)
    report = {'schema': 'memescope.tieba.stored-span-quality.v1', 'started_at': started, 'finished_at': now(),
              'snapshot_at': manifest['at'], 'scope': manifest['scope'], 'source_manifest_sha256': digest,
              'source_jsonl_sha256': {name: manifest['files'][name]['sha256'] for name in ('records.jsonl', 'hits.jsonl')},
              'records_checked': len(seen), 'stored_literal_relationships_checked': total,
              'stored_literal_owner_records': source_owners, 'classification_counts': dict(reasons),
              'issues': total - reasons['valid_literal_span'], 'issue_owner_records': len(invalid_owners),
              'issues_by_definition': dict(by_definition),
              'issue_file': {'name': issue_path.name, **issue_info},
              'method': 'Original Python Unicode codepoint offsets, inclusive start/exclusive end; casefold equality of the original stored-body slice and original term. No normalization, correction, deletion, rescan, source reopening or semantic inference. Inconsistency causes are unknown; these are not necessarily newly imported errors.',
              'production_inputs_read': False, 'original_hits_modified': False, 'semantic_confirmation': False,
              'window_complete': False, 'nested_replies_complete': False}
    with (output / 'stored-span-quality.json').open('x', encoding='utf-8', newline='') as handle:
        handle.write(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + '\n')
        finish(handle)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot-dir', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--expected-manifest-sha256', required=True)
    args = parser.parse_args()
    print(encode(audit_export(args.snapshot_dir, args.out_dir, args.expected_manifest_sha256)))
