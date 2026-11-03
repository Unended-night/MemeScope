"""Offline OTHER-only derived saved-file excerpts, NOT raw HTTP receipts.

Pack checks the omitted complete source files and physical-LF row membership.
Verify needs only the frozen corpus ZIP and this evidence ZIP. It verifies the
included projections, NOT their membership in omitted original raw files.
Neither mode collects, imports, repairs, opens a database or accesses a service.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# Reuse the real immutable-corpus validator and hash implementation. No collector,
# database, browser or service functions are called by this module.
from scripts.package_weibo_year_evidence import corpus, sha

FORMAT = 'weibo-other-derived-excerpts-v1'
PREFIX = 'other-evidence/'
FILES = {'provenance.jsonl', 'excerpts.jsonl', 'README.md'}
SHANGHAI = timezone(timedelta(hours=8))  # Correct for the 2025-2026 corpus.
SOURCE_PATTERN = re.compile(
    r'data/crawler/([a-f0-9]{32})/output/'
    r'(weibo-search\.jsonl|weibo/jsonl/search_contents_(\d{4}-\d{2}-\d{2})\.jsonl)')
BOUNDARY = {
    'evidence_kind': 'DERIVED SAVED-FILE EXCERPTS',
    'raw_http_receipts': False,
    'pack_side_full_file_and_lf_membership_checked': True,
    'zip_only_proves_membership_in_omitted_raw_files': False,
    'per_item_observation_timestamp_available': False,
    'collected_at_is_fetch_or_commit_timestamp': False,
    'source_link_availability_checked': False,
    'independent_origin_attested': False,
    'meme_meaning_or_full_platform_coverage_attested': False,
}
SOURCE_KEYS = {'path', 'file_sha256', 'schema', 'lf_line_1based',
               'byte_offset_0based', 'byte_length_excluding_lf', 'raw_line_sha256_excluding_lf'}
PROVENANCE_KEYS = {'source_id', 'frozen_body_sha256', 'frozen_body_chars', 'frozen_batch',
                   'frozen_query', 'frozen_sample_source', 'published_date_shanghai',
                   'published_at', 'frozen_precision', 'body_row', 'publication_row',
                   'body_match', 'field_origins'}
MANIFEST_KEYS = {'format', 'source_bundle', 'source_bundle_sha256', 'source_generated_at',
                 'field_map_sha256', 'claim_boundary', 'summary', 'raw_files', 'sha256'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_keys(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected), label + ' schema differs')


def digest_string(value):
    require(isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) is not None,
            'Invalid SHA256 value')


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def _constant(_):
    raise ValueError('Non-finite JSON number')


def json_value(blob):
    return json.loads(blob, object_pairs_hook=_pairs, parse_constant=_constant)


def jsonl(blob):
    # A Unicode U+2028/U+2029 INSIDE text is not a record boundary.
    lines = blob.split(b'\n')
    if lines and not lines[-1]:
        lines.pop()
    require(all(line.strip() for line in lines), 'Blank/nonrecord physical JSONL row')
    return [json_value(line) for line in lines]


def jsonl_bytes(rows):
    return b''.join(json_bytes(row) + b'\n' for row in rows)


def source_path(value):
    require(isinstance(value, str), 'Not an allowed source path')
    match = SOURCE_PATTERN.fullmatch(value)
    require(match is not None, 'Not an allowed source path')
    if match[3]:
        date.fromisoformat(match[3])
    schema = 'native_feeds' if match[2] == 'weibo-search.jsonl' else 'mediacrawler_jsonl'
    return match[1], schema


def _not_link(path):
    return not path.is_symlink() and not getattr(path, 'is_junction', lambda: False)()


def load_source(name):
    """Only pack calls this function. Reject links/junctions and resolved escapes."""
    source_path(name)
    root = ROOT.resolve(strict=True)
    require(_not_link(ROOT), 'Source root is a symlink/junction')
    candidate = root
    for part in name.split('/'):
        candidate = candidate / part
        require(_not_link(candidate), 'Source path contains a symlink/junction')
    resolved = candidate.resolve(strict=True)
    require(resolved.is_relative_to(root / 'data' / 'crawler'), 'Source resolves outside ROOT')
    require(resolved.is_file(), 'Source is not a regular file')
    return resolved.read_bytes()


def checked_source(value):
    exact_keys(value, SOURCE_KEYS, 'Raw source reference')
    _, schema = source_path(value['path'])
    require(schema == value['schema'], 'Source path/schema mismatch')
    for key in ('file_sha256', 'raw_line_sha256_excluding_lf'):
        digest_string(value[key])
    for key, minimum in (('lf_line_1based', 1), ('byte_offset_0based', 0),
                         ('byte_length_excluding_lf', 1)):
        require(type(value[key]) is int and value[key] >= minimum, 'Invalid LF/byte reference')
    return value


def row_id(source):
    return sha(json_bytes(source))


def aware_instant(value):
    require(isinstance(value, str), 'Frozen instant must be a string')
    instant = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(instant.tzinfo is not None, 'Publication instant requires an offset')
    return instant.astimezone(timezone.utc)


def publication(payload, schema):
    """Return original clock interpretation; do not copy an inferred precision into frozen metadata."""
    if schema == 'native_feeds':
        text = payload['weibo']['created_at']
        require(isinstance(text, str), 'Native publication must be a string')
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', text):
            return date.fromisoformat(text).isoformat(), None, 'day'
        require(re.search(r'[T ]\d{2}:\d{2}(?::\d{2})?', text) is not None,
                'Unsupported native publication clock')
        instant = datetime.fromisoformat(text.replace('Z', '+00:00'))
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=SHANGHAI)
        precision = 'second' if re.search(r'[T ]\d{2}:\d{2}:\d{2}', text) else 'minute'
    else:
        epoch = payload['create_time']
        require(type(epoch) is int and epoch > 0, 'MediaCrawler epoch must be a positive integer')
        instant = datetime.fromtimestamp(epoch / 1000 if epoch > 100_000_000_000 else epoch,
                                         timezone.utc)
        rendered = aware_instant(payload['create_date_time'])
        require(rendered == instant, 'Epoch/rendered publication timestamps disagree')
        precision = 'second'
    return instant.astimezone(SHANGHAI).date().isoformat(), instant.astimezone(timezone.utc), precision


def payload_info(payload, schema, body):
    """Exact role-dependent projection schema: timestamp-only rows must not disclose body."""
    if schema == 'native_feeds':
        exact_keys(payload, {'keyword', 'weibo'}, 'Native excerpt')
        exact_keys(payload['weibo'], {'id', 'created_at'} | ({'text'} if body else set()), 'Native post')
        ident = payload['weibo']['id']
        text = payload['weibo'].get('text')
        query = payload['keyword']
    else:
        exact_keys(payload, {'note_id', 'create_time', 'create_date_time', 'source_keyword'}
                   | ({'content'} if body else set()), 'MediaCrawler excerpt')
        ident, text, query = payload['note_id'], payload.get('content'), payload['source_keyword']
    require(isinstance(ident, str) and re.fullmatch(r'[0-9]+', ident) is not None, 'Invalid source ID')
    require(isinstance(query, str), 'Query must be a string')
    if body:
        require(isinstance(text, str) and bool(text.strip()), 'Body witness requires nonempty raw text')
    day, instant, precision = publication(payload, schema)
    return ident, text, day, instant, precision


def project(raw, schema, body):
    # Do NOT serialize raw, author metadata, arbitrary fields or a fake empty body.
    if schema == 'native_feeds':
        p = raw['weibo']
        result = {'keyword': raw['keyword'], 'weibo': {k: p[k] for k in
                  ('id', 'created_at', 'text') if k != 'text' or body}}
    else:
        result = {k: raw[k] for k in ('note_id', 'create_time', 'create_date_time', 'source_keyword', 'content')
                  if k != 'content' or body}
    payload_info(result, schema, body)
    return result


def targets_from(posts):
    require(all(type(p.get('current_campaign')) is bool for p in posts), 'Frozen cohort flag is not boolean')
    require(len({p['source_id'] for p in posts}) == len(posts), 'Duplicate frozen source IDs')
    targets = {p['source_id']: p for p in posts if p['current_campaign'] is False}
    for p in targets.values():
        require(isinstance(p['text'], str) and p['text'] == p['text'].strip(), 'Frozen body is not normalized')
        require(p['published_precision'] in {'minute', 'second', 'unspecified'}, 'Unsupported frozen precision')
        dt = aware_instant(p['published_at'])
        require(dt.astimezone(SHANGHAI).date().isoformat() == p['published_date_shanghai'], 'Frozen day/instant mismatch')
    return targets


def frozen_fields(post):
    return {'source_id': post['source_id'], 'frozen_body_sha256': sha(post['text'].encode('utf-8')),
            'frozen_body_chars': len(post['text']), 'frozen_batch': post['batch'], 'frozen_query': post['query'],
            'frozen_sample_source': post['sample_source'], 'published_date_shanghai': post['published_date_shanghai'],
            'published_at': post['published_at'], 'frozen_precision': post['published_precision']}


def check_contents(posts, provenance, excerpts, raw_files):
    """ZIP-only semantic check. Raw membership claims are deliberately NOT treated as established here."""
    targets = targets_from(posts)
    require(len(provenance) == len(targets) and {p.get('source_id') for p in provenance} == set(targets),
            'Provenance does not exactly cover frozen OTHER source IDs')
    require(len({e.get('row_id') for e in excerpts}) == len(excerpts), 'Duplicate excerpt row IDs')
    by_row, by_location, actual_roles, source_names = {}, set(), defaultdict(set), set()
    require(isinstance(raw_files, list), 'Raw file index must be a list')
    indexed_files = {}
    for f in raw_files:
        exact_keys(f, {'path', 'sha256', 'bytes', 'physical_lf_rows'}, 'Raw file index')
        source_path(f['path']); digest_string(f['sha256'])
        require(f['path'] not in indexed_files, 'Duplicate raw file entry')
        require(type(f['bytes']) is int and f['bytes'] > 0 and type(f['physical_lf_rows']) is int
                and f['physical_lf_rows'] > 0, 'Invalid raw file dimensions')
        indexed_files[f['path']] = f
    for e in excerpts:
        exact_keys(e, {'row_id', 'source', 'roles', 'payload'}, 'Excerpt record')
        source = checked_source(e['source'])
        require(e['row_id'] == row_id(source), 'Excerpt row ID differs from source reference hash')
        location = (source['path'], source['lf_line_1based'])
        require(location not in by_location, 'Duplicate raw source row location')
        by_location.add(location)
        require(e['roles'] in (['body'], ['published_at'], ['body', 'published_at']), 'Invalid/duplicate excerpt roles')
        info = payload_info(e['payload'], source['schema'], 'body' in e['roles'])
        by_row[e['row_id']] = (e, info)
        source_names.add(source['path'])
        f = indexed_files.get(source['path'])
        require(f is not None and f['sha256'] == source['file_sha256'], 'Raw file SHA/index mismatch')
        require(source['lf_line_1based'] <= f['physical_lf_rows'] and
                source['byte_offset_0based'] + source['byte_length_excluding_lf'] <= f['bytes'],
                'LF/byte reference exceeds claimed source file')
    counts, match_counts, precisions = Counter(), Counter(), Counter()
    for p in provenance:
        exact_keys(p, PROVENANCE_KEYS, 'Provenance entry')
        target = targets[p['source_id']]
        require(all(type(p[k]) is type(v) and p[k] == v for k, v in frozen_fields(target).items()),
                'Provenance differs from frozen snapshot')
        require(p['body_row'] in by_row and p['publication_row'] in by_row, 'Missing referenced excerpt')
        b, bi = by_row[p['body_row']]; t, ti = by_row[p['publication_row']]
        require('body' in b['roles'] and 'published_at' in t['roles'], 'Excerpt role cannot satisfy reference')
        actual_roles[p['body_row']].add('body'); actual_roles[p['publication_row']].add('published_at')
        require(bi[0] == ti[0] == p['source_id'], 'Body/timestamp witness source ID mismatch')
        require(bi[1].strip() == target['text'], 'Body is not exact after documented outer strip')
        require(bi[2] == ti[2] == target['published_date_shanghai'], 'Publication day mismatch')
        require(ti[3] == aware_instant(target['published_at']), 'Publication instant mismatch')
        frozen_precision = target['published_precision']
        require(frozen_precision == 'unspecified' or ti[4] == frozen_precision, 'Frozen precision mismatch')
        mode = 'exact_raw_body' if bi[1] == target['text'] else 'outer_strip'
        require(p['body_match'] == mode, 'Selected body normalization claim differs')
        split = p['body_row'] != p['publication_row']
        require(p['field_origins'] == ('separate_raw_rows' if split else 'same_raw_row'), 'Field-origin claim differs')
        if split:
            require(frozen_precision == 'second' and ti[4] == 'second', 'Separate witness must preserve frozen seconds')
            require(source_path(t['source']['path'])[0] == target['batch'], 'Timestamp witness is not the frozen batch')
        match_counts[mode] += 1; precisions[frozen_precision] += 1
        counts['separate_publication_witnesses'] += int(split)
        counts['body_source_same_frozen_batch'] += int(source_path(b['source']['path'])[0] == target['batch'])
    require(set(actual_roles) == set(by_row), 'Unused excerpt records')
    require(source_names == set(indexed_files), 'Unused raw file entries')
    require(all(e['roles'] == sorted(actual_roles[e['row_id']]) for e in excerpts), 'Excerpt roles differ from exact usage')
    return {'snapshot_posts': len(posts), 'campaign_posts_outside_scope': len(posts) - len(targets),
            'other_posts': len(targets), 'body_matches': dict(sorted(match_counts.items())),
            'frozen_precision_counts': dict(sorted(precisions.items())),
            'body_source_same_frozen_batch': counts['body_source_same_frozen_batch'],
            'body_source_cross_frozen_batch': len(targets) - counts['body_source_same_frozen_batch'],
            'separate_publication_witnesses': counts['separate_publication_witnesses'],
            'excerpt_rows': len(excerpts), 'body_rows': sum('body' in e['roles'] for e in excerpts),
            'timestamp_only_rows': sum(e['roles'] == ['published_at'] for e in excerpts),
            'source_files': len(indexed_files)}


def readme(manifest):
    return (f'# OTHER-only derived saved-file excerpt evidence\n\n'
        f'Frozen corpus SHA256: {manifest["source_bundle_sha256"]}\n'
        f'Frozen generated_at: {manifest["source_generated_at"]}\n'
        f'OTHER posts: {manifest["summary"]["other_posts"]}\n\n'
        'Evidence kind: DERIVED SAVED-FILE EXCERPTS, NOT raw HTTP receipts.\n'
        'The pack step reopened each allowlisted complete saved JSONL file and checked its SHA256, '
        'physical LF row number, byte offset, byte length and original line SHA256 BEFORE field projection. '
        'Row hashes exclude only the LF delimiter (any CR remains). Unicode U+2028/U+2029 are not delimiters.\n\n'
        'CRITICAL LIMITATION: ZIP-only verification cannot independently prove that an included excerpt '
        'belongs to an omitted whole raw file or original row from the claimed fileSHA/lineSHA alone. '
        'Those are pack-side checked reference commitments, not portable cryptographic membership proofs. '
        'An independent reviewer needs the external original raw files to recheck membership. '
        'The included excerpt hashes prove integrity of the included projections only.\n\n'
        'Native BODY allowlist: keyword and weibo{id,text,created_at}. MediaCrawler BODY allowlist: '
        'note_id,content,create_time,create_date_time,source_keyword. Timestamp-only witnesses omit '
        'text/content entirely; they cannot satisfy body references. No author/profile/cookie/token/private '
        'config fields are included. Body/query text can itself contain public mentions or personal data; '
        'this is not an anonymity or comprehensive privacy certification.\n\n'
        'Raw body text is retained verbatim; matching permits only Python str.strip() on its outer Unicode '
        'whitespace. No inner-whitespace changes, nearest-body substitution, later body replacement or '
        'automatic precision upgrade is permitted. Manifest body counts describe SELECTED witnesses, '
        'not existence of another exact raw candidate. Frozen unspecified precision stays unspecified. '
        'Separate body/day and second-timestamp rows are field-level origins, not one co-observation.\n\n'
        'Per-item observation/fetch/commit timestamp is absent. collected_at is importer normalization '
        'time, not fetch/commit time. No claim is made that sources were fetched between archive timestamps. '
        'This package does not independently attest origin, current source-link availability, meme meaning, '
        'search completeness or full-platform coverage. No HTTP/CDP/browser/DB/import/replay/repair is used.\n\n'
        'Offline verification (only the two ZIPs; raw directory and mapping are not needed):\n'
        'python -B scripts/package_weibo_other_evidence.py verify <corpus.zip> <other-evidence.zip>\n').encode('utf-8')


def pack(corpus_path, field_map_path, output_path=None):
    corpus_path, field_map_path = Path(corpus_path), Path(field_map_path)
    posts, original, corpus_sha = corpus(corpus_path)
    targets = targets_from(posts)
    mapping_blob = field_map_path.read_bytes()
    mapping = jsonl(mapping_blob)
    require(len(mapping) == len(targets) and {m.get('source_id') for m in mapping} == set(targets),
            'Field map does not exactly cover frozen OTHER cohort')
    references, roles, entries = {}, defaultdict(set), []
    for m in mapping:
        target = targets[m['source_id']]
        for key, value in {'frozen_body_sha256': sha(target['text'].encode('utf-8')),
                           'frozen_body_chars': len(target['text']), 'frozen_batch': target['batch'],
                           'frozen_query': target['query'], 'frozen_sample_source': target['sample_source'],
                           'frozen_published_at': target['published_at'],
                           'frozen_published_date_shanghai': target['published_date_shanghai'],
                           'frozen_precision_KEEP_UNCHANGED': target['published_precision']}.items():
            require(type(m.get(key)) is type(value) and m.get(key) == value, 'Field map differs from frozen snapshot')
        ids = []
        for key, role in (('body_day_source', 'body'), ('published_at_source', 'published_at')):
            value = m[key]
            source = checked_source({k: value[k] for k in SOURCE_KEYS})
            ident = row_id(source); ids.append(ident)
            references[ident] = source; roles[ident].add(role)
        entries.append(frozen_fields(target) | {'body_row': ids[0], 'publication_row': ids[1],
                       'field_origins': 'same_raw_row' if ids[0] == ids[1] else 'separate_raw_rows'})
    # Build physical LF indexes once. No complete raw rows/files are serialized into evidence.
    raw_files, cache = [], {}
    for name in sorted({r['path'] for r in references.values()}):
        blob = load_source(name)
        digest = sha(blob)
        physical = blob.split(b'\n')
        if physical and not physical[-1]: physical.pop()
        indexed = []; offset = 0
        for line in physical:
            indexed.append((offset, line)); offset += len(line) + 1
        cache[name] = indexed
        raw_files.append({'path': name, 'sha256': digest, 'bytes': len(blob), 'physical_lf_rows': len(indexed)})
        require(all(r['file_sha256'] == digest for r in references.values() if r['path'] == name),
                'Complete raw source file SHA256 mismatch')
    excerpts = []
    for ident, source in sorted(references.items()):
        indexed = cache[source['path']]
        n = source['lf_line_1based']
        require(n <= len(indexed), 'Source LF row is missing')
        offset, line = indexed[n-1]
        require(offset == source['byte_offset_0based'] and len(line) == source['byte_length_excluding_lf']
                and sha(line) == source['raw_line_sha256_excluding_lf'], 'Physical LF row membership mismatch')
        raw = json_value(line)
        payload = project(raw, source['schema'], 'body' in roles[ident])
        excerpts.append({'row_id': ident, 'source': source, 'roles': sorted(roles[ident]), 'payload': payload})
    by_row = {e['row_id']: e for e in excerpts}
    for entry in entries:
        e = by_row[entry['body_row']]
        text = payload_info(e['payload'], e['source']['schema'], True)[1]
        entry['body_match'] = 'exact_raw_body' if text == targets[entry['source_id']]['text'] else 'outer_strip'
    entries.sort(key=lambda e: e['source_id'])
    summary = check_contents(posts, entries, excerpts, raw_files)
    manifest = {'format': FORMAT, 'source_bundle': corpus_path.name, 'source_bundle_sha256': corpus_sha,
                'source_generated_at': original['generated_at'], 'field_map_sha256': sha(mapping_blob),
                'claim_boundary': dict(BOUNDARY), 'summary': summary, 'raw_files': raw_files}
    files = {'provenance.jsonl': jsonl_bytes(entries), 'excerpts.jsonl': jsonl_bytes(excerpts),
             'README.md': readme(manifest)}
    manifest['sha256'] = {name: sha(blob) for name, blob in files.items()}
    output = Path(output_path) if output_path is not None else corpus_path.with_name(corpus_path.stem + '-other-excerpts-evidence.zip')
    # All semantic/membership checks precede exclusive creation; no replacing existing artifacts.
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, blob in files.items(): archive.writestr(PREFIX + name, blob)
        archive.writestr(PREFIX + 'manifest.json', json_bytes(manifest))
    return output


def verify(corpus_path, evidence_path):
    posts, original, corpus_sha = corpus(Path(corpus_path))
    with zipfile.ZipFile(evidence_path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), 'Duplicate ZIP entries')
        require(set(names) == {PREFIX + name for name in FILES | {'manifest.json'}},
                'Unexpected/missing ZIP entries (including traversal or unreferenced files)')
        require(all(not info.is_dir() and (info.external_attr >> 16) & 0o170000 != 0o120000
                    for info in archive.infolist()), 'ZIP directories/symlinks are not evidence')
        require(archive.testzip() is None, 'ZIP CRC mismatch')
        manifest = json_value(archive.read(PREFIX + 'manifest.json'))
        exact_keys(manifest, MANIFEST_KEYS, 'Manifest')
        require(manifest['format'] == FORMAT and json_bytes(manifest['claim_boundary']) == json_bytes(BOUNDARY),
                'Evidence claim boundary differs')
        require(manifest['source_bundle_sha256'] == corpus_sha and
                manifest['source_generated_at'] == original['generated_at'], 'Evidence belongs to another frozen snapshot')
        require(isinstance(manifest['source_bundle'], str) and '/' not in manifest['source_bundle']
                and '\\' not in manifest['source_bundle'], 'Invalid source bundle label')
        digest_string(manifest['field_map_sha256'])
        require(isinstance(manifest['sha256'], dict) and set(manifest['sha256']) == FILES, 'Manifest file hash set differs')
        files = {name: archive.read(PREFIX + name) for name in FILES}
        require(all(sha(blob) == manifest['sha256'][name] for name, blob in files.items()), 'Evidence member SHA256 mismatch')
        require(files['README.md'] == readme(manifest), 'README evidence limitations differ')
        summary = check_contents(posts, jsonl(files['provenance.jsonl']), jsonl(files['excerpts.jsonl']), manifest['raw_files'])
        require(json_bytes(summary) == json_bytes(manifest['summary']), 'Recomputed selected-witness summary differs')
    return {'evidence_bundle': str(evidence_path), 'source_bundle_sha256': corpus_sha,
            'source_generated_at': original['generated_at'], 'summary': summary,
            'all_other_bodies_exact_after_declared_outer_strip': True,
            'all_publication_days_and_frozen_instants_verified': True,
            'frozen_precision_labels_unchanged': True, 'no_unused_or_duplicate_evidence': True,
            'claim_boundary': dict(BOUNDARY),
            'raw_membership_verification': 'NOT independently verified from ZIPs: omitted full-file/line SHA commitments need external raw files; pack checked membership before projection',
            'verification_inputs': 'corpus ZIP and evidence ZIP only; no raw files, field map, DB or network'}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['pack', 'verify'])
    parser.add_argument('corpus', type=Path)
    parser.add_argument('evidence', type=Path, help='field-map JSONL for pack; excerpt ZIP for verify')
    parser.add_argument('--output', type=Path, help='exclusive new ZIP output (pack only)')
    args = parser.parse_args()
    require(args.action == 'pack' or args.output is None, '--output is pack-only')
    path = pack(args.corpus, args.evidence, args.output) if args.action == 'pack' else args.evidence
    print(json.dumps(verify(args.corpus, path), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
