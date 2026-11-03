"""Offline, fail-closed compiler for explicitly written AI semantic reviews.

No collection, database access, semantic inference or publishing. CLI outputs must
be explicit compiler-*.json files in artifacts/semantic-review-20261029.

Decision interface (the relations array is authoritative, never merged with proposals):
  {"relations": [{...all production edge fields..., "refs": {
      "source_ids": ["id", {"source_id": "id", "source_binding": {
          "excerpt_start": 0, "excerpt_end": 12, "frozen_body_sha256": "..."}}],
      "catalog_ids": ["m001"], "external_evidence_ids": ["parent-ext-id"]}}],
   "definition_external_evidence": {"m001": ["parent-ext-id"]}}
Direct evidence_ids are also allowed, but cannot be combined with refs. Existing
external IDs and compiler-generated IDs are listed in the validation report.
Source selectors may also name definition_id and packet; multiple unequal excerpts
always require an explicit selection. Original proposals are audit-only, including
unresolved sense placeholders. No decisions means zero compiled relations.

Optional --reading-resolutions accepts {"resolutions": [{"definition_id": "m001",
"source_id": "...", "select_variant_id": "reading-<hash from report>",
"reviewer": "explicit parent identity", "reason": "explicit selection rationale"}]}.
It selects an existing, hash-bound reading verbatim; all alternatives stay in audit.
It cannot create a replacement judgment or change a source excerpt.

Optional --review-replacements accepts {"format_version": 1, "replacements": [{
  "original": "review-a.json", "original_sha256": "...",
  "derived": "parent-review-a-adjudicated.json", "derived_sha256": "...",
  "audit": "parent-word-adjudication.json", "audit_sha256": "..."}]}.
All names are plain JSON basenames in the fixed artifact directory; --reviews
must replace exactly those original roles. Audits contain input_sha256 and
output_sha256 basename maps plus changes:{definition_id,field_path,before,after,
reason,adjudicator,decision:"accepted"}. Each before is checked against the pinned
original; nonoverlapping semantic patches must reconstruct the WHOLE derived JSON.
IDs, sense keys, sources/bindings, catalog records and raw proposals cannot change.
A shared audit must account for all its roles/outputs. v2 must be cumulative against
originals, not an implicit incremental chain. No replacements means strict defaults.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'artifacts' / 'semantic-review-20261029'
CATALOG_SHA256 = '272abd447e3fc76042a8252ec088214ce058047e605b801802b6f7b3c4ccd935'
A_SHA256 = '1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923'
FINAL_REVIEWS = {
    'review-a.json': (1, 75), 'recovery-b076-090.json': (76, 90),
    'recovery-c091-105.json': (91, 105), 'recovery-b106-120.json': (106, 120),
    'recovery-b121-135.json': (121, 135), 'parent-b136-150-part1.json': (136, 140),
    'recovery-b141-150.json': (141, 150),
}
BODY_FIELDS = ('source_id', 'url', 'published_at', 'published_date_shanghai',
               'published_precision', 'sample_source')
CONTEXT_FIELDS = BODY_FIELDS + ('frozen_body_sha256', 'frozen_body_chars',
    'excerpt_start', 'excerpt_end', 'excerpt_is_full_frozen_body', 'excerpt')
MATCH_FIELDS = ('matched_literal', 'matched_start', 'matched_end', 'selection_is_semantic_judgement')
BINDING_ALIASES = {'excerpt_chars': 'excerpt_chars', 'excerpt_sha256': 'excerpt_sha256',
    'full_body_hash_computed_from_displayed_text': 'frozen_body_sha256',
    'primary_frozen_body_sha256': 'frozen_body_sha256'}
AUXILIARY_BINDING_FIELDS = frozenset({'reading_artifact', 'reading_artifact_sha256',
    'primary_packet', 'primary_packet_sha256', 'section', 'date_precision_shown_in_reading',
    'original_minute_precision_not_read', 'same_source_primary_definition_ids'})
BINDING_FIELDS = frozenset(CONTEXT_FIELDS + MATCH_FIELDS + tuple(BINDING_ALIASES)) | AUXILIARY_BINDING_FIELDS | {
    'packet', 'packet_path', 'source_file', 'packet_sha256'}
LIMITATIONS = [
    'Structural validation and frozen-source verification are not semantic accuracy measurements.',
    'Judgments, senses, limits and corrections are copied, not independently semantically reviewed.',
    'Source IDs count original posts, not independent authors or statistically independent evidence.',
    'Mechanical and targeted contexts are not representative samples; literal counts are not sense counts.',
    'Full frozen body does not mean full platform post; images/video and live external pages were not accessed.',
    'External excerpts are supplied review material, not independently fetched or verified by this compiler.',
    'Candidate proposals are audit-only. Only the explicit authority file can supply compiled edges.',
    'No production file, service, database, catalog, packet or review draft is modified.',
]


class CompileError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise CompileError(message)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def strict_json(blob):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f'duplicate JSON key: {key}')
            result[key] = value
        return result
    return json.loads(blob, object_pairs_hook=pairs)


def production_validate(document, catalog, catalog_digest):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from backend.semantic_review import validate_review
    return validate_review(document, catalog, catalog_digest)


def path_label(path):
    path = Path(path).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


class Ledger:
    def __init__(self, report):
        self.report = report
        self.entries = report.setdefault('input_hashes', {})
        self.protected_paths = set()

    def blob(self, path, expected=None):
        path = Path(path).resolve()
        self.protected_paths.add(path_label(path))
        require(path.is_file(), f'missing input: {path_label(path)}')
        blob = path.read_bytes()
        self.record(path_label(path), sha(blob), len(blob), expected)
        return blob

    def record(self, label, digest, size, expected=None):
        previous = self.entries.get(label)
        row = {'sha256': digest, 'bytes': size}
        require(previous is None or previous == row, f'input changed during compilation: {label}')
        self.entries[label] = row
        require(expected is None or digest == expected, f'input hash mismatch: {label}: expected {expected}, got {digest}')

    def json(self, path, expected=None):
        return strict_json(self.blob(path, expected))

    def stream_digest(self, path, expected):
        path = Path(path).resolve()
        require(path.is_file(), f'missing input: {path_label(path)}')
        digest, size = hashlib.sha256(), 0
        with path.open('rb') as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b''):
                digest.update(chunk)
                size += len(chunk)
        self.record(path_label(path), digest.hexdigest(), size, expected)

    def audit_pointer(self, value, digest=None):
        path = (ROOT / value).resolve()
        require(path.is_relative_to(ROOT), f'input pointer outside workspace: {value}')
        self.blob(path, digest)
        return path_label(path)


def artifact_basename(name):
    require(isinstance(name, str) and name not in ('', '.', '..') and
            not any(char in name for char in '/\\:') and Path(name).name == name and
            Path(name).suffix == '.json', f'expected artifact JSON basename: {name!r}')
    path = ARTIFACTS / name
    require(not path.is_symlink() and path.resolve().parent == ARTIFACTS.resolve(),
            f'artifact path escape/symlink: {name}')
    return path


def valid_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(char in '0123456789abcdef' for char in value)


def review_role_ids(draft, role):
    lo, hi = FINAL_REVIEWS[role]
    expected = {f'm{i:03d}' for i in range(lo, hi+1)}
    rows = index_unique(draft.get('definition_reviews'), 'id', role)
    declared = draft.get('definition_ids')
    require(isinstance(declared, list) and len(declared) == len(expected) and
            set(declared) == set(rows) == expected, f'{role}: final review ID range mismatch')
    return rows


def audit_field(container, path):
    for key in path:
        if isinstance(container, list):
            require(type(key) is int and 0 <= key < len(container), 'audit path has invalid list index')
        else:
            require(isinstance(container, dict) and isinstance(key, str) and key in container,
                    'audit path names a missing/non-object field')
        container = container[key]
    return container


def semantic_patch_path(path):
    if not isinstance(path, list) or not path or not isinstance(path[0], str):
        return False
    root = path[0]
    index = len(path) >= 2 and type(path[1]) is int and path[1] >= 0
    if root in ('reading_summary', 'support_status'):
        return len(path) == 1
    if root == 'boundary_notes':
        return len(path) == 1 or (len(path) == 2 and index)
    if root in ('senses', 'proposed_corrections'):
        fields = ('meaning', 'usage_function') if root == 'senses' else ('field', 'proposal', 'reason')
        return len(path) == 1 or (index and (len(path) == 2 or (len(path) == 3 and path[2] in fields)))
    return root in ('evidence_reviews', 'supplementary_evidence_reviews') and index and len(path) == 3 and path[2] in ('reading', 'reason', 'supports_sense_keys')


def immutable_review_view(draft):
    """Keep identities, bindings, source metadata, sense keys, proposals and unknown fields."""
    frozen = deepcopy(draft)
    for review in frozen['definition_reviews']:
        for field in ('reading_summary', 'support_status', 'boundary_notes', 'proposed_corrections'):
            review.pop(field, None)
        for sense in review['senses']:
            for field in ('meaning', 'usage_function'):
                sense.pop(field, None)
        for field in ('evidence_reviews', 'supplementary_evidence_reviews'):
            for reading in review.get(field, []):
                for key in ('reading', 'reason', 'supports_sense_keys'):
                    reading.pop(key, None)
    return frozen


def reconstruct_review(original, derived, changes, role):
    original_rows = review_role_ids(original, role)
    derived_rows = review_role_ids(derived, role)
    rebuilt = deepcopy(original)
    rebuilt_rows = {row['id']: row for row in rebuilt['definition_reviews']}
    seen = defaultdict(list)
    for change in changes:
        require(isinstance(change, dict) and {'definition_id', 'field_path', 'before', 'after',
            'reason', 'adjudicator', 'decision'} <= set(change), 'incomplete explicit field adjudication')
        mid, path = change['definition_id'], change['field_path']
        require(mid in original_rows, 'audit change belongs to another original role')
        require(change['decision'] == 'accepted' and all(isinstance(change[k], str) and change[k].strip()
            for k in ('reason', 'adjudicator')), 'audit change lacks explicit accepted adjudication')
        require(semantic_patch_path(path), f'{mid}: audit path is not an allowed semantic field: {path}')
        require(not any(path[:len(old)] == old or old[:len(path)] == path for old in seen[mid]),
                f'{mid}: duplicate/overlapping audit paths')
        seen[mid].append(path)
        require(canonical(audit_field(original_rows[mid], path)) == canonical(change['before']),
                f'{mid}: audit before differs from original field')
        parent = audit_field(rebuilt_rows[mid], path[:-1])
        parent[path[-1]] = deepcopy(change['after'])
    require(canonical(rebuilt) == canonical(derived), f'{role}: derived object has unrecorded changes or differs from audit reconstruction')
    require(canonical(immutable_review_view(original)) == canonical(immutable_review_view(derived)),
            f'{role}: protected source/binding/id/sense key/proposal changed')
    for mid, row in derived_rows.items():
        keys = [sense['key'] for sense in original_rows[mid]['senses']]
        require(all(isinstance(sense.get(k), str) and sense[k].strip() for sense in row['senses']
                    for k in ('meaning', 'usage_function')), f'{mid}: invalid derived sense text')
        for field in ('evidence_reviews', 'supplementary_evidence_reviews'):
            for reading in row.get(field, []):
                values = reading.get('supports_sense_keys')
                require(isinstance(values, list) and all(key in keys for key in values), f'{mid}: derived reading names unknown sense key')
        require(isinstance(row.get('boundary_notes'), list) and all(isinstance(v, str) for v in row['boundary_notes']),
                f'{mid}: invalid derived boundaries')
        require(isinstance(row.get('proposed_corrections'), list) and all(isinstance(v, dict) and
            set(v) <= {'field', 'proposal', 'reason'} and all(isinstance(text, str) for text in v.values())
            for v in row['proposed_corrections']), f'{mid}: invalid derived semantic corrections')
    return derived


def load_review_inputs(paths, ledger, replacements_path=None, protected_outputs=()):
    """Explicit original-role replacement, never an implicit basename or hash bypass."""
    require(len(paths) == 7 and len({p.name for p in paths}) == 7, 'supply exactly seven final review files')
    replacements, audits, loaded, by_derived = [], {}, {}, {}
    protected = {Path(p).resolve() for p in protected_outputs}
    if replacements_path is not None:
        require(Path(replacements_path).absolute() == artifact_basename(Path(replacements_path).name).absolute(),
                'replacement manifest must be in the same artifact directory')
        manifest = ledger.json(replacements_path)
        require(isinstance(manifest, dict) and set(manifest) <= {'format_version', 'replacements'} and
                manifest.get('format_version', 1) == 1 and isinstance(manifest.get('replacements'), list) and
                manifest['replacements'], 'invalid explicit replacement manifest')
        replacements = manifest['replacements']
        for declaration in replacements:
            if isinstance(declaration, dict):
                for key in ('original', 'derived', 'audit'):
                    name = declaration.get(key)
                    if isinstance(name, str) and name and not any(char in name for char in '/\\:'):
                        ledger.protected_paths.add(path_label(ARTIFACTS / name))
        roles, names = set(), set()
        for entry in replacements:
            require(isinstance(entry, dict) and set(entry) == {'original', 'original_sha256', 'derived',
                'derived_sha256', 'audit', 'audit_sha256'}, 'replacement needs exactly six explicit binding fields')
            require(all(isinstance(entry[key], str) for key in ('original', 'derived', 'audit')), 'replacement filenames must be strings')
            require(entry['original'] in FINAL_REVIEWS, 'unknown original review role')
            require(entry['original'] not in roles, 'duplicate original review replacement')
            require(entry['derived'] not in FINAL_REVIEWS and entry['derived'] not in names, 'duplicate or original-name derived replacement')
            refs = [artifact_basename(entry[key]) for key in ('original', 'derived', 'audit')]
            ledger.protected_paths.update(path_label(p) for p in refs)
            require(len({p.resolve() for p in refs}) == 3, 'replacement original/derived/audit paths must differ')
            require(not protected & {p.resolve() for p in refs}, 'output collides with a transitive replacement input')
            require(all(valid_digest(entry[key+'_sha256']) for key in ('original', 'derived', 'audit')), 'invalid replacement SHA256')
            roles.add(entry['original'])
            names.add(entry['derived'])
            by_derived[entry['derived']] = entry
        expected_names = set(FINAL_REVIEWS) - roles | names
        require({p.name for p in paths} == expected_names, 'reviews must use exactly the explicitly authorized replacements')
        require(all(p.absolute() == artifact_basename(p.name).absolute() for p in paths), 'replacement reviews must stay in the same artifact directory')
        for entry in replacements:
            role = entry['original']
            original = ledger.json(artifact_basename(role), entry['original_sha256'])
            require(role != 'review-a.json' or entry['original_sha256'] == A_SHA256, 'original review-a fixed SHA256 pin mismatch')
            review_role_ids(original, role)
            derived = ledger.json(artifact_basename(entry['derived']), entry['derived_sha256'])
            audit = ledger.json(artifact_basename(entry['audit']), entry['audit_sha256'])
            require(isinstance(audit, dict) and isinstance(audit.get('changes'), list) and audit['changes'] and
                isinstance(audit.get('input_sha256'), dict) and isinstance(audit.get('output_sha256'), dict), 'invalid field adjudication audit')
            require(audit['input_sha256'].get(role) == entry['original_sha256'] and
                audit['output_sha256'].get(entry['derived']) == entry['derived_sha256'], 'audit original/derived SHA256 binding mismatch')
            if 'change_count' in audit:
                require(type(audit['change_count']) is int and audit['change_count'] == len(audit['changes']), 'audit change_count mismatch')
            audits[entry['audit']] = audit
            loaded[role] = (original, derived)
        for audit_name, audit in audits.items():
            entries = [entry for entry in replacements if entry['audit'] == audit_name]
            authorized_ids = set().union(*(set(review_role_ids(loaded[entry['original']][0], entry['original'])) for entry in entries))
            require(all(isinstance(change, dict) and isinstance(change.get('definition_id'), str) and change['definition_id'] in authorized_ids
                        for change in audit['changes']), 'audit contains changes for an unauthorized/unmapped original role')
            require(audit['output_sha256'] == {entry['derived']: entry['derived_sha256'] for entry in entries}, 'audit outputs must exactly match authorized replacements')
            for name in audit['input_sha256']:
                if isinstance(name, str) and name and not any(char in name for char in '/\\:'):
                    ledger.protected_paths.add(path_label(ARTIFACTS / name))
            dependency_paths = [artifact_basename(name) for name in audit['input_sha256']]
            ledger.protected_paths.update(path_label(p) for p in dependency_paths)
            require(not protected & {p.resolve() for p in dependency_paths}, 'output collides with audit dependency')
            for name, digest in audit['input_sha256'].items():
                require(valid_digest(digest), 'invalid audit dependency SHA256')
                ledger.blob(artifact_basename(name), digest)
        for entry in replacements:
            role = entry['original']
            original, derived = loaded[role]
            own_ids = set(review_role_ids(original, role))
            changes = [change for change in audits[entry['audit']]['changes'] if change['definition_id'] in own_ids]
            require(changes, 'replacement has no explicitly adjudicated changes')
            reconstruct_review(original, derived, changes, role)
        ledger.report['review_replacements'] = {'manifest': path_label(replacements_path),
            'manifest_sha256': ledger.entries[path_label(replacements_path)]['sha256'],
            'roles': deepcopy(replacements), 'audits': deepcopy(audits),
            'change_count': sum(len(audit['changes']) for audit in audits.values()),
            'whole_object_reconstruction_verified': True, 'immutable_identity_and_proposals_verified': True}
    else:
        require({p.name for p in paths} == set(FINAL_REVIEWS), 'supply exactly seven final review files; unauthorized renamed/derived input')
    result = []
    for path in paths:
        entry = by_derived.get(path.name)
        role = entry['original'] if entry else path.name
        draft = ledger.json(path, entry['derived_sha256'] if entry else A_SHA256 if role == 'review-a.json' else None)
        review_role_ids(draft, role)
        result.append((path_label(path), ledger.entries[path_label(path)]['sha256'], draft))
    return result


def index_unique(rows, key, label):
    require(isinstance(rows, list), f'{label}: expected list')
    result = {}
    for row in rows:
        require(isinstance(row, dict) and isinstance(row.get(key), str) and row[key], f'{label}: missing {key}')
        require(row[key] not in result, f'{label}: duplicate {key} {row[key]}')
        result[row[key]] = row
    return result


def evidence_identity(context):
    return [context['source_id'], context['excerpt_start'], context['excerpt_end'],
            context['frozen_body_sha256'], sha(context['excerpt'].encode('utf-8'))]


def context_id(context):
    return 'ctx-' + sha(canonical(evidence_identity(context)))


def verify_context(context, post):
    sid = context.get('source_id')
    require(isinstance(post.get('text'), str), f'{sid}: original body is not text')
    body = post['text']
    for key in BODY_FIELDS:
        require(context.get(key) == post.get(key) and key in post, f'{sid}: original metadata mismatch: {key}')
    require(context.get('frozen_body_sha256') == sha(body.encode('utf-8')), f'{sid}: original body hash mismatch')
    require(type(context.get('frozen_body_chars')) is int and context['frozen_body_chars'] == len(body), f'{sid}: original body length mismatch')
    start, end = context.get('excerpt_start'), context.get('excerpt_end')
    require(type(start) is int and type(end) is int and 0 <= start < end <= len(body), f'{sid}: invalid excerpt offsets')
    require(context.get('excerpt') == body[start:end], f'{sid}: excerpt does not match original slice')
    require(type(context.get('excerpt_is_full_frozen_body')) is bool and context['excerpt_is_full_frozen_body'] == (start == 0 and end == len(body)), f'{sid}: false full-body flag')
    if any(key in context for key in ('matched_start', 'matched_end', 'matched_literal')):
        lo, hi = context.get('matched_start'), context.get('matched_end')
        require(type(lo) is int and type(hi) is int and start <= lo < hi <= end, f'{sid}: invalid literal match offsets')
        require(body[lo:hi] == context.get('matched_literal'), f'{sid}: literal match slice mismatch')


def verify_archive(bundle, manifest, candidates, ledger):
    """Stream all physical JSONL records; retain no unrelated full bodies."""
    ledger.stream_digest(bundle, manifest['source_bundle_sha256'])
    by_source = defaultdict(list)
    for candidate in candidates:
        by_source[candidate['context']['source_id']].append(candidate['context'])
    seen, found, body_scopes = set(), set(), Counter()
    with zipfile.ZipFile(bundle) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), 'duplicate archive member names')
        def member(name):
            blob = archive.read(name)
            ledger.record(path_label(bundle) + '!' + name, sha(blob), len(blob))
            return strict_json(blob)
        frozen = member('weibo-year/manifest.json')
        annual = member('weibo-year/annual-report.json')
        digest, size = hashlib.sha256(), 0
        with archive.open('weibo-year/posts.jsonl') as handle:
            for line in handle:
                digest.update(line)
                size += len(line)
                if not line.strip():
                    continue
                post = strict_json(line)
                sid = post.get('source_id')
                require(isinstance(sid, str) and sid and sid not in seen, f'duplicate/invalid original source_id: {sid}')
                seen.add(sid)
                require(post.get('data_mode') == 'real', f'{sid}: original post is not real data')
                require(isinstance(post.get('text'), str), f'{sid}: missing original text')
                if sid in by_source:
                    for context in by_source[sid]:
                        verify_context(context, post)
                    found.add(sid)
                    body_scopes[str(post.get('body_truncated'))] += 1
        ledger.record(path_label(bundle) + '!weibo-year/posts.jsonl', digest.hexdigest(), size, manifest['post_jsonl_sha256'])
    require(len(seen) == manifest['posts'] == annual['summary']['sample_posts'] == frozen['summary']['sample_posts'], 'frozen corpus post count mismatch')
    require(found == set(by_source), f'candidate source IDs absent from original archive: {sorted(set(by_source)-found)}')
    for field in ('start_date', 'end_date', 'time_zone', 'generated_at'):
        require(frozen[field] == annual[field], f'archive snapshot mismatch: {field}')
    require(frozen['generated_at'] == manifest['source_cutoff'], 'manifest source cutoff mismatch')
    snapshot = {key: frozen[key] for key in ('start_date', 'end_date', 'time_zone')}
    snapshot.update(sample_posts=len(seen), source_bundle_sha256=manifest['source_bundle_sha256'],
                    generated_at=frozen['generated_at'])
    ledger.report['archive_verification'] = {'all_source_ids_unique': True, 'posts_streamed': len(seen),
        'candidate_sources_verified': len(found), 'original_body_hashes_and_slices_verified': True,
        'original_metadata_verified': True, 'related_original_body_truncated_flags': dict(body_scopes)}
    return snapshot, annual


class ContextRegistry:
    def __init__(self, candidates, ledger=None):
        self.candidates = candidates
        self.ledger = ledger
        self.by_source = defaultdict(list)
        self.evidence = {}
        for candidate in candidates:
            context = candidate['context']
            self.by_source[context['source_id']].append(candidate)
            eid = context_id(context)
            entry = {key: deepcopy(context[key]) for key in CONTEXT_FIELDS}
            entry.update(id=eid, kind='saved_context', excerpt_sha256=sha(context['excerpt'].encode('utf-8')))
            entry['candidate_bindings'] = []
            if eid in self.evidence:
                previous = {k: v for k, v in self.evidence[eid].items() if k != 'candidate_bindings'}
                require(previous == {k: v for k, v in entry.items() if k != 'candidate_bindings'}, f'{eid}: inconsistent candidate metadata')
            else:
                self.evidence[eid] = entry
            self.evidence[eid]['candidate_bindings'].append(deepcopy(candidate))

    def binding_matches(self, candidate, binding):
        context = candidate['context']
        expected = dict(context, excerpt_chars=len(context['excerpt']), excerpt_sha256=sha(context['excerpt'].encode('utf-8')))
        for key in CONTEXT_FIELDS + MATCH_FIELDS + tuple(BINDING_ALIASES):
            target = BINDING_ALIASES.get(key, key)
            if key in binding and (target not in expected or binding[key] != expected[target] or type(binding[key]) is not type(expected[target])):
                return False
        for key in ('packet', 'packet_path', 'source_file'):
            if key in binding:
                if path_label(ROOT / binding[key]) != candidate['packet']:
                    return False
        if 'packet_sha256' in binding and binding['packet_sha256'] != candidate.get('packet_sha256'):
            return False
        return True

    def select(self, sid, mid=None, binding=None):
        require(isinstance(sid, str) and sid in self.by_source, f'{mid}: unknown source_id {sid}')
        rows = self.by_source[sid]
        if binding:
            require(isinstance(binding, dict), f'{mid}/{sid}: source_binding must be object')
            require(set(binding) <= BINDING_FIELDS, f'{mid}/{sid}: unknown source_binding fields: {sorted(set(binding)-BINDING_FIELDS)}')
            if 'primary_packet' in binding:
                primary_path = path_label(ROOT / binding['primary_packet'])
                require(any(r['role'] == 'primary' and r['packet'] == primary_path for r in rows), f'{mid}/{sid}: primary_packet does not contain this source')
            if 'same_source_primary_definition_ids' in binding:
                declared = binding['same_source_primary_definition_ids']
                require(isinstance(declared, list) and set(declared) <= {r['definition_id'] for r in rows if r['role'] == 'primary'}, f'{mid}/{sid}: incorrect primary definition metadata')
            rows = [row for row in rows if self.binding_matches(row, binding)]
            require(rows, f'{mid}/{sid}: source_binding mismatch (metadata, fragment, hash or packet)')
            if self.ledger:
                for key in ('reading_artifact', 'primary_packet'):
                    if key in binding:
                        expected = binding.get(key + '_sha256')
                        self.ledger.audit_pointer(binding[key], expected)
        else:
            own_base = [row for row in rows if row['definition_id'] == mid and row['role'] == 'primary']
            own_extra = [row for row in rows if mid in row['owner_ids'] and row['role'] == 'supplementary']
            rows = own_base or own_extra or rows
        identities = {context_id(row['context']) for row in rows}
        require(len(identities) == 1, f'{mid}/{sid}: ambiguous source excerpts; explicit source_binding required; choices={sorted(identities)}')
        return next(iter(identities)), deepcopy(rows)


def new_report():
    return {'format': 'semantic-review-compiler-validation-v1', 'success': False,
        'semantic_accuracy_measured': False, 'database_access': False, 'network_access': False,
        'published': False, 'input_hashes': {}, 'conflicts': [], 'errors': [], 'limitations': LIMITATIONS.copy()}


def load_frozen(manifest_path, extra_path, ledger):
    manifest_path = Path(manifest_path).resolve()
    manifest = ledger.json(manifest_path)
    require(manifest.get('format') == 'semantic-reading-inputs-v1', 'unsupported frozen manifest')
    require(manifest['catalog_sha256'] == CATALOG_SHA256, 'frozen manifest catalog hash differs from pinned catalog')
    require((manifest['definitions'], manifest['posts'], manifest['candidate_contexts']) == (150, 68964, 884), 'unexpected frozen corpus counts')
    base = manifest_path.parent
    for name, entry in manifest['output_files'].items():
        path = (base / name).resolve()
        require(path.parent == base, f'unsafe manifest member: {name}')
        blob = ledger.blob(path, entry['sha256'])
        require(len(blob) == entry['bytes'], f'frozen byte count mismatch: {name}')
    catalog = ledger.json(base / 'catalog-frozen.json', CATALOG_SHA256)
    ledger.blob(ROOT / 'data/catalog.json', CATALOG_SHA256)
    catalog_index = index_unique(catalog, 'id', 'catalog')
    require(set(catalog_index) == {f'm{i:03d}' for i in range(1, 151)}, 'unexpected catalog ID set')
    packet_names = sorted(name for name in manifest['output_files'] if name.startswith('packet-m') and name.endswith('.json'))
    require(len(packet_names) == 10, 'expected exactly ten frozen packets')
    packets, candidates, literal_counts = {}, [], {}
    for name in packet_names:
        packet_path = base / name
        packet_sha = manifest['output_files'][name]['sha256']
        for row in ledger.json(packet_path, packet_sha):
            mid = row['definition']['id']
            require(mid in catalog_index and mid not in packets, f'duplicate/unknown packet definition: {mid}')
            require(row['definition'] == catalog_index[mid], f'{mid}: packet original definition mismatch')
            packets[mid] = {'row': row, 'packet': path_label(packet_path), 'packet_sha256': packet_sha}
            values = [row[k] for k in ('frozen_literal_matched_posts', 'frozen_literal_docs') if k in row]
            require(values and all(type(n) is int and n >= 0 and n == values[0] for n in values), f'{mid}: invalid frozen literal counts')
            literal_counts[mid] = values[0]
            for context in row['candidate_contexts']:
                candidates.append({'definition_id': mid, 'owner_ids': [mid], 'role': 'primary',
                    'packet': path_label(packet_path), 'packet_sha256': packet_sha, 'context': context})
    require(set(packets) == set(catalog_index), 'missing packet definitions')
    summaries = index_unique(ledger.json(base / 'packet-summary.json'), 'id', 'packet summary')
    require(set(summaries) == set(packets), 'packet summary coverage mismatch')
    for mid, item in packets.items():
        require(summaries[mid]['literal_posts'] == literal_counts[mid], f'{mid}: summary literal count mismatch')
        contexts = item['row']['candidate_contexts']
        require(summaries[mid]['candidate_contexts'] == len(contexts), f'{mid}: summary candidate count mismatch')
        require(summaries[mid]['complete_frozen_bodies_shown'] == sum(c['excerpt_is_full_frozen_body'] for c in contexts), f'{mid}: summary excerpt scope mismatch')
    primary_sources = {c['context']['source_id'] for c in candidates}
    require(len(candidates) == 884 and len(primary_sources) == 800, 'base candidate counts mismatch')
    extra = ledger.json(extra_path)
    require(extra.get('source_bundle_sha256') == manifest['source_bundle_sha256'], 'supplementary source bundle mismatch')
    extra_candidates = []
    for row in extra['results']:
        request = row['request']
        mid = request['definition_id']
        owners = [mid] + request.get('also_matches_definition_ids', [])
        require(set(owners) <= set(catalog_index), 'unknown supplementary definition ID')
        for context in row['candidate_contexts']:
            extra_candidates.append({'definition_id': mid, 'owner_ids': owners, 'role': 'supplementary',
                'packet': path_label(extra_path), 'packet_sha256': ledger.entries[path_label(extra_path)]['sha256'], 'context': context})
    extra_sources = {c['context']['source_id'] for c in extra_candidates}
    require((len(extra_candidates), len(extra_sources), len(extra_sources-primary_sources)) == (36, 36, 32), 'supplementary candidate counts mismatch')
    candidates += extra_candidates
    bundle = (ROOT / manifest['source_bundle']).resolve()
    snapshot, annual = verify_archive(bundle, manifest, candidates, ledger)
    annual_index = index_unique(annual['items'], 'id', 'annual items')
    require(set(annual_index) == set(catalog_index), 'annual definition coverage mismatch')
    for mid, original in catalog_index.items():
        require(annual_index[mid]['matched_posts'] == literal_counts[mid], f'{mid}: annual literal count mismatch')
        for key in ('name', 'original_meaning', 'current_meaning', 'provenance'):
            require(annual_index[mid][key] == original[key], f'{mid}: annual original field mismatch: {key}')
    ledger.report['frozen_counts'] = {'definitions': len(catalog), 'base_context_instances': 884,
        'base_unique_sources': 800, 'supplementary_context_instances': 36, 'supplementary_unique_sources': 36,
        'supplementary_sources_outside_base': 32, 'all_unique_sources': len(primary_sources | extra_sources)}
    return catalog, packets, candidates, literal_counts, snapshot


def binding_from_reading(reading):
    binding = deepcopy(reading.get('source_binding', {}))
    require(isinstance(binding, dict), 'source_binding must be object')
    for key in CONTEXT_FIELDS + MATCH_FIELDS + tuple(BINDING_ALIASES) + ('source_file', 'packet', 'packet_path', 'packet_sha256'):
        if key in reading:
            require(key not in binding or binding[key] == reading[key], f'reading and source_binding disagree: {key}')
            binding[key] = reading[key]
    # source_id alone is not a fragment selection; normal own-word preference applies.
    return binding if set(binding) - {'source_id'} else None


def compile_documents(catalog, catalog_digest, packets, candidates, literal_counts, snapshot,
                      review_inputs, *, decisions=None, external_inputs=(), report=None,
                      ledger=None, preserve_pending=False, reading_resolutions=None):
    """Pure compilation core; caller must verify candidates against the original archive."""
    report = report if report is not None else new_report()
    originals = index_unique(catalog, 'id', 'catalog')
    registry = ContextRegistry(candidates, ledger)
    reviews, origins, raw_readings, proposals, metadata = {}, {}, defaultdict(list), [], []
    counts = Counter()
    for filename, file_sha, draft in review_inputs:
        require(draft.get('reviewer_kind') == 'ai_semantic_reading', f'{filename}: reviewer identity missing')
        rows = index_unique(draft.get('definition_reviews'), 'id', filename)
        declared = draft.get('definition_ids')
        require(isinstance(declared, list) and len(declared) == len(set(declared)) and set(declared) == set(rows), f'{filename}: declared definition coverage mismatch')
        metadata.append({'input': filename, 'sha256': file_sha, 'original_metadata': {k: deepcopy(v) for k, v in draft.items() if k not in ('definition_reviews', 'supplementary_evidence_reviews')}})
        for mid, row in rows.items():
            require(mid in originals and mid not in reviews, f'duplicate/unknown definition review: {mid}')
            reviews[mid] = deepcopy(row)
            origins[mid] = filename
            keys = [sense.get('key') for sense in row.get('senses', [])]
            require(keys and all(isinstance(k, str) and k for k in keys) and len(keys) == len(set(keys)), f'{mid}: invalid/duplicate sense keys')
            binding = row.get('definition_binding')
            if binding is not None:
                require(binding.get('original_definition') == originals[mid], f'{mid}: definition_binding original mismatch')
                if 'packet' in binding:
                    require(path_label(ROOT / binding['packet']) == packets[mid]['packet'], f'{mid}: definition_binding packet mismatch')
                if 'packet_sha256' in binding:
                    require(binding['packet_sha256'] == packets[mid]['packet_sha256'], f'{mid}: definition_binding hash mismatch')
            for field in ('evidence_reviews', 'supplementary_evidence_reviews'):
                readings = row.get(field, [] if field.startswith('supplementary') else None)
                require(isinstance(readings, list), f'{mid}: missing/invalid {field}')
                for position, reading in enumerate(readings):
                    raw_readings[mid].append((deepcopy(reading), {'input': filename, 'field': field, 'position': position, 'original': deepcopy(reading)}))
                    counts['input_reading_rows'] += 1
                    counts['input_' + field + '_rows'] += 1
            proposal_input, proposal_sha = filename, file_sha
            for replacement in report.get('review_replacements', {}).get('roles', []):
                if filename == path_label(ARTIFACTS / replacement['derived']):
                    proposal_input = path_label(ARTIFACTS / replacement['original'])
                    proposal_sha = replacement['original_sha256']
            for position, proposal in enumerate(row.get('relation_candidates', [])):
                record = {'id': 'proposal-' + sha(canonical([proposal_input, mid, position, proposal])),
                    'input': proposal_input, 'input_sha256': proposal_sha, 'source_definition': mid,
                    'ordinal': position, 'original_proposal': deepcopy(proposal)}
                if proposal_input != filename:
                    record['compiled_review_input'] = filename
                    record['compiled_review_input_sha256'] = file_sha
                proposals.append(record)
        for position, reading in enumerate(draft.get('supplementary_evidence_reviews', [])):
            mids = reading.get('definition_ids')
            require(isinstance(mids, list) and mids and len(mids) == len(set(mids)) and set(mids) <= set(rows), f'{filename}: supplementary definition_ids invalid')
            all_keys = set().union(*({s['key'] for s in rows[mid]['senses']} for mid in mids))
            keys = reading.get('supports_sense_keys')
            require(isinstance(keys, list) and all(k in all_keys for k in keys), f'{filename}: unknown supplementary sense keys')
            counts['input_reading_rows'] += 1
            counts['input_top_level_supplementary_rows'] += 1
            for mid in mids:
                projected = deepcopy(reading)
                own = {s['key'] for s in rows[mid]['senses']}
                projected['supports_sense_keys'] = [key for key in keys if key in own]
                raw_readings[mid].append((projected, {'input': filename, 'field': 'top_level_supplementary_evidence_reviews', 'position': position, 'original': deepcopy(reading), 'key_projection': 'intersection with explicitly named definition senses'}))
    require(set(reviews) == set(originals), f'missing definitions: {sorted(set(originals)-set(reviews))}; unexpected definitions: {sorted(set(reviews)-set(originals))}')
    external, aliases = {}, {}
    def register_external(raw, origin):
        require(isinstance(raw, dict), f'{origin}: external evidence must be object')
        for key in ('url', 'title', 'excerpt', 'supported_claim'):
            require(isinstance(raw.get(key), str) and raw[key].strip(), f'{origin}: external evidence missing {key}')
        if 'http_status' in raw:
            require(type(raw['http_status']) is int and 200 <= raw['http_status'] < 300, f'{origin}: failed HTTP response cannot be positive evidence')
        require(not any(raw.get(k) in ('search_snippet', 'search_summary', 'search_result', 'retrieval_summary', 'error', 'failed', 'unavailable') for k in ('kind', 'source_kind', 'excerpt_format', 'status')), f'{origin}: retrieval summary/failure is not source evidence')
        eid = 'ext-' + sha(canonical({k: v for k, v in raw.items() if k != 'id'}))
        entry = deepcopy(raw)
        entry.update(id=eid, kind='external_source')
        external.setdefault(eid, entry)
        external[eid].setdefault('compiler_origins', []).append(origin)
        if raw.get('id'):
            require(raw['id'] not in aliases or aliases[raw['id']] == eid, f'conflicting external evidence ID: {raw["id"]}')
            aliases[raw['id']] = eid
        aliases[eid] = eid
        return eid
    for filename, file_sha, document in external_inputs:
        require(isinstance(document.get('sources'), list), f'{filename}: expected sources array')
        for position, row in enumerate(document['sources']):
            register_external(row, {'input': filename, 'input_sha256': file_sha, 'position': position})
    for mid, row in reviews.items():
        mapped = [register_external(ext, {'input': origins[mid], 'definition_id': mid, 'position': i}) for i, ext in enumerate(row.get('external_evidence', []))]
        require(not row.get('external_evidence_ids'), f'{mid}: draft external IDs require explicit inline source records')
        row['external_evidence_ids'] = list(dict.fromkeys(mapped))
    resolution_map = {}
    if reading_resolutions is not None:
        require(isinstance(reading_resolutions, dict) and isinstance(reading_resolutions.get('resolutions'), list), 'reading resolution file must contain resolutions array')
        for resolution in reading_resolutions['resolutions']:
            fields = ('definition_id', 'source_id', 'select_variant_id', 'reviewer', 'reason')
            require(isinstance(resolution, dict) and all(isinstance(resolution.get(k), str) and resolution[k].strip() for k in fields), 'incomplete explicit reading resolution')
            require(set(resolution) == set(fields), 'unknown reading resolution fields; replacement judgments are not allowed')
            require(resolution['select_variant_id'].startswith('reading-'), 'invalid selected reading variant ID')
            key = (resolution['definition_id'], resolution['source_id'])
            require(key not in resolution_map, 'duplicate reading resolution')
            resolution_map[key] = deepcopy(resolution)
    pending, resolved, deduplicated, used, per_definition = [], [], [], set(), {}
    applied_resolutions = set()
    all_bound_readings = []
    for mid, review in reviews.items():
        senses = {s['key'] for s in review['senses']}
        grouped = defaultdict(list)
        for reading, audit in raw_readings[mid]:
            keys = reading.get('supports_sense_keys')
            require(isinstance(keys, list) and all(k in senses for k in keys), f'{mid}: unknown supported sense keys: {keys}')
            require(all(isinstance(reading.get(k), str) and reading[k].strip() for k in ('reading', 'reason')), f'{mid}: incomplete reading')
            eid, selected = registry.select(reading.get('source_id'), mid, binding_from_reading(reading))
            if 'evidence_id' in reading:
                require(reading['evidence_id'] == eid, f'{mid}: supplied evidence_id mismatch')
            bound = deepcopy(reading)
            variant_id = 'reading-' + sha(canonical([mid, audit, eid, reading['supports_sense_keys']]))
            bound.update(evidence_id=eid, compiler_variant_id=variant_id,
                         compiler_provenance=[dict(audit, selected_candidate_bindings=selected)])
            grouped[reading['source_id']].append(bound)
            used.add(eid)
            all_bound_readings.append((mid, bound))
        merged = []
        for sid, readings in grouped.items():
            signatures = {canonical([r['reading'], r['reason'], r['supports_sense_keys'], r['evidence_id']]) for r in readings}
            if len(signatures) > 1:
                conflict = {'definition_id': mid, 'source_id': sid, 'reason': 'same source has different judgment/reason/keys or excerpt', 'readings': readings}
                report['conflicts'].append(conflict)
                resolution = resolution_map.get((mid, sid))
                if resolution is None:
                    pending.append(conflict)
                else:
                    chosen = [row for row in readings if row['compiler_variant_id'] == resolution['select_variant_id']]
                    require(len(chosen) == 1, f'{mid}/{sid}: unknown or nonunique selected reading variant; source/input may have changed')
                    selected = deepcopy(chosen[0])
                    selected['compiler_explicit_resolution'] = deepcopy(resolution)
                    merged.append(selected)
                    resolved.append(dict(conflict, resolution=deepcopy(resolution)))
                    applied_resolutions.add((mid, sid))
                continue
            result = readings[0]
            for duplicate in readings[1:]:
                result['compiler_provenance'].extend(duplicate['compiler_provenance'])
                deduplicated.append({'definition_id': mid, 'source_id': sid, 'evidence_id': result['evidence_id']})
            merged.append(result)
        review['evidence_reviews'] = merged
        review.pop('supplementary_evidence_reviews', None)
        base_contexts = packets[mid]['row']['candidate_contexts']
        expected = {context_id(c) for c in base_contexts}
        covered = {r['evidence_id'] for rs in grouped.values() for r in rs}
        require(expected <= covered, f'{mid}: missing primary context readings: {sorted(expected-covered)}')
        per_definition[mid] = {'base_contexts': len(base_contexts), 'input_expanded_readings': sum(map(len, grouped.values())),
            'merged_readings': len(merged), 'unique_source_ids_including_pending': len(grouped),
            'pending_source_conflicts': sum(x['definition_id'] == mid for x in pending),
            'primary_bound_instances': sum(r['evidence_id'] in expected for rs in grouped.values() for r in rs)}
    require(applied_resolutions == set(resolution_map), f'unknown/non-conflicting reading resolution targets: {sorted(set(resolution_map)-applied_resolutions)}')
    report['resolved_reading_conflicts'] = resolved
    base_pairs = {(mid, context_id(ctx)) for mid, packet in packets.items() for ctx in packet['row']['candidate_contexts']}
    read_pairs = {(mid, row['evidence_id']) for mid, row in all_bound_readings}
    source_pairs = {(mid, row['source_id']) for mid, row in all_bound_readings}
    base_source_ids = {candidate['context']['source_id'] for candidate in candidates if candidate['role'] == 'primary'}
    read_source_ids = {row['source_id'] for _, row in all_bound_readings}
    by_source_excerpts = defaultdict(set)
    for eid in used:
        by_source_excerpts[registry.evidence[eid]['source_id']].add(eid)
    report['counts'] = dict(counts, definitions=len(reviews), expanded_reading_instances=len(all_bound_readings),
        compiled_reading_instances=sum(len(r['evidence_reviews']) for r in reviews.values()),
        unique_definition_source_pairs_including_pending=len(source_pairs),
        base_definition_context_pairs_read=len(read_pairs & base_pairs),
        additional_definition_context_pairs_read=len(read_pairs - base_pairs),
        unique_read_source_ids=len(read_source_ids),
        read_sources_in_base=len(read_source_ids & base_source_ids),
        read_sources_outside_base=len(read_source_ids - base_source_ids),
        source_ids_with_multiple_excerpt_intervals=sum(len(ids) > 1 for ids in by_source_excerpts.values()),
        unique_read_excerpt_ids=len(used), exact_duplicate_reading_instances=len(deduplicated),
        pending_source_conflicts=len(pending), resolved_source_conflicts=len(resolved), candidate_proposals=len(proposals))
    report['per_definition_counts'] = per_definition
    report['external_evidence_id_map'] = aliases
    report['proposal_index'] = [{k: v for k, v in p.items() if k != 'original_proposal'} for p in proposals]
    report['requires_parent_review'] = bool(pending)
    require(preserve_pending or not pending, f'{len(pending)} conflicting same-word readings; inspect report, obtain parent revision or explicitly preserve pending')
    authority = decisions if decisions is not None else {'relations': []}
    require(isinstance(authority, dict) and isinstance(authority.get('relations'), list), 'decision file must contain authoritative relations array')
    require('semantic_overrides' not in authority, 'semantic_overrides is not implemented; original written review semantics must remain unchanged')
    attachments = authority.get('definition_external_evidence', {})
    require(isinstance(attachments, dict), 'definition_external_evidence must be object')
    for mid, ids in attachments.items():
        require(mid in reviews and isinstance(ids, list) and all(e in aliases for e in ids), f'{mid}: invalid explicit external attachment')
        reviews[mid]['external_evidence_ids'] = list(dict.fromkeys(reviews[mid]['external_evidence_ids'] + [aliases[e] for e in ids]))
    catalog_evidence = {'catalog:' + mid: {'id': 'catalog:' + mid, 'kind': 'catalog_record',
        'definition_id': mid, 'quoted_fields': deepcopy(original)} for mid, original in originals.items()}
    edges = []
    for raw in authority['relations']:
        edge = deepcopy(raw)
        require(isinstance(edge, dict), 'decision relation must be object')
        require(not ('refs' in edge and 'evidence_ids' in edge), 'edge must use refs OR evidence_ids, not both')
        if 'refs' in edge:
            refs = edge['refs']
            require(isinstance(refs, dict) and set(refs) <= {'source_ids', 'catalog_ids', 'external_evidence_ids'}, 'unknown refs field')
            ids = []
            for selector in refs.get('source_ids', []):
                selector = {'source_id': selector} if isinstance(selector, str) else selector
                require(isinstance(selector, dict) and set(selector) <= {'source_id', 'definition_id', 'source_binding'}, 'invalid source selector')
                eid, _ = registry.select(selector.get('source_id'), selector.get('definition_id'), selector.get('source_binding'))
                ids.append(eid)
                used.add(eid)
            for mid in refs.get('catalog_ids', []):
                require(mid in originals, f'unknown catalog ref: {mid}')
                ids.append('catalog:' + mid)
            for eid in refs.get('external_evidence_ids', []):
                require(eid in aliases, f'unknown external evidence ref: {eid}')
                ids.append(aliases[eid])
            edge['evidence_ids'] = list(dict.fromkeys(ids))
        else:
            require(isinstance(edge.get('evidence_ids'), list), 'edge missing explicit evidence references')
            for eid in edge['evidence_ids']:
                if eid in registry.evidence:
                    used.add(eid)
        for side in ('source', 'target'):
            mid, key = edge.get(side), edge.get(side + '_sense')
            require(mid in reviews, f'unknown edge endpoint: {mid}')
            if key is not None:
                require(key in {s['key'] for s in reviews[mid]['senses']}, f'{mid}: unknown decision sense key: {key}')
        require(not pending or edge.get('status') != 'accepted', 'cannot compile accepted relations while reading conflicts are pending')
        edges.append(edge)
    evidence = [registry.evidence[eid] for eid in sorted(used)] + list(catalog_evidence.values()) + list(external.values())
    document = {'format_version': 1, 'reviewer_kind': 'ai_semantic_reading',
        'catalog_sha256': catalog_digest, 'definition_reviews': [reviews[mid] for mid in originals],
        'evidence': evidence, 'relations': edges, 'frozen_literal_counts': deepcopy(literal_counts),
        'source_snapshot': deepcopy(snapshot), 'semantic_accuracy_measured': False,
        'compiler_audit': {'staging_only': True, 'semantic_accuracy_measured': False,
            'input_hashes': deepcopy(report['input_hashes']), 'original_draft_metadata': metadata,
            'proposals': proposals, 'reading_conflicts_pending': pending,
            'reading_conflicts_resolved': resolved, 'original_reading_resolution_document': deepcopy(reading_resolutions),
            'exact_duplicate_readings': deduplicated, 'decision_authority_supplied': decisions is not None,
            'original_decision_document': deepcopy(decisions), 'limitations': LIMITATIONS.copy()}}
    if report.get('review_replacements'):
        document['compiler_audit']['review_replacements'] = deepcopy(report['review_replacements'])
    production_validate(document, catalog, catalog_digest)
    report['counts'].update(evidence_records=len(evidence), accepted_relations=sum(e['status'] == 'accepted' for e in edges),
        compiled_relations=len(edges), relation_statuses=dict(Counter(e['status'] for e in edges)),
        reading_categories=dict(Counter(r['reading'] for review in reviews.values() for r in review['evidence_reviews'])))
    report['production_validate_review'] = 'passed'
    return document


def ensure_output(path, overwrite=False):
    path = Path(path).absolute()
    require(path.parent.resolve() == ARTIFACTS.resolve() and path.name.startswith('compiler-') and path.suffix == '.json',
            'output must be explicit artifacts/semantic-review-20261029/compiler-*.json')
    require(not path.is_symlink() and path.resolve().parent == ARTIFACTS.resolve(), 'symlink output is forbidden')
    require(not path.exists() or (overwrite and path.is_file()), f'output exists (use explicit --overwrite only for expected compiler artifact): {path_label(path)}')
    return path


def save_output(path, document, overwrite):
    # Stage complete bytes before committing. On Windows rename is exclusive;
    # POSIX uses an exclusive hard-link commit rather than clobbering rename.
    path = ensure_output(path, overwrite)
    blob = encode(document)
    temporary = path.with_name(path.stem + '-' + uuid.uuid4().hex + '.tmp')
    require(temporary.resolve().parent == ARTIFACTS.resolve() and temporary.name.startswith('compiler-'),
            'temporary output escaped artifact directory')
    try:
        with temporary.open('xb') as handle:
            handle.write(blob)
            handle.flush()
            os.fsync(handle.fileno())
        ensure_output(path, overwrite)
        if overwrite:
            temporary.replace(path)
        elif os.name == 'nt':
            temporary.rename(path)
        else:
            os.link(temporary, path)
    finally:
        # Both resolved paths were checked above; never remove a user input.
        if temporary.exists():
            require(temporary.resolve().parent == ARTIFACTS.resolve() and temporary != path,
                    'unsafe temporary cleanup target')
            temporary.unlink()
    return {'path': path_label(path), 'sha256': sha(blob), 'bytes': len(blob)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--manifest', type=Path, default=ARTIFACTS / 'manifest.json')
    parser.add_argument('--extra-contexts', type=Path, default=ARTIFACTS / 'parent-extra-contexts.json')
    parser.add_argument('--reviews', nargs='+', type=Path, required=True)
    parser.add_argument('--decisions', type=Path)
    parser.add_argument('--reading-resolutions', type=Path)
    parser.add_argument('--review-replacements', type=Path, help='explicit original-role/derived/audit SHA256 bindings; default seven-role policy stays strict')
    parser.add_argument('--external-sources', nargs='*', type=Path, default=[])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--preserve-pending-conflicts', action='store_true', help='quarantine ALL conflicting readings; accepted edges forbidden until parent resolves them')
    args = parser.parse_args(argv)
    report = new_report()
    report_safe, staging_written = False, False
    try:
        output = ensure_output(args.output, args.overwrite)
        report_path = ensure_output(args.report, args.overwrite)
        require(output.resolve() != report_path.resolve(), 'output and report must differ')
        input_paths = [args.manifest, args.extra_contexts] + args.reviews + args.external_sources + ([args.decisions] if args.decisions else []) + ([args.reading_resolutions] if args.reading_resolutions else []) + ([args.review_replacements] if args.review_replacements else [])
        require(not {output.resolve(), report_path.resolve()} & {p.resolve() for p in input_paths}, 'output collides with input')
        report_safe = True
        require(len(args.reviews) == 7 and (args.review_replacements is not None or
            {p.name for p in args.reviews} == set(FINAL_REVIEWS)), 'supply exactly seven final review files; renamed/derived files require --review-replacements')
        missing = [path_label(p) for p in input_paths if not p.is_file()]
        require(not missing, 'missing inputs: ' + ', '.join(missing))
        ledger = Ledger(report)
        ledger.blob(Path(__file__))
        ledger.blob(ROOT / 'backend/semantic_review.py')
        catalog, packets, candidates, counts, snapshot = load_frozen(args.manifest, args.extra_contexts, ledger)
        review_inputs = load_review_inputs(args.reviews, ledger, args.review_replacements, (output, report_path))
        decisions = ledger.json(args.decisions) if args.decisions else None
        reading_resolutions = ledger.json(args.reading_resolutions) if args.reading_resolutions else None
        external_inputs = []
        for path in args.external_sources:
            value = ledger.json(path)
            external_inputs.append((path_label(path), ledger.entries[path_label(path)]['sha256'], value))
        document = compile_documents(catalog, CATALOG_SHA256, packets, candidates, counts, snapshot,
            review_inputs, decisions=decisions, external_inputs=external_inputs, report=report,
            ledger=ledger, preserve_pending=args.preserve_pending_conflicts, reading_resolutions=reading_resolutions)
        # Recheck live catalog and each parsed review at the end; never publish a mixed input generation.
        ledger.blob(ROOT / 'data/catalog.json', CATALOG_SHA256)
        for path in args.reviews + args.external_sources + ([args.decisions] if args.decisions else []) + ([args.reading_resolutions] if args.reading_resolutions else []):
            ledger.blob(path)
        if args.review_replacements:
            replacement_paths = {args.review_replacements}
            replacement_audit = report['review_replacements']
            for entry in replacement_audit['roles']:
                replacement_paths.update(artifact_basename(entry[key]) for key in ('original', 'derived', 'audit'))
            for audit in replacement_audit['audits'].values():
                replacement_paths.update(artifact_basename(name) for name in audit['input_sha256'])
            for path in replacement_paths:
                ledger.blob(path)
        require(path_label(output) not in ledger.entries and path_label(report_path) not in ledger.entries,
                'output collides with a transitive input or source-binding artifact')
        report['output'] = save_output(output, document, args.overwrite)
        staging_written = True
        report['success'] = True
        save_output(report_path, report, args.overwrite)
        print(json.dumps({'success': True, 'output': report['output'], 'report': path_label(report_path), 'counts': report['counts'], 'requires_parent_review': report['requires_parent_review']}, ensure_ascii=False))
        return 0
    except (CompileError, OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        report['success'] = False
        report['staging_written'] = staging_written
        report['errors'].append(str(exc))
        # Failed validation never creates or overwrites the staging document.
        try:
            if report_safe and ('ledger' not in locals() or path_label(report_path) not in ledger.entries and path_label(report_path) not in ledger.protected_paths):
                save_output(report_path, report, args.overwrite)
        except (CompileError, OSError) as report_exc:
            report['errors'].append('report not written: ' + str(report_exc))
        print(json.dumps({'success': False, 'errors': report['errors'],
            'report': path_label(report_path) if 'report_path' in locals() else None,
            'counts': report.get('counts'), 'conflict_count': len(report['conflicts']),
            'staging_written': staging_written, 'semantic_accuracy_measured': False}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
