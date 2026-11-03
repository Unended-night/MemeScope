"""Synthetic, in-memory tests only. Never write or deploy production review data."""
from copy import deepcopy
import io
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile

from scripts import compile_semantic_review as c


def fixture():
    catalog = [{'id': mid, 'name': 'same', 'aliases': ['same'], 'original_meaning': 'original',
                'current_meaning': 'supplied', 'provenance': {'row': i}}
               for i, mid in enumerate(('m001', 'm002'), 1)]
    post = {'source_id': 'source-1', 'text': '甲😀乙\u2028丙', 'data_mode': 'real',
            'url': 'https://example.test/original?exact=1', 'published_at': '2025-10-26T00:00:00+00:00',
            'published_date_shanghai': '2025-10-26', 'published_precision': 'minute',
            'sample_source': 'synthetic-not-deployable'}
    context = {k: post[k] for k in c.BODY_FIELDS}
    context.update(frozen_body_sha256=c.sha(post['text'].encode('utf-8')), frozen_body_chars=len(post['text']),
                   excerpt_start=0, excerpt_end=3, excerpt='甲😀乙', excerpt_is_full_frozen_body=False,
                   matched_literal='甲', matched_start=0, matched_end=1, selection_is_semantic_judgement=False)
    packets = {row['id']: {'packet': 'synthetic-packet.json', 'packet_sha256': 'a'*64,
               'row': {'definition': deepcopy(row), 'candidate_contexts': [deepcopy(context)] if i == 0 else []}}
               for i, row in enumerate(catalog)}
    candidates = [{'definition_id': 'm001', 'owner_ids': ['m001'], 'role': 'primary',
                   'packet': 'synthetic-packet.json', 'packet_sha256': 'a'*64, 'context': deepcopy(context)}]
    reading = {'source_id': post['source_id'], 'reading': '引用讨论', 'reason': '原稿理由，不推断', 'supports_sense_keys': ['sense-1']}
    reviews = [{'id': row['id'], 'reading_summary': '原稿摘要', 'senses': [{'key': 'sense-'+str(i+1), 'meaning': '原稿义项', 'usage_function': '原稿功能'}],
                'boundary_notes': ['原稿边界'], 'proposed_corrections': [{'field': 'current_meaning', 'proposal': '原稿建议', 'reason': '原稿依据'}],
                'support_status': 'unresolved', 'evidence_reviews': [deepcopy(reading)] if i == 0 else [],
                'external_evidence': [], 'relation_candidates': []}
               for i, row in enumerate(catalog)]
    draft = {'reviewer_kind': 'ai_semantic_reading', 'definition_ids': ['m001', 'm002'], 'definition_reviews': reviews,
             'review_metadata': {'synthetic': True}}
    snapshot = {'start_date': '2025-10-26', 'end_date': '2026-10-25', 'time_zone': 'Asia/Shanghai',
                'sample_posts': 10, 'source_bundle_sha256': 'b'*64}
    return {'catalog': catalog, 'catalog_digest': c.sha(c.encode(catalog)), 'packets': packets,
            'candidates': candidates, 'literal_counts': {'m001': 7, 'm002': 0}, 'snapshot': snapshot,
            'review_inputs': [('synthetic-review.json', 'd'*64, draft)]}, post


def edge(status='accepted', relation_type='near_meaning'):
    return {'id': 'decision-1', 'source': 'm001', 'target': 'm002', 'type': relation_type,
            'status': status, 'source_sense': 'sense-1', 'target_sense': 'sense-2',
            'claim': 'explicit claim', 'rationale': 'explicit rationale', 'counterexample_or_limit': 'explicit limit',
            'confidence': 'low', 'refs': {'source_ids': ['source-1'], 'catalog_ids': ['m001', 'm002']},
            'proposed_by': 'ai-proposer', 'cross_review': {'decision': 'accepted', 'reason': 'explicit cross review', 'reviewer': 'parent-ai'}}


class CompilationTests(unittest.TestCase):
    def setUp(self):
        self.kw, self.post = fixture()
        self.draft = self.kw['review_inputs'][0][2]
        self.review = self.draft['definition_reviews'][0]
        self.reading = self.review['evidence_reviews'][0]

    def compile(self, **kwargs):
        return c.compile_documents(**self.kw, **kwargs)

    def test_derived_input_keeps_original_proposal_identity(self):
        self.review['relation_candidates']=[{'target_id':'m002','claim':'original unchanged candidate'}]
        original_input=c.path_label(c.ARTIFACTS/'review-a.json')
        derived_input=c.path_label(c.ARTIFACTS/'compiler-derived-review.json')
        self.kw['review_inputs']=[(original_input,'d'*64,self.draft)]
        before=self.compile()['compiler_audit']['proposals'][0]
        self.kw['review_inputs']=[(derived_input,'e'*64,self.draft)]
        report=c.new_report()
        report['review_replacements']={'roles':[{'original':'review-a.json','original_sha256':'d'*64,
            'derived':'compiler-derived-review.json','derived_sha256':'e'*64}]}
        doc=self.compile(report=report)
        after=doc['compiler_audit']['proposals'][0]
        self.assertEqual({k:after[k] for k in before},before)
        self.assertEqual(after['compiled_review_input'],derived_input)
        self.assertEqual(doc['relations'],[])

    def test_zero_candidates_no_fabricated_edges_or_readings(self):
        doc = self.compile()
        self.assertEqual(doc['relations'], [])
        self.assertEqual(doc['definition_reviews'][1]['evidence_reviews'], [])
        self.assertEqual(doc['frozen_literal_counts']['m001'], 7)  # not one positive reading
        self.assertEqual(doc['source_snapshot'], self.kw['snapshot'])
        self.assertFalse(doc['semantic_accuracy_measured'])

    def test_all_written_judgments_preserved_exactly(self):
        before = deepcopy(self.kw)
        doc = self.compile()
        for key in ('reading_summary', 'senses', 'boundary_notes', 'proposed_corrections', 'support_status'):
            self.assertEqual(doc['definition_reviews'][0][key], self.review[key])
        for key in ('reading', 'reason', 'supports_sense_keys', 'source_id'):
            self.assertEqual(doc['definition_reviews'][0]['evidence_reviews'][0][key], self.reading[key])
        self.assertEqual(self.kw, before)

    def test_missing_definitions_rejected(self):
        self.draft['definition_ids'].pop()
        self.draft['definition_reviews'].pop()
        with self.assertRaisesRegex(c.CompileError, 'missing definitions'):
            self.compile()

    def test_duplicate_definition_across_drafts_rejected(self):
        self.kw['review_inputs'].append(('other.json', 'e'*64, deepcopy(self.draft)))
        with self.assertRaisesRegex(c.CompileError, 'duplicate/unknown definition'):
            self.compile()

    def test_unknown_source_rejected(self):
        self.reading['source_id'] = 'not-an-original-source'
        with self.assertRaisesRegex(c.CompileError, 'unknown source_id'):
            self.compile()

    def test_unknown_sense_key_rejected(self):
        self.reading['supports_sense_keys'] = ['invented']
        with self.assertRaisesRegex(c.CompileError, 'unknown supported sense'):
            self.compile()

    def test_missing_primary_reading_rejected(self):
        self.review['evidence_reviews'] = []
        with self.assertRaisesRegex(c.CompileError, 'missing primary context readings'):
            self.compile()

    def test_mismatched_metadata_rejected(self):
        for key, value in [('url', 'https://example.test/fabricated'), ('excerpt_start', 1),
                           ('frozen_body_sha256', 'e'*64), ('excerpt_is_full_frozen_body', True),
                           ('excerpt', '甲'), ('excerpt_sha256', 'f'*64), ('published_precision', 'day')]:
            with self.subTest(key=key):
                self.reading['source_binding'] = {key: value}
                with self.assertRaisesRegex(c.CompileError, 'source_binding mismatch'):
                    self.compile()

    def test_unknown_binding_fields_are_not_silently_ignored(self):
        self.reading['source_binding'] = {'made_up_offset': 999}
        with self.assertRaisesRegex(c.CompileError, 'unknown source_binding fields'):
            self.compile()

    def test_different_valid_fragments_same_word_are_not_silently_deduplicated(self):
        other = deepcopy(self.kw['candidates'][0])
        other['role'] = 'supplementary'
        other['context'].update(excerpt_start=2, excerpt_end=5, excerpt=self.post['text'][2:5], matched_start=2, matched_end=3, matched_literal='乙')
        self.kw['candidates'].append(other)
        self.review['supplementary_evidence_reviews'] = [dict(self.reading, source_binding={'excerpt_start': 2, 'excerpt_end': 5})]
        report = c.new_report()
        with self.assertRaisesRegex(c.CompileError, 'conflicting same-word readings'):
            self.compile(report=report)
        self.assertNotEqual(report['conflicts'][0]['readings'][0]['evidence_id'], report['conflicts'][0]['readings'][1]['evidence_id'])

    def test_external_id_collision_is_not_silently_overwritten(self):
        source = {'id': 'same-id', 'url': 'https://example.test/one', 'title': 'title', 'excerpt': 'quote', 'supported_claim': 'claim'}
        other = dict(source, excerpt='different quote')
        with self.assertRaisesRegex(c.CompileError, 'conflicting external evidence ID'):
            self.compile(external_inputs=[('sources.json', 'a'*64, {'sources': [source, other]})])

    def test_flat_and_nested_metadata_disagreement_rejected(self):
        self.reading['url'] = 'https://example.test/other'
        self.reading['source_binding'] = {'url': self.post['url']}
        with self.assertRaisesRegex(c.CompileError, 'reading and source_binding disagree'):
            self.compile()

    def test_same_source_different_fragment_requires_explicit_selection(self):
        other = deepcopy(self.kw['candidates'][0])
        other['definition_id'] = 'm002'
        other['owner_ids'] = ['m002']
        other['context'].update(excerpt_start=2, excerpt_end=5, excerpt=self.post['text'][2:5], matched_start=2, matched_end=3, matched_literal='乙')
        self.kw['candidates'].append(other)
        registry = c.ContextRegistry(self.kw['candidates'])
        with self.assertRaisesRegex(c.CompileError, 'ambiguous source excerpts'):
            registry.select('source-1', 'm999')
        eid, _ = registry.select('source-1', 'm999', {'excerpt_start': 2, 'excerpt_end': 5})
        self.assertEqual(eid, c.context_id(other['context']))
        own, _ = registry.select('source-1', 'm001')
        self.assertEqual(own, c.context_id(self.kw['candidates'][0]['context']))
        self.assertNotEqual(eid, own)

    def test_short_fragment_cannot_be_rebound_as_full_body(self):
        self.reading['source_binding'] = {'excerpt_start': 0, 'excerpt_end': len(self.post['text']),
                                         'excerpt_is_full_frozen_body': True}
        with self.assertRaisesRegex(c.CompileError, 'source_binding mismatch'):
            self.compile()

    def test_stable_excerpt_id_deduplicates_cross_word_without_new_posts(self):
        self.draft['definition_reviews'][1]['evidence_reviews'] = [dict(self.reading, supports_sense_keys=['sense-2'])]
        report = c.new_report()
        doc = self.compile(report=report)
        contexts = [x for x in doc['evidence'] if x['kind'] == 'saved_context']
        self.assertEqual(len(contexts), 1)
        self.assertEqual(report['counts']['unique_read_source_ids'], 1)
        self.assertEqual(report['counts']['expanded_reading_instances'], 2)
        self.assertEqual(contexts[0]['url'], self.post['url'])
        self.assertFalse(contexts[0]['excerpt_is_full_frozen_body'])

    def test_identical_main_supplementary_reading_deduplicates_with_audit(self):
        duplicate = deepcopy(self.reading)
        duplicate['source_binding'] = {'excerpt_sha256': c.sha('甲😀乙'.encode())}
        self.review['supplementary_evidence_reviews'] = [duplicate]
        report = c.new_report()
        doc = self.compile(report=report)
        readings = doc['definition_reviews'][0]['evidence_reviews']
        self.assertEqual(len(readings), 1)
        self.assertEqual(len(readings[0]['compiler_provenance']), 2)
        self.assertEqual(report['counts']['exact_duplicate_reading_instances'], 1)

    def test_same_source_changed_reason_is_explicit_conflict(self):
        self.review['supplementary_evidence_reviews'] = [dict(self.reading, reason='another written reason')]
        report = c.new_report()
        with self.assertRaisesRegex(c.CompileError, 'conflicting same-word readings'):
            self.compile(report=report)
        self.assertEqual(len(report['conflicts']), 1)
        self.assertEqual(len(report['conflicts'][0]['readings']), 2)

    def test_pending_conflicts_quarantine_both_not_arbitrary_first(self):
        self.review['supplementary_evidence_reviews'] = [dict(self.reading, reading='本义')]
        doc = self.compile(preserve_pending=True)
        self.assertEqual(doc['definition_reviews'][0]['evidence_reviews'], [])
        self.assertEqual(len(doc['compiler_audit']['reading_conflicts_pending'][0]['readings']), 2)
        self.assertEqual(doc['relations'], [])
        with self.assertRaisesRegex(c.CompileError, 'accepted relations while reading conflicts'):
            self.compile(preserve_pending=True, decisions={'relations': [edge()]})

    def test_explicit_hash_resolution_retains_original_and_both_audits(self):
        self.review['supplementary_evidence_reviews'] = [dict(self.reading, reason='alternate written wording')]
        resolution = {'definition_id': 'm001', 'source_id': 'source-1',
                      'select_variant_id': self.compile(preserve_pending=True)['compiler_audit']['reading_conflicts_pending'][0]['readings'][0]['compiler_variant_id'],
                      'reviewer': 'parent-ai', 'reason': 'explicit parent selection'}
        report = c.new_report()
        doc = self.compile(reading_resolutions={'resolutions': [resolution]}, decisions={'relations': [edge()]}, report=report)
        self.assertEqual(doc['definition_reviews'][0]['evidence_reviews'][0]['reason'], self.reading['reason'])
        self.assertEqual(len(doc['compiler_audit']['reading_conflicts_resolved'][0]['readings']), 2)
        self.assertEqual(doc['compiler_audit']['reading_conflicts_resolved'][0]['resolution'], resolution)
        self.assertFalse(report['requires_parent_review'])
        self.assertEqual(report['counts']['resolved_source_conflicts'], 1)
        self.assertEqual(report['counts']['accepted_relations'], 1)

    def test_resolution_variant_hash_selects_only_an_existing_exact_reading(self):
        self.review['supplementary_evidence_reviews'] = [dict(self.reading, reason='alternate written wording')]
        pending = self.compile(preserve_pending=True)
        variant = pending['compiler_audit']['reading_conflicts_pending'][0]['readings'][1]['compiler_variant_id']
        resolution = {'definition_id': 'm001', 'source_id': 'source-1', 'select_variant_id': variant,
                      'reviewer': 'parent-ai', 'reason': 'explicit selection'}
        doc = self.compile(reading_resolutions={'resolutions': [resolution]})
        self.assertEqual(doc['definition_reviews'][0]['evidence_reviews'][0]['reason'], 'alternate written wording')
        self.review['supplementary_evidence_reviews'][0]['reason'] = 'changed since selection'
        with self.assertRaisesRegex(c.CompileError, 'unknown or nonunique selected reading variant'):
            self.compile(reading_resolutions={'resolutions': [resolution]})

    def test_invalid_or_ambiguous_resolution_is_rejected(self):
        self.review['supplementary_evidence_reviews'] = [dict(self.reading, reason='alternate')]
        base = {'definition_id': 'm001', 'source_id': 'source-1', 'select_variant_id': 'reading-absent',
                'reviewer': 'parent-ai', 'reason': 'explicit'}
        for change in ({}, {'keep': {'input': 'synthetic-review.json', 'field': 'evidence_reviews'}},
                       {'select_variant_id': 'reading-absent'}, {'reason': ''}):
            with self.subTest(change=change):
                with self.assertRaises(c.CompileError):
                    self.compile(reading_resolutions={'resolutions': [dict(base, **change)]})
        with self.assertRaisesRegex(c.CompileError, 'duplicate reading resolution'):
            self.compile(reading_resolutions={'resolutions': [base, base]})

    def test_resolution_of_one_term_does_not_remove_shared_supplementary_row(self):
        self.draft['supplementary_evidence_reviews'] = [dict(self.reading, definition_ids=['m001', 'm002'],
            supports_sense_keys=['sense-1', 'sense-2'], reason='shared supplement')]
        resolution = {'definition_id': 'm001', 'source_id': 'source-1', 'select_variant_id': self.compile(preserve_pending=True)['compiler_audit']['reading_conflicts_pending'][0]['readings'][0]['compiler_variant_id'],
                      'reviewer': 'parent-ai', 'reason': 'explicit'}
        doc = self.compile(reading_resolutions={'resolutions': [resolution]})
        self.assertEqual(doc['definition_reviews'][0]['evidence_reviews'][0]['reason'], self.reading['reason'])
        self.assertEqual(doc['definition_reviews'][1]['evidence_reviews'][0]['reason'], 'shared supplement')
        self.assertEqual(doc['definition_reviews'][1]['evidence_reviews'][0]['supports_sense_keys'], ['sense-2'])

    def test_top_level_supplementary_projects_only_explicit_valid_keys(self):
        self.draft['supplementary_evidence_reviews'] = [dict(self.reading, definition_ids=['m001', 'm002'], supports_sense_keys=['sense-1', 'sense-2'])]
        doc = self.compile()
        self.assertEqual(doc['definition_reviews'][1]['evidence_reviews'][0]['supports_sense_keys'], ['sense-2'])
        self.assertEqual(len(doc['definition_reviews'][0]['evidence_reviews']), 1)
        self.draft['supplementary_evidence_reviews'][0]['supports_sense_keys'].append('invented')
        with self.assertRaisesRegex(c.CompileError, 'unknown supplementary sense'):
            self.compile()

    def test_original_catalog_quotes_are_exact_not_corrections(self):
        doc = self.compile()
        for original in self.kw['catalog']:
            record = next(e for e in doc['evidence'] if e['id'] == 'catalog:' + original['id'])
            self.assertEqual(record['quoted_fields'], original)
        doc['evidence'][-1]['quoted_fields']['current_meaning'] = 'not original'
        with self.assertRaisesRegex(ValueError, 'catalog quote mismatch'):
            c.production_validate(doc, self.kw['catalog'], self.kw['catalog_digest'])

    def test_definition_binding_mismatch_rejected(self):
        self.review['definition_binding'] = {'original_definition': {'id': 'm001'}}
        with self.assertRaisesRegex(c.CompileError, 'definition_binding original mismatch'):
            self.compile()

    def test_proposals_never_become_edges_even_if_labeled_accepted(self):
        proposal = {'target_id': 'm002', 'type': 'near_meaning', 'status': 'accepted', 'target_sense': 'unresolved-placeholder'}
        self.review['relation_candidates'] = [proposal]
        doc = self.compile()
        self.assertEqual(doc['relations'], [])
        audit = doc['compiler_audit']['proposals'][0]
        self.assertEqual(audit['original_proposal'], proposal)
        self.assertEqual(audit['id'], self.compile()['compiler_audit']['proposals'][0]['id'])
        self.assertEqual(self.compile(decisions={'relations': []})['relations'], [])

    def test_authority_edges_only_and_both_new_types_supported(self):
        for relation_type in ('near_meaning', 'construction_extension', 'evaluative_application'):
            with self.subTest(relation_type=relation_type):
                raw = edge(relation_type=relation_type)
                doc = self.compile(decisions={'relations': [raw]})
                self.assertEqual(len(doc['relations']), 1)
                self.assertEqual(doc['relations'][0]['status'], 'accepted')
                self.assertEqual(doc['relations'][0]['claim'], raw['claim'])
                self.assertEqual(len(doc['relations'][0]['evidence_ids']), 3)

    def test_duplicate_entry_uses_both_exact_catalog_records(self):
        raw = edge(relation_type='duplicate_entry')
        raw['shared_forms'] = ['same']
        raw['refs'] = {'catalog_ids': ['m001', 'm002']}
        self.assertEqual(self.compile(decisions={'relations': [raw]})['relations'][0]['status'], 'accepted')

    def test_accepted_edge_requires_cross_review_not_defaulted(self):
        raw = edge()
        raw.pop('cross_review')
        with self.assertRaisesRegex(ValueError, 'no explicit acceptance audit'):
            self.compile(decisions={'relations': [raw]})

    def test_decision_unknown_sense_source_or_ref_rejected(self):
        for field, value, message in [('target_sense', 'invented', 'unknown decision sense'),
                                      ('source', 'm999', 'unknown edge endpoint'),
                                      ('refs', {'source_ids': ['invented']}, 'unknown source_id'),
                                      ('refs', {'catalog_ids': ['m999']}, 'unknown catalog ref'),
                                      ('refs', {'external_evidence_ids': ['invented']}, 'unknown external evidence')]:
            with self.subTest(field=field):
                raw = edge()
                raw[field] = value
                with self.assertRaisesRegex(c.CompileError, message):
                    self.compile(decisions={'relations': [raw]})

    def test_external_sources_only_explicit_attachments_and_original_values(self):
        source = {'id': 'parent-source', 'url': 'https://example.test/dictionary#exact', 'title': 'Read title',
                  'excerpt': 'short exact quote', 'supported_claim': 'narrow written claim', 'http_status': 200}
        ext = [('synthetic-sources.json', 'c'*64, {'sources': [source]})]
        doc = self.compile(external_inputs=ext)
        self.assertEqual(doc['definition_reviews'][0]['external_evidence_ids'], [])
        doc = self.compile(external_inputs=ext, decisions={'relations': [], 'definition_external_evidence': {'m001': ['parent-source']}})
        eid = doc['definition_reviews'][0]['external_evidence_ids'][0]
        entry = next(e for e in doc['evidence'] if e['id'] == eid)
        for field in ('url', 'title', 'excerpt', 'supported_claim'):
            self.assertEqual(entry[field], source[field])

    def test_failed_http_and_snippets_never_positive_external_evidence(self):
        base = {'url': 'https://example.test/', 'title': 'title', 'excerpt': 'written', 'supported_claim': 'claim'}
        for extra in ({'http_status': 403}, {'http_status': 404}, {'source_kind': 'search_summary'}, {'excerpt_format': 'search_snippet'}):
            with self.subTest(extra=extra):
                self.review['external_evidence'] = [dict(base, **extra)]
                with self.assertRaises(c.CompileError):
                    self.compile()

    def test_external_missing_quote_is_not_fabricated(self):
        self.review['external_evidence'] = [{'url': 'https://example.test/', 'title': 'title', 'supported_claim': 'claim'}]
        with self.assertRaisesRegex(c.CompileError, 'missing excerpt'):
            self.compile()


class ArchiveAndOutputTests(unittest.TestCase):
    def setUp(self):
        self.kw, self.post = fixture()
        self.context = self.kw['candidates'][0]['context']

    def test_original_body_hash_not_just_self_consistent_excerpt(self):
        c.verify_context(self.context, self.post)
        changed = dict(self.post, text='丙😀乙\u2028丙')
        with self.assertRaisesRegex(c.CompileError, 'original body hash mismatch'):
            c.verify_context(self.context, changed)

    def test_original_metadata_not_just_review_self_consistency(self):
        changed = dict(self.context, url='https://example.test/other')
        with self.assertRaisesRegex(c.CompileError, 'original metadata mismatch'):
            c.verify_context(changed, self.post)

    def test_excerpt_slice_and_full_flag_verified_against_original(self):
        for extra, message in [({'excerpt': '甲😀丙'}, 'original slice'),
                               ({'excerpt_is_full_frozen_body': True}, 'false full-body'),
                               ({'matched_start': 1}, 'literal match offsets')]:
            with self.subTest(extra=extra):
                with self.assertRaisesRegex(c.CompileError, message):
                    c.verify_context(dict(self.context, **extra), self.post)

    def archive(self, posts):
        frozen = {k: self.kw['snapshot'][k] for k in ('start_date', 'end_date', 'time_zone')}
        frozen.update(generated_at='frozen-date', summary={'sample_posts': len(posts)})
        blob = io.BytesIO()
        post_blob = b''.join(c.canonical(p) + b'\n' for p in posts)
        with zipfile.ZipFile(blob, 'w') as z:
            z.writestr('weibo-year/manifest.json', c.encode(frozen))
            z.writestr('weibo-year/annual-report.json', c.encode(frozen))
            z.writestr('weibo-year/posts.jsonl', post_blob)
        payload = blob.getvalue()
        manifest = {'source_bundle_sha256': c.sha(payload), 'post_jsonl_sha256': c.sha(post_blob),
                    'posts': len(posts), 'source_cutoff': 'frozen-date'}
        return payload, manifest

    def verify_memory_archive(self, payload, manifest):
        report = c.new_report()
        ledger = c.Ledger(report)
        real_zipfile = zipfile.ZipFile
        with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'open', side_effect=lambda *a, **k: io.BytesIO(payload)), \
             patch.object(c.zipfile, 'ZipFile', side_effect=lambda path: real_zipfile(io.BytesIO(payload))):
            snapshot, annual = c.verify_archive(c.ARTIFACTS / 'compiler-memory.zip', manifest, self.kw['candidates'], ledger)
        return snapshot, report

    def test_archive_streams_physical_lf_not_unicode_line_separators(self):
        payload, manifest = self.archive([self.post])
        snapshot, report = self.verify_memory_archive(payload, manifest)
        self.assertEqual(snapshot['sample_posts'], 1)
        self.assertEqual(report['archive_verification']['posts_streamed'], 1)
        self.assertTrue(report['archive_verification']['original_body_hashes_and_slices_verified'])

    def test_original_archive_hash_mismatch_rejected(self):
        payload, manifest = self.archive([self.post])
        manifest['source_bundle_sha256'] = '0'*64
        with self.assertRaisesRegex(c.CompileError, 'input hash mismatch'):
            self.verify_memory_archive(payload, manifest)

    def test_jsonl_original_hash_mismatch_rejected(self):
        payload, manifest = self.archive([self.post])
        manifest['post_jsonl_sha256'] = '0'*64
        with self.assertRaisesRegex(c.CompileError, 'input hash mismatch'):
            self.verify_memory_archive(payload, manifest)

    def test_original_duplicate_source_identity_rejected(self):
        payload, manifest = self.archive([self.post, self.post])
        with self.assertRaisesRegex(c.CompileError, 'duplicate/invalid original source_id'):
            self.verify_memory_archive(payload, manifest)

    def test_candidate_absent_from_original_archive_rejected(self):
        payload, manifest = self.archive([dict(self.post, source_id='different-source')])
        with self.assertRaisesRegex(c.CompileError, 'absent from original archive'):
            self.verify_memory_archive(payload, manifest)

    def test_ledger_missing_input_and_changed_generation(self):
        ledger = c.Ledger(c.new_report())
        with patch.object(Path, 'is_file', return_value=False):
            with self.assertRaisesRegex(c.CompileError, 'missing input'):
                ledger.blob(c.ARTIFACTS / 'compiler-nonexistent-input.json')
        ledger.record('same.json', 'a'*64, 1)
        with self.assertRaisesRegex(c.CompileError, 'changed during compilation'):
            ledger.record('same.json', 'b'*64, 1)

    def test_duplicate_json_keys_rejected(self):
        with self.assertRaisesRegex(c.CompileError, 'duplicate JSON key'):
            c.strict_json(b'{"relations": [], "relations": []}')

    def test_production_and_noncompiler_output_paths_rejected(self):
        for path in (c.ROOT / 'data/semantic_review.json', c.ARTIFACTS / 'review-a.json', c.ARTIFACTS / 'compiler-no.txt'):
            with self.subTest(path=path):
                with self.assertRaisesRegex(c.CompileError, 'output must be explicit'):
                    c.ensure_output(path, overwrite=True)

    def test_default_refuses_existing_compiler_output(self):
        target = c.ARTIFACTS / 'compiler-synthetic.json'
        with patch.object(Path, 'exists', return_value=True), patch.object(Path, 'is_file', return_value=True):
            with self.assertRaisesRegex(c.CompileError, 'output exists'):
                c.ensure_output(target)
            self.assertEqual(c.ensure_output(target, overwrite=True), target)

    def test_report_input_collision_never_writes_even_on_failure(self):
        target = c.ARTIFACTS / 'compiler-explicit-source.json'
        args = ['--reviews', *[str(c.ARTIFACTS / name) for name in c.FINAL_REVIEWS],
                '--external-sources', str(target), '--output', str(c.ARTIFACTS / 'compiler-never-written.json'),
                '--report', str(target), '--overwrite']
        with patch.object(c, 'save_output') as save, patch('sys.stderr', new_callable=io.StringIO):
            self.assertEqual(c.main(args), 1)
        save.assert_not_called()

    def test_main_missing_inputs_are_reported_not_fabricated(self):
        args = ['--reviews', *[str(c.ARTIFACTS / name) for name in c.FINAL_REVIEWS],
                '--output', str(c.ARTIFACTS / 'compiler-never-written.json'),
                '--report', str(c.ARTIFACTS / 'compiler-missing-report.json')]
        with patch.object(Path, 'is_file', return_value=False), patch.object(c, 'save_output', return_value={}) as save, \
             patch('sys.stderr', new_callable=io.StringIO):
            self.assertEqual(c.main(args), 1)
        self.assertEqual(save.call_count, 1)
        self.assertIn('missing inputs', save.call_args.args[1]['errors'][0])
        self.assertFalse(save.call_args.args[1]['success'])

    def test_main_failure_never_writes_staging(self):
        output = c.ARTIFACTS / 'compiler-never-written.json'
        report = c.ARTIFACTS / 'compiler-failure-report.json'
        args = ['--reviews', *[str(c.ARTIFACTS / name) for name in c.FINAL_REVIEWS], '--output', str(output), '--report', str(report)]
        with patch.object(Path, 'is_file', return_value=True), patch.object(c, 'load_frozen', side_effect=c.CompileError('synthetic validation failure')), \
             patch.object(c, 'save_output', return_value={}) as save, patch('sys.stderr', new_callable=io.StringIO):
            self.assertEqual(c.main(args), 1)
        self.assertEqual(save.call_count, 1)
        self.assertEqual(save.call_args.args[0], report)
        self.assertFalse(save.call_args.args[1]['success'])


class ReviewReplacementTests(unittest.TestCase):
    def setUp(self):
        template = fixture()[0]['review_inputs'][0][2]['definition_reviews'][0]
        self.originals = {}
        for role, (lo, hi) in c.FINAL_REVIEWS.items():
            rows = []
            for number in range(lo, hi+1):
                row = deepcopy(template)
                row['id'] = f'm{number:03d}'
                row['definition_binding'] = {'original_definition': {'id': row['id']}}
                row['evidence_reviews'][0]['source_id'] = 'source-' + row['id']
                row['evidence_reviews'][0]['source_binding'] = {'excerpt_start': 0, 'excerpt_end': 3, 'frozen_body_sha256': 'a'*64}
                row['relation_candidates'] = [{'target_id': 'm002', 'claim': 'untouched original proposal'}]
                rows.append(row)
            self.originals[role] = {'reviewer_kind': 'ai_semantic_reading', 'definition_ids': [r['id'] for r in rows], 'definition_reviews': rows}
        self.roles = ['review-a.json', 'recovery-b121-135.json']
        self.derived_names = ['compiler-derived-a.json', 'compiler-derived-b.json']
        self.derived = {name: deepcopy(self.originals[role]) for name, role in zip(self.derived_names, self.roles)}
        self.audit_name = 'compiler-memory-adjudication.json'
        self.audit = {'changes': []}
        self.manifest_name = 'compiler-memory-replacements.json'
        self.manifest = {'format_version': 1, 'replacements': []}
        for role, name in zip(self.roles, self.derived_names):
            self.manifest['replacements'].append({'original': role, 'derived': name, 'audit': self.audit_name})
        for number in list(range(1, 28)) + [121]:
            self.add_change(f'm{number:03d}', ['reading_summary'], f'Explicit parent wording {number}')
        self.a_pin = c.sha(c.encode(self.originals['review-a.json']))
        self.flush()

    def add_change(self, mid, path, after):
        role = next(role for role in self.roles if mid in self.originals[role]['definition_ids'])
        name = self.derived_names[self.roles.index(role)]
        before_row = next(r for r in self.originals[role]['definition_reviews'] if r['id'] == mid)
        after_row = next(r for r in self.derived[name]['definition_reviews'] if r['id'] == mid)
        before = deepcopy(c.audit_field(before_row, path))
        c.audit_field(after_row, path[:-1])[path[-1]] = deepcopy(after)
        self.audit['changes'].append({'definition_id': mid, 'field_path': path, 'before': before, 'after': deepcopy(after),
            'reason': 'explicit synthetic adjudication', 'adjudicator': 'parent-test', 'decision': 'accepted'})

    def flush(self):
        self.blobs = {name:c.encode(value) for name,value in {**self.originals, **self.derived}.items()}
        self.audit['input_sha256'] = {role:c.sha(self.blobs[role]) for role in self.roles}
        self.audit['output_sha256'] = {name:c.sha(self.blobs[name]) for name in self.derived_names}
        self.audit['change_count'] = len(self.audit['changes'])
        self.blobs[self.audit_name] = c.encode(self.audit)
        for entry in self.manifest['replacements']:
            for key in ('original', 'derived', 'audit'):
                if entry[key] in self.blobs:
                    entry[key+'_sha256'] = c.sha(self.blobs[entry[key]])
                else:
                    entry.setdefault(key+'_sha256', 'a'*64)
        self.blobs[self.manifest_name] = c.encode(self.manifest)

    def paths(self):
        mapping = dict(zip(self.roles, self.derived_names))
        return [c.ARTIFACTS / mapping.get(role, role) for role in c.FINAL_REVIEWS]

    def load(self, use_manifest=True, paths=None, protected=()):
        ledger = c.Ledger(c.new_report())
        with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'is_symlink', return_value=False), \
             patch.object(Path, 'read_bytes', autospec=True, side_effect=lambda path: self.blobs[path.name]), \
             patch.object(c, 'A_SHA256', self.a_pin):
            result = c.load_review_inputs(paths or self.paths(), ledger,
                c.ARTIFACTS/self.manifest_name if use_manifest else None, protected)
        return result, ledger

    def test_28_explicit_shared_audit_changes_preserve_originals(self):
        before = deepcopy(self.originals)
        result, ledger = self.load()
        self.assertEqual(len(result), 7)
        self.assertEqual(ledger.report['review_replacements']['change_count'], 28)
        self.assertEqual(ledger.report['review_replacements']['audits'][self.audit_name], self.audit)
        self.assertEqual(result[0][2], self.derived[self.derived_names[0]])
        self.assertEqual(self.originals, before)
        for name in self.roles + self.derived_names + [self.audit_name, self.manifest_name]:
            self.assertIn(c.path_label(c.ARTIFACTS/name), ledger.entries)

    def test_renamed_review_without_authority_rejected(self):
        with self.assertRaisesRegex(c.CompileError, 'unauthorized renamed'):
            self.load(use_manifest=False)

    def test_original_defaults_still_require_pinned_a(self):
        self.originals['review-a.json']['definition_reviews'][0]['reading_summary'] = 'tampered original'
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'hash mismatch'):
            self.load(use_manifest=False, paths=[c.ARTIFACTS/name for name in c.FINAL_REVIEWS])

    def test_each_replacement_declared_hash_is_verified(self):
        for key in ('original_sha256', 'derived_sha256', 'audit_sha256'):
            with self.subTest(key=key):
                self.flush()
                self.manifest['replacements'][0][key] = '0'*64
                self.blobs[self.manifest_name] = c.encode(self.manifest)
                with self.assertRaisesRegex(c.CompileError, 'hash mismatch'):
                    self.load()

    def test_replacement_cannot_repin_original_a(self):
        self.originals['review-a.json']['definition_reviews'][30]['reading_summary'] = 'tampered original'
        self.derived[self.derived_names[0]]['definition_reviews'][30]['reading_summary'] = 'tampered original'
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'fixed SHA256 pin'):
            self.load()

    def test_unrecorded_derived_change_rejected(self):
        self.derived[self.derived_names[0]]['definition_reviews'][30]['reading_summary'] = 'unrecorded change'
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'unrecorded changes'):
            self.load()

    def test_wrong_before_rejected_even_with_consistent_hashes(self):
        self.audit['changes'][0]['before'] = 'not the original'
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'before differs'):
            self.load()

    def test_protected_source_binding_catalog_id_and_proposal_paths_rejected(self):
        cases = [(['evidence_reviews',0,'source_id'], 'different-source'),
            (['evidence_reviews',0,'source_binding'], {'excerpt_start':99}),
            (['definition_binding'], {'original_definition': {'id':'forged'}}),
            (['relation_candidates'], []), (['id'], 'm999')]
        for path,value in cases:
            with self.subTest(path=path):
                self.setUp()
                self.add_change('m030',path,value)
                self.flush()
                with self.assertRaises(c.CompileError):
                    self.load()

    def test_whole_sense_patch_cannot_change_key_or_add_identity(self):
        for key in ('key', 'source_id'):
            with self.subTest(key=key):
                self.setUp()
                sense = deepcopy(self.originals['review-a.json']['definition_reviews'][29]['senses'][0])
                sense[key] = 'forged'
                self.add_change('m030',['senses',0],sense)
                self.flush()
                with self.assertRaisesRegex(c.CompileError, 'protected source/binding/id/sense key/proposal'):
                    self.load()

    def test_explicit_reading_support_retraction_allowed_not_unknown_key(self):
        self.add_change('m030',['evidence_reviews',0,'supports_sense_keys'],[])
        self.add_change('m030',['evidence_reviews',0,'reading'],'不足以判断')
        self.flush()
        self.load()
        self.audit['changes'][-2]['after'] = ['nonexistent-sense']
        self.derived[self.derived_names[0]]['definition_reviews'][29]['evidence_reviews'][0]['supports_sense_keys'] = ['nonexistent-sense']
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'unknown sense key'):
            self.load()

    def test_unknown_role_and_duplicate_replacement_rejected(self):
        self.manifest['replacements'][0]['original'] = 'review-b.json'
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'unknown original review role'):
            self.load()
        self.setUp()
        self.manifest['replacements'].append(deepcopy(self.manifest['replacements'][0]))
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'duplicate original review replacement'):
            self.load()

    def test_derived_basename_path_escape_rejected(self):
        for name in ('../data/semantic_review.json','..\\outside.json','C:\\outside.json','nested/file.json'):
            with self.subTest(name=name):
                self.setUp()
                self.manifest['replacements'][0]['derived'] = name
                self.flush()
                with self.assertRaisesRegex(c.CompileError, 'expected artifact JSON basename'):
                    self.load()

    def test_review_outside_artifact_directory_rejected(self):
        paths=self.paths()
        paths[0]=c.ROOT/self.derived_names[0]
        with self.assertRaisesRegex(c.CompileError, 'same artifact directory'):
            self.load(paths=paths)

    def test_unselected_authority_role_rejected(self):
        paths=self.paths()
        paths[0]=c.ARTIFACTS/'review-a.json'
        with self.assertRaisesRegex(c.CompileError, 'exactly the explicitly authorized'):
            self.load(paths=paths)

    def test_shared_audit_unknown_role_and_extra_output_rejected(self):
        self.audit['changes'][0]['definition_id']='m090'
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'unauthorized/unmapped'):
            self.load()
        self.setUp()
        self.audit['output_sha256']['unused.json']='0'*64
        self.blobs[self.audit_name]=c.encode(self.audit)
        for entry in self.manifest['replacements']:
            entry['audit_sha256']=c.sha(self.blobs[self.audit_name])
        self.blobs[self.manifest_name]=c.encode(self.manifest)
        with self.assertRaisesRegex(c.CompileError, 'outputs must exactly match'):
            self.load()

    def test_repeated_field_or_missing_acceptance_rejected(self):
        self.audit['changes'].append(deepcopy(self.audit['changes'][0]))
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'duplicate/overlapping'):
            self.load()
        self.setUp()
        self.audit['changes'][0]['decision']='pending'
        self.flush()
        with self.assertRaisesRegex(c.CompileError, 'explicit accepted'):
            self.load()

    def test_transitive_output_collision_protected_before_read(self):
        ledger=c.Ledger(c.new_report())
        target=c.ARTIFACTS/self.audit_name
        with patch.object(Path,'is_file',return_value=True), patch.object(Path,'is_symlink',return_value=False), \
             patch.object(Path,'read_bytes',autospec=True,side_effect=lambda p:self.blobs[p.name]):
            with self.assertRaisesRegex(c.CompileError,'transitive replacement input'):
                c.load_review_inputs(self.paths(),ledger,c.ARTIFACTS/self.manifest_name,[target])
        self.assertIn(c.path_label(target),ledger.protected_paths)

    def test_audit_extra_input_hash_is_really_verified(self):
        self.blobs['compiler-cross-review.json']=b'{"review":"actual"}'
        self.audit['input_sha256']['compiler-cross-review.json']='0'*64
        self.blobs[self.audit_name]=c.encode(self.audit)
        for entry in self.manifest['replacements']:
            entry['audit_sha256']=c.sha(self.blobs[self.audit_name])
        self.blobs[self.manifest_name]=c.encode(self.manifest)
        with self.assertRaisesRegex(c.CompileError,'input hash mismatch'):
            self.load()

    def test_duplicate_derived_name_is_rejected(self):
        self.manifest['replacements'][1]['derived']=self.derived_names[0]
        self.flush()
        with self.assertRaisesRegex(c.CompileError,'duplicate or original-name derived'):
            self.load()

    def test_symlink_replacement_file_is_rejected(self):
        with patch.object(Path,'is_symlink',return_value=True):
            with self.assertRaisesRegex(c.CompileError,'escape/symlink'):
                c.artifact_basename(self.derived_names[0])

    def test_failed_cli_cannot_overwrite_transitive_audit(self):
        self.blobs['compile_semantic_review.py']=b'# synthetic compiler'
        self.blobs['semantic_review.py']=b'# synthetic validator'
        # Even a bad earlier declaration must not hide a later declared input.
        self.manifest['replacements'][0]['original']='unknown-role.json'
        self.flush()
        self.blobs['compile_semantic_review.py']=b'# synthetic compiler'
        self.blobs['semantic_review.py']=b'# synthetic validator'
        args=['--reviews',*[str(p) for p in self.paths()], '--review-replacements',str(c.ARTIFACTS/self.manifest_name),
            '--output',str(c.ARTIFACTS/'compiler-memory-output.json'),'--report',str(c.ARTIFACTS/self.audit_name),'--overwrite']
        with patch.object(Path,'is_file',return_value=True), patch.object(Path,'is_symlink',return_value=False), \
             patch.object(Path,'read_bytes',autospec=True,side_effect=lambda p:self.blobs[p.name]), \
             patch.object(c,'load_frozen',return_value=([],{},{},{},{})), \
             patch.object(c,'save_output') as save, patch('sys.stderr',new_callable=io.StringIO):
            self.assertEqual(c.main(args),1)
        save.assert_not_called()

    def test_cli_accepts_exact_authorized_replacements(self):
        self.blobs['compile_semantic_review.py']=b'# synthetic compiler'
        self.blobs['semantic_review.py']=b'# synthetic validator'
        self.blobs['catalog.json']=b'[]'
        args=['--reviews',*[str(p) for p in self.paths()], '--review-replacements',str(c.ARTIFACTS/self.manifest_name),
            '--output',str(c.ARTIFACTS/'compiler-memory-output.json'),'--report',str(c.ARTIFACTS/'compiler-memory-report.json')]
        def mocked_compile(*arguments, **options):
            options['report'].update(counts={}, requires_parent_review=False)
            return {'synthetic':True}
        with patch.object(Path,'is_file',return_value=True), patch.object(Path,'is_symlink',return_value=False), \
             patch.object(Path,'read_bytes',autospec=True,side_effect=lambda p:self.blobs[p.name]), \
             patch.object(c,'A_SHA256',self.a_pin),patch.object(c,'CATALOG_SHA256',c.sha(b'[]')), \
             patch.object(c,'load_frozen',return_value=([],{},{},{},{})), \
             patch.object(c,'compile_documents',side_effect=mocked_compile) as compile_mock, \
             patch.object(c,'save_output',return_value={'synthetic':True}) as save, patch('sys.stdout',new_callable=io.StringIO):
            self.assertEqual(c.main(args),0)
        self.assertEqual(save.call_count,2)
        self.assertEqual(compile_mock.call_args.args[6][0][2],self.derived[self.derived_names[0]])
        self.assertEqual(compile_mock.call_args.kwargs['report']['review_replacements']['change_count'],28)


if __name__ == '__main__':
    unittest.main()
