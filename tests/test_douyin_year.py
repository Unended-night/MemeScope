"""Public offline qualification/import seams; no real browser or network."""
import hashlib
import json
import sqlite3

import pytest

from backend import store
from scripts import douyin_year as year

CATALOG = [{'id': 'm001', 'name': '偷感', 'aliases': ['偷感']},
           {'id': 'm002', 'name': 'another meaning', 'aliases': ['偷感']}]


def raw(**changes):
    return {**dict(aweme_id='123456', desc='这句话有偷感', create_time=1761408000,
                   source_keyword='偷感', collection_method='normal-browser-search-pilot-v1',
                   response_sha256='b' * 64), **changes}


@pytest.mark.parametrize(('stamp', 'ok'), [
    (1761407999, False), (1761408000, True), (1792943999, True),
    (1792944000, False), (True, False), (1761408000000, False), (None, False),
])
def test_own_caption_original_year_privacy_and_typed_identity(stamp, ok):
    item = raw()
    item.update(create_time=stamp, author='PRIVATE', cookie='SECRET', title='ignored')
    prepared, reason = year.prepare(item, CATALOG, source_file='source.jsonl',
                                    source_line=1, source_sha256='a' * 64)
    assert (prepared is not None) is ok
    if ok:
        rec, hits = prepared
        assert rec['source_id'] == 'video:123456'
        assert rec['text'] == '这句话有偷感'
        assert rec['context'] == ''
        assert 'PRIVATE' not in json.dumps(rec) and 'SECRET' not in json.dumps(rec)
        assert {hit['meme_id'] for hit in hits} == {'m001', 'm002'}
        meta = json.loads(rec['metadata'])
        assert meta['source_line_sha256'] == 'a' * 64
        assert meta['response_sha256'] == 'b' * 64
        assert meta['source_evidence_type'] == 'sanitized_browser_response_projection'


@pytest.mark.parametrize('change', [
    {'desc': '普通文案', 'title': '偷感'}, {'desc': ''}, {'source_keyword': '新词'},
    {'response_sha256': ''}, {'collection_method': 'forged-client'},
    {'aweme_id': True}, {'create_time': float('nan')},
])
def test_rejects_inherited_text_unproven_response_or_wrong_query(change):
    assert year.prepare(raw(**change), CATALOG, source_file='a', source_line=1,
                        source_sha256='a' * 64)[0] is None


def test_literal_query_cannot_be_replaced_by_another_alias():
    catalog = [{'id': 'm001', 'aliases': ['偷感', '另一个词']}]
    assert year.prepare(raw(desc='另一个词'), catalog, source_file='a', source_line=1,
                        source_sha256='a' * 64)[0] is None


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / 'dy.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', path)
    store.init_db()
    return path


def test_append_only_replay_cap_and_source_line_hashes(db, tmp_path):
    path = tmp_path / 'caption.jsonl'
    path.write_bytes(b'\n' + (json.dumps(raw()) + '\n').encode() +
                     (json.dumps(raw(aweme_id='999999')) + '\n').encode() + b'{"unfinished":')
    first = year.import_files([path], db_path=db, catalog=CATALOG, target=1)
    assert first['inserted'] == first['database_qualified_records'] == 1
    assert first['deferred_partial_line'] == 1
    with sqlite3.connect(db) as con:
        before = list(con.execute('SELECT * FROM records'))
        meta = json.loads(con.execute('SELECT metadata FROM records').fetchone()[0])
        assert meta['source_line'] == 2
        assert meta['source_line_sha256'] == hashlib.sha256(path.read_bytes().splitlines(keepends=True)[1]).hexdigest()
        assert con.execute('SELECT count(*) FROM hits').fetchone()[0] == 2
    path.write_text(json.dumps(raw(desc='偷感 changed')) + '\n', encoding='utf-8')
    assert year.import_files([path], db_path=db, catalog=CATALOG, target=2)['existing_source'] == 1
    with sqlite3.connect(db) as con:
        assert list(con.execute('SELECT * FROM records')) == before


def test_shared_pilot_cap_rechecked_after_another_writer(db, tmp_path, monkeypatch):
    a, b = tmp_path / 'a.jsonl', tmp_path / 'b.jsonl'
    a.write_text(json.dumps(raw()) + '\n', encoding='utf-8')
    b.write_text(json.dumps(raw(aweme_id='777777')) + '\n', encoding='utf-8')
    original = year.prepare
    def other_writer(item, *args, **kwargs):
        if item['aweme_id'] == '123456':
            assert year.import_files([b], db_path=db, catalog=CATALOG, target=1)['inserted'] == 1
        return original(item, *args, **kwargs)
    monkeypatch.setattr(year, 'prepare', other_writer)
    result = year.import_files([a], db_path=db, catalog=CATALOG, target=1)
    assert result.get('inserted', 0) == 0
    assert result['database_qualified_records'] == 1


def test_validation_failure_cannot_commit_part_of_batch(db, tmp_path, monkeypatch):
    path = tmp_path / 'a.jsonl'
    path.write_text(json.dumps(raw()) + '\n' + json.dumps(raw(aweme_id='777777')) + '\n', encoding='utf-8')
    original = year.prepare
    def broken(item, *args, **kwargs):
        if item['aweme_id'] == '777777':
            raise RuntimeError('offline fixture failure')
        return original(item, *args, **kwargs)
    monkeypatch.setattr(year, 'prepare', broken)
    with pytest.raises(RuntimeError):
        year.import_files([path], db_path=db, catalog=CATALOG)
    with sqlite3.connect(db) as con:
        assert year.qualified_count(con) == 0


@pytest.mark.parametrize('target', [0, 101, True, -1])
def test_pilot_does_not_expand_unauthorized_quota(db, target):
    with pytest.raises(ValueError):
        year.import_files([], db_path=db, catalog=CATALOG, target=target)


def test_formal_import_exceeds_pilot_cap_but_keeps_year_and_caption_rules(db, tmp_path):
    path = tmp_path / 'formal.jsonl'
    rows = [raw(aweme_id=str(800000 + i), collection_method='normal-browser-search-campaign-v1')
            for i in range(105)]
    rows += [raw(aweme_id='900001', create_time=1792944000,
                 collection_method='normal-browser-search-campaign-v1'),
             raw(aweme_id='900002', desc='ordinary caption', title='偷感',
                 collection_method='normal-browser-search-campaign-v1')]
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
    result = year.import_files([path], db_path=db, catalog=CATALOG, target=None, campaign=True)
    assert result['inserted'] == result['database_qualified_records'] == 105
    assert result['outside_annual_window'] == result['own_caption_missing_query_alias'] == 1
    assert year.import_files([path], db_path=db, catalog=CATALOG,
                             target=None, campaign=True).get('inserted', 0) == 0
    with sqlite3.connect(db) as con:
        assert year.qualified_count(con, campaign=True) == 105
        assert year.qualified_count(con) == 0
