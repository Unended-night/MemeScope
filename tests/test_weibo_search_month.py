import csv
from datetime import datetime, timezone
import json

import pytest

from scripts import import_weibo_search_month as subject


@pytest.fixture()
def offline(tmp_path, monkeypatch):
    monkeypatch.setattr(subject.store, 'DATA', tmp_path / 'data')
    monkeypatch.setattr(subject.store, 'DB_PATH', tmp_path / 'data' / 'test.sqlite3')
    monkeypatch.setattr(subject.store, 'load_catalog', lambda: [])
    subject.store.init_db()
    job = 'a' * 32
    output = tmp_path / 'data' / 'crawler' / job / 'output'
    output.mkdir(parents=True)
    return tmp_path, job, output


def feed(ident, text='人机', created_at='2026-10-10 ', **fields):
    return {'keyword': '检索归属不可作正文命中', 'weibo': {
        'id': ident, 'text': text, 'created_at': created_at,
        'user_id': 'DO-NOT-EXPORT-UID', 'screen_name': 'DO-NOT-EXPORT-AUTHOR', **fields}}


def write_feed(output, rows):
    (output / 'items.jsonl').write_text(
        '\n'.join(json.dumps(row, ensure_ascii=False) for row in rows) + '\n', encoding='utf-8')


def index(root):
    with (root / 'artifacts' / 'weibo-month-matching-post-index.csv').open(encoding='utf-8-sig') as handle:
        return list(csv.DictReader(handle))


def test_dates_keep_precision_and_shanghai_boundaries():
    day = subject.native_record(feed('1', created_at='2026-09-25 '), 'a' * 32)
    assert subject.in_window(day)
    assert day['published_at'] is None
    assert day['publication']['precision'] == 'day'
    assert subject.in_window(subject.native_record(feed('2', created_at='2026-10-24'), 'a' * 32))
    assert not subject.in_window(subject.native_record(feed('3', created_at='2026-10-25'), 'a' * 32))
    assert subject.in_window(subject.native_record(feed('4', created_at='2026-09-24T16:00:00Z'), 'a' * 32))
    assert not subject.in_window(subject.native_record(feed('5', created_at='2026-10-24T16:00:00Z'), 'a' * 32))
    minute = subject.native_record(feed('6', created_at='2026-10-24 23:59'), 'a' * 32)
    assert minute['publication']['precision'] == 'minute'
    assert minute['published_at'] == '2026-10-24T15:59:00+00:00'
    assert not subject.in_window(subject.native_record(feed('7', created_at='2026-02-30'), 'a' * 32))
    assert subject.publication('2026-10-01T12:00:00')['precision'] == 'unknown'


def test_literal_counts_are_substrings_not_queries_or_aliases():
    assert subject.literal_counts('唐人机人机人机抽象') == {'人机': 3, '唐': 1, '抽象': 1}
    assert subject.literal_counts('普通文字') == {}
    assert len(subject.KEYWORDS) == 30


def test_union_filters_without_deleting_and_exports_no_authors(offline):
    root, job, output = offline
    native_old = [{'id': '101', 'text': '人机人机', 'published_at': '2026-10-10T12:30:45+00:00', 'likes': 7},
                  {'id': '102', 'text': '普通文字', 'published_at': '2026-10-10T12:30:45+00:00'}]
    subject.store.import_records([(row, 'post') for row in native_old], 'wb', batch=subject.PREVIOUS_NATIVE)
    subject.store.import_records([({'id': '103', 'text': '唐', 'published_at': '2026-10-11T12:00:00+00:00'}, 'post')],
                                 'wb', batch='old-campaign-job')
    subject.store.import_records([({'id': '104', 'text': '牛马', 'published_at': '2026-10-11T12:00:00+00:00'}, 'post')],
                                 'wb', batch='unrelated-job')
    state = root / 'data' / 'crawler' / 'windows' / subject.BASELINE / 'state.json'
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({'queries': [{'observations': {'103': {}}}]}), encoding='utf-8')
    write_feed(output, [feed('101', '人机人机人机抽象', attitudes_count='0'),
                        feed('105', '唐唐', attitudes_count='0', comments_count='', reposts_count='2'),
                        feed('105', '唐', comments_count='0'), feed('106', '普通文字'),
                        feed('107', '牛马', created_at='2026-09-24'),
                        feed('108', '牛马', created_at='不可解析'), {'not_a_native_item': True}])
    # Logs are deliberately unreadable as text and must never be used for reports.
    (output.parent / 'native.log').write_bytes(b'\xffDO-NOT-READ-COOKIE')
    report = subject.run(job, root)
    assert report['all_window_candidates'] == 5
    assert report['matched_window_unique'] == 3
    assert report['unmatched_window_candidates'] == 2
    assert report['outside_window_rows'] == 1 and report['unknown_date_rows'] == 1
    assert report['invalid_rows'] == 1 and report['duplicate_source_rows'] == 2
    assert report['window_complete'] is False and report['globalfreq'] is None
    rows = {row['source_id']: row for row in index(root)}
    assert set(rows) == {'101', '103', '105'}
    assert rows['101']['published_at_utc'] == '2026-10-10T12:30:45+00:00'
    assert rows['101']['precision'] == 'second' and rows['101']['likes'] == '0'
    assert rows['105']['published_at_utc'] == '' and rows['105']['precision'] == 'day'
    assert rows['105']['comments'] == '0' and rows['105']['views'] == ''
    with subject.store.connect() as con:
        records = {row['source_id']: dict(row) for row in con.execute('SELECT * FROM records')}
    assert set(records) == {'101', '102', '103', '104', '105'}
    assert records['101']['text'] == '人机人机人机抽象'
    assert records['101']['published_at'] == '2026-10-10T12:30:45+00:00'
    assert records['105']['published_at'] is None
    meta = json.loads(records['105']['metadata'])
    assert meta['published_date_shanghai'] == '2026-10-10' and meta['published_precision'] == 'day'
    with (root / 'artifacts' / 'weibo-month-matching-frequency.csv').open(encoding='utf-8-sig') as handle:
        frequencies = {row['keyword']: row for row in csv.DictReader(handle)}
    assert frequencies['人机']['posts_with_wordform'] == '1'
    assert frequencies['人机']['wordform_occurrences'] == '3'
    assert frequencies['唐']['posts_with_wordform'] == '2'
    assert frequencies['唐']['wordform_occurrences'] == '3'
    assert frequencies['唐']['matched_window_unique'] == '3'
    artifacts = list((root / 'artifacts').iterdir())
    assert len(artifacts) == 3
    delivery = ''.join(path.read_text(encoding='utf-8-sig') for path in artifacts)
    for value in ('DO-NOT-EXPORT-UID', 'DO-NOT-EXPORT-AUTHOR', 'DO-NOT-READ-COOKIE', '人机人机人机抽象'):
        assert value not in delivery
    assert not {'text', 'user_id', 'screen_name', 'context'} & rows['101'].keys()


def test_rerun_preserves_day_and_minute_without_synthetic_seconds(offline):
    root, job, output = offline
    subject.store.import_records([({'id': '203', 'text': '牛马', 'published_at': '2026-10-10'}, 'post')],
                                 'wb', batch=subject.PREVIOUS_NATIVE)
    write_feed(output, [feed('201', '抽象'), feed('202', '人机', created_at='2026-10-10 12:34')])
    first = subject.run(job, root)
    write_feed(output, [feed('201', '抽象'), feed('202', '人机', created_at='2026-10-10 12:34:56')])
    second = subject.run(job, root)
    assert first['import_result']['imported_posts'] == 2
    assert second['import_result']['imported_posts'] == 0
    rows = {row['source_id']: row for row in index(root)}
    assert rows['201']['precision'] == 'day' and rows['201']['published_at_utc'] == ''
    assert rows['202']['precision'] == 'minute'
    with subject.store.connect() as con:
        rows = {row['source_id']: dict(row) for row in con.execute('SELECT * FROM records')}
    assert rows['201']['published_at'] is None
    assert rows['203']['published_at'] is None
    assert json.loads(rows['203']['metadata'])['published_precision'] == 'day'
    assert json.loads(rows['202']['metadata'])['published_precision'] == 'minute'


def test_empty_sample_and_job_validation(offline):
    root, job, output = offline
    write_feed(output, [feed('301', '普通文字'), feed('302', '人机', created_at='2026-10-25')])
    report = subject.run(job, root)
    assert report['all_window_candidates'] == 1 and report['matched_window_unique'] == 0
    assert index(root) == []
    with (root / 'artifacts' / 'weibo-month-matching-frequency.csv').open(encoding='utf-8-sig') as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 30 and all(row['per_1000_matched_posts'] == '' for row in rows)
    with subject.store.connect() as con:
        assert con.execute('SELECT count(*) FROM records').fetchone()[0] == 0
    with pytest.raises(ValueError, match='32 lowercase'):
        subject.run('../not-a-job', root)
