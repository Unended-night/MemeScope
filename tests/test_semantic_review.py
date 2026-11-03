"""Synthetic structure tests only: no real semantic claims or corpus writes."""
from copy import deepcopy
import hashlib
import json

import pytest
from backend import semantic_review as sr


@pytest.fixture
def bundle(tmp_path):
    catalog = [{'id': mid, 'name': name, 'aliases': [name], 'category': '合成测试',
                'original_meaning': '结构测试原文', 'current_meaning': '非真实研读释义'}
               for mid, name in [('m001', '甲'), ('m002', '乙'), ('m003', '甲')]]
    catalog_bytes = json.dumps(catalog, ensure_ascii=False).encode()
    body = '这是合成证据，不表示甲乙之间有真实语义关系。'
    context = {'id': 'ctx-test', 'kind': 'saved_context', 'source_id': 'synthetic-only',
               'url': 'https://example.org/synthetic', 'excerpt': body,
               'frozen_body_sha256': hashlib.sha256(body.encode()).hexdigest(),
               'frozen_body_chars': len(body), 'excerpt_start': 0, 'excerpt_end': len(body),
               'excerpt_is_full_frozen_body': True}
    evidence = [context] + [{'id': 'cat-' + row['id'], 'kind': 'catalog_record',
                            'definition_id': row['id'], 'quoted_fields': {'name': row['name']}}
                           for row in catalog]
    readings = [{'id': row['id'], 'reading_summary': '合成结构样本，不是有效语义判断。',
                 'senses': [{'key': 's1', 'meaning': '合成释义', 'usage_function': '结构测试'}],
                 'boundary_notes': ['不可用于真实图谱'], 'proposed_corrections': [],
                 'support_status': 'unresolved', 'external_evidence_ids': [],
                 'evidence_reviews': [{'source_id': 'synthetic-only', 'evidence_id': 'ctx-test',
                                       'reading': 'synthetic', 'reason': '只检查字段绑定',
                                       'supports_sense_keys': []}]} for row in catalog]
    edge = {'id': 'edge-test', 'source': 'm001', 'target': 'm002', 'type': 'near_meaning',
            'source_sense': 's1', 'target_sense': 's1', 'claim': '合成边，不证明近义',
            'rationale': '仅测试审核字段', 'counterexample_or_limit': '绝不可导入生产',
            'confidence': 'low', 'status': 'accepted', 'evidence_ids': ['ctx-test'],
            'proposed_by': 'synthetic-author', 'cross_review': {'reviewer': 'synthetic-auditor',
                'decision': 'accepted', 'reason': '合成结构字段，不是实质审定'}}
    document = {'format_version': 1, 'reviewer_kind': 'ai_semantic_reading',
                'catalog_sha256': hashlib.sha256(catalog_bytes).hexdigest(),
                'definition_reviews': readings, 'evidence': evidence, 'relations': [edge],
                'frozen_literal_counts': {'m001': 2, 'm002': 0, 'm003': 2},
                'source_snapshot': {'start_date': '2025-10-26', 'end_date': '2026-10-25',
                    'time_zone': 'Asia/Shanghai', 'sample_posts': 3, 'source_bundle_sha256': '0' * 64}}
    # Synthetic release metadata exists only in this temporary fixture, never production.
    document['publication'] = {'status': 'published', 'reviewer_kind': 'ai_semantic_reading',
        'decision_by': 'synthetic-release-reviewer', 'published_at': '2026-10-29T12:00:00+08:00',
        'source_staging_sha256': 'f' * 64, 'semantic_accuracy_measured': False}
    document['compiler_audit'] = {'staging_only': False, 'decision_authority_supplied': True,
        'reading_conflicts_pending': [], 'original_decision_document': {'relations': [deepcopy(edge)]}}
    catalog_path, review_path = tmp_path / 'catalog.json', tmp_path / 'review.json'
    catalog_path.write_bytes(catalog_bytes)
    def save():
        review_path.write_text(json.dumps(document, ensure_ascii=False), encoding='utf-8')
    save()
    return catalog, document, catalog_path, review_path, save


def checked(bundle):
    catalog, document, catalog_path, _, _ = bundle
    return sr.validate_review(document, catalog, hashlib.sha256(catalog_path.read_bytes()).hexdigest())


def graph(bundle, mode='real'):
    return sr.build_graph(mode, catalog_path=bundle[2], review_path=bundle[3])


def test_valid_graph_keeps_isolated_and_zero_nodes(bundle):
    result = graph(bundle)
    assert len(result['nodes']) == 3 and len(result['links']) == 1
    assert result['nodes'][1]['literal_posts'] == 0
    assert result['review_meta']['isolated_nodes'] == 1
    assert result['links'][0]['weight'] == 1
    assert result['links'][0]['weight_interpretation'] == 'layout_only'
    assert result['links'][0]['source_sense_label'] == '合成释义'
    assert result['links'][0]['evidence_details'][0]['source_id'] == 'synthetic-only'


@pytest.mark.parametrize('status', ['candidate', 'pending', 'rejected', 'downgraded'])
def test_nonaccepted_relations_are_withheld(bundle, status):
    bundle[1]['relations'][0]['status'] = status
    bundle[4]()
    assert graph(bundle)['links'] == []
    assert graph(bundle)['review_meta']['relation_decisions'] == {status: 1}


def test_same_form_edge_has_both_original_records(bundle):
    edge = bundle[1]['relations'][0]
    edge.update(type='duplicate_entry', target='m003', shared_forms=['甲'], evidence_ids=['cat-m001', 'cat-m003'])
    checked(bundle)
    edge['evidence_ids'] = ['cat-m001']
    with pytest.raises(sr.ReviewValidationError, match='both catalog'):
        checked(bundle)


def test_no_auto_alias_or_category_links(bundle):
    bundle[1]['relations'] = []
    bundle[4]()
    assert graph(bundle)['links'] == []  # m001/m003 share alias; all three share category.


@pytest.mark.parametrize('mutation', [
    lambda d: d['definition_reviews'].pop(),
    lambda d: d['definition_reviews'].append(deepcopy(d['definition_reviews'][0])),
    lambda d: d['definition_reviews'][0].update(id='outside-catalog'),
    lambda d: d['definition_reviews'][0]['senses'].append(deepcopy(d['definition_reviews'][0]['senses'][0])),
    lambda d: d['definition_reviews'][0]['evidence_reviews'][0].update(source_id='not-the-evidence-source'),
    lambda d: d['definition_reviews'][0]['evidence_reviews'][0].update(supports_sense_keys=['not-a-sense']),
    lambda d: d['relations'][0].update(source='outside-catalog'),
    lambda d: d['relations'][0].update(target='m001'),
    lambda d: d['relations'][0].update(type='shared_mechanism'),
    lambda d: d['relations'][0].update(source_sense='missing'),
    lambda d: d['relations'][0].update(evidence_ids=['missing']),
    lambda d: d['relations'][0].update(evidence_ids=['cat-m001', 'cat-m002']),
    lambda d: d['relations'][0].update(cross_review={}),
    lambda d: d['relations'][0].update(proposed_by='synthetic-auditor'),
    lambda d: d['relations'][0].update(confidence=0.99),
    lambda d: d['evidence'][0].update(url='javascript:alert(1)'),
    lambda d: d['evidence'][0].update(url='https://name:password@example.org/private'),
    lambda d: d['evidence'][0].update(excerpt_end=9999),
    lambda d: d['evidence'][0].update(excerpt_is_full_frozen_body=False),
    lambda d: d['evidence'][1].update(quoted_fields={'name': '篡改'}),
    lambda d: d['frozen_literal_counts'].update(m001=True),
    lambda d: d['frozen_literal_counts'].update(m001=4),
    lambda d: d.update(reviewer_kind='independent_human_expert'),
])
def test_reject_inconsistent_or_unreviewed_structure(bundle, mutation):
    mutation(bundle[1])
    with pytest.raises(sr.ReviewValidationError):
        checked(bundle)


def test_missing_review_fails_closed(bundle, tmp_path):
    result = sr.build_graph('real', catalog_path=bundle[2], review_path=tmp_path/'missing.json')
    assert len(result['nodes']) == 3 and result['links'] == []
    assert result['review_meta']['status'] == 'unavailable'
    assert all(node['literal_posts'] is None for node in result['nodes'])


def test_catalog_hash_mismatch_fails_closed(bundle):
    bundle[1]['catalog_sha256'] = '0' * 64
    bundle[4]()
    result = graph(bundle)
    assert result['review_meta']['status'] == 'invalid' and not result['links']


def test_invalid_json_fails_closed(bundle):
    bundle[3].write_text('{broken', encoding='utf-8')
    assert graph(bundle)['review_meta']['status'] == 'invalid'


def test_demo_never_exposes_real_review_evidence(bundle):
    result = graph(bundle, 'demo')
    assert result['review_meta']['status'] == 'real_only'
    assert result['links'] == [] and all('review' not in node for node in result['nodes'])
    assert 'synthetic-only' not in json.dumps(result)


def test_explicit_publication_is_ready_and_load_returns_a_copy(bundle):
    loaded, meta = sr.load_review(bundle[3], bundle[2])
    assert meta['status'] == 'ready'
    assert loaded['publication'] == bundle[1]['publication']
    loaded['publication']['status'] = 'mutated'
    assert sr.load_review(bundle[3], bundle[2])[1]['status'] == 'ready'


def test_explicit_empty_authority_can_publish_zero_edges(bundle):
    bundle[1]['relations'] = []
    bundle[1]['compiler_audit']['original_decision_document'] = {'relations': []}
    bundle[4]()
    result = graph(bundle)
    assert result['review_meta']['status'] == 'ready'
    assert result['links'] == [] and len(result['nodes']) == 3
    assert result['review_meta']['isolated_nodes'] == 3


@pytest.mark.parametrize('stamp', [
    '2026-10-29T12:00:00+08:00', '2026-10-29T04:00:00Z',
    '2026-10-29T12:00:00.123456+08:00', '2026-10-29T01:00-03:00',
])
def test_publication_accepts_valid_offset_timestamps(bundle, stamp):
    bundle[1]['publication']['published_at'] = stamp
    bundle[4]()
    assert graph(bundle)['review_meta']['status'] == 'ready'


@pytest.mark.parametrize('mutation', [
    pytest.param(lambda d: d.pop('publication'), id='missing-publication'),
    pytest.param(lambda d: d.update(publication=None), id='null-publication'),
    pytest.param(lambda d: d.update(publication=[]), id='nonobject-publication'),
    pytest.param(lambda d: d['publication'].pop('status'), id='missing-status'),
    pytest.param(lambda d: d['publication'].update(status='draft'), id='unpublished'),
    pytest.param(lambda d: d['publication'].pop('reviewer_kind'), id='missing-ai-declaration'),
    pytest.param(lambda d: d['publication'].update(reviewer_kind='independent_human_expert'), id='non-ai-declaration'),
    pytest.param(lambda d: d['publication'].pop('decision_by'), id='missing-decision-author'),
    pytest.param(lambda d: d['publication'].update(decision_by='  '), id='blank-decision-author'),
    pytest.param(lambda d: d['publication'].pop('semantic_accuracy_measured'), id='missing-accuracy-disclaimer'),
    pytest.param(lambda d: d['publication'].update(semantic_accuracy_measured=True), id='false-accuracy-claim'),
    pytest.param(lambda d: d['publication'].update(semantic_accuracy_measured=0), id='numeric-accuracy-disclaimer'),
    pytest.param(lambda d: d['publication'].pop('source_staging_sha256'), id='missing-staging-hash'),
    pytest.param(lambda d: d['publication'].update(source_staging_sha256='g' * 64), id='nonhex-staging-hash'),
    pytest.param(lambda d: d['publication'].update(source_staging_sha256='a' * 63), id='short-staging-hash'),
    pytest.param(lambda d: d['publication'].pop('published_at'), id='missing-published-time'),
    pytest.param(lambda d: d['publication'].update(published_at=20261029), id='nontimestamp'),
    pytest.param(lambda d: d['publication'].update(published_at='not-an-iso-time'), id='fake-time'),
    pytest.param(lambda d: d['publication'].update(published_at='2026-10-29T12:00:00'), id='naive-time'),
    pytest.param(lambda d: d['publication'].update(published_at='2026-10-29'), id='date-only'),
    pytest.param(lambda d: d['publication'].update(published_at='2026-02-30T12:00:00+08:00'), id='invalid-date'),
    pytest.param(lambda d: d['publication'].update(published_at='2026-10-29T25:00:00+08:00'), id='invalid-hour'),
    pytest.param(lambda d: d['publication'].update(published_at='2026-10-29T12:00:00+24:00'), id='invalid-offset-hour'),
    pytest.param(lambda d: d['publication'].update(published_at='2026-10-29T12:00:00+08:60'), id='invalid-offset-minute'),
    pytest.param(lambda d: d.pop('compiler_audit'), id='missing-compiler-audit'),
    pytest.param(lambda d: d.update(compiler_audit=[]), id='nonobject-compiler-audit'),
    pytest.param(lambda d: d['compiler_audit'].pop('staging_only'), id='missing-staging-state'),
    pytest.param(lambda d: d['compiler_audit'].update(staging_only=True), id='still-staging'),
    pytest.param(lambda d: d['compiler_audit'].update(staging_only=0), id='numeric-staging-state'),
    pytest.param(lambda d: d['compiler_audit'].pop('decision_authority_supplied'), id='missing-authority-state'),
    pytest.param(lambda d: d['compiler_audit'].update(decision_authority_supplied=False), id='no-authority'),
    pytest.param(lambda d: d['compiler_audit'].update(decision_authority_supplied=1), id='numeric-authority-state'),
    pytest.param(lambda d: d['compiler_audit'].pop('reading_conflicts_pending'), id='missing-pending-list'),
    pytest.param(lambda d: d['compiler_audit'].update(reading_conflicts_pending={}), id='nonlist-pending'),
    pytest.param(lambda d: d['compiler_audit'].update(reading_conflicts_pending=[{'definition_id': 'm001'}]), id='unresolved-conflict'),
    pytest.param(lambda d: d['compiler_audit'].pop('original_decision_document'), id='missing-decision-document'),
    pytest.param(lambda d: d['compiler_audit'].update(original_decision_document=None), id='no-decision-document'),
    pytest.param(lambda d: d['compiler_audit'].update(original_decision_document=[]), id='nonobject-decision-document'),
    pytest.param(lambda d: d['compiler_audit'].update(original_decision_document={}), id='missing-relations-decision'),
    pytest.param(lambda d: d['compiler_audit'].update(original_decision_document={'relations': None}), id='nonlist-relations-decision'),
])
def test_nonfinal_publication_fails_closed_even_when_structure_is_valid(bundle, mutation):
    mutation(bundle[1])
    assert checked(bundle) is bundle[1]  # Structural validation must still serve offline staging checks.
    bundle[4]()
    loaded, meta = sr.load_review(bundle[3], bundle[2])
    assert loaded is None and meta['status'] == 'invalid'
    assert '发布' in meta['message']
    result = graph(bundle)
    assert len(result['nodes']) == 3 and result['links'] == []
    assert all(node['literal_posts'] is None and 'review' not in node for node in result['nodes'])
    demo = graph(bundle, 'demo')
    assert demo['review_meta']['status'] == 'real_only'
    assert demo['links'] == [] and all('review' not in node for node in demo['nodes'])
    assert 'synthetic-only' not in json.dumps(demo)


def test_final_filename_does_not_authorize_unpublished_review(bundle, tmp_path):
    bundle[1].pop('publication')
    final_path = tmp_path / 'compiler-staging-hash-final.json'
    final_path.write_text(json.dumps(bundle[1], ensure_ascii=False), encoding='utf-8')
    result = sr.build_graph('real', review_path=final_path, catalog_path=bundle[2])
    assert result['review_meta']['status'] == 'invalid' and result['links'] == []
    assert all(node['literal_posts'] is None for node in result['nodes'])


def test_publication_is_rechecked_after_cached_structural_validation(bundle):
    assert graph(bundle)['review_meta']['status'] == 'ready'
    bundle[1]['compiler_audit']['staging_only'] = True
    bundle[4]()
    assert graph(bundle)['review_meta']['status'] == 'invalid'


def test_expanded_word_preserves_original_document(bundle):
    result = sr.expanded_word_review(bundle[1], 'm001')
    assert result['evidence_reviews'][0]['context']['source_id'] == 'synthetic-only'
    result['senses'][0]['meaning'] = 'changed output'
    assert bundle[1]['definition_reviews'][0]['senses'][0]['meaning'] == '合成释义'
    assert sr.expanded_word_review(bundle[1], 'missing') is None


def test_graph_output_does_not_mutate_cached_review(bundle):
    result = graph(bundle)
    result['links'][0]['evidence_details'][0]['excerpt'] = 'mutated output'
    result['nodes'][0]['review']['senses'][0]['meaning'] = 'mutated output'
    again = graph(bundle)
    assert again['links'][0]['evidence_details'][0]['excerpt'].startswith('这是合成证据')
    assert again['nodes'][0]['review']['senses'][0]['meaning'] == '合成释义'
