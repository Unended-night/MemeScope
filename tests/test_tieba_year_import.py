"""Offline receipt import tests. All databases/receipts are synthetic tmp files."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import sqlite3

import pytest

from backend import store
from scripts import import_tieba_year as tieba


CATALOG = [
    {'id': 'm001', 'name': '人机', 'aliases': ['人机']},
    {'id': 'm002', 'name': '人机', 'aliases': ['人机']},
    {'id': 'm003', 'name': 'man', 'aliases': ['man']},
]


def post(ident='100', text='你像人机一样', when='2026-03-01T12:34:00+08:00', **extra):
    return {'kind': 'post', 'source_id': ident, 'thread_id': ident, 'text': text,
            'publication': {'value': when, 'source': 'first_floor.time'}, **extra}


def comment(ident='200', thread='100', text='这不是人机', when='2026-03-02T12:00:00+08:00', **extra):
    return {'kind': 'comment', 'source_id': ident, 'thread_id': thread, 'text': text,
            'publication': {'value': when, 'source': 'comment.time'}, **extra}


@pytest.fixture(autouse=True)
def prohibit_global_database_helpers(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Global initialization/import/database connection forbidden')
    monkeypatch.setattr(store, 'connect', forbidden)
    monkeypatch.setattr(store, 'init_db', forbidden)
    monkeypatch.setattr(store, 'import_records', forbidden)


@pytest.fixture
def receipt(tmp_path):
    def write(records, name='receipt.json', **fields):
        path = tmp_path / name
        envelope = {'schema': tieba.SCHEMA, 'platform': 'tieba', 'batch': 'tieba-test-01',
                    'query': '人机', 'collected_at': '2026-11-04T20:00:00+08:00',
                    'records': records, **fields}
        path.write_text(json.dumps(envelope, ensure_ascii=False), encoding='utf-8')
        return path
    return write


@pytest.fixture
def database(tmp_path):
    path = tmp_path / 'isolated.sqlite3'
    with sqlite3.connect(path) as con:
        con.executescript('''
            CREATE TABLE records (
                id TEXT PRIMARY KEY,platform TEXT,kind TEXT,source_id TEXT,post_id TEXT,parent_id TEXT,
                text TEXT,context TEXT,url TEXT,published_at TEXT,collected_at TEXT,
                likes INTEGER,comments INTEGER,shares INTEGER,views INTEGER,data_mode TEXT,
                query TEXT,batch TEXT,metadata TEXT);
            CREATE TABLE hits (record_id TEXT,meme_id TEXT,term TEXT,start INTEGER,end INTEGER,
                PRIMARY KEY(record_id,meme_id,start,end));
            CREATE TABLE existing_state (payload TEXT);
            INSERT INTO existing_state VALUES ('untouched');
        ''')
        sentinel = store.normalize({'id': '999', 'text': '微博人机', 'publish_time': '2026-01-01T00:00:00+08:00'},
                                   'wb', batch='old-weibo')
        keys = list(sentinel)
        con.execute(f"INSERT INTO records ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})", list(sentinel.values()))
        con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (sentinel['id'], 'm001', '人机', 2, 4))
    return path


def read_rows(path):
    with sqlite3.connect(path) as con:
        con.row_factory = sqlite3.Row
        return [dict(row) for row in con.execute('SELECT * FROM records ORDER BY platform,source_id')]


def test_embedded_preview_uses_own_date_parent_context_and_limited_scope(receipt, database):
    path = receipt([
        post(text='根帖上下文', when='2024-03-01T12:00:00+08:00'),
        comment(text='父楼自身正文', when='2024-03-02T12:00:00+08:00'),
        comment('201', text='子回复人机', parent_id='200', body_source='embedded_preview'),
        comment('202', text='窗外人机', parent_id='200', body_source='embedded_preview',
                when='2026-10-26T00:00:00+08:00'),
        comment('203', text='未知时间人机', parent_id='200', body_source='embedded_preview', when=None),
    ])
    report = tieba.import_receipts([path], db_path=database, apply=True, catalog=CATALOG)
    assert report['inserted_records'] == 1
    row = next(row for row in read_rows(database) if row['platform'] == 'tieba')
    assert row['source_id'] == '201' and row['parent_id'] == '200' and row['post_id'] == '100'
    assert row['text'] == '子回复人机'
    assert row['context'] == '根帖上下文\n\n父楼自身正文'
    meta = json.loads(row['metadata'])
    assert meta['body_source'] == 'embedded_preview'
    assert meta['reply_collection_scope'] == 'preview_only'
    assert meta['published_date_shanghai'] == '2026-03-02'
    assert all(source['within_annual_window'] is False for source in meta['context_sources'])
    assert tieba.import_receipts([path], db_path=database, apply=True, catalog=CATALOG)['inserted_records'] == 0


def test_dry_run_does_not_open_or_create_database(receipt, tmp_path, monkeypatch):
    path = receipt([post()])
    before = path.read_bytes()
    def forbidden(*args, **kwargs):
        raise AssertionError('Dry-run must not open any database')
    monkeypatch.setattr(tieba.sqlite3, 'connect', forbidden)
    report = tieba.import_receipts([path], db_path=tmp_path/'missing.sqlite3', catalog=CATALOG)
    assert report['mode'] == 'dry-run'
    assert report['counts']['planned_records'] == 1
    assert report['counts']['planned_hits'] == 2
    assert report['inserted_records'] == 0
    assert path.read_bytes() == before
    assert not (tmp_path/'missing.sqlite3').exists()


@pytest.mark.parametrize('when,inside,expected_day', [
    ('2025-10-25T15:59:59Z', False, '2025-10-25'),
    ('2025-10-25T16:00:00Z', True, '2025-10-26'),
    ('2026-10-25T15:59:59Z', True, '2026-10-25'),
    ('2026-10-25T16:00:00Z', False, '2026-10-26'),
    ('2026-10-25T23:59:59+08:00', True, '2026-10-25'),
])
def test_shanghai_year_boundaries(receipt, when, inside, expected_day):
    parsed = tieba.publication({'value': when, 'source': 'first_floor.time'}, 'post')
    assert parsed['published_date_shanghai'] == expected_day
    result = tieba.import_receipts([receipt([post(when=when)])], catalog=CATALOG)
    assert result['counts']['planned_records'] == int(inside)


@pytest.mark.parametrize('source', ['last_reply_time', 'thread.last_reply_time', 'search_card.time',
                                   'search_card.create_time', 'collected_at', 'comment.time'])
def test_post_never_uses_last_reply_search_or_comment_time(receipt, source):
    raw = post()
    raw['publication']['source'] = source
    result = tieba.import_receipts([receipt([raw])], catalog=CATALOG)
    assert result['counts']['planned_records'] == 0
    assert result['counts']['unknown_or_untrusted_publication'] == 1


@pytest.mark.parametrize('value', ['', '昨天 13:40', '03-02 12:00', '2026-02-30', 0, True,
                                   1760000000.5, {}, None, '2026-03-01 12:00'])
def test_unknown_ambiguous_or_unqualified_dates_are_not_invented(receipt, value):
    raw = post()
    raw['publication']['value'] = value
    path = receipt([raw])
    before = path.read_bytes()
    result = tieba.import_receipts([path], catalog=CATALOG)
    assert result['counts']['planned_records'] == 0
    assert path.read_bytes() == before


def test_explicit_day_precision_does_not_invent_midnight(receipt, database):
    raw = post()
    raw['publication'] = {'value': '2026-03-01', 'source': 'thread.publication_text', 'timezone': 'Asia/Shanghai'}
    tieba.import_receipts([receipt([raw])], db_path=database, apply=True, catalog=CATALOG)
    row = next(row for row in read_rows(database) if row['platform'] == 'tieba')
    meta = json.loads(row['metadata'])
    assert row['published_at'] is None
    assert meta['published_date_shanghai'] == '2026-03-01'
    assert meta['published_precision'] == 'day' and meta['time_missing'] is False


@pytest.mark.parametrize('millis', [False, True])
def test_epoch_time_is_independent_of_host_timezone(millis):
    epoch = int(datetime(2025, 10, 25, 16, tzinfo=timezone.utc).timestamp())
    result = tieba.publication({'value': epoch * (1000 if millis else 1), 'source': 'comment.time'}, 'comment')
    assert result['published_date_shanghai'] == '2025-10-26'
    assert result['published_precision'] == ('millisecond' if millis else 'second')
    assert result['source_timezone'] == 'UTC'


def test_naive_minute_time_requires_explicit_source_timezone():
    value = {'source': 'comment.publication_text', 'value': '2026-01-02 03:04', 'timezone': 'Asia/Shanghai'}
    result = tieba.publication(value, 'comment')
    assert result['published_precision'] == 'minute'
    assert result['published_at'] == '2026-01-01T19:04:00+00:00'


@pytest.mark.parametrize('ident', ['', None, True, 1.0, '001', '-2', 'abc', '123e2', '123 '])
def test_real_source_identity_is_required_no_hash_fallback(receipt, ident):
    result = tieba.import_receipts([receipt([post(ident=ident)])], catalog=CATALOG)
    assert result['counts']['planned_records'] == 0
    assert result['counts']['invalid_source_identity'] == 1


@pytest.mark.parametrize('change', [
    {'thread_id': '777'}, {'parent_id': '100'}, {'post_id': 'account-id'},
    {'source_url': 'https://evil.example/p/100'},
    {'source_url': 'https://account:cookie@tieba.baidu.com/p/100'},
    {'source_url': 'https://tieba.baidu.com/p/999'},
])
def test_invalid_relationship_or_source_url_is_not_imported(receipt, change):
    result = tieba.import_receipts([receipt([post(**change)])], catalog=CATALOG)
    assert result['counts']['planned_records'] == 0


def test_query_and_unverified_context_do_not_create_hits(receipt):
    raw = post(text='普通讨论', context='人机', query='人机', metadata={'meme_id': 'm001'})
    result = tieba.import_receipts([receipt([raw], query='人机')], catalog=CATALOG)
    assert result['counts']['planned_hits'] == result['counts']['planned_records'] == 0


def test_comment_title_is_context_not_comment_body(receipt):
    raw = comment(text='普通回复', title='人机')
    result = tieba.import_receipts([receipt([raw])], catalog=CATALOG)
    assert result['counts']['planned_records'] == 0


def test_word_boundaries_and_original_duplicate_definitions(receipt):
    catalog = deepcopy(CATALOG)
    path = receipt([post(text='woman说人机')])
    plan = tieba.prepare_receipts([path], catalog=catalog)
    assert catalog == CATALOG
    hits = plan['records'][0][1]
    assert {hit['meme_id'] for hit in hits} == {'m001', 'm002'}
    assert all(plan['records'][0][0]['text'][hit['start']:hit['end']] == hit['term'] for hit in hits)


def test_same_window_context_only_relations_have_no_hits(receipt, database):
    path = receipt([post(text='主帖背景'), comment(),
                    comment('201', text='这是对上一条的回复', parent_id='200'),
                    comment('202', text='没有直接关系的另一层楼')])
    report = tieba.import_receipts([path], db_path=database, apply=True, catalog=CATALOG)
    assert report['inserted_records'] == 3
    assert report['counts']['context_only_records'] == 2
    rows = {row['source_id']: row for row in read_rows(database) if row['platform'] == 'tieba'}
    assert '202' not in rows
    assert rows['200']['post_id'] == '100'
    assert rows['201']['parent_id'] == '200'
    assert '主帖背景' in rows['201']['context'] and '这不是人机' in rows['201']['context']
    with sqlite3.connect(database) as con:
        for ident in ('100', '201'):
            assert con.execute('SELECT COUNT(*) FROM hits WHERE record_id=?', (rows[ident]['id'],)).fetchone()[0] == 0
            assert json.loads(rows[ident]['metadata'])['evidence_role'] == 'context_only'


@pytest.mark.parametrize('old_time', ['2020-01-01T00:00:00+08:00', '日期未知'])
def test_outside_or_unknown_thread_is_only_grounded_context(receipt, database, old_time):
    path = receipt([post(text='实际读取的旧主帖', when=old_time), comment()])
    before = path.read_bytes()
    report = tieba.import_receipts([path], db_path=database, apply=True, catalog=CATALOG)
    rows = [row for row in read_rows(database) if row['platform'] == 'tieba']
    assert report['inserted_records'] == len(rows) == 1
    row = rows[0]
    assert row['kind'] == 'comment' and row['source_id'] == '200'
    assert row['context'] == '实际读取的旧主帖'
    assert row['published_at'] == '2026-03-02T04:00:00+00:00'
    context = json.loads(row['metadata'])['context_sources'][0]
    assert context['source_id'] == '100' and context['within_annual_window'] is False
    assert path.read_bytes() == before


def test_comments_never_borrow_thread_date(receipt):
    result = tieba.import_receipts([receipt([post(text='背景'), comment(when='未知')])], catalog=CATALOG)
    assert result['counts']['planned_records'] == 0
    assert result['counts']['unknown_or_untrusted_publication'] == 1


def test_privacy_whitelist_and_canonical_thread_link(receipt, database):
    sensitive = {'user_id': 'USER_PRIVATE_998', 'user_nickname': 'NICK_PRIVATE',
                 'avatar': 'AVATAR_PRIVATE', 'cookies': 'COOKIE_PRIVATE', 'creator_hash': 'HASH_PRIVATE'}
    root = post(text='公开背景', **sensitive)
    child = comment(post_id='200', context={'text': 'INJECTED_CONTEXT', **sensitive},
                    source_url='http://tieba.baidu.com/p/100?token=URL_PRIVATE&uid=SECRET#fragment',
                    provenance={'page': 2, 'request_kind': 'thread_comments', 'headers': sensitive,
                                'route': '/c/f/pb/page_pc', **sensitive}, **sensitive)
    tieba.import_receipts([receipt([root, child])], db_path=database, apply=True, catalog=CATALOG)
    rows = [row for row in read_rows(database) if row['platform'] == 'tieba']
    serialized = json.dumps(rows, ensure_ascii=False)
    for secret in (*sensitive.values(), 'INJECTED_CONTEXT', 'URL_PRIVATE', 'SECRET'):
        assert secret not in serialized
    child = next(row for row in rows if row['kind'] == 'comment')
    assert child['url'] == 'https://tieba.baidu.com/p/100'
    meta = json.loads(child['metadata'])
    assert meta['tieba_post_id'] == '200' and meta['thread_id'] == '100'
    observation = meta['observations'][0]
    assert len(observation['receipt_sha256']) == 64
    assert observation['record_index'] == 1 and observation['batch'] == 'tieba-test-01'
    assert observation['provenance'] == {'page': 2, 'request_kind': 'thread_comments', 'route': '/c/f/pb/page_pc'}


def test_duplicate_ids_merge_receipt_provenance_but_not_distinct_equal_text(receipt, database):
    a = receipt([post(text='人机')], name='a.json')
    b = receipt([post(text='一个更完整的人机正文'), post('101', text='一个更完整的人机正文')],
                name='b.json', batch='tieba-test-02', query='另一查询')
    plan = tieba.prepare_receipts([a, b, a], catalog=CATALOG)
    assert plan['receipt_count'] == 2
    assert plan['counts']['planned_records'] == 2
    first = next(row for row, _ in plan['records'] if row['source_id'] == '100')
    assert first['text'] == '一个更完整的人机正文'
    assert len(first['metadata']['observations']) == 2
    report = tieba.import_receipts([a, b], db_path=database, apply=True, catalog=CATALOG)
    assert report['inserted_records'] == 2


def test_replay_append_only_and_other_platforms_remain_identical(receipt, database):
    before = read_rows(database)
    with sqlite3.connect(database) as con:
        old_hits = con.execute('SELECT * FROM hits').fetchall()
        old_schema = con.execute('SELECT type,name,sql FROM sqlite_master ORDER BY name').fetchall()
    path = receipt([post()])
    first = tieba.import_receipts([path], db_path=database, apply=True, catalog=CATALOG)
    snapshot = read_rows(database)
    second = tieba.import_receipts([path], db_path=database, apply=True, catalog=CATALOG)
    assert first['inserted_records'] == 1 and second['inserted_records'] == 0
    assert second['existing_records'] == 1
    assert read_rows(database) == snapshot
    assert [row for row in snapshot if row['platform'] == 'wb'] == before
    with sqlite3.connect(database) as con:
        assert con.execute('SELECT * FROM hits WHERE record_id=?', (before[0]['id'],)).fetchall() == old_hits
        assert con.execute('SELECT type,name,sql FROM sqlite_master ORDER BY name').fetchall() == old_schema
        assert con.execute('SELECT * FROM existing_state').fetchall() == [('untouched',)]


def test_existing_longer_or_different_body_is_reported_not_overwritten(receipt, database):
    first = receipt([post(text='人机原正文')], name='first.json')
    second = receipt([post(text='人机后来更完整正文')], name='second.json')
    tieba.import_receipts([first], db_path=database, apply=True, catalog=CATALOG)
    before = read_rows(database)
    result = tieba.import_receipts([second], db_path=database, apply=True, catalog=CATALOG)
    assert result['existing_text_differs'] == 1
    assert read_rows(database) == before


def test_all_files_validate_before_any_database_changes(receipt, database):
    good = receipt([post()], name='good.json')
    bad = receipt([post('101')], name='bad.json', platform='wb')
    before = read_rows(database)
    with pytest.raises(ValueError, match='invalid_tieba_receipt_schema'):
        tieba.import_receipts([good, bad], db_path=database, apply=True, catalog=CATALOG)
    assert read_rows(database) == before


def test_sql_failure_rolls_back_this_import(receipt, database):
    with sqlite3.connect(database) as con:
        con.execute("CREATE TRIGGER reject_second BEFORE INSERT ON records WHEN NEW.source_id='101' BEGIN SELECT RAISE(ABORT,'test failure'); END")
    before = read_rows(database)
    with pytest.raises(sqlite3.IntegrityError, match='test failure'):
        tieba.import_receipts([receipt([post(), post('101')])], db_path=database, apply=True, catalog=CATALOG)
    assert read_rows(database) == before
    with sqlite3.connect(database) as con:
        assert con.execute('SELECT COUNT(*) FROM hits').fetchone()[0] == 1


def test_conflicting_source_relationship_aborts_before_db(receipt, database):
    a = receipt([comment(thread='100')], name='a.json')
    b = receipt([comment(thread='101')], name='b.json')
    before = read_rows(database)
    with pytest.raises(ValueError, match='conflicting_source_relationship'):
        tieba.import_receipts([a, b], db_path=database, apply=True, catalog=CATALOG)
    assert read_rows(database) == before


def test_apply_requires_explicit_existing_database(receipt, tmp_path):
    path = receipt([post()])
    with pytest.raises(ValueError, match='apply_requires_explicit'):
        tieba.import_receipts([path], apply=True, catalog=CATALOG)
    missing = tmp_path/'not-created.sqlite3'
    with pytest.raises(sqlite3.OperationalError):
        tieba.import_receipts([path], apply=True, db_path=missing, catalog=CATALOG)
    assert not missing.exists()


def test_only_explicit_files_are_read_no_directory_scan(receipt, monkeypatch):
    good = receipt([post()], name='good.json')
    receipt([post('101')], name='unselected.json', platform='wb')
    result = tieba.import_receipts([good], catalog=CATALOG)
    assert result['counts']['planned_records'] == 1
    with pytest.raises(ValueError, match='explicit_json_file'):
        tieba.import_receipts([good.parent], catalog=CATALOG)


def test_cli_repeated_receipts_default_dry_run(receipt, monkeypatch, capsys):
    a = receipt([post()], name='a.json')
    b = receipt([post('101')], name='b.json')
    monkeypatch.setattr(store, 'load_catalog', lambda: deepcopy(CATALOG))
    tieba.main(['--receipt', str(a), '--receipt', str(b)])
    result = json.loads(capsys.readouterr().out)
    assert result['mode'] == 'dry-run' and result['counts']['planned_records'] == 2
    with pytest.raises(SystemExit):
        tieba.main(['--receipt', str(a), '--apply'])


def test_envelope_and_record_provenance_merge_only_safe_fields(receipt):
    root = post(provenance={'page': 3, 'headers': {'Cookie': 'PRIVATE_RECORD_COOKIE'}})
    path = receipt([root], provenance={'page': 1, 'thread_id': '100', 'thread_page': 1,
                   'route': '/c/f/pb/page_pc', 'request_kind': 'api_detail',
                   'cookies': 'PRIVATE_ENVELOPE_COOKIE'})
    row = tieba.prepare_receipts([path], catalog=CATALOG)['records'][0][0]
    provenance = row['metadata']['observations'][0]['provenance']
    assert provenance == {'page': 3, 'thread_id': '100', 'route': '/c/f/pb/page_pc', 'request_kind': 'api_detail'}
    assert 'PRIVATE_' not in json.dumps(row)


@pytest.mark.parametrize('body_source', ['first_floor', 'thread_title_only'])
def test_body_source_whitelist_and_title_only_truncation(receipt, body_source):
    raw = post(text='' if body_source == 'thread_title_only' else '正文', title='真实人机标题',
               body_source=body_source, body_truncated=body_source == 'thread_title_only',
               abstract='不属于该帖正文的敏感转帖内容')
    row, hits = tieba.prepare_receipts([receipt([raw])], catalog=CATALOG)['records'][0]
    assert row['metadata']['body_source'] == body_source
    assert row['metadata']['body_truncated'] == (body_source == 'thread_title_only')
    assert hits and '敏感转帖内容' not in row['text']


def test_unknown_body_source_is_not_copied(receipt):
    row = tieba.prepare_receipts([receipt([post(body_source={'user_id': 'PRIVATE'})])], catalog=CATALOG)['records'][0][0]
    assert 'body_source' not in row['metadata']
    assert 'PRIVATE' not in json.dumps(row)


@pytest.mark.parametrize('change', [
    {'kind': {'user_id': 'PRIVATE'}},
    {'publication': {'source': ['last_reply_time'], 'value': '2026-03-01T00:00:00+08:00'}},
    {'publication': {'source': 'first_floor.time', 'value': '2026-03-01', 'timezone': ['Asia/Shanghai']}},
])
def test_malformed_nested_type_excluded_without_stringifying(receipt, change):
    result = tieba.import_receipts([receipt([post(**change)])], catalog=CATALOG)
    assert result['counts']['planned_records'] == 0
    assert 'PRIVATE' not in json.dumps(result)


def test_malformed_provenance_values_are_ignored(receipt):
    row = tieba.prepare_receipts([receipt([post(provenance={'request_kind': ['cookie'], 'page': True})])], catalog=CATALOG)['records'][0][0]
    assert row['metadata']['observations'][0]['provenance'] == {}


def test_all_150_original_definition_ids_survive_alias_overlap(receipt):
    catalog = [{'id': f'm{index:03}', 'name': '同名不同义', 'aliases': ['人机']} for index in range(1, 151)]
    before = deepcopy(catalog)
    plan = tieba.prepare_receipts([receipt([post()])], catalog=catalog)
    assert plan['catalog_count'] == 150 and catalog == before
    assert {hit['meme_id'] for hit in plan['records'][0][1]} == {item['id'] for item in catalog}


def test_context_truncation_is_explicit_not_a_word_hit(receipt):
    root = post(text='背景' * 16000, when='2020-01-01T00:00:00+08:00')
    row, hits = tieba.prepare_receipts([receipt([root, comment()])], catalog=CATALOG)['records'][0]
    assert len(row['context']) == 30000 and row['metadata']['context_truncated'] is True
    assert {hit['meme_id'] for hit in hits} == {'m001', 'm002'}


def test_existing_identity_collision_never_replaces_other_platform(receipt, database):
    planned_id = tieba.prepare_receipts([receipt([post()])], catalog=CATALOG)['records'][0][0]['id']
    with sqlite3.connect(database) as con:
        con.execute("UPDATE records SET id=? WHERE platform='wb'", (planned_id,))
    before = read_rows(database)
    with pytest.raises(ValueError, match='existing_identity_collision'):
        tieba.import_receipts([receipt([post()])], db_path=database, apply=True, catalog=CATALOG)
    assert read_rows(database) == before


def test_missing_schema_is_not_initialized(receipt, tmp_path):
    path = tmp_path/'empty.sqlite3'
    sqlite3.connect(path).close()
    with pytest.raises(sqlite3.OperationalError, match='no such table'):
        tieba.import_receipts([receipt([post()])], db_path=path, apply=True, catalog=CATALOG)
    with sqlite3.connect(path) as con:
        assert con.execute('SELECT COUNT(*) FROM sqlite_master').fetchone()[0] == 0
