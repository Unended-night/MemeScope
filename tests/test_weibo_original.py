import csv
import json
from datetime import timedelta
import sys

from scripts import import_weibo_original as subject
from scripts.run_weibo_original import KEYWORDS


def record(ident, text, when=None):
    return {'source_id': ident, 'kind': 'post', 'text': text,
            'published_at': (when or subject.START).isoformat()}


def test_month_boundaries_and_unknown_dates():
    assert subject.in_window(record('1', '人机', subject.START))
    assert subject.in_window(record('1', '人机', subject.END - timedelta(seconds=1)))
    assert not subject.in_window(record('1', '人机', subject.START - timedelta(seconds=1)))
    assert not subject.in_window(record('1', '人机', subject.END))
    assert not subject.in_window({'published_at': '2026-10-24T12:00:00'})
    assert not subject.in_window({'published_at': None})


def test_literal_frequency_is_unique_posts_not_meme_classification():
    one = record('1', '唐：人机人机')
    rows = subject.frequency_rows([one, one, record('2', '普通文本')])
    assert len(rows) == 30
    assert [r['keyword'] for r in rows] == KEYWORDS
    assert rows[0] == {'keyword': '人机', 'posts_with_wordform': 1,
                       'wordform_occurrences': 2, 'sample_posts': 2, 'per_1000_sample_posts': 500.0}


def test_empty_sample_frequency_is_unknown():
    rows = subject.frequency_rows([record('1', '人机', subject.END)])
    assert all(r['sample_posts'] == 0 and r['per_1000_sample_posts'] is None for r in rows)


def test_import_original_jsonl_preserves_unique_posts_and_safe_index(tmp_path, monkeypatch):
    job = 'a' * 32
    output = tmp_path / 'data' / 'crawler' / job / 'output'
    output.mkdir(parents=True)
    (tmp_path / 'artifacts').mkdir()
    monkeypatch.setattr(subject, 'ROOT', tmp_path)
    monkeypatch.setattr(subject.store, 'DATA', tmp_path / 'data')
    monkeypatch.setattr(subject.store, 'DB_PATH', tmp_path / 'data' / 'test.sqlite3')
    monkeypatch.setattr(subject.store, 'load_catalog', lambda: [])
    subject.store.init_db()
    raw = {'note_id': '1234567890123456', 'content': '人机人机',
           'create_time': int(subject.START.timestamp()), 'source_keyword': '人机',
           'liked_count': '0', 'comments_count': '0', 'shared_count': '0',
           'creator_hash': 'not-for-delivery', 'nickname': 'not-for-delivery'}
    old = dict(raw, note_id='1234567890123457', create_time=int(subject.END.timestamp()))
    (output / 'posts.jsonl').write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in [raw,raw,old]) + '\n', encoding='utf-8')
    (output.parent / 'native.log').write_text('\x1b[32m[WeiboCrawler.search] Current search keyword: 人机\x1b[0m\n', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['import_weibo_original.py', '--job', job, '--native-exit', '0'])
    subject.main()
    report = json.loads((tmp_path / 'artifacts' / 'weibo-original-report.json').read_text(encoding='utf-8'))
    assert report['native_rows'] == 3 and report['native_window_unique_posts'] == 1
    assert report['attempted_keywords'] == ['人机']
    assert report['union_sample_posts'] == 1 and report['outside_window_rows'] == 1
    assert report['window_complete'] is False and report['global_frequency'] is None
    with (tmp_path / 'artifacts' / 'weibo-original-post-index.csv').open(encoding='utf-8-sig') as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1 and rows[0]['likes'] == '0' and rows[0]['views'] == ''
    assert 'creator_hash' not in rows[0] and 'nickname' not in rows[0] and 'text' not in rows[0]
