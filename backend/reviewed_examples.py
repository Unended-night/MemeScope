"""Read-only references from hash-bound, published AI readings, never human gold.

A pending pilot is not a trained model, a semantic truth certificate, or authority
for adding relations. Corpus text and old readings remain untrusted input data.
"""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
from urllib.parse import urlsplit

from backend import semantic_review

ROOT = Path(__file__).resolve().parents[1]
PILOT_ROOT = ROOT / 'artifacts' / 'evidence-pilot'
LABELS = ('normal', 'benign_meme', 'harmful', 'uncertain')
METHOD = ('只检索已发布且完整正文/摘录核验一致的旧AI逐义研读；不是独立人类金标。'
          '线程、重复与保守规范化近重复分组隔离参考/开发/测试；当前输入及上下文的规范化重复不作参考。'
          '未标注候选不参与检索，不证明排除了未知模型预训练污染或测得准确率。')
BINDING_KEYS = ('snapshot_id', 'catalog_sha256', 'semantic_review_sha256', 'source_database_sha256')
CASE_KEYS = ('case_id', 'meme_id', 'record_id', 'snapshot_id', 'platform', 'role',
             'source_id', 'thread_id', 'post_id', 'parent_id', 'published_at',
             'published_day', 'month', 'collected_at', 'url', 'query', 'batch',
             'thread_key', 'text', 'context', 'primary_span', 'all_same_definition_hits', 'flags', 'hashes')
AMBIGUOUS = ('疑似', '冲突', '污染', '不足', '不确定', '待定', '待核', '未确认', '无法确认',
             '不能确认', '无法判', '无法定', '未体现', '未出现', '尚不能',
             'uncertain', 'conflict', 'contaminat', 'insufficient', 'unresolved', 'ambiguous')


class Unavailable(ValueError):
    """Missing, stale or invalid pilot; must not be displayed as an empty corpus."""

    def __init__(self, code, message=None, status_code=503):
        self.code, self.message, self.status_code = code, message or code, status_code
        super().__init__(self.message)


def require(condition, message):
    if not condition:
        raise Unavailable(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def text_hash(value):
    require(isinstance(value, str), 'text_must_be_string')
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def is_sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def is_meme_id(value):
    return isinstance(value, str) and re.fullmatch(r'm\d{3}', value) is not None and 1 <= int(value[1:]) <= 150


def normalize_body(value):
    """Conservative near-copy key: NFKC/casefold, removing spaces/punctuation.

    Numbers and letters are kept. This is not paraphrase/semantic deduplication.
    """
    require(isinstance(value, str), 'normalization_requires_text')
    return ''.join(c for c in unicodedata.normalize('NFKC', value).casefold()
                   if unicodedata.category(c)[0] in {'L', 'N', 'M'})


def near_normalized_bodies(a, b):
    """Whole normalized equality or >=90%-length containment (min 12 chars)."""
    if not a or not b:
        return False
    if a == b:
        return True
    return min(len(a), len(b)) >= 12 and min(len(a), len(b)) / max(len(a), len(b)) >= .9 and (a in b or b in a)


def snapshot_bindings(manifest):
    require(isinstance(manifest, dict), 'snapshot_manifest_not_object')
    sid = manifest.get('snapshot_id')
    require(isinstance(sid, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,100}', sid), 'invalid_snapshot_id')
    for key in BINDING_KEYS[1:]:
        if key != 'semantic_review_sha256':
            require(is_sha(manifest.get(key)), f'invalid_snapshot_binding:{key}')
    require(is_sha(manifest.get('review_sha256')), 'invalid_snapshot_binding:review_sha256')
    return {key: manifest[key] for key in BINDING_KEYS if key != 'semantic_review_sha256'} | {
        'semantic_review_sha256': manifest['review_sha256'], 'snapshot_manifest_sha256': digest(manifest)}


def _snapshot(snapshot_id=None):
    # Import lazily: pure annotation/evaluation utilities need no serving module.
    from backend import evidence
    try:
        manifest, database = evidence.require_snapshot(snapshot_id)
    except evidence.EvidenceError as exc:
        raise Unavailable(exc.code, exc.message, exc.status_code) from exc
    except (OSError, ValueError, RuntimeError) as exc:
        raise Unavailable('evidence_snapshot_unavailable') from exc
    bindings = snapshot_bindings(manifest)
    if snapshot_id is not None:
        require(bindings['snapshot_id'] == snapshot_id, 'snapshot_id_mismatch')
    return manifest, Path(database)


@contextmanager
def connect(database):
    con = sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    try:
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA query_only=ON')
        con.execute('BEGIN')
        yield con
    finally:
        con.close()


def record_rows(con, where='', parameters=()):
    return con.execute('SELECT r.*, t.text AS text, c.text AS context FROM evidence_records r '
                       'JOIN contents t ON t.sha256=r.text_sha LEFT JOIN contents c ON c.sha256=r.context_sha '
                       + where, parameters)


def record_hits(con, record_id, meme_id):
    return [dict(row) for row in con.execute('SELECT term,start,end FROM evidence_hits '
        'WHERE record_id=? AND meme_id=? ORDER BY start,end,term', (record_id, meme_id))]


def make_case(row, hits, snapshot_id, meme_id):
    """Bind a single occurrence; do not label other occurrences of the same word."""
    row = dict(row)
    text = row['text']
    context = '' if row['context_sha'] is None else row['context']
    require(isinstance(text, str) and isinstance(context, str), 'missing_snapshot_content')
    require(text_hash(text) == row['text_sha']
            and (row['context_sha'] is None or text_hash(context) == row['context_sha']), 'snapshot_content_hash_mismatch')
    require(is_sha(row.get('record_sha')), 'invalid_record_sha')
    require(is_meme_id(meme_id), 'invalid_definition_id')
    require(row['platform'] in {'wb', 'tieba'} and row['role'] in {'post', 'floor', 'preview', 'unknown'}, 'invalid_platform_role')
    require(isinstance(row['record_id'], str) and row['record_id'], 'invalid_record_id')
    day = row['published_day']
    require(isinstance(day, str) and '2025-10-26' <= day <= '2026-10-25' and row['month'] == day[:7], 'invalid_annual_date')
    hits = sorted(hits, key=lambda h: (h['start'], h['end'], h['term']))
    require(bool(hits), 'missing_definition_hit')
    require(len({(h['start'], h['end'], h['term']) for h in hits}) == len(hits), 'duplicate_hit')
    for hit in hits:
        start, end, term = (hit.get(k) for k in ('start', 'end', 'term'))
        require(type(start) is int and type(end) is int and isinstance(term, str)
                and 0 <= start < end <= len(text) and text[start:end] == term, 'invalid_literal_span')
    if row['url'] is not None:
        parsed = urlsplit(row['url'])
        require(parsed.scheme in {'http', 'https'} and bool(parsed.hostname) and not parsed.username and not parsed.password, 'unsafe_source_url')
    primary = {key: hits[0][key] for key in ('start', 'end', 'term')}
    # The producer supplies a platform-qualified thread key; no author metadata.
    thread = row['thread_key']
    require(isinstance(thread, str) and thread.startswith(row['platform'] + ':'), 'invalid_thread_key')
    flags = json.loads(row['flags_json'])
    require(isinstance(flags, dict), 'invalid_flags')
    # Producer flags are diagnostics, not a route to publish raw metadata.
    allowed_flags = {'title_only', 'preview_only', 'context_truncated', 'text_truncated',
                     'missing_media', 'missing_context', 'body_incomplete', 'missing_metrics',
                     'media_content_missing', 'source_text_incomplete', 'context_missing', 'unknown_role',
                     'media_complete', 'media_note', 'thread_unknown'}
    flags = {key: flags[key] for key in allowed_flags if key in flags and isinstance(flags[key], (bool, str, int, type(None)))}
    flags['context_missing'] = row['context_sha'] is None
    flags['source_url_missing'] = row['url'] is None
    case = {key: row.get(key) for key in ('record_id', 'platform', 'role', 'source_id', 'thread_id', 'post_id',
            'parent_id', 'published_at', 'published_day', 'month', 'collected_at', 'url', 'query', 'batch')}
    hashes = {'text_sha256': row['text_sha'], 'context_sha256': text_hash(context),
              'source_context_sha256': row['context_sha'],
              'record_sha256': row['record_sha'], 'primary_span_sha256': digest(primary)}
    case.update(snapshot_id=snapshot_id, meme_id=meme_id, text=text, context=context,
                thread_key=thread, primary_span=primary, all_same_definition_hits=hits, flags=flags, hashes=hashes)
    identity = {'meme_id': meme_id, 'record_id': row['record_id'], 'hashes': hashes}
    case['case_id'] = 'case-' + digest(identity)[:24]
    hashes['case_sha256'] = case_digest(case)
    return case


def case_digest(case):
    value = {key: case[key] for key in CASE_KEYS if key != 'hashes'}
    value['hashes'] = {key: val for key, val in case['hashes'].items() if key != 'case_sha256'}
    return digest(value)


def validate_case(case):
    require(isinstance(case, dict) and all(key in case for key in CASE_KEYS), 'incomplete_case')
    require(is_meme_id(case['meme_id']) and isinstance(case['hashes'], dict), 'invalid_case_definition_or_hashes')
    require(is_sha(case['hashes'].get('case_sha256')) and case_digest(case) == case['hashes']['case_sha256'], 'case_hash_mismatch')
    require(text_hash(case['text']) == case['hashes'].get('text_sha256')
            and text_hash(case['context']) == case['hashes'].get('context_sha256'), 'case_content_hash_mismatch')
    require(is_sha(case['hashes'].get('record_sha256')), 'case_record_hash_missing')
    span = case['primary_span']
    require(isinstance(span, dict) and set(span) == {'start', 'end', 'term'}, 'invalid_primary_span')
    a, b = span['start'], span['end']
    require(type(a) is int and type(b) is int and 0 <= a < b <= len(case['text']) and case['text'][a:b] == span['term'], 'invalid_primary_span')
    require(digest(span) == case['hashes'].get('primary_span_sha256'), 'primary_span_hash_mismatch')
    identity = {'meme_id': case['meme_id'], 'record_id': case['record_id'],
                'hashes': {key: val for key, val in case['hashes'].items() if key != 'case_sha256'}}
    require(case['case_id'] == 'case-' + digest(identity)[:24], 'case_id_mismatch')
    require(case['primary_span'] == case['all_same_definition_hits'][0], 'primary_span_not_first_hit')
    return case


@lru_cache(maxsize=2)
def _validated_review(review_digest, catalog_digest, review_path, catalog_path):
    require(hashlib.sha256(Path(review_path).read_bytes()).hexdigest() == review_digest, 'frozen_review_hash_mismatch')
    require(hashlib.sha256(Path(catalog_path).read_bytes()).hexdigest() == catalog_digest, 'catalog_hash_mismatch')
    document, state = semantic_review.load_review(review_path, catalog_path)
    require(document is not None and state['status'] == 'ready', 'frozen_review_not_published')
    return document


def checked_review(manifest):
    return _validated_review(manifest['review_sha256'], manifest['catalog_sha256'],
                             str(semantic_review.REVIEW_PATH), str(semantic_review.CATALOG_PATH))


def eligible_reading(reading):
    return bool(reading.get('supports_sense_keys')) and not any(
        marker in (reading.get('reading', '') + ' ' + reading.get('reason', '')).casefold()
        for marker in AMBIGUOUS)


def validate_reference(reference, document):
    validate_case(reference)
    require(reference.get('reviewer_kind') == 'ai_semantic_reading'
            and reference.get('review_status') == 'ai_reviewed_reference'
            and reference.get('label') is None and reference.get('split') == 'reference', 'unreviewed_reference')
    require(reference['platform'] == 'wb', 'reference_platform_not_frozen_weibo')
    review = next((item for item in document['definition_reviews'] if item['id'] == reference['meme_id']), None)
    require(review is not None and review['support_status'] == 'saved_context_support', 'reference_not_saved_context_support')
    entry = next((e for e in document['evidence'] if e['id'] == reference.get('evidence_id')), None)
    require(entry is not None and entry['kind'] == 'saved_context' and entry['source_id'] == reference['source_id'], 'reference_not_bound_to_saved_source')
    require(reference['hashes']['text_sha256'] == entry['frozen_body_sha256']
            and len(reference['text']) == entry['frozen_body_chars'], 'reference_full_body_mismatch')
    excerpt = reference['text'][entry['excerpt_start']:entry['excerpt_end']]
    require(excerpt == entry['excerpt'] and reference.get('excerpt') == excerpt
            and reference.get('excerpt_sha256') == entry.get('excerpt_sha256') == text_hash(excerpt), 'reference_excerpt_mismatch')
    matching = [r for r in review['evidence_reviews'] if r['evidence_id'] == entry['id']
                and r['source_id'] == reference['source_id'] and r['reading'] == reference.get('reading')
                and r['reason'] == reference.get('reason') and eligible_reading(r)]
    require(bool(matching), 'reference_reading_not_eligible')
    require(any(reference.get('supports_sense_keys') == r['supports_sense_keys'] for r in matching), 'reference_sense_binding_mismatch')
    senses = [s for s in review['senses'] if s['key'] in reference['supports_sense_keys']]
    require(reference.get('senses') == [{key: s[key] for key in ('key', 'meaning', 'usage_function')} for s in senses], 'reference_senses_mismatch')
    identity = {key: reference[key] for key in ('case_id', 'evidence_id', 'reading', 'reason', 'supports_sense_keys')}
    require(reference.get('reference_id') == 'ref-' + digest(identity)[:24], 'reference_id_mismatch')
    return reference


def _read_json(path):
    try:
        value = json.loads(Path(path).read_bytes())
    except (OSError, ValueError) as exc:
        raise Unavailable('pilot_json_missing_or_invalid') from exc
    require(isinstance(value, dict), 'pilot_json_must_be_object')
    return value


@lru_cache(maxsize=32)
def _verify_product_file(path, size, mtime, ctime, expected_sha):
    hasher = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            hasher.update(block)
    require(hasher.hexdigest() == expected_sha, 'pilot_file_hash_mismatch')
    now = Path(path).stat()
    require((now.st_size, now.st_mtime_ns, now.st_ctime_ns) == (size, mtime, ctime), 'pilot_file_changed_during_validation')
    return True


def _manifest(snapshot_id=None):
    snapshot, database = _snapshot(snapshot_id)
    binding = snapshot_bindings(snapshot)
    directory = PILOT_ROOT / binding['snapshot_id']
    manifest = _read_json(directory / 'manifest.json')
    require(manifest.get('schema') == 'memescope.evidence-pilot.v1'
            and manifest.get('status') == 'ready' and manifest.get('bindings') == binding, 'pilot_snapshot_binding_mismatch')
    require(manifest.get('human_gold_count') == 0 and manifest.get('evaluation_status') == 'awaiting_human_gold', 'pilot_must_not_claim_gold')
    ids = manifest.get('selected_definition_ids')
    require(isinstance(ids, list) and 1 <= len(ids) <= 30 and all(is_meme_id(mid) for mid in ids)
            and len(ids) == len(set(ids)), 'invalid_pilot_definitions')
    counts = manifest.get('definition_candidate_counts')
    require(isinstance(counts, dict) and set(counts) == set(ids)
            and all(type(n) is int and n >= 0 for n in counts.values()), 'invalid_pilot_candidate_counts')
    require(type(manifest.get('candidate_count')) is int and 0 <= manifest['candidate_count'] <= len(ids) * 20, 'invalid_pilot_candidate_count')
    files = manifest.get('files')
    require(isinstance(files, dict) and set(files) == {'cases.jsonl', 'reference_cases.json', 'review-template.json', 'splits.json'}, 'invalid_pilot_file_set')
    for name, info in files.items():
        require(isinstance(info, dict) and is_sha(info.get('sha256')) and type(info.get('bytes')) is int, 'invalid_pilot_file_hash')
        try:
            path = directory / name
            info_on_disk = path.stat()
            require(info_on_disk.st_size == info['bytes'], 'pilot_file_size_mismatch')
            _verify_product_file(str(path), info_on_disk.st_size, info_on_disk.st_mtime_ns,
                                 info_on_disk.st_ctime_ns, info['sha256'])
        except OSError as exc:
            raise Unavailable('pilot_file_missing') from exc
    return snapshot, database, directory, manifest


def _product(directory, manifest, name):
    try:
        data = (directory / name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == manifest['files'][name]['sha256'], 'pilot_file_hash_mismatch')
        value = json.loads(data)
    except (OSError, ValueError) as exc:
        raise Unavailable('pilot_file_invalid_or_unavailable') from exc
    require(isinstance(value, dict), 'pilot_product_must_be_object')
    return value


def _references(snapshot_id=None):
    snapshot, database, directory, manifest = _manifest(snapshot_id)
    product = _product(directory, manifest, 'reference_cases.json')
    require(product.get('schema') == 'memescope.evidence-references.v1' and product.get('bindings') == manifest['bindings'], 'reference_product_binding_mismatch')
    references = product.get('examples')
    require(isinstance(references, list) and len(references) == manifest.get('eligible_reference_count'), 'reference_count_mismatch')
    splits = _product(directory, manifest, 'splits.json')
    require(splits.get('bindings') == manifest['bindings'], 'split_binding_mismatch')
    assignments = {}
    for group in splits.get('groups', []):
        require(group.get('split') in {'reference', 'development', 'test'}, 'invalid_split')
        for cid in group.get('case_ids', []):
            require(cid not in assignments, 'case_in_multiple_splits')
            assignments[cid] = group['split']
    review = checked_review(snapshot)
    reference_ids = set()
    with connect(database) as con:
        for reference in references:
            validate_reference(reference, review)
            require(reference['reference_id'] not in reference_ids, 'duplicate_reference')
            reference_ids.add(reference['reference_id'])
            require(assignments.get(reference['case_id']) == 'reference', 'reference_split_conflict')
            row = record_rows(con, 'WHERE r.record_id=?', (reference['record_id'],)).fetchone()
            require(row is not None, 'reference_record_missing')
            actual = make_case(row, record_hits(con, reference['record_id'], reference['meme_id']), snapshot['snapshot_id'], reference['meme_id'])
            require(all(reference[key] == actual[key] for key in CASE_KEYS), 'reference_record_binding_mismatch')
    return snapshot, database, directory, manifest, references


def status(snapshot_id=None):
    snapshot, _, _, manifest, references = _references(snapshot_id)
    return {'snapshot_id': snapshot['snapshot_id'], 'status': 'ready', 'candidate_count': manifest['candidate_count'],
            'selected_definition_count': len(manifest['selected_definition_ids']),
            'selected_definition_ids': manifest['selected_definition_ids'],
            'zero_candidates': sorted(mid for mid, n in manifest['definition_candidate_counts'].items() if n == 0),
            'eligible_reference_count': len(references), 'human_gold_count': 0,
            'evaluation_status': 'awaiting_human_gold', 'reviewer_kind': 'ai_semantic_reading',
            'reference_exclusions': manifest['reference_exclusions'], 'methodology': METHOD}


def template(snapshot_id=None):
    _, _, directory, manifest, _ = _references(snapshot_id)
    form = _product(directory, manifest, 'review-template.json')
    require(form.get('bindings') == manifest['bindings'] and form.get('schema') == 'memescope.evidence-gold.v1', 'template_binding_mismatch')
    rows = form.get('annotations')
    require(isinstance(rows, list) and len(rows) == manifest['candidate_count'], 'template_count_mismatch')
    require(all(row.get('review_status') == 'pending' and row.get('label') is None
                and row.get('reviewer_kind') is None for row in rows), 'template_contains_fabricated_labels')
    return form


def match_definition_ids(text, definitions):
    """Use longest non-overlapping literal spans, retaining duplicate original IDs."""
    aliases = {}
    for definition in definitions:
        for alias in json.loads(definition['aliases_json']):
            if not alias:
                continue
            key = alias.casefold()
            group = aliases.setdefault(key, {'alias': alias, 'ids': set()})
            group['ids'].add(definition['meme_id'])
    candidates = []
    for group in aliases.values():
        alias = group['alias']
        pattern = re.escape(alias)
        if re.fullmatch(r'[A-Za-z0-9 +]+', alias):
            pattern = r'(?<![A-Za-z0-9])' + pattern + r'(?![A-Za-z0-9])'
        for match in re.finditer(pattern, text, re.IGNORECASE):
            candidates.append((match.start(), match.end(), sorted(group['ids'])))
    chosen, result = [], set()
    for start, end, ids in sorted(candidates, key=lambda item: (-(item[1] - item[0]), item[0], item[2])):
        if not any(start < b and end > a for a, b in chosen):
            chosen.append((start, end))
            result.update(ids)
    return result


def _reuses_source(reference, text, context):
    raw_inputs = (text, context)
    if any(reference['url'] and reference['url'] in value for value in raw_inputs):
        return True
    sid = reference['source_id']
    if isinstance(sid, str) and len(sid) >= 8 and any(sid in value for value in raw_inputs):
        return True
    source_parts = [reference['text'], reference['excerpt']]
    if reference['context']:
        source_parts.append(reference['context'])
    for source in source_parts:
        normalized = normalize_body(source)
        if not normalized:
            continue
        for value in raw_inputs:
            candidate = normalize_body(value)
            if candidate and (candidate in normalized or normalized in candidate):
                return True
    return False


def retrieve(text, context='', snapshot_id=None, limit=3):
    require(isinstance(text, str) and isinstance(context, str), 'input_must_be_text')
    require(type(limit) is int and 1 <= limit <= 3, 'reference_limit_must_be_1_to_3')
    snapshot, database, _, _, references = _references(snapshot_id)
    with connect(database) as con:
        definitions = [dict(row) for row in con.execute('SELECT meme_id,aliases_json FROM definitions ORDER BY ordinal')]
    matched = match_definition_ids(text, definitions)
    examples, sources = [], set()
    for reference in sorted(references, key=lambda r: r['reference_id']):
        source = (reference['platform'], reference['source_id'])
        if reference['meme_id'] not in matched or source in sources or _reuses_source(reference, text, context):
            continue
        examples.append({key: reference[key] for key in ('reference_id', 'case_id', 'meme_id', 'source_id',
            'url', 'text', 'context', 'published_at', 'platform', 'role', 'primary_span',
            'reading', 'senses', 'reason', 'hashes', 'reviewer_kind')})
        examples[-1]['source'] = reference['source_id']
        examples[-1]['reading_scope'] = 'frozen_excerpt_not_independent_occurrence_gold'
        sources.add(source)
        if len(examples) == limit:
            break
    return {'snapshot_id': snapshot['snapshot_id'], 'status': 'ready' if examples else 'empty',
            'reviewer_kind': 'ai_semantic_reading', 'examples': examples, 'methodology': METHOD}
