"""Isolated detail regressions: synthetic catalog/review and temporary SQLite only.

The legacy projection helpers below intentionally freeze the pre-fix assembly;
expected output must not reuse the new detail/relationship projection helpers.
"""
from copy import deepcopy
import hashlib
import json
import math

import pytest

from backend import semantic_review as sr, store
from backend.read_cache import ProjectionCache
from test_semantic_review import bundle  # Reuse the existing synthetic-only fixture.


@pytest.fixture
def isolated_detail(bundle, tmp_path, monkeypatch):
    catalog, document, catalog_path, review_path, save = bundle
    # Exercise normalization against all 150 definitions, including zero-hit ones.
    for index in range(4, 151):
        mid = f'm{index:03}'
        catalog.append(dict(catalog[1], id=mid, name=mid, aliases=[mid]))
        document['definition_reviews'].append(dict(deepcopy(document['definition_reviews'][1]), id=mid))
        document['frozen_literal_counts'][mid] = 0
    catalog_bytes = json.dumps(catalog, ensure_ascii=False).encode()
    catalog_path.write_bytes(catalog_bytes)
    document['catalog_sha256'] = hashlib.sha256(catalog_bytes).hexdigest()
    external = {'id': 'external-test', 'kind': 'external_source',
                'url': 'https://example.org/external', 'excerpt': 'Synthetic external evidence',
                'title': 'Synthetic source', 'supported_claim': 'Structure only'}
    document['evidence'].append(external)
    document['definition_reviews'][0]['external_evidence_ids'] = ['external-test']
    first = document['relations'][0]
    first['evidence_ids'] += ['external-test', 'cat-m001']
    document['relations'] += [
        dict(deepcopy(first), id='unrelated', source='m002', target='m003'),
        dict(deepcopy(first), id='incoming', source='m003', target='m001'),
        dict(deepcopy(first), id='not-accepted', status='candidate'),
        dict(deepcopy(first), id='same-form', target='m003', type='duplicate_entry',
             shared_forms=['甲'], evidence_ids=['cat-m001', 'cat-m003']),
    ]
    save()
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'detail.sqlite3')
    monkeypatch.setattr(store, '_DETAIL_STATISTICS_CACHE', ProjectionCache(2))
    monkeypatch.setattr(store, 'CATALOG_PATH', catalog_path)
    monkeypatch.setattr(sr, 'CATALOG_PATH', catalog_path)
    monkeypatch.setattr(sr, 'REVIEW_PATH', review_path)
    store.init_db()
    with store.connect() as con:
        for mode in ('real', 'demo'):
            rows = [
                ('parent-post', 'wb', 'post', 'post-source', '', '', '', 'parent post ' + mode),
                ('parent-comment', 'wb', 'comment', 'parent-source', 'post-source', '', '', 'parent comment ' + 'x' * 11000),
                ('wrong-platform', 'bili', 'post', 'post-source', '', '', '', 'must not enter context'),
                ('child', 'wb', 'comment', 'child-source', 'post-source', 'parent-source', '', '甲 child ' + mode),
                ('explicit', 'wb', 'comment', 'explicit-source', 'post-source', '', 'explicit context', '甲 explicit ' + mode),
            ]
            rows += [(f'target-{i:02}', 'bili', 'post', f'target-{i}', '', '', '', f'甲 target {i} {mode}') for i in range(12)]
            rows += [(f'beta-{i:02}', 'wb', 'post', f'beta-{i}', '', '', '', f'乙 beta {i} {mode}') for i in range(16)]
            for index, (suffix, platform, kind, source, post, parent, context, body) in enumerate(rows):
                con.execute('''INSERT INTO records
                    (id,platform,kind,source_id,post_id,parent_id,text,context,url,published_at,
                     collected_at,likes,comments,shares,views,data_mode,metadata)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (mode + '-' + suffix, platform, kind, source, post, parent, body, context,
                     'https://example.org/' + suffix, None if suffix == 'child' else f'2026-01-{index % 9 + 1:02}',
                     '2026-10-29', index, 2, 3, 4, mode, '{}'))
                if suffix in {'child', 'explicit'} or suffix.startswith('target-'):
                    con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (mode + '-' + suffix, 'm001', '甲', 0, 1))
                elif suffix.startswith('beta-'):
                    con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (mode + '-' + suffix, 'm002', '乙', 0, 1))
            # Duplicate definition/spans and an additional mention in one record.
            con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (mode + '-child', 'm003', '甲', 0, 1))
            con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (mode + '-child', 'm001', '甲', 2, 3))
    return bundle


def legacy_links(document):
    if not document:
        return []
    reviews = {r['id']: r for r in document['definition_reviews']}
    evidence = {e['id']: e for e in document['evidence']}
    links = []
    for edge in document['relations']:
        if edge['status'] != 'accepted':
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


def legacy_semantic_detail(mid, mode):
    if mode != 'real':
        return {'review': None, 'review_meta': {'status': 'real_only',
                'message': '演示模式不展示真实冻结语料的研读证据。'}}
    document, meta = sr.load_review(catalog_path=store.CATALOG_PATH)
    if document is not None:
        meta['source_snapshot'] = document['source_snapshot']
    return {'review': sr.expanded_word_review(document, mid) if document else None,
            'review_meta': meta}


def legacy_detail(mid, mode):
    catalog = store.load_catalog()
    with store.connect() as con:
        con.execute('BEGIN')
        records = {r['id']: dict(r) for r in con.execute(
            'SELECT * FROM records INDEXED BY record_mode WHERE data_mode=?', (mode,))}
        hits = [dict(h) for h in con.execute(
            'SELECT h.* FROM hits h JOIN records r INDEXED BY record_mode ON r.id=h.record_id WHERE r.data_mode=?', (mode,))]
    items = store._catalog_with_stats(catalog, records, hits, mode)
    item = next((m for m in items if m['id'] == mid), None)
    if item is None:
        return None
    wanted = store.canonical_ids(item, items)
    ids = list(dict.fromkeys(h['record_id'] for h in hits if h['meme_id'] in wanted))
    examples = []
    for rid in ids[:12]:
        r = records[rid]
        context = r['context']
        if not context and r['kind'] == 'comment':
            parents = [p['text'] for p in records.values() if p['platform'] == r['platform'] and
                       ((p['kind'] == 'post' and p['source_id'] == r['post_id']) or
                        (r['parent_id'] and p['kind'] == 'comment' and p['source_id'] == r['parent_id']))]
            context = '\n'.join(parents)[:10000]
        examples.append({'text': r['text'], 'context': context, 'platform': store.PLATFORMS.get(r['platform'], r['platform']),
                         'published_at': r['published_at'], 'url': r['url'], 'kind': r['kind'], 'data_mode': mode})
    document = sr.load_review(catalog_path=store.CATALOG_PATH)[0] if mode == 'real' else None
    relations = [link for link in legacy_links(document) if mid in [link['source'], link['target']]]
    return {'meme': item, 'examples': examples, 'relations': relations, **legacy_semantic_detail(mid, mode)}


@pytest.mark.parametrize('mode', ['real', 'demo'])
@pytest.mark.parametrize('mid', ['m001', 'm002', 'm003', 'm150'])
def test_detail_reads_one_projected_snapshot_and_matches_legacy(isolated_detail, monkeypatch, mode, mid):
    expected = legacy_detail(mid, mode)
    snapshot, connect, compute_stats = store._detail_snapshot, store.connect, store.compute_stats
    read_dataset = store._read_dataset
    calls, snapshots, queries, connections, datasets = [], [], [], [], []

    def observed_connect():
        con = connect()
        connections.append(con)
        con.set_trace_callback(queries.append)
        return con

    def observed_snapshot(requested, wanted, *, catalog):
        calls.append((requested, wanted))
        result = snapshot(requested, wanted, catalog=catalog)
        snapshots.append(result)
        return result

    def observed_dataset(con, requested, statistics_only):
        result = read_dataset(con, requested, statistics_only)
        datasets.append(result)
        return result

    def observed_stats(catalog, records, hits, requested):
        assert len(catalog) == 150
        assert records is datasets[0][0] and hits is datasets[0][1]
        assert all(set(row) == set(store.STATISTICS_COLUMNS.split(',')) for row in records.values())
        return compute_stats(catalog, records, hits, requested)

    monkeypatch.setattr(store, 'connect', observed_connect)
    monkeypatch.setattr(store, '_detail_snapshot', observed_snapshot)
    monkeypatch.setattr(store, '_read_dataset', observed_dataset)
    monkeypatch.setattr(store, 'dataset', lambda *a, **kw: pytest.fail('detail must not materialize the full dataset'))
    monkeypatch.setattr(store, 'compute_stats', observed_stats)
    monkeypatch.setattr(store, 'graph', lambda *a, **kw: pytest.fail('detail must not build a full graph'))
    actual = store.detail(mid, mode)
    wanted = store.canonical_ids(actual['meme'], isolated_detail[0])
    assert calls == [(mode, wanted)]
    assert len(connections) == 1
    assert sum(sql == 'BEGIN' for sql in queries) == 1
    assert sum(sql.startswith('SELECT ' + store.STATISTICS_COLUMNS + ',rowid AS _rowid FROM records') for sql in queries) == 1
    body_queries = [sql for sql in queries if sql.startswith('SELECT * FROM records')]
    assert len(body_queries) == (1 if actual['examples'] else 0)
    assert all(' AND id IN (' in sql for sql in body_queries)
    assert sum(sql.startswith('SELECT h.') for sql in queries) == 1
    assert json.dumps(actual, ensure_ascii=False) == json.dumps(expected, ensure_ascii=False)
    if mid in {'m001', 'm003'}:
        assert actual['meme']['stats']['matched_records'] == 14
        assert actual['meme']['stats']['mentions'] == 15
        assert actual['meme']['stats']['heat_score'] == round(100 * math.log1p(14) / math.log1p(16), 1)
        assert len(actual['examples']) == 12
        child = next(e for e in actual['examples'] if e['text'].startswith('甲 child'))
        assert child['context'].startswith('parent post ' + mode + '\nparent comment ')
        assert len(child['context']) == 10000 and 'must not enter' not in child['context']
        assert next(e for e in actual['examples'] if e['text'].startswith('甲 explicit'))['context'] == 'explicit context'
    if mode == 'demo':
        assert actual['relations'] == [] and actual['review'] is None
        assert 'synthetic-only' not in json.dumps(actual)


@pytest.mark.parametrize('mode', ['real', 'demo'])
@pytest.mark.parametrize('operation', ['detail', 'semantic_detail'])
def test_unknown_id_exits_before_dataset_or_review(isolated_detail, monkeypatch, mode, operation):
    def forbidden(*args, **kwargs):
        pytest.fail('unknown ID performed expensive work')
    for name in ('connect', 'dataset', 'compute_stats', 'graph'):
        monkeypatch.setattr(store, name, forbidden)
    monkeypatch.setattr(sr, 'load_review', forbidden)
    assert getattr(store, operation)('unknown', mode) is None


def test_one_checked_review_snapshot_and_no_unrelated_expansion(isolated_detail, monkeypatch):
    load, copy, expand_links, expand_word = sr.load_review, sr.deepcopy, sr.expanded_relations, sr.expanded_word_review
    loads, documents, full_copies, edge_copies, file_reads = [], [], [], [], []
    read_bytes = type(sr.REVIEW_PATH).read_bytes

    def observed_read(path):
        file_reads.append(path)
        return read_bytes(path)

    def observed_load(*args, **kwargs):
        result = load(*args, **kwargs)
        loads.append(result)
        return result

    def observed_copy(value):
        if isinstance(value, dict):
            if 'format_version' in value:
                full_copies.append(value)
            if 'cross_review' in value:
                edge_copies.append(value['id'])
        return copy(value)

    def observed_links(document, mid=None):
        documents.append(document)
        return expand_links(document, mid)

    def observed_word(document, mid):
        documents.append(document)
        return expand_word(document, mid)

    monkeypatch.setattr(type(sr.REVIEW_PATH), 'read_bytes', observed_read)
    monkeypatch.setattr(sr, 'load_review', observed_load)
    monkeypatch.setattr(sr, 'deepcopy', observed_copy)
    monkeypatch.setattr(sr, 'expanded_relations', observed_links)
    monkeypatch.setattr(sr, 'expanded_word_review', observed_word)
    actual = store.detail('m001', 'real')
    assert len(loads) == len(full_copies) == 1
    assert len(documents) == 2 and all(d is loads[0][0] for d in documents)
    assert loads[0][0] is not full_copies[0]  # Still never expose the checked cache object.
    assert file_reads.count(sr.REVIEW_PATH) == 1
    assert file_reads.count(store.CATALOG_PATH) == 1
    assert edge_copies == ['edge-test', 'incoming', 'same-form']
    assert [edge['id'] for edge in actual['relations']] == edge_copies
    assert actual['review_meta']['status'] == 'ready'


@pytest.mark.parametrize('operation', ['detail', 'semantic_detail'])
def test_demo_does_not_load_review_even_after_ready(isolated_detail, monkeypatch, operation):
    assert store.detail('m001', 'real')['review_meta']['status'] == 'ready'
    monkeypatch.setattr(sr, 'load_review', lambda *a, **kw: pytest.fail('demo loaded real review'))
    result = getattr(store, operation)('m001', 'demo')
    assert result['review_meta'] == {'status': 'real_only', 'message': '演示模式不展示真实冻结语料的研读证据。'}
    assert result['review'] is None
    if operation == 'detail':
        assert result['relations'] == []
    assert 'synthetic-only' not in json.dumps(result)


@pytest.mark.parametrize('state', ['unavailable', 'invalid-json', 'catalog-mismatch', 'unpublished'])
def test_invalid_review_withholds_both_projections_and_matches_legacy(isolated_detail, state, monkeypatch):
    catalog, document, catalog_path, review_path, save = isolated_detail
    assert store.detail('m001', 'real')['review_meta']['status'] == 'ready'
    if state == 'unavailable':
        monkeypatch.setattr(sr, 'REVIEW_PATH', review_path.parent / 'missing-review.json')
    elif state == 'invalid-json':
        review_path.write_text('{broken', encoding='utf-8')
    elif state == 'catalog-mismatch':
        document['catalog_sha256'] = '0' * 64
        save()
    else:
        document['publication']['status'] = 'draft'
        save()
    expected = legacy_detail('m001', 'real')
    actual = store.detail('m001', 'real')
    assert json.dumps(actual) == json.dumps(expected)
    assert actual['review'] is None and actual['relations'] == []
    assert actual['review_meta']['status'] == ('unavailable' if state == 'unavailable' else 'invalid')
    assert 'source_snapshot' not in actual['review_meta']
    assert store.semantic_detail('m001') == {key: actual[key] for key in ('review', 'review_meta')}
    assert 'synthetic-only' not in json.dumps(actual)


def test_outputs_isolate_snapshot_relations_review_and_later_requests(isolated_detail):
    pristine = deepcopy(isolated_detail[1])
    expected = store.detail('m001', 'real')
    result = store.detail('m001', 'real')
    # The same evidence appears in multiple links and the expanded word view.
    result['relations'][0]['evidence_details'][0]['excerpt'] = 'changed link'
    result['relations'][0]['external_evidence'][0]['excerpt'] = 'changed external'
    result['relations'][0]['catalog_evidence'][0]['quoted_fields']['name'] = 'changed catalog'
    result['relations'][0]['cross_review']['reason'] = 'changed audit'
    assert result['relations'][1] == expected['relations'][1]
    assert result['review'] == expected['review']
    result['review']['evidence_reviews'][0]['context']['excerpt'] = 'changed word'
    result['review']['external_evidence'][0]['excerpt'] = 'changed word external'
    result['review']['senses'][0]['meaning'] = 'changed sense'
    result['review_meta']['source_snapshot']['sample_posts'] = 999
    result['meme']['aliases'].append('changed alias')
    result['meme']['stats']['series'].clear()
    result['examples'][0]['text'] = 'changed example'
    assert isolated_detail[1] == pristine
    assert store.detail('m001', 'real') == expected
    assert store.semantic_detail('m001') == {key: expected[key] for key in ('review', 'review_meta')}
    graph = store.graph('real')
    assert [edge for edge in graph['links'] if 'm001' in (edge['source'], edge['target'])] == expected['relations']
    assert sr.load_review()[0] == pristine


def test_projection_does_not_copy_unrelated_edges_or_alias_input(isolated_detail, monkeypatch):
    document = isolated_detail[1]
    pristine = deepcopy(document)
    expected = legacy_links(document)
    assert sr.expanded_relations(document) == expected
    assert sr.expanded_relations(document, 'unknown') == []
    assert sr.expanded_relations(None, 'm001') == []
    projected = sr.expanded_relations(document, 'm001')
    assert projected == [edge for edge in expected if 'm001' in (edge['source'], edge['target'])]
    projected[0]['evidence_details'][0]['excerpt'] = 'mutated'
    projected[0]['evidence_ids'].clear()
    assert projected[1] == expected[2]
    assert document == pristine


def test_later_request_reads_new_publication_and_new_dataset(isolated_detail):
    before = store.detail('m001', 'real')
    document = isolated_detail[1]
    document['definition_reviews'][0]['reading_summary'] = 'New synthetic publication'
    document['relations'][0]['claim'] = 'New synthetic claim'
    document['source_snapshot']['sample_posts'] = 4
    isolated_detail[4]()
    with store.connect() as con:
        con.execute("UPDATE records SET text='changed current example' WHERE id='real-child'")
    after = store.detail('m001', 'real')
    assert before['review']['reading_summary'] != after['review']['reading_summary']
    assert after['review']['reading_summary'] == 'New synthetic publication'
    assert after['relations'][0]['evidence'] == 'New synthetic claim'
    assert after['review_meta']['source_snapshot']['sample_posts'] == 4
    assert any(e['text'] == 'changed current example' for e in after['examples'])
