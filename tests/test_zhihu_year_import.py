"""Offline fixtures only; native network/login/search functions are untouched."""
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend import store
from scripts import import_zhihu_year as importer


CATALOG = [{'id': 'm001', 'aliases': ['偷感'], 'name': '偷感'},
           {'id': 'm002', 'aliases': ['偷感'], 'name': 'another definition'}]


def raw(**changes):
    return dict({'content_type': 'answer', 'content_id': '123', 'question_id': '456',
                 'content_text': '这句话有偷感', 'title': '', 'source_keyword': '偷感',
                 'created_time': 1761408000, 'user_nickname': 'PRIVATE',
                 'cookie': 'SECRET', 'content_url': 'https://bad.test/?token=SECRET'}, **changes)


def prepare(**changes):
    return importer.prepare(raw(**changes), CATALOG, batch='test', source_file='test.jsonl',
                            source_line=1, source_sha256='a' * 64)


@pytest.mark.parametrize(('stamp', 'accepted'), [
    (1761407999, False), (1761408000, True), (1792943999, True),
    (1792944000, False), (None, False), (True, False), (1761408000000, False),
])
def test_exact_original_annual_window(stamp, accepted):
    value, _ = prepare(created_time=stamp)
    assert (value is not None) is accepted


def test_answer_cannot_inherit_query_from_question_title_or_excerpt():
    value, reason = prepare(content_text='普通回答', title='偷感', desc='偷感')
    assert value is None
    assert reason == 'own_body_missing_query_alias'
    value, reason = prepare(content_text='', desc='偷感')
    assert value is None


def test_privacy_typed_identity_and_both_definitions():
    (rec, hits), _ = prepare(title='问题标题')
    encoded = json.dumps(rec)
    assert 'PRIVATE' not in encoded and 'SECRET' not in encoded and 'bad.test' not in encoded
    assert rec['source_id'] == 'answer:123'
    assert rec['context'] == '问题标题' and rec['text'] == '这句话有偷感'
    assert {h['meme_id'] for h in hits} == {'m001', 'm002'}
    assert prepare(content_type='zvideo')[0] is None


def test_append_only_replay_type_namespace_cap_and_incomplete_tail(tmp_path, monkeypatch):
    db = tmp_path / 'test.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', db)
    store.init_db()
    path = tmp_path / 'native.jsonl'
    values = [raw(), raw(content_type='article'), raw(content_id='999')]
    path.write_bytes(b''.join((json.dumps(v) + '\n').encode() for v in values) + b'{"partial":')
    report = importer.import_files([path], db_path=db, catalog=CATALOG, target=2)
    assert report['inserted'] == 2 and report['database_qualified_records'] == 2
    assert report['target_reached'] is True
    with sqlite3.connect(db) as con:
        before = list(con.execute('SELECT * FROM records ORDER BY id'))
        assert {r[0] for r in con.execute('SELECT source_id FROM records')} == {'answer:123', 'article:123'}
    report = importer.import_files([path], db_path=db, catalog=CATALOG, target=2)
    assert report.get('inserted', 0) == 0 and report['target_reached'] is True
    with sqlite3.connect(db) as con:
        assert list(con.execute('SELECT * FROM records ORDER BY id')) == before
        assert con.execute('SELECT count(*) FROM hits').fetchone()[0] == 4


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / 'corpus.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', path)
    store.init_db()
    return path


def test_legacy_records_do_not_consume_proven_quota_and_existing_text_is_not_overwritten(db, tmp_path):
    legacy = store.normalize(raw(content_id='777'), 'zhihu', batch='legacy')
    with sqlite3.connect(db) as con:
        cols = list(legacy)
        con.execute(f"INSERT INTO records ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
                    [legacy[k] for k in cols])
        con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (legacy['id'], 'm001', '偷感', 0, 2))
    path = tmp_path / 'export.jsonl'
    path.write_text(json.dumps(raw()) + '\n', encoding='utf-8')
    assert importer.import_files([path], db_path=db, catalog=CATALOG, target=1)['inserted'] == 1
    path.write_text(json.dumps(raw(content_text='偷感 changed')) + '\n', encoding='utf-8')
    assert importer.import_files([path], db_path=db, catalog=CATALOG, target=2)['existing_source'] == 1
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT text FROM records WHERE source_id='answer:123'").fetchone()[0] == '这句话有偷感'
        assert con.execute('SELECT count(*) FROM records').fetchone()[0] == 2


def test_completed_tail_is_imported_and_line_evidence_persisted(db, tmp_path):
    path = tmp_path / 'export.jsonl'
    line = (json.dumps(raw()) + '\n').encode()
    path.write_bytes(line[:-3])
    assert importer.import_files([path], db_path=db, catalog=CATALOG)['deferred_partial_line'] == 1
    with path.open('ab') as handle:
        handle.write(line[-3:])
    assert importer.import_files([path], db_path=db, catalog=CATALOG)['inserted'] == 1
    with sqlite3.connect(db) as con:
        metadata = json.loads(con.execute('SELECT metadata FROM records').fetchone()[0])
    assert metadata['source_file'] == path.name and metadata['source_line'] == 1
    assert metadata['source_line_sha256'] == importer.hashlib.sha256(line).hexdigest()


def test_validation_does_not_hold_database_write_lock(db, tmp_path, monkeypatch):
    path = tmp_path / 'export.jsonl'
    path.write_text(json.dumps(raw()) + '\n' + json.dumps(raw(content_id='999')) + '\n', encoding='utf-8')
    original = importer.prepare
    probes = []

    def checking(raw_row, *args, **kwargs):
        with sqlite3.connect(db, timeout=0) as other:
            other.execute('BEGIN IMMEDIATE')
            other.rollback()
        probes.append(raw_row['content_id'])
        return original(raw_row, *args, **kwargs)

    monkeypatch.setattr(importer, 'prepare', checking)
    report = importer.import_files([path], db_path=db, catalog=CATALOG)
    assert probes == ['123', '999']
    assert report['inserted'] == report['database_qualified_records'] == 2


def test_cap_is_rechecked_after_concurrent_commit_during_validation(db, tmp_path, monkeypatch):
    path = tmp_path / 'first.jsonl'
    other_path = tmp_path / 'other.jsonl'
    path.write_text(json.dumps(raw()) + '\n', encoding='utf-8')
    other_path.write_text(json.dumps(raw(content_id='999')) + '\n', encoding='utf-8')
    original = importer.prepare

    def concurrent(raw_row, *args, **kwargs):
        if raw_row['content_id'] == '123':
            assert importer.import_files([other_path], db_path=db, catalog=CATALOG, target=1)['inserted'] == 1
        return original(raw_row, *args, **kwargs)

    monkeypatch.setattr(importer, 'prepare', concurrent)
    report = importer.import_files([path], db_path=db, catalog=CATALOG, target=1)
    assert report.get('inserted', 0) == 0
    assert report['database_qualified_records'] == 1 and report['target_reached'] is True


def test_write_failure_rolls_back_all_staged_records(db, tmp_path, monkeypatch):
    path = tmp_path / 'export.jsonl'
    path.write_text(json.dumps(raw()) + '\n' + json.dumps(raw(content_id='999')) + '\n', encoding='utf-8')
    original = importer.prepare

    def invalid_hit(raw_row, *args, **kwargs):
        prepared, reason = original(raw_row, *args, **kwargs)
        if raw_row['content_id'] == '999':
            rec, hits = prepared
            prepared = (rec, hits + [hits[0]])
        return prepared, reason

    monkeypatch.setattr(importer, 'prepare', invalid_hit)
    with pytest.raises(sqlite3.IntegrityError):
        importer.import_files([path], db_path=db, catalog=CATALOG)
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT count(*) FROM records').fetchone()[0] == 0
        assert con.execute('SELECT count(*) FROM hits').fetchone()[0] == 0


def test_transaction_rolls_back_on_local_failure(db, tmp_path, monkeypatch):
    path = tmp_path / 'export.jsonl'
    path.write_text(json.dumps(raw()) + '\n' + json.dumps(raw(content_id='999')) + '\n', encoding='utf-8')
    original = importer.prepare
    def failing(raw_row, *args, **kwargs):
        if raw_row['content_id'] == '999':
            raise RuntimeError('local fixture failure')
        return original(raw_row, *args, **kwargs)
    monkeypatch.setattr(importer, 'prepare', failing)
    with pytest.raises(RuntimeError, match='fixture failure'):
        importer.import_files([path], db_path=db, catalog=CATALOG)
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT count(*) FROM records').fetchone()[0] == 0


def test_target_accepts_one_hundred_thousand_and_continues_past_old_limit(db, tmp_path, monkeypatch):
    path = tmp_path / 'expanded.jsonl'
    path.write_text(json.dumps(raw()) + '\n', encoding='utf-8')
    count_existing = importer.qualified_count
    monkeypatch.setattr(importer, 'qualified_count', lambda con: 10000 + count_existing(con))
    report = importer.import_files([path], db_path=db, catalog=CATALOG, target=100000)
    assert report['inserted'] == 1
    assert report['database_qualified_records'] == 10001
    assert report['target_reached'] is False


@pytest.mark.parametrize('target', [0, -1, 100001])
def test_target_rejects_values_outside_authorized_range(db, target):
    with pytest.raises(ValueError, match='target_must_be_1_to_100000'):
        importer.import_files([], db_path=db, catalog=CATALOG, target=target)


def test_expanded_default_and_competing_importers_stop_at_one_hundred_thousand(db, tmp_path, monkeypatch):
    paths = [tmp_path / f'expanded-{i}.jsonl' for i in range(2)]
    for i, path in enumerate(paths):
        path.write_text(json.dumps(raw(content_id=str(i + 1))) + '\n', encoding='utf-8')
    count_existing = importer.qualified_count
    monkeypatch.setattr(importer, 'qualified_count', lambda con: 99999 + count_existing(con))
    def run(path):
        return importer.import_files([path], db_path=db, catalog=CATALOG)
    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = list(pool.map(run, paths))
    assert sum(report.get('inserted', 0) for report in reports) == 1
    assert all(report['database_qualified_records'] == 100000 for report in reports)
    assert all(report['target_reached'] is True for report in reports)


def test_competing_offline_importers_observe_the_same_hard_cap(db, tmp_path):
    paths = [tmp_path / f'{i}.jsonl' for i in range(2)]
    for i, path in enumerate(paths):
        path.write_text(json.dumps(raw(content_id=str(i + 1))) + '\n', encoding='utf-8')
    def run(path):
        return importer.import_files([path], db_path=db, catalog=CATALOG, target=1)
    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = list(pool.map(run, paths))
    assert sum(report.get('inserted', 0) for report in reports) == 1
    with sqlite3.connect(db) as con:
        assert importer.qualified_count(con) == 1
