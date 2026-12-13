"""Synthetic temporary DB evidence contracts; never live collection or source writes."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend import evidence, main, store
from scripts import build_evidence_snapshot as builder

SOURCE_SCHEMA = '''CREATE TABLE records(
 id TEXT PRIMARY KEY,platform TEXT,kind TEXT,source_id TEXT,post_id TEXT,parent_id TEXT,
 text TEXT,context TEXT,url TEXT,published_at TEXT,collected_at TEXT,
 likes INTEGER,comments INTEGER,shares INTEGER,views INTEGER,data_mode TEXT,query TEXT,batch TEXT,metadata TEXT);
CREATE TABLE hits(record_id TEXT,meme_id TEXT,term TEXT,start INTEGER,end INTEGER,PRIMARY KEY(record_id,meme_id,start,end));'''


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    source_dir = tmp_path / 'static'
    source_dir.mkdir()
    source, catalog_path, review_path = source_dir / 'source.sqlite3', source_dir / 'catalog.json', source_dir / 'review.json'
    catalog = [{'id': f'm{i:03}', 'name': name, 'aliases': [name]} for i, name in enumerate(
        ['人机', '红温', '人机', '给', *[f'词{i:03}' for i in range(5, 151)]], 1)]
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False), encoding='utf-8')
    review_path.write_text('{"frozen":true}', encoding='utf-8')
    con = sqlite3.connect(source)
    con.executescript(SOURCE_SCHEMA)

    def record(rid, text, platform='tieba', kind='comment', published='2026-01-02T00:00:00+08:00', parent='', context='', meta=None, mode='real'):
        dt = datetime.fromisoformat(published) if published else None
        metadata = {'metrics_missing': ['likes', 'shares', 'views'], 'observations': [{'receipt_sha256': 'a' * 64}],
                    'cookies': 'PRIVATE_COOKIE', 'author': {'user_id': 'PRIVATE_USER'}}
        if platform == 'tieba' and dt is not None and dt.tzinfo is not None:
            metadata.update(time_original=str(int(dt.timestamp())), time_source='first_floor.time' if kind == 'post' else 'comment.time',
                            time_missing=False, published_date_shanghai=dt.date().isoformat(), published_precision='second')
        metadata.update(meta or {})
        con.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (rid, platform, kind, '100' if kind == 'post' else rid, '100', parent, text, context,
                     'https://tieba.baidu.com/p/100?token=PRIVATE#x' if platform == 'tieba' else 'https://weibo.com/1/2',
                     published, '2026-11-12T00:00:00+08:00', 0, 2, 0, 0, mode, '查询', 'synthetic', json.dumps(metadata)))

    record('w1', '😀人机人机红温', 'wb', 'post', '2025-10-26T00:00:00+08:00')
    record('p1', '人机', kind='post', meta={'body_source': 'first_floor'})
    record('f1', '给红温', context='实际主帖正文', meta={'context_sources': [{'kind': 'post', 'source_id': '100', 'within_annual_window': True, 'receipt_sha256': 'b' * 64}]})
    record('u1', '红温', parent='unknown', context='未知角色上文')
    record('v1', '人机红温', parent='f1', context='保存的父评论', meta={'body_source': 'embedded_preview', 'reply_collection_scope': 'preview_only'})
    record('p2', '红温', kind='post', meta={'body_source': 'thread_title_only', 'body_truncated': True})
    record('ctx', '没有目标词', context='人机红温')
    record('outside1', '人机', 'wb', 'post', '2025-10-25T23:59:59+08:00')
    record('outside2', '人机', 'wb', 'post', '2026-10-26T00:00:00+08:00')
    record('naive', '人机', 'wb', 'post', '2025-10-26T00:00:00')
    record('badtime', '人机', meta={'published_date_shanghai': '2026-01-03'})
    record('demo', '人机', mode='demo')
    record('other', '人机', 'bili', 'post')
    hits = [('w1', 'm001', '人机', 1, 3), ('w1', 'm001', '人机', 3, 5), ('w1', 'm003', '人机', 1, 3),
            ('w1', 'm003', '人机', 3, 5), ('w1', 'm002', '红温', 5, 7),
            ('p1', 'm001', '人机', 0, 2), ('p1', 'm003', '人机', 0, 2),
            ('f1', 'm004', '给', 0, 1), ('f1', 'm002', '红温', 1, 3),
            ('u1', 'm002', '红温', 0, 2), ('v1', 'm001', '人机', 0, 2), ('v1', 'm003', '人机', 0, 2),
            ('v1', 'm002', '红温', 2, 4), ('p2', 'm002', '红温', 0, 2),
            ('ctx', 'm001', '人机', 0, 2), ('f1', 'm001', '给', 0, 1), ('f1', 'unknown', '给', 0, 1)]
    con.executemany('INSERT INTO hits VALUES (?,?,?,?,?)', hits)
    con.commit()
    con.close()
    root = tmp_path / 'snapshots'
    before = builder.source_fingerprint(source)
    manifest = builder.build_snapshot(source, root, catalog_path=catalog_path, review_path=review_path)
    assert builder.source_fingerprint(source) == before
    monkeypatch.setattr(evidence, 'SNAPSHOT_ROOT', root)
    monkeypatch.setattr(evidence, 'CATALOG_PATH', catalog_path)
    monkeypatch.setattr(evidence, 'REVIEW_PATH', review_path)
    return {'source': source, 'catalog': catalog_path, 'review': review_path, 'root': root,
            'manifest': manifest, 'id': manifest['snapshot_id'], 'database': root / manifest['snapshot_id'] / 'evidence.sqlite3'}


def test_scope_counts_duplicate_spans_and_unknown_role(snapshot):
    result = evidence.summary(platform='all')
    assert '关键词检索' in result['methodology']['sampling']
    assert result['methodology']['literal_match_method'] == evidence.MATCH_METHOD
    assert '不是' not in str(result['warnings']) + str(result['methodology'])
    stats = result['summary']
    assert stats['denominator_records'] == 7
    assert stats['literal_records'] == 6
    assert stats['stored_hit_rows'] == 14
    assert stats['literal_occurrences'] == 10
    assert stats['record_definition_pairs'] == 12
    assert stats['quality']['unknown_role'] == 1
    assert len(result['items']) == 150
    assert result['items'][0]['matched_records'] == 3
    assert result['items'][2]['matched_records'] == 3
    assert result['items'][149]['matched_records'] == 0
    assert snapshot['manifest']['excluded']['hits:invalid_span_or_alias'] == 2
    assert snapshot['manifest']['excluded']['hits:unknown_definition'] == 1
    tieba = evidence.summary()['summary']
    assert tieba['denominator_records'] == 6 and tieba['literal_records'] == 5
    assert evidence.summary(role='floor')['summary']['denominator_records'] == 2
    assert evidence.summary(role='preview')['summary']['denominator_records'] == 1
    assert evidence.summary(role='post')['summary']['quality']['title_only'] == 1


def test_date_boundaries_calendar_and_null_no_sample(snapshot):
    wb = evidence.summary(platform='wb', month='2025-10')
    assert wb['summary']['denominator_records'] == 1
    months = wb['window']['months']
    assert len(months) == 13
    assert months[0]['start_date'] == '2025-10-26' and months[0]['days'] == 6
    assert months[-1]['end_date'] == '2026-10-25' and months[-1]['days'] == 25
    empty = evidence.summary(platform='wb', role='preview')
    assert empty['summary']['sample_status'] == 'no_sample'
    assert empty['summary']['literal_records'] is None
    assert empty['items'][0]['matched_records'] is None
    assert snapshot['manifest']['excluded']['wb:outside_window'] == 2
    assert snapshot['manifest']['excluded']['wb:unknown_or_inconsistent_publication'] == 1
    assert snapshot['manifest']['excluded']['tieba:unknown_or_inconsistent_publication'] == 1


def test_monthly_trends_keep_platform_role_definition_and_snapshot_counts(snapshot, monkeypatch):
    def no_source(*args, **kwargs):
        raise AssertionError('Monthly trends must use the packaged snapshot')
    monkeypatch.setattr(store, 'connect', no_source)
    for platform, role in [('tieba', 'all'), ('tieba', 'post'), ('tieba', 'preview'), ('wb', 'all')]:
        result = evidence.trends(platform=platform, role=role, snapshot_id=snapshot['id'])
        assert result['snapshot_id'] == snapshot['id']
        assert len(result['months']) == 13
        assert len(result['items']) == 150
        assert result['months'][0]['days'] == 6 and result['months'][-1]['days'] == 25
        assert sum(month['summary']['denominator_records'] for month in result['months']) == result['summary']['denominator_records']
        for month in result['months']:
            expected = evidence.summary(platform=platform, role=role, month=month['month'])
            assert month['summary'] == expected['summary']
            assert month['items'] == expected['items']
            if month['summary']['denominator_records'] == 0:
                assert month['items'][0]['matched_records'] is None
        assert result['items'][0]['matched_records'] == result['items'][2]['matched_records']


def test_monthly_trends_endpoint_validates_scope_and_snapshot(snapshot):
    client = TestClient(main.app)
    response = client.get('/api/evidence/trends?platform=tieba&role=post')
    assert response.status_code == 200
    assert response.json()['summary']['denominator_records'] == 2
    assert client.get('/api/evidence/trends?platform=bili').status_code == 422
    assert client.get('/api/evidence/trends?role=invalid').status_code == 422
    assert client.get('/api/evidence/trends?snapshot_id=ev1-' + '0' * 32).status_code == 409


def test_original_text_sha_context_and_metrics(snapshot):
    result = evidence.examples('m001', platform='wb', snapshot_id=snapshot['id'])
    row = result['examples'][0]
    assert row['text'] == '😀人机人机红温'
    assert row['hits'][0]['start'] == 1 and row['hits'][0]['end'] == 3
    assert row['text_sha256'] == hashlib.sha256(row['text'].encode('utf-8')).hexdigest()
    assert row['receipt_sha256s'] == ['a' * 64] and row['record_sha256'] != 'a' * 64
    assert row['metrics']['likes'] == {'value': None, 'status': 'missing'}
    assert row['metrics']['comments'] == {'value': 2, 'status': 'reported'}
    assert 'PRIVATE_COOKIE' not in json.dumps(result) and 'PRIVATE_USER' not in json.dumps(result)
    floor = evidence.examples('m002', role='floor', snapshot_id=snapshot['id'])['examples'][0]
    assert floor['text'] == '给红温' and floor['context'] == '实际主帖正文'
    assert floor['context_sources'][0]['within_annual_window'] is True
    assert floor['url'] == 'https://tieba.baidu.com/p/100'
    assert floor['thread_key'] == 'tieba:thread:100'


def test_pairs_only_same_record_and_distinct_threads(snapshot):
    pair = evidence.cooccurrence(platform='all', snapshot_id=snapshot['id'], left_id='m001', right_id='m002')
    assert '同一条正文' in pair['notice']
    assert pair['pair_summary']['shared_records'] == 2
    assert pair['pair_summary']['supporting_threads'] == 2
    assert pair['pair_summary']['semantic_status'] == 'unreviewed'
    assert len(pair['examples']) == 2
    same = evidence.cooccurrence(platform='all', snapshot_id=snapshot['id'], left_id='m001', right_id='m003')
    assert same['pair_summary']['same_form_overlap'] is True
    zero = evidence.cooccurrence(snapshot_id=snapshot['id'], left_id='m001', right_id='m004')
    assert zero['pair_summary']['shared_records'] == 0 and zero['examples'] == []
    empty = evidence.cooccurrence(platform='wb', role='preview', snapshot_id=snapshot['id'], left_id='m001', right_id='m002')
    assert empty['pair_summary']['shared_records'] is None
    assert empty['pair_summary']['supporting_threads'] is None


@pytest.mark.parametrize('kwargs,code', [({'platform': 'bili'}, 'invalid_evidence_filter'),
    ({'role': 'unknown'}, 'invalid_evidence_filter'), ({'month': '2026-11'}, 'invalid_evidence_filter')])
def test_invalid_filters(snapshot, kwargs, code):
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.summary(**kwargs)
    assert exc.value.status_code == 422 and exc.value.code == code


def test_snapshot_guards(snapshot):
    with pytest.raises(evidence.EvidenceError, match='snapshot_id'):
        evidence.examples('m001')
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.examples('unknown', snapshot_id=snapshot['id'])
    assert exc.value.status_code == 404
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.require_snapshot('ev1-' + '0' * 32)
    assert exc.value.status_code == 409
    snapshot['catalog'].write_text('[]', encoding='utf-8')
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.require_snapshot()
    assert exc.value.code == 'snapshot_binding_changed'


def test_missing_invalid_snapshot_never_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, 'SNAPSHOT_ROOT', tmp_path)
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.summary()
    assert exc.value.status_code == 503 and exc.value.code == 'snapshot_missing'
    (tmp_path / 'CURRENT.json').write_text('{"schema_version":999,"snapshot_id":"wrong"}', encoding='utf-8')
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.summary()
    assert exc.value.code == 'snapshot_invalid'


def test_static_wal_and_failure_do_not_publish(snapshot, tmp_path):
    before = (snapshot['root'] / 'CURRENT.json').read_bytes()
    wal = Path(str(snapshot['source']) + '-wal')
    wal.write_bytes(b'nonempty')
    with pytest.raises(ValueError, match='nonempty_wal'):
        builder.build_snapshot(snapshot['source'], snapshot['root'], catalog_path=snapshot['catalog'], review_path=snapshot['review'])
    assert wal.read_bytes() == b'nonempty'
    assert (snapshot['root'] / 'CURRENT.json').read_bytes() == before


def test_failure_source_change_prevents_publication(snapshot, monkeypatch):
    before = (snapshot['root'] / 'CURRENT.json').read_bytes()
    original = builder.source_fingerprint
    calls = 0
    def changed(path):
        nonlocal calls
        calls += 1
        value = original(path)
        if calls == 2:
            value['database']['mtime_ns'] += 1
        return value
    monkeypatch.setattr(builder, 'source_fingerprint', changed)
    with pytest.raises(ValueError, match='source_or_frozen_bindings_changed'):
        builder.build_snapshot(snapshot['source'], snapshot['root'], catalog_path=snapshot['catalog'], review_path=snapshot['review'])
    assert (snapshot['root'] / 'CURRENT.json').read_bytes() == before


@pytest.mark.parametrize('stamp,day', [
    ('2025-10-25T16:00:00+00:00', '2025-10-26'),
    ('2025-10-25T15:59:59+00:00', '2025-10-25'),
    ('2026-10-25T15:59:59+00:00', '2026-10-25'),
    ('2026-10-25T16:00:00+00:00', '2026-10-26'),
    ('2026-10-25', '2026-10-25'),
    ('2026-10-25T00:00:00', None),
])
def test_weibo_trusted_shanghai_days(stamp, day):
    from backend import annual
    value = annual.published_day({'published_at': stamp, 'metadata': '{}'})
    assert (value.isoformat() if value else None) == day


def test_nested_provenance_not_leaked():
    result = builder.provenance({'time_original': {'Cookie': 'NESTED_PRIVATE'},
        'context_sources': [{'source_id': {'user': 'NESTED_PRIVATE'}, 'kind': 'post'}],
        'observations': [{'receipt_sha256': {'Cookie': 'NESTED_PRIVATE'}}]})
    assert 'NESTED_PRIVATE' not in json.dumps(result)
    assert result['time_original'] is None


def test_database_corruption_is_unavailable(snapshot):
    snapshot['database'].write_bytes(b'not sqlite')
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.summary()
    assert exc.value.status_code == 503


def test_manifest_binding_and_schema_invalid(snapshot):
    manifest_path = snapshot['root'] / snapshot['id'] / 'manifest.json'
    value = json.loads(manifest_path.read_text(encoding='utf-8'))
    value['schema_version'] = 999
    manifest_path.write_text(json.dumps(value), encoding='utf-8')
    with pytest.raises(evidence.EvidenceError) as exc:
        evidence.require_snapshot()
    assert exc.value.code == 'snapshot_invalid'


def test_api_uses_only_derived_snapshot_no_source_network(snapshot, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('original database / collection / network must not be used')
    monkeypatch.setattr(store, 'connect', forbidden)
    monkeypatch.setattr(store, 'dataset', forbidden)
    monkeypatch.setattr(store, 'init_db', forbidden)
    import socket
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    # Do not enter app lifespan, which belongs to the pre-existing application.
    client = TestClient(main.app)
    response = client.get('/api/evidence?platform=all')
    assert response.status_code == 200 and len(response.json()['items']) == 150
    sid = response.json()['snapshot_id']
    assert client.get('/api/evidence/examples', params={'meme_id': 'm001', 'snapshot_id': sid}).status_code == 200
    pair = client.get('/api/evidence/cooccurrence', params={'snapshot_id': sid, 'left_id': 'm001', 'right_id': 'm002'})
    assert pair.status_code == 200 and pair.json()['pair_summary']['semantic_status'] == 'unreviewed'
    assert client.get('/api/evidence?platform=other').status_code == 422
    assert client.get('/api/evidence/examples?meme_id=m001').status_code == 422
    assert client.get('/api/evidence/cooccurrence', params={'snapshot_id': sid, 'left_id': 'm001'}).status_code == 422
    assert client.get('/api/evidence/examples', params={'snapshot_id': sid, 'meme_id': 'm001', 'limit': 13}).status_code == 422
