"""All corpora, 150 definitions, release decisions and annotators below are synthetic."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest

from backend import reviewed_examples as rx, semantic_review
from scripts import prepare_evidence_pilot as pilot

ORIGINAL_SNAPSHOT_PROVIDER = rx._snapshot


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    source = tmp_path / 'original.sqlite3'
    with sqlite3.connect(source) as con:
        con.execute('CREATE TABLE protected(value TEXT)')
        con.execute("INSERT INTO protected VALUES ('do-not-change')")
    database = tmp_path / 'evidence.sqlite3'
    with sqlite3.connect(database) as con:
        con.executescript('''
        CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE definitions(meme_id TEXT PRIMARY KEY,ordinal INTEGER,name TEXT,aliases_json TEXT);
        CREATE TABLE contents(sha256 TEXT PRIMARY KEY,text TEXT);
        CREATE TABLE evidence_records(record_id TEXT PRIMARY KEY,platform TEXT,role TEXT,source_id TEXT,
          thread_id TEXT,thread_key TEXT,post_id TEXT,parent_id TEXT,published_at TEXT,published_day TEXT,
          month TEXT,collected_at TEXT,url TEXT,query TEXT,batch TEXT,text_sha TEXT,context_sha TEXT,
          record_sha TEXT,flags_json TEXT,provenance_json TEXT,metrics_json TEXT);
        CREATE TABLE evidence_hits(record_id TEXT,meme_id TEXT,term TEXT,start INTEGER,end INTEGER);
        ''')
    names = ['人机', '唐', '给', '米', '出生', '绿茶', '抽象', '安卓', '伞兵', '牛马', '逆天', '福瑞']
    catalog = [{'id': f'm{i:03}', 'name': names[i-1] if i <= len(names) else f'合成词{i}',
                'aliases': [names[i-1] if i <= len(names) else f'合成词{i}']} for i in range(1, 151)]
    catalog[1]['aliases'].append('唐人')
    catalog_path, review_path = tmp_path / 'catalog.json', tmp_path / 'review.json'
    catalog_path.write_bytes(rx.canonical(catalog))
    with sqlite3.connect(database) as con:
        con.executemany('INSERT INTO definitions VALUES (?,?,?,?)',
                        [(row['id'], i, row['name'], json.dumps(row['aliases'], ensure_ascii=False)) for i, row in enumerate(catalog, 1)])

    def insert(identity, text='人机模式是游戏中电脑控制角色，适合练习。', mid='m001', term='人机',
               platform='wb', role='post', thread=None, day='2026-01-02', context='合成前文：请勿以人机攻击其他玩家。'):
        thread = thread or identity
        text_sha, context_sha = rx.text_hash(text), rx.text_hash(context)
        row = {'record_id': identity, 'platform': platform, 'role': role, 'source_id': identity,
               'thread_id': thread, 'thread_key': platform + ':' + thread, 'post_id': thread, 'parent_id': None,
               'published_at': day + 'T12:00:00+08:00', 'published_day': day, 'month': day[:7],
               'collected_at': '2026-11-12T12:00:00+00:00', 'url': f'https://example.org/{identity}',
               'query': term, 'batch': 'synthetic', 'text_sha': text_sha, 'context_sha': context_sha,
               'flags_json': json.dumps({'preview_only': role == 'preview'}),
               'provenance_json': json.dumps({'author_id': 'PRIVATE_NEVER_PUBLISH'}), 'metrics_json': '{}'}
        row['record_sha'] = rx.digest(row)
        with sqlite3.connect(database) as con:
            for sha, body in ((text_sha, text), (context_sha, context)):
                con.execute('INSERT OR IGNORE INTO contents VALUES (?,?)', (sha, body))
            columns = ','.join(row)
            con.execute(f"INSERT INTO evidence_records ({columns}) VALUES ({','.join('?' for _ in row)})", list(row.values()))
            hits = []
            position = 0
            while True:
                start = text.find(term, position)
                if start < 0:
                    break
                hits.append((identity, mid, term, start, start + len(term)))
                position = start + len(term)
            con.executemany('INSERT INTO evidence_hits VALUES (?,?,?,?,?)', hits)
        return row | {'text': text, 'context': context}

    ref_text = '人机模式是游戏中电脑控制角色，适合练习。'
    insert('wb-reference', ref_text)
    insert('wb-tang', '唐人街是普通地名，这里的唐人不是对他人的贬损。', mid='m002', term='唐人')
    for i in range(44):
        insert(f'case-{i}', f'第{i}个合成局的电脑对手属于人机模式，和玩家对战不同。',
               platform='wb' if i % 2 == 0 else 'tieba', role=('post', 'floor', 'preview')[i % 3],
               thread=f'game-{i // 2}', day=f'2026-{(i % 3) + 1:02}-02')
    reviews = []
    for row in catalog:
        reviews.append({'id': row['id'], 'reading_summary': '合成逐义研读',
                        'support_status': 'saved_context_support' if row['id'] in {'m001', 'm002'} else 'catalog_only',
                        'senses': [{'key': 'literal', 'meaning': '合成领域本义', 'usage_function': '领域说明'}],
                        'boundary_notes': [], 'proposed_corrections': [], 'evidence_reviews': [], 'external_evidence_ids': []})
    evidence = []
    for mid, sid, body in [('m001', 'wb-reference', ref_text),
                           ('m002', 'wb-tang', '唐人街是普通地名，这里的唐人不是对他人的贬损。')]:
        eid = 'ctx-' + sid
        evidence.append({'id': eid, 'kind': 'saved_context', 'source_id': sid, 'url': f'https://example.org/{sid}',
                         'excerpt': body, 'excerpt_sha256': rx.text_hash(body), 'frozen_body_sha256': rx.text_hash(body), 'frozen_body_chars': len(body),
                         'excerpt_start': 0, 'excerpt_end': len(body), 'excerpt_is_full_frozen_body': True})
        next(row for row in reviews if row['id'] == mid)['evidence_reviews'].append(
            {'source_id': sid, 'evidence_id': eid, 'reading': '本义', 'reason': '合成游戏或地名领域说明。',
             'supports_sense_keys': ['literal']})
    document = {'format_version': 1, 'reviewer_kind': 'ai_semantic_reading', 'catalog_sha256': file_hash(catalog_path),
                'definition_reviews': reviews, 'evidence': evidence, 'relations': [],
                'frozen_literal_counts': {row['id']: 0 for row in catalog},
                'source_snapshot': {'start_date': '2025-10-26', 'end_date': '2026-10-25', 'time_zone': 'Asia/Shanghai',
                                    'source_bundle_sha256': 'a'*64, 'sample_posts': 100},
                'publication': {'status': 'published', 'reviewer_kind': 'ai_semantic_reading', 'decision_by': 'synthetic-release',
                                'semantic_accuracy_measured': False, 'source_staging_sha256': 'b'*64,
                                'published_at': '2026-11-01T12:00:00+08:00'},
                'compiler_audit': {'staging_only': False, 'decision_authority_supplied': True,
                                   'reading_conflicts_pending': [], 'original_decision_document': {'relations': []}}}
    review_path.write_bytes(rx.canonical(document))
    rx._validated_review.cache_clear()
    monkeypatch.setattr(semantic_review, 'REVIEW_PATH', review_path)
    monkeypatch.setattr(semantic_review, 'CATALOG_PATH', catalog_path)
    monkeypatch.setattr(rx, 'PILOT_ROOT', tmp_path / 'new-pilot-output')
    manifest = {'snapshot_id': 'synthetic-snapshot', 'built_at': '2026-11-13T00:00:00+00:00',
                'catalog_sha256': file_hash(catalog_path), 'review_sha256': file_hash(review_path),
                'source_database_sha256': file_hash(source), 'evidence_database_sha256': file_hash(database)}
    def verified_snapshot(snapshot_id=None):
        rx.require(snapshot_id is None or snapshot_id == manifest['snapshot_id'], 'snapshot_id_mismatch')
        for path, key in ((source, 'source_database_sha256'), (database, 'evidence_database_sha256'),
                          (catalog_path, 'catalog_sha256'), (review_path, 'review_sha256')):
            rx.require(file_hash(path) == manifest[key], 'synthetic_source_binding_mismatch')
        return deepcopy(manifest), database
    monkeypatch.setattr(rx, '_snapshot', verified_snapshot)
    def refresh():
        manifest['evidence_database_sha256'] = file_hash(database)
        manifest['review_sha256'] = file_hash(review_path)
        rx._validated_review.cache_clear()
    return {'database': database, 'source': source, 'catalog': catalog_path, 'review': review_path,
            'document': document, 'manifest': manifest, 'insert': insert, 'refresh': refresh}


def read_cases(directory):
    return [json.loads(line) for line in (directory / 'cases.jsonl').read_bytes().splitlines()]


def gold_row(case, label='normal'):
    return ({key: deepcopy(case[key]) for key in ('case_id', 'hashes', 'primary_span', 'text', 'context')}
            | {'review_status': 'accepted', 'reviewer_kind': 'human', 'reviewer': 'synthetic-test-human',
               'label': label, 'reason': '合成标注理由，不是真实人类金标。', 'evidence_quote': case['primary_span']['term']})


def simple_case(corpus, identity, text, thread, platform='wb', mid='m001', term='人机'):
    row = corpus['insert'](identity, text, mid, term, platform, thread=thread)
    with rx.connect(corpus['database']) as con:
        case = rx.make_case(row, rx.record_hits(con, identity, mid), 'synthetic-snapshot', mid)
    case.update(review_status='pending', reviewer_kind=None, label=None)
    return case


def test_prepare_preserves_sources_and_actual_unlabeled_30_scope(corpus):
    protected = [corpus[key] for key in ('source', 'database', 'catalog', 'review')]
    before = {path: file_hash(path) for path in protected}
    with sqlite3.connect(corpus['database']) as con:
        before_rows = con.execute('SELECT COUNT(*) FROM evidence_records').fetchone()[0]
    directory, manifest = pilot.prepare()
    cases = read_cases(directory)
    assert len(manifest['selected_definition_ids']) == 30
    assert set(pilot.ZERO_AUDIT_IDS).issubset(manifest['selected_definition_ids'])
    assert manifest['explicit_zero_audit'] == {'m053': 0, 'm125': 0, 'm126': 0}
    assert manifest['candidate_count'] == len(cases) < 600
    assert manifest['definition_selected_counts']['m001'] == 20
    assert all(n <= 20 for n in manifest['definition_selected_counts'].values())
    assert all(case['review_status'] == 'pending' and case['label'] is None for case in cases)
    assert len({case['case_id'] for case in cases}) == len(cases)
    assert 'PRIVATE_NEVER_PUBLISH' not in (directory / 'cases.jsonl').read_text(encoding='utf-8')
    assert before == {path: file_hash(path) for path in protected}
    with sqlite3.connect(corpus['database']) as con:
        assert con.execute('SELECT COUNT(*) FROM evidence_records').fetchone()[0] == before_rows
    assert rx.status()['human_gold_count'] == 0
    assert rx.status()['evaluation_status'] == 'awaiting_human_gold'
    assert rx.template()['annotations']
    with pytest.raises(rx.Unavailable, match='already_exists'):
        pilot.prepare()


def test_sampling_rotates_platform_month_role_and_unique_threads():
    rows = [{'record_id': str(i), 'platform': 'wb' if i % 2 else 'tieba', 'month': f'2026-0{i%3+1}',
             'role': ('post', 'floor', 'preview')[i%3], 'thread_key': f'thread-{i//2}'} for i in range(60)]
    chosen = pilot.sample_records(rows)
    assert len(chosen) == 20 and len({row['thread_key'] for row in chosen}) == 20
    assert {row['platform'] for row in chosen} == {'wb', 'tieba'}
    assert {row['role'] for row in chosen} == {'post', 'floor', 'preview'}
    assert pilot.sample_records([]) == []


@pytest.mark.parametrize('maximum', [0, 21, True, 1.5])
def test_invalid_sampling_limit(maximum):
    with pytest.raises(rx.Unavailable):
        pilot.sample_records([], maximum)


def test_case_occurrence_is_not_all_same_definition_label(corpus):
    case = simple_case(corpus, 'twice', '人机模式中出现人机敌兵。', 'twice')
    assert case['primary_span'] == {'term': '人机', 'start': 0, 'end': 2}
    assert len(case['all_same_definition_hits']) == 2
    assert rx.validate_case(case) is case
    assert 'label' not in case['primary_span']


@pytest.mark.parametrize('field,value', [('text', '伪造正文'), ('context', '伪造上下文'), ('case_id', 'case-forged'),
                                         ('meme_id', 'm999'), ('primary_span', {'start': 0, 'end': 1, 'term': '人'})])
def test_case_binding_tampering_rejected(corpus, field, value):
    case = simple_case(corpus, 'bound', '人机领域说明。', 'bound')
    case[field] = value
    with pytest.raises(rx.Unavailable):
        rx.validate_case(case)


def test_transitive_thread_and_cross_platform_near_copy_isolation(corpus):
    a = simple_case(corpus, 'split-a', '人机模式需要玩家练习操作。', 'shared')
    b = simple_case(corpus, 'split-b', '人机对手可用于练习反应。', 'shared')
    c = simple_case(corpus, 'split-c', '人机 对手，可用于练习反应！！！', 'elsewhere', platform='tieba')
    reference = deepcopy(a) | {'reference_id': 'synthetic-reference'}
    cases = [a, b, c]
    splits = pilot.assign_splits(cases, [reference], rx.snapshot_bindings(corpus['manifest']))
    assert {case['split'] for case in cases} == {'reference'}
    assert len(splits['groups']) == 1
    pilot.assert_no_leakage(cases, [reference], splits)
    cases[2]['split'] = 'test'
    with pytest.raises(rx.Unavailable):
        pilot.assert_no_leakage(cases, [reference], splits)


def test_thread_key_is_platform_qualified_not_author(corpus):
    a = simple_case(corpus, 'thread-wb', '人机游戏领域说明甲。', 'same', 'wb')
    b = simple_case(corpus, 'thread-tieba', '人机游戏领域说明乙。', 'same', 'tieba')
    splits = pilot.assign_splits([a, b], [], rx.snapshot_bindings(corpus['manifest']))
    assert len(splits['groups']) == 2


def test_retrieval_old_ai_only_no_pending_and_excludes_current_text_context(corpus):
    directory, manifest = pilot.prepare()
    result = rx.retrieve('这一句说的是人机还是玩家？')
    assert result['status'] == 'ready' and 1 <= len(result['examples']) <= 3
    assert all(row['reviewer_kind'] == 'ai_semantic_reading' for row in result['examples'])
    assert manifest['eligible_reference_count'] == 2
    known = next(e for e in result['examples'] if e['meme_id'] == 'm001')
    assert rx.retrieve(known['text'])['examples'] == []
    near = '  ' + known['text'].replace('，', '！！！') + '  '
    assert rx.retrieve(near)['examples'] == []
    assert rx.retrieve('人机是什么意思？', context=known['text'])['examples'] == []
    assert rx.retrieve('人机是什么意思？', context='上下文：' + known['text'] + '；接着讨论。')['examples'] == []
    assert rx.retrieve(known['text'][:12])['examples'] == []
    assert rx.retrieve(known['text'][:12].replace('是', ' 是，'))['examples'] == []
    assert rx.retrieve('摘自wb-reference，究竟是不是人机？')['examples'] == []
    assert rx.retrieve('完全没有目标词形。')['status'] == 'empty'
    assert len(rx.retrieve('人机和唐人', limit=1)['examples']) == 1
    before = file_hash(corpus['database'])
    for _ in range(3):
        rx.status(); rx.template(); rx.retrieve('人机')
    assert file_hash(corpus['database']) == before


@pytest.mark.parametrize('limit', [0, 4, True, 1.5])
def test_retrieval_limit_is_bounded(corpus, limit):
    with pytest.raises(rx.Unavailable, match='limit'):
        rx.retrieve('人机', limit=limit)


def test_empty_pool_is_ready_not_fabricated_examples(corpus):
    with sqlite3.connect(corpus['database']) as con:
        con.execute('DELETE FROM evidence_hits')
        con.execute('DELETE FROM evidence_records')
    corpus['refresh']()
    _, manifest = pilot.prepare()
    assert manifest['candidate_count'] == manifest['eligible_reference_count'] == 0
    assert len(manifest['selected_definition_ids']) == 30
    assert rx.retrieve('人机')['status'] == 'empty'
    assert rx.status()['candidate_count'] == 0
    assert rx.template()['annotations'] == []


def test_missing_product_is_unavailable_not_zero(corpus):
    with pytest.raises(rx.Unavailable):
        rx.status()


@pytest.mark.parametrize('tamper', ['catalog', 'review', 'source', 'database'])
def test_snapshot_bound_files_tampering_rejected(corpus, tamper):
    pilot.prepare()
    path = corpus[tamper]
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(rx.Unavailable):
        rx.status()


def test_partial_excerpt_prefix_is_not_a_full_source_match(corpus):
    extra = corpus['document']['evidence'][0]['excerpt'] + '新增正文，不能只凭前缀冒充旧冻结原文。'
    with sqlite3.connect(corpus['database']) as con:
        sha = rx.text_hash(extra)
        con.execute('INSERT INTO contents VALUES (?,?)', (sha, extra))
        con.execute('UPDATE evidence_records SET text_sha=? WHERE record_id=?', (sha, 'wb-reference'))
    corpus['refresh']()
    _, manifest = pilot.prepare()
    assert manifest['reference_exclusions']['full_body_or_excerpt_mismatch'] == 1
    assert rx.retrieve('人机')['status'] == 'empty'


@pytest.mark.parametrize('change', ['uncertain', 'unsupported', 'unpublished'])
def test_noneligible_readings_never_enter_reference(corpus, change):
    document = deepcopy(corpus['document'])
    if change == 'uncertain':
        document['definition_reviews'][0]['evidence_reviews'][0]['reading'] = '疑似且证据不足'
    elif change == 'unsupported':
        document['definition_reviews'][0]['evidence_reviews'][0]['supports_sense_keys'] = []
    else:
        document['publication']['status'] = 'pending'
    corpus['review'].write_bytes(rx.canonical(document))
    corpus['refresh']()
    if change == 'unpublished':
        with pytest.raises(rx.Unavailable, match='not_published'):
            pilot.prepare()
    else:
        pilot.prepare()
        assert rx.retrieve('人机')['status'] == 'empty'


def update_product(directory, filename, document):
    data = rx.canonical(document) + b'\n'
    (directory / filename).write_bytes(data)
    manifest = json.loads((directory / 'manifest.json').read_bytes())
    manifest['files'][filename] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    (directory / 'manifest.json').write_bytes(rx.canonical(manifest))


@pytest.mark.parametrize('change', ['pending', 'human', 'test', 'reading', 'source'])
def test_rebound_but_unreviewed_or_wrong_source_reference_rejected(corpus, change):
    directory, _ = pilot.prepare()
    doc = json.loads((directory / 'reference_cases.json').read_bytes())
    ref = doc['examples'][0]
    if change == 'pending':
        ref['review_status'] = 'pending'
    elif change == 'human':
        ref['reviewer_kind'] = 'human'
    elif change == 'test':
        ref['split'] = 'test'
    elif change == 'reading':
        ref['reading'] = '伪造审核结论'
    else:
        ref['source_id'] = 'wrong-source'
    update_product(directory, 'reference_cases.json', doc)
    with pytest.raises(rx.Unavailable):
        rx.retrieve('人机')


def test_reference_split_manifest_conflict_rejected(corpus):
    directory, _ = pilot.prepare()
    document = json.loads((directory / 'splits.json').read_bytes())
    next(group for group in document['groups'] if group['reference_ids'])['split'] = 'test'
    update_product(directory, 'splits.json', document)
    with pytest.raises(rx.Unavailable, match='split_conflict'):
        rx.status()


def test_raw_product_sha_tamper_rejected(corpus):
    directory, _ = pilot.prepare()
    path = directory / 'reference_cases.json'
    raw = path.read_bytes()
    path.write_bytes(raw.replace(b'\"reading\":', b'\"READING\":', 1))
    with pytest.raises(rx.Unavailable):
        rx.retrieve('人机')


@pytest.fixture
def evaluation(corpus):
    directory, _ = pilot.prepare()
    cases, references, splits, bindings = pilot.load_evaluation_bundle()
    tests = [case for case in cases if case['split'] == 'test']
    assert tests
    gold = {'schema': 'memescope.evidence-gold.v1', 'bindings': bindings, 'annotations': [gold_row(case) for case in tests]}
    predictions = {'schema': 'memescope.evidence-predictions.v1', 'bindings': bindings,
                   'predictions': [{key: row[key] for key in ('case_id', 'hashes', 'primary_span', 'label')} for row in gold['annotations']]}
    return cases, references, splits, bindings, gold, predictions


def test_input_longest_match_boundaries_and_original_duplicate_ids():
    definitions = [{'meme_id': mid, 'aliases_json': json.dumps(aliases)} for mid, aliases in
                   [('m001', ['唐']), ('m002', ['唐人']), ('m003', ['give']), ('m004', ['唐人'])]]
    assert rx.match_definition_ids('唐人以及giveaway', definitions) == {'m002', 'm004'}
    assert rx.match_definition_ids('唐人以及唐，Give 普通动词。', definitions) == {'m001', 'm002', 'm003', 'm004'}


def test_without_human_gold_metrics_are_null(evaluation):
    cases, references, splits, bindings, _, predictions = evaluation
    assert pilot.evaluate(cases, references, splits, bindings, None, predictions)['metrics'] is None
    template = pilot._form(cases, bindings)
    result = pilot.evaluate(cases, references, splits, bindings, template, predictions)
    assert result['status'] == 'awaiting_human_gold' and result['metrics'] is None


@pytest.mark.parametrize('field,value', [('label', None), ('label', 'meme'), ('reviewer_kind', 'ai_semantic_reading'),
                                         ('review_status', 'candidate'), ('reason', ''), ('reviewer', ''),
                                         ('evidence_quote', '证据并未在原文出现'), ('case_id', 'unknown'),
                                         ('primary_span', {'start': 0, 'end': 1, 'term': '人'})])
def test_invalid_or_not_human_gold_rejected(evaluation, field, value):
    cases, references, splits, bindings, gold, predictions = evaluation
    gold['annotations'][0][field] = value
    with pytest.raises(rx.Unavailable):
        pilot.evaluate(cases, references, splits, bindings, gold, predictions)


def test_hash_bound_gold_and_predictions_rejected(evaluation):
    cases, references, splits, bindings, gold, predictions = evaluation
    gold['annotations'][0]['hashes']['context_sha256'] = '0'*64
    with pytest.raises(rx.Unavailable, match='binding'):
        pilot.evaluate(cases, references, splits, bindings, gold, predictions)


def test_non_test_gold_and_prediction_rejected(evaluation):
    cases, references, splits, bindings, gold, predictions = evaluation
    other = next(case for case in cases if case['split'] != 'test')
    gold['annotations'] = [gold_row(other)]
    with pytest.raises(rx.Unavailable, match='non_test'):
        pilot.evaluate(cases, references, splits, bindings, gold, predictions)


def test_four_class_metrics_include_uncertain_and_missing_predictions(evaluation):
    cases, references, splits, bindings, gold, predictions = evaluation
    for i, row in enumerate(gold['annotations']):
        row['label'] = rx.LABELS[i % 4]
    predictions['predictions'] = [{key: row[key] for key in ('case_id', 'hashes', 'primary_span', 'label')}
                                  for row in gold['annotations'][:-1]]
    result = pilot.evaluate(cases, references, splits, bindings, gold, predictions)
    metrics = result['metrics']
    assert set(metrics['confusion_matrix']) == set(rx.LABELS)
    assert set(metrics['per_class']) == set(rx.LABELS)
    assert metrics['coverage']['prediction_coverage'] < 1
    assert len(metrics['missing_predictions']) == 1
    assert metrics['accuracy'] < 1
    assert sum(row['support'] for row in metrics['per_class'].values()) == len(gold['annotations'])
    assert 0 <= metrics['macro_f1'] < 1


def test_absent_classes_not_omitted_to_inflate_macro_f1(evaluation):
    cases, references, splits, bindings, gold, predictions = evaluation
    result = pilot.evaluate(cases, references, splits, bindings, gold, predictions)
    assert result['metrics']['per_class']['normal']['f1'] == 1
    assert result['metrics']['macro_f1'] is None
    assert result['metrics']['macro_f1_status'] == 'partial_gold_class_coverage'
    assert set(result['metrics']['missing_gold_classes']) == {'benign_meme', 'harmful', 'uncertain'}
    assert result['metrics']['per_class']['uncertain']['f1'] == 0


def test_cli_evaluate_no_model_or_network(corpus, capsys):
    pilot.prepare()
    assert pilot.main(['evaluate', '--snapshot-id', 'synthetic-snapshot']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['status'] == 'awaiting_human_gold' and result['metrics'] is None


@pytest.mark.parametrize('code,status_code', [('snapshot_missing', 503), ('invalid_snapshot_id', 422), ('snapshot_changed', 409)])
def test_real_evidence_exception_contract_preserved(corpus, monkeypatch, code, status_code):
    from backend import evidence
    def missing(_=None):
        raise evidence.EvidenceError(status_code, code, 'synthetic unavailable')
    monkeypatch.setattr(evidence, 'require_snapshot', missing)
    with pytest.raises(rx.Unavailable) as raised:
        ORIGINAL_SNAPSHOT_PROVIDER()
    assert raised.value.code == code and raised.value.status_code == status_code


def test_null_context_and_missing_url_are_not_invented(corpus):
    row = corpus['insert']('no-context', context='')
    with sqlite3.connect(corpus['database']) as con:
        con.execute('UPDATE evidence_records SET context_sha=NULL,url=NULL WHERE record_id=?', ('no-context',))
    with rx.connect(corpus['database']) as con:
        row = rx.record_rows(con, 'WHERE r.record_id=?', ('no-context',)).fetchone()
        case = rx.make_case(row, rx.record_hits(con, 'no-context', 'm001'), 'synthetic-snapshot', 'm001')
        with pytest.raises(sqlite3.OperationalError):
            con.execute("INSERT INTO contents VALUES ('not-allowed','never-write')")
    assert case['context'] == '' and case['url'] is None
    assert case['hashes']['context_sha256'] == rx.text_hash('')
    assert case['hashes']['source_context_sha256'] is None
    assert case['flags']['context_missing'] is True and case['flags']['source_url_missing'] is True
    rx.validate_case(case)


def test_cross_platform_near_copy_with_small_prefix_is_grouped(corpus):
    body = '人机模式中的电脑控制角色主要供玩家练习操作与熟悉游戏规则。'
    a = simple_case(corpus, 'near-a', body, 'near-a')
    b = simple_case(corpus, 'near-b', '转载：' + body, 'near-b', platform='tieba')
    splits = pilot.assign_splits([a, b], [], rx.snapshot_bindings(corpus['manifest']))
    assert len(splits['groups']) == 1
    assert a['group_id'] == b['group_id'] and a['split'] == b['split']


def test_frozen_excerpt_sha_mismatch_is_disclosed_and_not_retrieved(corpus):
    document = deepcopy(corpus['document'])
    document['evidence'][0]['excerpt_sha256'] = '0'*64
    corpus['review'].write_bytes(rx.canonical(document))
    corpus['refresh']()
    _, manifest = pilot.prepare()
    assert manifest['reference_exclusions']['frozen_excerpt_sha_mismatch'] == 1
    assert rx.retrieve('请判断人机模式的实际领域语义。')['examples'] == []


def test_retrieval_has_at_most_three_distinct_sources(corpus):
    document = deepcopy(corpus['document'])
    for i in range(4):
        sid, eid = f'wb-extra-{i}', f'ctx-extra-{i}'
        body = f'第{i}条合成人机游戏领域参考，说明电脑对手用途，不是攻击玩家。'
        corpus['insert'](sid, body)
        document['evidence'].append({'id': eid, 'kind': 'saved_context', 'source_id': sid,
            'url': f'https://example.org/{sid}', 'excerpt': body, 'excerpt_sha256': rx.text_hash(body),
            'frozen_body_sha256': rx.text_hash(body), 'frozen_body_chars': len(body),
            'excerpt_start': 0, 'excerpt_end': len(body), 'excerpt_is_full_frozen_body': True})
        document['definition_reviews'][0]['evidence_reviews'].append({'source_id': sid, 'evidence_id': eid,
            'reading': '本义', 'reason': '合成游戏领域说明。', 'supports_sense_keys': ['literal']})
    corpus['review'].write_bytes(rx.canonical(document))
    corpus['refresh']()
    _, manifest = pilot.prepare()
    result = rx.retrieve('请比较人机与唐人词的领域含义，需要不同原句参考。')
    assert len(result['examples']) == len({r['source_id'] for r in result['examples']}) == 3
    assert manifest['reference_exclusions']['reference_cap'] == 2
    assert len(rx.retrieve('请比较人机与唐人词的领域含义，需要不同原句参考。', limit=2)['examples']) == 2


@pytest.mark.parametrize('filename', ['cases.jsonl', 'reference_cases.json', 'review-template.json', 'splits.json'])
def test_every_product_sha_is_checked_even_in_lightweight_status(corpus, filename):
    directory, _ = pilot.prepare()
    path = directory / filename
    data = path.read_bytes()
    path.write_bytes(b'!' + data[1:])
    with pytest.raises(rx.Unavailable):
        rx.status()


def test_self_rebound_case_still_requires_actual_snapshot_record(corpus):
    directory, _ = pilot.prepare()
    cases = read_cases(directory)
    case = next(c for c in cases if c['record_id'].startswith('case-'))
    case['text'] += '添加并未冻结的正文。'
    case['hashes']['text_sha256'] = rx.text_hash(case['text'])
    identity = {'meme_id': case['meme_id'], 'record_id': case['record_id'],
                'hashes': {k: v for k, v in case['hashes'].items() if k != 'case_sha256'}}
    case['case_id'] = 'case-' + rx.digest(identity)[:24]
    case['hashes']['case_sha256'] = rx.case_digest(case)
    rx.validate_case(case)
    data = b''.join(rx.canonical(c) + b'\n' for c in cases)
    (directory / 'cases.jsonl').write_bytes(data)
    manifest = json.loads((directory / 'manifest.json').read_bytes())
    manifest['files']['cases.jsonl'] = {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    (directory / 'manifest.json').write_bytes(rx.canonical(manifest))
    with pytest.raises(rx.Unavailable, match='source_binding'):
        pilot.load_evaluation_bundle()


@pytest.mark.parametrize('hash_key', ['case_sha256', 'text_sha256', 'context_sha256', 'primary_span_sha256', 'record_sha256'])
def test_each_prediction_hash_binding_is_required(evaluation, hash_key):
    cases, references, splits, bindings, gold, predictions = evaluation
    predictions['predictions'][0]['hashes'] = deepcopy(predictions['predictions'][0]['hashes'])
    predictions['predictions'][0]['hashes'][hash_key] = '0'*64
    with pytest.raises(rx.Unavailable, match='binding'):
        pilot.evaluate(cases, references, splits, bindings, gold, predictions)


def test_invalid_prediction_is_rejected_even_without_gold(evaluation):
    cases, references, splits, bindings, _, predictions = evaluation
    predictions['predictions'][0]['label'] = 'unsupported_class'
    with pytest.raises(rx.Unavailable):
        pilot.evaluate(cases, references, splits, bindings, None, predictions)


def test_development_or_reference_predictions_are_rejected(evaluation):
    cases, references, splits, bindings, gold, predictions = evaluation
    other = next(case for case in cases if case['split'] != 'test')
    row = gold_row(other)
    predictions['predictions'] = [{key: row[key] for key in ('case_id', 'hashes', 'primary_span', 'label')}]
    with pytest.raises(rx.Unavailable, match='non_test'):
        pilot.evaluate(cases, references, splits, bindings, gold, predictions)
