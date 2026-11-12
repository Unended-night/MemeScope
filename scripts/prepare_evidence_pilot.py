"""Prepare unlabeled evidence pilots and score external, bound human annotations.

Offline only: no crawler, source writes, model calls, automatic labels or edges.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import reviewed_examples as rx

PRIORITY_WORDS = ('人机', '唐', '唐人', '给', '米', '出生', '绿茶', '抽象', '安卓', '伞兵', '牛马', '逆天', '福瑞')
ZERO_AUDIT_IDS = ('m053', 'm125', 'm126')
ANNOTATION_NOTE = ('标注的是 primary_span 所指的这一次使用，不强制同一句中其他出现同标。'
                   'normal=正常字面/领域义；benign_meme=无明显贬损攻击的梗/隐喻；'
                   'harmful=本次实际低俗/贬损/攻击；uncertain=证据或上下文不足。'
                   '普通网络义、自嘲、引述、讨论或反对辱骂不自动判为直接攻击。'
                   'AI旧研读不是人类金标；表单不会验证填写者身份或语义真值。')


def select_definitions(definitions, counts, limit=30):
    rx.require(type(limit) is int and 1 <= limit <= 30, 'definition_limit_must_be_1_to_30')
    by_id = {item['meme_id']: item for item in definitions}
    rx.require(len(by_id) == len(definitions) == 150 and all(rx.is_meme_id(mid) for mid in by_id), 'pilot_requires_original_150_definitions')
    rx.require(set(counts).issubset(by_id), 'unknown_hit_definition')
    chosen = []
    def add(mid):
        if mid in by_id and mid not in chosen and len(chosen) < limit:
            chosen.append(mid)
    # Zero audit rows are deliberately retained rather than replaced by easy words.
    for mid in ZERO_AUDIT_IDS:
        add(mid)
    for word in PRIORITY_WORDS:
        for item in sorted(definitions, key=lambda item: item['ordinal']):
            aliases = json.loads(item['aliases_json'])
            if word == item['name'] or word in aliases:
                add(item['meme_id'])
    for item in sorted(definitions, key=lambda item: (counts.get(item['meme_id'], 0), item['ordinal'])):
        add(item['meme_id'])
    return chosen


def sample_records(rows, maximum=20):
    """Round-robin observed platform/month/role strata; distinct threads first."""
    rx.require(type(maximum) is int and 1 <= maximum <= 20, 'case_limit_must_be_1_to_20')
    buckets = defaultdict(list)
    identities = set()
    for row in rows:
        rx.require(row['record_id'] not in identities, 'duplicate_record_in_pool')
        identities.add(row['record_id'])
        buckets[(row['platform'], row['month'], row['role'])].append(row)
    for bucket in buckets.values():
        bucket.sort(key=lambda row: rx.digest(row['record_id']))
    selected, threads = [], set()
    keys = sorted(buckets)
    for unique_only in (True, False):
        while len(selected) < maximum:
            progress = False
            for key in keys:
                bucket = buckets[key]
                index = next((i for i, row in enumerate(bucket)
                              if not unique_only or row['thread_key'] not in threads), None)
                if index is None:
                    continue
                row = bucket.pop(index)
                selected.append(row)
                threads.add(row['thread_key'])
                progress = True
                if len(selected) == maximum:
                    break
            if not progress:
                break
    return selected


def collect_references(con, document, selected_ids, snapshot_id, per_definition=3):
    examples, exclusions = [], Counter()
    evidence = {entry['id']: entry for entry in document['evidence']}
    for review in document['definition_reviews']:
        if review['id'] not in selected_ids:
            continue
        eligible = 0
        for reading in review['evidence_reviews']:
            if review['support_status'] != 'saved_context_support' or not rx.eligible_reading(reading):
                exclusions['non_supporting_or_ambiguous_reading'] += 1
                continue
            entry = evidence[reading['evidence_id']]
            if not rx.is_sha(entry.get('excerpt_sha256')) or rx.text_hash(entry['excerpt']) != entry['excerpt_sha256']:
                exclusions['frozen_excerpt_sha_mismatch'] += 1
                continue
            candidates = list(rx.record_rows(con, 'WHERE r.platform=? AND r.source_id=? ORDER BY r.record_id',
                                             ('wb', entry['source_id'])))
            if not candidates:
                exclusions['source_not_in_snapshot_candidate_pool'] += 1
                continue
            matches = [row for row in candidates if row['text_sha'] == entry['frozen_body_sha256']
                       and rx.text_hash(row['text']) == entry['frozen_body_sha256']
                       and len(row['text']) == entry['frozen_body_chars']
                       and row['text'][entry['excerpt_start']:entry['excerpt_end']] == entry['excerpt']]
            if not matches:
                exclusions['full_body_or_excerpt_mismatch'] += 1
                continue
            row = matches[0]
            hits = rx.record_hits(con, row['record_id'], review['id'])
            if not hits:
                exclusions['no_literal_candidate_span'] += 1
                continue
            if eligible >= per_definition:
                exclusions['reference_cap'] += 1
                continue
            case = rx.make_case(row, hits, snapshot_id, review['id'])
            case.update(review_status='ai_reviewed_reference', reviewer_kind='ai_semantic_reading', label=None,
                        evidence_id=entry['id'], reading=reading['reading'], reason=reading['reason'],
                        supports_sense_keys=reading['supports_sense_keys'], excerpt=entry['excerpt'],
                        excerpt_sha256=rx.text_hash(entry['excerpt']), split='reference')
            case['senses'] = [{key: sense[key] for key in ('key', 'meaning', 'usage_function')}
                              for sense in review['senses'] if sense['key'] in reading['supports_sense_keys']]
            identity = {key: case[key] for key in ('case_id', 'evidence_id', 'reading', 'reason', 'supports_sense_keys')}
            case['reference_id'] = 'ref-' + rx.digest(identity)[:24]
            rx.validate_reference(case, document)
            if any(item['reference_id'] == case['reference_id'] for item in examples):
                exclusions['duplicate_reading'] += 1
                continue
            examples.append(case)
            eligible += 1
    return examples, dict(sorted(exclusions.items()))


def assign_splits(cases, references, bindings):
    """Transitive union of platform-thread and cross-platform normalized bodies."""
    nodes = {}
    for case in [*cases, *references]:
        rx.validate_case(case)
        cid = case['case_id']
        if cid in nodes:
            rx.require(all(nodes[cid][key] == case[key] for key in rx.CASE_KEYS), 'duplicate_case_binding_conflict')
        nodes[cid] = case
    parent = {cid: cid for cid in nodes}
    def root(cid):
        while parent[cid] != cid:
            parent[cid] = parent[parent[cid]]
            cid = parent[cid]
        return cid
    def union(a, b):
        a, b = root(a), root(b)
        parent[max(a, b)] = min(a, b)
    threads, bodies = {}, {}
    for cid, case in sorted(nodes.items()):
        key = case['thread_key']
        if key in threads:
            union(cid, threads[key])
        threads[key] = cid
        body = rx.normalize_body(case['text'])
        if body:
            if body in bodies:
                union(cid, bodies[body])
            else:
                for previous, owner in bodies.items():
                    if rx.near_normalized_bodies(body, previous):
                        union(cid, owner)
                bodies[body] = cid
    components = defaultdict(list)
    for cid in nodes:
        components[root(cid)].append(cid)
    reference_cases = {item['case_id'] for item in references}
    reference_ids = defaultdict(list)
    for reference in references:
        reference_ids[reference['case_id']].append(reference['reference_id'])
    groups, assignments = [], {}
    for ids in sorted(components.values(), key=lambda ids: sorted(ids)):
        ids = sorted(ids)
        group_id = 'group-' + rx.digest(ids)[:24]
        split = ('reference' if reference_cases.intersection(ids) else
                 'test' if int(rx.digest(ids)[:16], 16) % 10 < 3 else 'development')
        group = {'group_id': group_id, 'split': split, 'case_ids': ids,
                 'reference_ids': sorted(rid for cid in ids for rid in reference_ids[cid]),
                 'thread_keys': sorted({nodes[cid]['thread_key'] for cid in ids}),
                 'normalized_body_sha256s': sorted({rx.text_hash(rx.normalize_body(nodes[cid]['text'])) for cid in ids if rx.normalize_body(nodes[cid]['text'])})}
        groups.append(group)
        for cid in ids:
            assignments[cid] = {'group_id': group_id, 'split': split}
    for case in [*cases, *references]:
        case.update(assignments[case['case_id']])
    split_document = {'schema': 'memescope.evidence-splits.v1', 'bindings': bindings, 'groups': groups,
                      'counts': dict(Counter(group['split'] for group in groups)),
                      'methodology': '固定hash约70/30开发/测试；已审核参考所在连通组整体归参考。规范化去空白/标点、NFKC/casefold，保留字母和数字；不保证语义改写或未知模型训练数据无污染。'}
    assert_no_leakage(cases, references, split_document)
    return split_document


def assert_no_leakage(cases, references, split_document):
    assignments = {}
    for group in split_document['groups']:
        rx.require(group['split'] in {'reference', 'development', 'test'}, 'invalid_split')
        for cid in group['case_ids']:
            rx.require(cid not in assignments, 'case_in_multiple_splits')
            assignments[cid] = group['split']
    thread_splits, body_splits = {}, {}
    for case in [*cases, *references]:
        rx.require(assignments.get(case['case_id']) == case['split'], 'case_split_mismatch')
        if 'reference_id' in case:
            rx.require(case['split'] == 'reference', 'reference_split_conflict')
        thread = case['thread_key']
        rx.require(thread not in thread_splits or thread_splits[thread] == case['split'], 'thread_leakage')
        thread_splits[thread] = case['split']
        body = rx.normalize_body(case['text'])
        if body:
            for previous, previous_split in body_splits.items():
                rx.require(not rx.near_normalized_bodies(body, previous) or previous_split == case['split'], 'normalized_body_leakage')
            body_splits[body] = case['split']
    rx.require(set(assignments) == {case['case_id'] for case in [*cases, *references]}, 'unknown_or_missing_split_case')


def _form(cases, bindings):
    rows = []
    for case in cases:
        rows.append({key: case[key] for key in ('case_id', 'meme_id', 'text', 'context', 'primary_span',
                                                'all_same_definition_hits', 'hashes', 'split', 'url')}
                    | {'review_status': 'pending', 'reviewer_kind': None, 'reviewer': None, 'label': None,
                       'usage_function': None, 'quote_stance': None, 'target': None, 'meaning': None,
                       'evidence_quote': None, 'reason': None})
    return {'schema': 'memescope.evidence-gold.v1', 'bindings': bindings, 'labels': list(rx.LABELS),
            'methodology': ANNOTATION_NOTE, 'annotations': rows}


def prepare(snapshot_id=None, definition_limit=30, per_definition=20):
    snapshot, database = rx._snapshot(snapshot_id)
    bindings = rx.snapshot_bindings(snapshot)
    directory = rx.PILOT_ROOT / bindings['snapshot_id']
    rx.require(not directory.exists(), 'pilot_destination_already_exists')
    cases = []
    with rx.connect(database) as con:
        definitions = [dict(row) for row in con.execute('SELECT * FROM definitions ORDER BY ordinal')]
        counts = dict(con.execute('SELECT meme_id,COUNT(DISTINCT record_id) FROM evidence_hits GROUP BY meme_id'))
        selected = select_definitions(definitions, counts, definition_limit)
        for mid in selected:
            # Full candidate table, not the UI's bounded example pool.
            rows = [dict(row) for row in con.execute('SELECT r.record_id,r.platform,r.month,r.role,r.thread_key '
                'FROM evidence_records r WHERE r.record_id IN '
                '(SELECT record_id FROM evidence_hits WHERE meme_id=?) ORDER BY r.record_id', (mid,))]
            for metadata in sample_records(rows, per_definition):
                row = rx.record_rows(con, 'WHERE r.record_id=?', (metadata['record_id'],)).fetchone()
                case = rx.make_case(row, rx.record_hits(con, row['record_id'], mid), bindings['snapshot_id'], mid)
                case.update(review_status='pending', label=None, reviewer_kind=None)
                cases.append(case)
        references, exclusions = collect_references(con, rx.checked_review(snapshot), selected, bindings['snapshot_id'])
    rx.require(len({case['case_id'] for case in cases}) == len(cases), 'duplicate_prepared_case')
    splits = assign_splits(cases, references, bindings)
    reference_document = {'schema': 'memescope.evidence-references.v1', 'bindings': bindings,
                          'reviewer_kind': 'ai_semantic_reading', 'examples': references, 'methodology': rx.METHOD}
    products = {'cases.jsonl': b''.join(rx.canonical(case) + b'\n' for case in cases),
                'reference_cases.json': rx.canonical(reference_document) + b'\n',
                'review-template.json': rx.canonical(_form(cases, bindings)) + b'\n',
                'splits.json': rx.canonical(splits) + b'\n'}
    manifest = {'schema': 'memescope.evidence-pilot.v1', 'status': 'ready', 'bindings': bindings,
                'built_at': datetime.now(timezone.utc).isoformat(), 'selected_definition_ids': selected,
                'definition_candidate_counts': {mid: counts.get(mid, 0) for mid in selected},
                'definition_selected_counts': {mid: sum(case['meme_id'] == mid for case in cases) for mid in selected},
                'explicit_zero_audit': {mid: counts.get(mid, 0) for mid in ZERO_AUDIT_IDS if mid in selected},
                'candidate_count': len(cases), 'eligible_reference_count': len(references),
                'reference_exclusions': exclusions, 'human_gold_count': 0, 'evaluation_status': 'awaiting_human_gold',
                'sampling': {'definition_limit': definition_limit, 'per_definition_maximum': per_definition,
                             'unit': 'one_definition_one_occurrence', 'strata': ['platform', 'month', 'role'],
                             'distinct_threads_first': True, 'population': 'complete_snapshot_candidate_table'},
                'split_case_counts': dict(Counter(case['split'] for case in cases)),
                'methodology': ANNOTATION_NOTE,
                'files': {name: {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)} for name, data in products.items()}}
    # Exclusivity is checked again by mkdir; interrupted outputs are never replaced.
    directory.mkdir(parents=True, exist_ok=False)
    for name, data in products.items():
        with (directory / name).open('xb') as handle:
            handle.write(data)
    with (directory / 'manifest.json').open('xb') as handle:
        handle.write(rx.canonical(manifest) + b'\n')
    return directory, manifest


def _validate_bound_row(row, cases):
    rx.require(isinstance(row, dict) and isinstance(row.get('case_id'), str) and row['case_id'] in cases, 'unknown_case_id')
    case = cases[row['case_id']]
    rx.require(row.get('hashes') == case['hashes'], 'annotation_hash_binding_mismatch')
    rx.require(row.get('primary_span') == case['primary_span'], 'annotation_primary_span_mismatch')
    for field in ('text', 'context', 'meme_id', 'url', 'all_same_definition_hits', 'split'):
        if field in row:
            rx.require(row[field] == case[field], 'annotation_content_or_id_mismatch')
    return case


def validate_predictions(document, bindings, cases):
    result = {}
    if document is None:
        return result
    rx.require(isinstance(document, dict) and document.get('schema') == 'memescope.evidence-predictions.v1'
               and document.get('bindings') == bindings and isinstance(document.get('predictions'), list), 'invalid_predictions_document')
    for row in document['predictions']:
        case = _validate_bound_row(row, cases)
        cid = case['case_id']
        rx.require(case['split'] == 'test', 'predictions_contain_non_test_case')
        rx.require(cid not in result and row.get('label') in rx.LABELS, 'duplicate_or_invalid_prediction')
        result[cid] = row['label']
    return result


def evaluate(cases, references, splits, bindings, gold=None, predictions=None):
    """Score accepted, external human test labels; missing predictions hurt recall.

    Syntax validates recorded authority, not the annotator's identity or truth.
    """
    assert_no_leakage(cases, references, splits)
    by_id = {}
    for case in cases:
        rx.validate_case(case)
        rx.require(case['case_id'] not in by_id, 'duplicate_evaluation_case')
        by_id[case['case_id']] = case
    waiting = {'status': 'awaiting_human_gold', 'metrics': None, 'human_gold_count': 0,
               'methodology': '尚无独立人工accepted测试金标；不补正常标签、不推断准确率。'}
    predicted = validate_predictions(predictions, bindings, by_id)
    if gold is None:
        return waiting
    rx.require(isinstance(gold, dict) and gold.get('schema') == 'memescope.evidence-gold.v1'
               and gold.get('bindings') == bindings and isinstance(gold.get('annotations'), list), 'invalid_gold_document')
    accepted, seen = {}, set()
    for row in gold['annotations']:
        case = _validate_bound_row(row, by_id)
        cid = case['case_id']
        rx.require(cid not in seen, 'duplicate_gold_case')
        seen.add(cid)
        if row.get('review_status') == 'pending' and row.get('label') is None and row.get('reviewer_kind') is None:
            continue
        rx.require(case['split'] == 'test', 'gold_contains_non_test_case')
        rx.require(row.get('review_status') == 'accepted' and row.get('reviewer_kind') == 'human'
                   and isinstance(row.get('reviewer'), str) and bool(row['reviewer'].strip()), 'gold_requires_recorded_human_acceptance')
        rx.require(row.get('label') in rx.LABELS, 'gold_label_missing_or_invalid')
        rx.require(isinstance(row.get('reason'), str) and bool(row['reason'].strip()), 'gold_reason_missing')
        quote = row.get('evidence_quote')
        rx.require(isinstance(quote, str) and bool(quote.strip()) and (quote in case['text'] or quote in case['context']), 'gold_evidence_not_in_input')
        accepted[cid] = row['label']
    if not accepted:
        return waiting
    matrix = {actual: {prediction: 0 for prediction in rx.LABELS} for actual in rx.LABELS}
    support = Counter(accepted.values())
    predicted_support, missing = Counter(), Counter()
    for cid, actual in accepted.items():
        if cid not in predicted:
            missing[actual] += 1
            continue
        prediction = predicted[cid]
        matrix[actual][prediction] += 1
        predicted_support[prediction] += 1
    per_class = {}
    for label in rx.LABELS:
        tp = matrix[label][label]
        precision = tp / predicted_support[label] if predicted_support[label] else 0.0
        recall = tp / support[label] if support[label] else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {'precision': precision, 'recall': recall, 'f1': f1,
                            'support': support[label], 'predicted': predicted_support[label], 'unpredicted': missing[label]}
    eligible = sum(case['split'] == 'test' for case in cases)
    paired = sum(cid in predicted for cid in accepted)
    return {'status': 'evaluated_recorded_human_gold', 'human_gold_count': len(accepted),
            'metrics': {'labels': list(rx.LABELS), 'confusion_matrix': matrix, 'per_class': per_class,
                        'macro_f1': (sum(item['f1'] for item in per_class.values()) / len(rx.LABELS)
                                     if all(support[label] for label in rx.LABELS) else None),
                        'macro_f1_status': ('all_four_gold_classes_covered' if all(support[label] for label in rx.LABELS)
                                            else 'partial_gold_class_coverage'),
                        'missing_gold_classes': [label for label in rx.LABELS if not support[label]],
                        'accuracy': sum(matrix[label][label] for label in rx.LABELS) / len(accepted),
                        'coverage': {'eligible_test_cases': eligible, 'annotated_test_cases': len(accepted),
                                     'human_gold_coverage': len(accepted) / eligible if eligible else 0.0,
                                     'predicted_gold_cases': paired, 'prediction_coverage': paired / len(accepted)},
                        'missing_predictions': sorted(set(accepted) - set(predicted)),
                        'unused_test_predictions': len(set(predicted) - set(accepted))},
            'methodology': '仅评test组人工记录；未预测样本仍计入实际类support/recall及accuracy分母，缺失类指标0，Macro-F1固定含四类。结构校验不证明人类身份、标签真值或双人一致性。'}


def load_evaluation_bundle(snapshot_id=None):
    snapshot, database, directory, manifest, references = rx._references(snapshot_id)
    data = (directory / 'cases.jsonl').read_bytes()
    rx.require(hashlib.sha256(data).hexdigest() == manifest['files']['cases.jsonl']['sha256'], 'pilot_cases_hash_mismatch')
    cases = [json.loads(line) for line in data.splitlines() if line]
    rx.require(len(cases) == manifest['candidate_count'], 'evaluation_case_count_mismatch')
    with rx.connect(database) as con:
        for case in cases:
            rx.validate_case(case)
            row = rx.record_rows(con, 'WHERE r.record_id=?', (case['record_id'],)).fetchone()
            rx.require(row is not None, 'evaluation_source_record_missing')
            actual = rx.make_case(row, rx.record_hits(con, case['record_id'], case['meme_id']), snapshot['snapshot_id'], case['meme_id'])
            rx.require(all(case[key] == actual[key] for key in rx.CASE_KEYS), 'evaluation_source_binding_mismatch')
    splits = rx._product(directory, manifest, 'splits.json')
    return cases, references, splits, manifest['bindings']


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    prepare_parser = sub.add_parser('prepare', help='只读已核验快照，生成新的未标注试点目录')
    prepare_parser.add_argument('--snapshot-id')
    prepare_parser.add_argument('--definitions', type=int, default=30)
    prepare_parser.add_argument('--per-definition', type=int, default=20)
    score_parser = sub.add_parser('evaluate', help='离线校验与评测外部人工表单；不调用模型')
    score_parser.add_argument('--snapshot-id')
    score_parser.add_argument('--gold', type=Path)
    score_parser.add_argument('--predictions', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            directory, manifest = prepare(args.snapshot_id, args.definitions, args.per_definition)
            result = {'directory': str(directory), **manifest}
        else:
            gold = json.loads(args.gold.read_bytes()) if args.gold else None
            predictions = json.loads(args.predictions.read_bytes()) if args.predictions else None
            result = evaluate(*load_evaluation_bundle(args.snapshot_id), gold=gold, predictions=predictions)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (rx.Unavailable, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'unavailable', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
