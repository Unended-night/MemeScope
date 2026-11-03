"""Read-only, fail-closed serving of explicitly reviewed semantic assertions.

This checks internal consistency, not semantic truth or reviewer independence.
The original catalog and corpus are never modified; no edges are inferred here.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime
from functools import lru_cache
import hashlib
import json
import logging
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
REVIEW_PATH = ROOT / 'data' / 'semantic_review.json'
CATALOG_PATH = ROOT / 'data' / 'catalog.json'
RELATION_TYPES = frozenset({'duplicate_entry', 'lexical_variant', 'shared_referent',
    'near_meaning', 'contextual_contrast', 'derived_expression', 'shared_origin', 'paired_quotation',
    'construction_extension', 'evaluative_application'})
STATUSES = frozenset({'accepted', 'candidate', 'pending', 'rejected', 'downgraded'})
SUPPORT_STATUSES = frozenset({'saved_context_support', 'catalog_only', 'unresolved', 'external_evidence_support'})
METHOD = ('关系为AI逐义研读、逐边复核的限定义项判断，不是独立人类专家鉴定或测得的准确率。'
          '同词形资料边不等于语义边；不按类别、别名交集或字面共现自动连线。'
          '节点大小表示冻结年度样本的字面命中帖数，不是梗义次数；原分类仅配色，布局距离不表示语义距离。'
          '原资料保留，修订另列；本轮研读未训练实时识别模型。')
log = logging.getLogger(__name__)


class ReviewValidationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ReviewValidationError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def safe_url(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.scheme in {'https', 'http'} and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return False


def sha256(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) is not None


def unique_index(rows, label):
    require(isinstance(rows, list), f'{label}: expected list')
    require(all(isinstance(row, dict) and text(row.get('id')) for row in rows), f'{label}: missing id')
    result = {row['id']: row for row in rows}
    require(len(result) == len(rows), f'{label}: duplicate id')
    return result


def validate_review(document, catalog, catalog_digest):
    require(isinstance(document, dict), 'review: expected object')
    require(document.get('format_version') == 1, 'unsupported review format')
    require(document.get('reviewer_kind') == 'ai_semantic_reading', 'reviewer identity must be explicit AI reading')
    require(document.get('catalog_sha256') == catalog_digest, 'catalog hash mismatch')
    definitions = unique_index(catalog, 'catalog')
    reviews = unique_index(document.get('definition_reviews'), 'definition reviews')
    require(set(reviews) == set(definitions), 'definition review coverage does not exactly match catalog')
    senses = {}
    for mid, review in reviews.items():
        require(text(review.get('reading_summary')), f'{mid}: no reading summary')
        require(review.get('support_status') in SUPPORT_STATUSES, f'{mid}: unknown support status')
        entries = review.get('senses')
        require(isinstance(entries, list) and bool(entries), f'{mid}: no explicit senses')
        require(all(isinstance(s, dict) and text(s.get('key')) and text(s.get('meaning')) and text(s.get('usage_function')) for s in entries), f'{mid}: incomplete sense')
        senses[mid] = {s['key'] for s in entries}
        require(len(senses[mid]) == len(entries), f'{mid}: duplicate sense key')
        require(isinstance(review.get('boundary_notes'), list) and all(text(s) for s in review['boundary_notes']), f'{mid}: invalid boundaries')
        require(isinstance(review.get('proposed_corrections'), list), f'{mid}: missing corrections list')
        for correction in review['proposed_corrections']:
            require(isinstance(correction, dict) and all(text(correction.get(k)) for k in ('field', 'proposal', 'reason')), f'{mid}: incomplete correction')
    evidence = unique_index(document.get('evidence'), 'evidence')
    for eid, entry in evidence.items():
        kind = entry.get('kind')
        require(kind in {'saved_context', 'external_source', 'catalog_record'}, f'{eid}: unknown evidence kind')
        if kind == 'catalog_record':
            mid = entry.get('definition_id')
            require(mid in definitions, f'{eid}: unknown catalog reference')
            fields = entry.get('quoted_fields')
            require(isinstance(fields, dict) and bool(fields), f'{eid}: empty catalog evidence')
            require(all(key in definitions[mid] and value == definitions[mid][key] for key, value in fields.items()), f'{eid}: catalog quote mismatch')
        else:
            require(safe_url(entry.get('url')), f'{eid}: unsafe evidence URL')
            require(text(entry.get('excerpt')), f'{eid}: empty evidence excerpt')
        if kind == 'saved_context':
            require(text(entry.get('source_id')) and sha256(entry.get('frozen_body_sha256')), f'{eid}: missing frozen source binding')
            start, end, size = (entry.get(k) for k in ('excerpt_start', 'excerpt_end', 'frozen_body_chars'))
            require(all(type(n) is int for n in (start, end, size)) and 0 <= start < end <= size, f'{eid}: invalid excerpt offsets')
            require(len(entry['excerpt']) == end - start, f'{eid}: excerpt length mismatch')
            require(type(entry.get('excerpt_is_full_frozen_body')) is bool, f'{eid}: missing excerpt scope')
            require(entry['excerpt_is_full_frozen_body'] == (start == 0 and end == size), f'{eid}: inconsistent full-body flag')
        if kind == 'external_source':
            require(text(entry.get('title')) and text(entry.get('supported_claim')), f'{eid}: no specific external claim')
    for mid, review in reviews.items():
        readings = review.get('evidence_reviews')
        require(isinstance(readings, list), f'{mid}: missing evidence readings')
        for reading in readings:
            require(isinstance(reading, dict) and text(reading.get('reading')) and text(reading.get('reason')), f'{mid}: incomplete reading')
            ref = reading.get('evidence_id')
            require(ref in evidence and evidence[ref]['kind'] == 'saved_context', f'{mid}: unbound context reading')
            require(reading.get('source_id') == evidence[ref]['source_id'], f'{mid}: reading source id mismatch')
            keys = reading.get('supports_sense_keys')
            require(isinstance(keys, list) and all(key in senses[mid] for key in keys), f'{mid}: unknown supported sense')
        external = review.get('external_evidence_ids', [])
        require(isinstance(external, list) and all(ref in evidence and evidence[ref]['kind'] == 'external_source' for ref in external), f'{mid}: unbound external evidence')
    relations = unique_index(document.get('relations'), 'relations')
    for rid, edge in relations.items():
        a, b = edge.get('source'), edge.get('target')
        require(a in definitions and b in definitions and a != b, f'{rid}: invalid endpoints')
        require(edge.get('type') in RELATION_TYPES and edge.get('status') in STATUSES, f'{rid}: unknown relation type/status')
        require(all(text(edge.get(k)) for k in ('claim', 'rationale', 'counterexample_or_limit')), f'{rid}: incomplete assertion or limit')
        require(edge.get('confidence') in {'high', 'medium', 'low'}, f'{rid}: confidence is not a qualitative category')
        refs = edge.get('evidence_ids')
        require(isinstance(refs, list) and all(ref in evidence for ref in refs) and len(refs) == len(set(refs)), f'{rid}: invalid evidence references')
        if edge['status'] != 'accepted':
            continue
        audit = edge.get('cross_review', {})
        require(isinstance(audit, dict) and audit.get('decision') == 'accepted' and text(audit.get('reason')) and text(audit.get('reviewer')), f'{rid}: no explicit acceptance audit')
        require(text(edge.get('proposed_by')) and edge['proposed_by'] != audit['reviewer'], f'{rid}: proposal and acceptance not separately recorded')
        if edge['type'] == 'duplicate_entry':
            referenced = {evidence[ref].get('definition_id') for ref in refs if evidence[ref]['kind'] == 'catalog_record'}
            require({a, b}.issubset(referenced), f'{rid}: same-form relation lacks both catalog records')
            forms = edge.get('shared_forms')
            require(isinstance(forms, list) and bool(forms) and all(text(form) for form in forms), f'{rid}: no shared wordform named')
            common = set(form.casefold() for form in definitions[a]['aliases']) & set(form.casefold() for form in definitions[b]['aliases'])
            require(all(form.casefold() in common for form in forms), f'{rid}: shared wordform absent from one endpoint')
        else:
            require(edge.get('source_sense') in senses[a] and edge.get('target_sense') in senses[b], f'{rid}: accepted relation lacks explicit valid senses')
            require(any(evidence[ref]['kind'] != 'catalog_record' for ref in refs), f'{rid}: semantic relation has no non-catalog evidence')
    counts = document.get('frozen_literal_counts')
    require(isinstance(counts, dict) and set(counts) == set(definitions) and all(type(n) is int and n >= 0 for n in counts.values()), 'invalid literal document counts')
    snapshot = document.get('source_snapshot')
    require(isinstance(snapshot, dict) and all(text(snapshot.get(k)) for k in ('start_date', 'end_date', 'time_zone')) and sha256(snapshot.get('source_bundle_sha256')), 'missing frozen corpus identity')
    require(type(snapshot.get('sample_posts')) is int and snapshot['sample_posts'] >= 0, 'invalid frozen corpus size')
    require(all(n <= snapshot['sample_posts'] for n in counts.values()), 'literal document count exceeds corpus size')
    return document


@lru_cache(maxsize=1)
def _checked(review_bytes, catalog_bytes):
    catalog = json.loads(catalog_bytes)
    return validate_review(json.loads(review_bytes), catalog, hashlib.sha256(catalog_bytes).hexdigest())


def validate_publication(document):
    """Require an explicit release decision, separately from staging validation.

    This validates the recorded release contract, not the reviewer's identity or
    the staging file's authenticity; promotion records its source hash explicitly.
    """
    publication = document.get('publication')
    require(isinstance(publication, dict), 'publication: explicit release record missing')
    require(publication.get('status') == 'published', 'publication: not published')
    require(publication.get('reviewer_kind') == 'ai_semantic_reading', 'publication: must declare AI reading')
    require(text(publication.get('decision_by')), 'publication: missing release decision author')
    require(publication.get('semantic_accuracy_measured') is False, 'publication: must not claim measured semantic accuracy')
    require(sha256(publication.get('source_staging_sha256')), 'publication: invalid staging SHA-256')
    stamp = publication.get('published_at')
    require(isinstance(stamp, str) and re.fullmatch(
        r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', stamp),
        'publication: published_at must be ISO date-time with UTC offset')
    try:
        published_at = datetime.fromisoformat(stamp)
    except ValueError as exc:
        raise ReviewValidationError('publication: invalid published_at date-time') from exc
    require(published_at.utcoffset() is not None, 'publication: published_at requires UTC offset')
    audit = document.get('compiler_audit')
    require(isinstance(audit, dict), 'publication: missing compiler audit')
    require(audit.get('staging_only') is False, 'publication: staging-only review cannot be served')
    require(audit.get('decision_authority_supplied') is True, 'publication: no explicit decision authority')
    pending = audit.get('reading_conflicts_pending')
    require(isinstance(pending, list) and not pending, 'publication: pending reading conflicts must be an empty list')
    authority = audit.get('original_decision_document')
    require(isinstance(authority, dict) and isinstance(authority.get('relations'), list),
        'publication: missing authoritative relations decision (explicit empty list is allowed)')
    return document


def load_review(review_path=None, catalog_path=None):
    review_path, catalog_path = Path(review_path or REVIEW_PATH), Path(catalog_path or CATALOG_PATH)
    try:
        document = _checked(review_path.read_bytes(), catalog_path.read_bytes())
    except FileNotFoundError:
        return None, {'status': 'unavailable', 'message': '审核研读资料尚未装载；不生成替代关系。'}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        log.warning('Semantic review rejected: %s', exc)
        return None, {'status': 'invalid', 'message': '研读资料未通过一致性校验；当前不显示任何关系。'}
    try:
        validate_publication(document)
    except ReviewValidationError as exc:
        log.warning('Semantic review publication rejected: %s', exc)
        return None, {'status': 'invalid', 'message': '研读资料尚未明确发布或未满足发布门槛；当前不展示研读结论或关系。'}
    return deepcopy(document), {'status': 'ready', 'message': '已装载AI逐义研读与逐边处置记录；这不是独立人类鉴定。'}


def expanded_word_review(document, mid):
    review = next((r for r in document['definition_reviews'] if r['id'] == mid), None)
    if review is None:
        return None
    result = deepcopy(review)
    evidence = {e['id']: e for e in document['evidence']}
    for reading in result['evidence_reviews']:
        reading['context'] = deepcopy(evidence[reading['evidence_id']])
    result['external_evidence'] = [deepcopy(evidence[eid]) for eid in result.get('external_evidence_ids', [])]
    return result


def expanded_relations(document, mid=None):
    """Copy accepted links, optionally only those incident to one definition.

    Filtering precedes expansion so detail never copies unrelated evidence.
    Every nested output remains isolated from both the snapshot and other links.
    """
    if document is None:
        return []
    reviews = {r['id']: r for r in document['definition_reviews']}
    evidence = {e['id']: e for e in document['evidence']}
    links = []
    for edge in document['relations']:
        if edge['status'] != 'accepted' or (mid is not None and mid not in (edge['source'], edge['target'])):
            continue
        link = deepcopy(edge)
        link.update(weight=1, weight_interpretation='layout_only', evidence=edge['claim'])
        link['evidence_details'] = [deepcopy(evidence[eid]) for eid in edge['evidence_ids'] if evidence[eid]['kind'] == 'saved_context']
        link['external_evidence'] = [deepcopy(evidence[eid]) for eid in edge['evidence_ids'] if evidence[eid]['kind'] == 'external_source']
        link['catalog_evidence'] = [deepcopy(evidence[eid]) for eid in edge['evidence_ids'] if evidence[eid]['kind'] == 'catalog_record']
        for endpoint in ('source', 'target'):
            key = edge.get(endpoint + '_sense')
            link[endpoint + '_sense_label'] = next((s['meaning'] for s in reviews[edge[endpoint]]['senses'] if s['key'] == key), None)
        links.append(link)
    return links


def build_graph(mode='real', *, review_path=None, catalog_path=None):
    catalog_path = Path(catalog_path or CATALOG_PATH)
    catalog = json.loads(catalog_path.read_bytes())
    document, meta = load_review(review_path, catalog_path) if mode == 'real' else (None, {
        'status': 'real_only', 'message': '演示模式不展示真实冻结语料的研读证据，也不生成模拟关系。'})
    reviews = {r['id']: r for r in document['definition_reviews']} if document else {}
    nodes = []
    for original in catalog:
        mid = original['id']
        count = document['frozen_literal_counts'][mid] if document else 0
        node = {key: original[key] for key in ('id', 'name', 'category', 'original_meaning', 'current_meaning')}
        node.update(value=max(1, count), mentions=count, literal_posts=count if document else None, heat_score=None)
        if mid in reviews:
            node['review'] = {key: deepcopy(reviews[mid][key]) for key in ('id', 'reading_summary', 'senses', 'boundary_notes', 'proposed_corrections', 'support_status')}
            node['review']['evidence_count'] = len(reviews[mid]['evidence_reviews'])
        nodes.append(node)
    links = expanded_relations(document)
    if document:
        connected = {edge[end] for edge in links for end in ('source', 'target')}
        meta.update(definition_count=len(nodes), accepted_relations=len(links),
            structural_relations=sum(edge['type'] == 'duplicate_entry' for edge in links),
            semantic_relations=sum(edge['type'] != 'duplicate_entry' for edge in links),
            relation_decisions=dict(Counter(edge['status'] for edge in document['relations'])),
            isolated_nodes=len(nodes) - len(connected), source_snapshot=deepcopy(document['source_snapshot']),
            reviewer_kind=document['reviewer_kind'])
    return {'nodes': nodes, 'links': links, 'data_mode': mode, 'methodology': METHOD, 'review_meta': meta}
