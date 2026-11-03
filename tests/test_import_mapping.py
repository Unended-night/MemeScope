"""Synthetic upstream-shaped imports only; no network, credentials or live DB."""
import hashlib
import json
from urllib.parse import parse_qsl, urlsplit

import pytest

from backend import store


METRICS = ('likes', 'comments', 'shares', 'views')
CATALOG = [{'id': 'fixture-meme', 'aliases': ['牛马'], 'name': '牛马', 'category': 'test',
            'original_meaning': 'fixture-original', 'current_meaning': 'fixture-current'}]


@pytest.fixture(autouse=True)
def isolated_store(tmp_path, monkeypatch):
    # Patch both locations before any connection/init: even DATA.mkdir is isolated.
    monkeypatch.setattr(store, 'DATA', tmp_path / 'isolated-data')
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'isolated-data' / 'test.sqlite3')
    monkeypatch.setattr(store, 'load_catalog', lambda: CATALOG)
    store.init_db()


# Keys mirror the seven local MediaCrawler serializers/models, not websites.
UPSTREAM_POSTS = [
    ('bili', {'video_id': '101', 'title': '标题', 'desc': '牛马正文', 'create_time': 1720000000,
              'liked_count': '12', 'video_comment': '3', 'video_share_count': '4', 'video_play_count': '1,234',
              'video_url': 'https://www.bilibili.com/video/av101', 'source_keyword': '牛马'}, (12, 3, 4, 1234)),
    ('wb', {'note_id': '102', 'content': '牛马正文', 'create_time': 1720000000,
            'liked_count': '12', 'comments_count': '3', 'shared_count': '4',
            'note_url': 'https://m.weibo.cn/detail/102', 'source_keyword': '牛马'}, (12, 3, 4, 0)),
    ('xhs', {'note_id': '103', 'title': '标题', 'desc': '牛马正文', 'time': 1720000000000,
             'liked_count': '12', 'comment_count': '3', 'share_count': '4',
             'note_url': 'https://www.xiaohongshu.com/explore/103?xsec_token=fixture-secret&xsec_source=pc_search',
             'source_keyword': '牛马'}, (12, 3, 4, 0)),
    ('dy', {'aweme_id': '104', 'title': '牛马正文', 'desc': '牛马正文', 'create_time': 1720000000,
            'liked_count': '12', 'comment_count': '3', 'share_count': '4',
            'aweme_url': 'https://www.douyin.com/video/104', 'source_keyword': '牛马'}, (12, 3, 4, 0)),
    ('ks', {'video_id': '105', 'title': '牛马正文', 'desc': '牛马正文', 'create_time': 1720000000000,
            'liked_count': '12', 'viewd_count': '1234', 'video_url': 'https://www.kuaishou.com/short-video/105',
            'source_keyword': '牛马'}, (12, 0, 0, 1234)),
    ('tieba', {'note_id': '106', 'title': '标题', 'desc': '牛马正文', 'publish_time': '2026-10-01 12:00:00',
               'total_replay_num': 3, 'note_url': 'https://tieba.baidu.com/p/106', 'source_keyword': '牛马'}, (0, 3, 0, 0)),
    ('zhihu', {'content_id': '107', 'content_type': 'answer', 'title': '标题', 'desc': '截断摘要',
               'content_text': '牛马完整正文，包含摘要之外的内容', 'created_time': 1720000000,
               'voteup_count': 12, 'comment_count': 3, 'content_url': 'https://www.zhihu.com/question/7/answer/107',
               'source_keyword': '牛马'}, (12, 3, 0, 0)),
]


@pytest.mark.parametrize('platform,raw,expected', UPSTREAM_POSTS, ids=[r[0] for r in UPSTREAM_POSTS])
def test_seven_canonical_upstream_posts(platform, raw, expected):
    result = store.import_records([(raw, '')], platform, batch='fixture-batch')
    assert result['imported_posts'] == 1 and result['matched_records'] == 1
    rows, hits = store.dataset()
    record = next(iter(rows.values()))
    assert tuple(record[key] for key in METRICS) == expected
    assert record['kind'] == 'post' and record['published_at']
    assert record['post_id'] == record['source_id']
    assert record['batch'] == 'fixture-batch' and record['query'] == '牛马'
    assert len(hits) == 1
    assert 'fixture-secret' not in json.dumps(record)
    missing = json.loads(record['metadata'])['metrics_missing']
    assert set(missing) == {key for key, value in zip(METRICS, expected) if value == 0}
    if platform == 'zhihu':
        assert record['source_id'] == 'answer:107'
        assert '完整正文' in record['text'] and '截断摘要' not in record['text']
        assert json.loads(record['metadata'])['content_type'] == 'answer'


COMMENT_KEYS = {'bili': 'video_id', 'wb': 'note_id', 'xhs': 'note_id', 'dy': 'aweme_id',
                'ks': 'video_id', 'tieba': 'note_id', 'zhihu': 'content_id'}


@pytest.mark.parametrize('platform', list(store.PLATFORMS))
def test_all_platform_subcomments_and_comment_like_alias(platform):
    raw = {'comment_id': '201', COMMENT_KEYS[platform]: '101', 'content': '牛马评论',
           'publish_time': 1720000000, 'sub_comment_count': '8', 'parent_comment_id': '200'}
    if platform == 'wb':
        raw['comment_like_count'] = '5'
    elif platform not in {'ks', 'tieba'}:
        raw['like_count'] = 5
    if platform == 'zhihu':
        raw['content_type'] = 'article'
    record = store.normalize(raw, platform)
    assert record['kind'] == 'comment' and record['comments'] == 8
    assert record['likes'] == (0 if platform in {'ks', 'tieba'} else 5)
    missing = json.loads(record['metadata'])['metrics_missing']
    assert 'comments' not in missing
    assert ('likes' in missing) == (platform in {'ks', 'tieba'})
    assert record['post_id'] == ('article:101' if platform == 'zhihu' else '101')
    assert record['parent_id'] == ('article:200' if platform == 'zhihu' else '200')


@pytest.mark.parametrize('platform,raw', [
    ('bili', {'video_share_count': 0}), ('wb', {'comment_like_count': '0', 'kind': 'comment'}),
    ('ks', {'viewd_count': 0}), ('tieba', {'total_replay_num': '0'}),
    *[(p, {'sub_comment_count': 0, 'kind': 'comment'}) for p in store.PLATFORMS],
])
def test_platform_alias_actual_zero_is_not_missing(platform, raw):
    record = store.normalize({'id': 'zero', 'text': '牛马', **raw}, platform)
    metric = 'shares' if 'video_share_count' in raw else 'views' if 'viewd_count' in raw else 'likes' if 'comment_like_count' in raw else 'comments'
    assert record[metric] == 0
    assert metric not in json.loads(record['metadata'])['metrics_missing']


@pytest.mark.parametrize('value', [None, '', '  ', 'None', 'null', 'NaN', 'unknown', False])
def test_missing_metrics_keep_compatible_zero_defaults(value):
    record = store.normalize({'id': 'missing', 'text': '牛马', **{key: value for key in METRICS}}, 'bili')
    assert all(record[key] == 0 for key in METRICS)
    assert json.loads(record['metadata'])['metrics_missing'] == list(METRICS)


def test_actual_zero_and_alias_precedence():
    record = store.normalize({'id': 'zero', 'text': '牛马', **dict.fromkeys(METRICS, 0),
                              'liked_count': 99, 'video_share_count': 99}, 'bili')
    assert tuple(record[key] for key in METRICS) == (0, 0, 0, 0)
    assert json.loads(record['metadata'])['metrics_missing'] == []
    assert store.normalize({'id': 'w', 'text': '牛马', 'liked_count': '1.2万'}, 'bili')['likes'] == 12000


SENSITIVE_KEYS = ['token', 'TOKENS', 'access_token', 'refresh-token', 'Auth', 'Authorization', 'authentication',
                  'auth_ticket', 'oauth', 'Cookie', 'COOKIES', 'set-cookie', 'password', 'PASSWORD',
                  'passwd', 'pwd', 'api_key', 'API-KEY', 'apiKey', 'xsec_token', 'XSEC_TOKEN', '%74oken']


@pytest.mark.parametrize('key', SENSITIVE_KEYS)
def test_url_removes_sensitive_query_keys_case_insensitively(key):
    link = f'https://fixture-user:fixture-password@example.invalid/p?{key}=fixture-secret&page=2&author=normal#fixture-fragment'
    cleaned = store.sanitize_url(link)
    assert cleaned == 'https://example.invalid/p?page=2&author=normal'
    assert all(secret not in cleaned for secret in ['fixture-user', 'fixture-password', 'fixture-secret', 'fixture-fragment'])


@pytest.mark.parametrize('url', ['', 'javascript:alert(1)', 'file:///tmp/test', '//example.invalid/p',
                                  'https:///p', 'http://', 'https://bad host/p', 'https://example.invalid:bad/p',
                                  'https://example.invalid:99999/p', 'http://[not-ip]/p',
                                  'https://example.invalid\\@evil.invalid/p', 'https://example.invalid/\nsecret',
                                  'https://-bad.invalid/p', 'https://example..invalid/p', None])
def test_url_rejects_invalid_non_http_links(url):
    assert store.sanitize_url(url) == ''


def test_url_retains_normal_queries_and_ipv6():
    url = 'HTTP://fixture-user:fixture-pass@[::1]:8080/p?page=1&page=2&blank=&q=%E7%89%9B%E9%A9%AC&xsec_source=pc_search#fragment'
    clean = store.sanitize_url(url)
    parts = urlsplit(clean)
    assert parts.scheme == 'http' and parts.netloc == '[::1]:8080'
    assert parse_qsl(parts.query, keep_blank_values=True) == [('page', '1'), ('page', '2'), ('blank', ''), ('q', '牛马'), ('xsec_source', 'pc_search')]
    assert store.sanitize_url(clean) == clean


@pytest.mark.parametrize('url_key', ['url', 'note_url', 'video_url', 'aweme_url', 'content_url', 'thread_url'])
def test_import_never_stores_sensitive_url_or_user_metadata(url_key):
    raw = {'id': 'privacy', 'text': '牛马', url_key: 'https://fixture-user:fixture-password@example.invalid/p?xsec_token=fixture-secret&from=search#fixture-fragment',
           'user_id': 'raw-user-secret', 'creator_hash': 'creator-secret', 'nickname': 'nickname-secret',
           'cookies': 'raw-cookie-secret', 'api_key': 'raw-api-secret', 'content_type': 'raw-user-secret'}
    store.import_records([(raw, '')], 'zhihu')
    record = next(iter(store.dataset()[0].values()))
    assert record['url'] == 'https://example.invalid/p?from=search'
    serialized = json.dumps(record)
    for secret in ['fixture-user', 'fixture-password', 'fixture-secret', 'fixture-fragment', 'raw-user-secret',
                   'creator-secret', 'nickname-secret', 'raw-cookie-secret', 'raw-api-secret']:
        assert secret not in serialized
    assert set(json.loads(record['metadata'])) == {'time_original', 'time_missing', 'metrics_missing', 'sample_source'}


def test_zhihu_type_collision_and_comment_parent_context_are_unambiguous():
    pairs = []
    for content_type in ['answer', 'article', 'zvideo']:
        pairs += [({'content_id': '7', 'content_type': content_type, 'content_text': f'{content_type}正文'}, ''),
                  ({'comment_id': '9', 'content_id': '7', 'content_type': content_type, 'content': f'{content_type}牛马根评论'}, ''),
                  ({'comment_id': '10', 'parent_comment_id': '9', 'content_id': '7', 'content_type': content_type,
                    'content': f'{content_type}牛马回复'}, '')]
    pairs.append(({'comment_id': '9', 'content_id': '7', 'content': '未标类型牛马评论'}, ''))
    result = store.import_records(pairs, 'zhihu')
    assert result['imported_posts'] == 3 and result['imported_comments'] == 7
    rows, hits = store.dataset()
    assert len(rows) == 10 and len(hits) == 7
    for content_type in ['answer', 'article', 'zvideo']:
        root = next(r for r in rows.values() if r['source_id'] == f'{content_type}:9')
        reply = next(r for r in rows.values() if r['source_id'] == f'{content_type}:10')
        assert root['post_id'] == reply['post_id'] == f'{content_type}:7'
        assert reply['parent_id'] == root['source_id']
    detail = store.detail('fixture-meme', 'real')
    for example in detail['examples']:
        if example['text'].startswith('未标类型'):
            assert example['context'] == ''
        else:
            content_type = example['text'].split('牛马')[0]
            assert content_type in example['context']
            assert not any(other in example['context'] for other in ['answer', 'article', 'zvideo'] if other != content_type)
    assert store.import_records(pairs, 'zhihu')['skipped'] == 10


def test_untyped_identity_unchanged_and_no_destructive_init_migration():
    legacy = store.normalize({'id': '7', 'text': '旧内容', **dict.fromkeys(METRICS, 8)}, 'zhihu')
    assert legacy['source_id'] == legacy['post_id'] == '7'
    assert legacy['id'] == hashlib.sha256(b'real:zhihu:post:7').hexdigest()
    # Construct a legacy row only in the temporary database.
    legacy['metadata'] = json.dumps({'legacy': True})
    with store.connect() as con:
        cols = list(legacy)
        con.execute(f"INSERT INTO records ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", list(legacy.values()))
    store.init_db()
    assert next(iter(store.dataset()[0].values())) == legacy
    store.import_records([({'content_id': '7', 'content_type': 'answer', 'content_text': '新正文'}, '')], 'zhihu')
    assert len(store.dataset()[0]) == 2
    assert store.dataset()[0][legacy['id']] == legacy


def test_duplicate_missing_metrics_preserve_existing_counts_and_missing_flags():
    raw = {'id': 'snapshot', 'text': '牛马', 'likes': 12, 'comments': 0}
    store.import_records([(raw, '')], 'bili', batch='original')
    store.import_records([({'id': 'snapshot', 'text': '替换内容', 'shares': 4}, '')], 'bili', batch='other')
    record = next(iter(store.dataset()[0].values()))
    assert tuple(record[key] for key in METRICS) == (12, 0, 4, 0)
    assert json.loads(record['metadata'])['metrics_missing'] == ['views']
    assert record['text'] == '牛马' and record['batch'] == 'original'
    store.import_records([({'id': 'snapshot', 'text': '牛马', 'likes': 0, 'views': 0}, '')], 'bili')
    record = next(iter(store.dataset()[0].values()))
    assert record['likes'] == 0 and json.loads(record['metadata'])['metrics_missing'] == []


@pytest.mark.parametrize('subdir', ['', 'bili/jsonl'])
def test_directory_uses_job_id_for_all_task_exports(tmp_path, subdir):
    jid = 'a1' * 16
    output = tmp_path / 'data' / 'crawler' / jid / 'output'
    exports = output / subdir
    exports.mkdir(parents=True)
    (exports / 'contents.jsonl').write_text(json.dumps({'video_id': 'v', 'desc': '牛马', 'source_keyword': '牛马'}), encoding='utf-8')
    (exports / 'comments.json').write_text(json.dumps([{'id': 'c', 'video_id': 'v', 'content': '牛马评论'}]), encoding='utf-8')
    result = store.import_directory(exports, 'bili')
    assert result['imported_posts'] == result['imported_comments'] == 1
    rows = list(store.dataset()[0].values())
    assert {r['batch'] for r in rows} == {jid}
    assert next(r for r in rows if r['kind'] == 'post')['query'] == '牛马'


@pytest.mark.parametrize('path_parts', [('data', 'crawler', 'unsafe-job', 'output'),
                                        ('data', 'other', 'a1' * 16, 'output'),
                                        ('not-data', 'crawler', 'a1' * 16, 'output'),
                                        ('ordinary-import',)])
def test_directory_does_not_infer_arbitrary_directory_names(tmp_path, path_parts):
    exports = tmp_path.joinpath(*path_parts)
    exports.mkdir(parents=True)
    (exports / 'contents.json').write_text(json.dumps([{'id': 'ordinary', 'text': '牛马'}]), encoding='utf-8')
    assert store.import_directory(exports, 'wb')['imported_posts'] == 1
    assert next(iter(store.dataset()[0].values()))['batch'] == 'contents.json'


def test_directory_separate_jobs_do_not_share_filename_batch(tmp_path):
    for index, jid in enumerate(['a1' * 16, 'b2' * 16]):
        exports = tmp_path / 'data' / 'crawler' / jid / 'output'
        exports.mkdir(parents=True)
        (exports / 'contents.json').write_text(json.dumps([{'id': str(index), 'text': '牛马'}]), encoding='utf-8')
        store.import_directory(exports, 'wb')
    assert {r['batch'] for r in store.dataset()[0].values()} == {'a1' * 16, 'b2' * 16}
