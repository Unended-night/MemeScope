"""Offline tests for the independent adapter; synthetic API fixtures, not a crawl.

Run: .venv/Scripts/python.exe -B -m pytest --noconftest -p no:cacheprovider
     tests/test_tieba_public_api.py -q
The isolation regression runs with -I -S (no site packages or project import
path), denies SDK reads/imports and transport/process/write side effects, then
exercises every public function. No production receipt/database is written.
"""
from __future__ import annotations

import ast
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / 'scripts/tieba_public_api.py'


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


api = load_file('_independent_tieba_api', ADAPTER)


def detail():
    return {
        'thread': {'id': 12345, 'tid': '12345', 'title': '人机讨论',
                   'create_time': 1767225600, 'reply_num': 1,
                   'origin_thread_info': {'abstract': [{'text': 'OTHER_THREAD_SUMMARY'}]}},
        'first_floor': {'id': 80001, 'tid': '12345', 'time': '1770000000',
                        'content': [{'type': 0, 'text': '主帖'}, {'type': 0, 'text': '正文'}],
                        'author_id': 99881, 'user_name': 'ACCOUNT_NAME'},
        'post_list': [
            {'id': '80001', 'tid': 12345, 'floor': '1', 'time': 1770000000,
             'content': [{'type': 0, 'text': '主帖正文'}]},
            {'id': 80002, 'tid': '12345', 'floor': 2, 'time': 1770000060,
             'content': [{'type': 0, 'text': '回复人机'}], 'sub_post_number': 3,
             'author_id': 99881, 'portrait': 'ACCOUNT_PORTRAIT',
             'sub_post_list': [{'id': 80003, 'text': 'UNREQUESTED_NESTED_REPLY'}]},
        ],
        'user_list': [{'id': 99881, 'name_show': 'ACCOUNT_NAME', 'portrait': 'ACCOUNT_PORTRAIT'}],
        'anti': {'tbs': 'SESSION_TBS'}, 'cookie': 'SESSION_COOKIE',
        'page': {'current_page': 1, 'total_page': 2},
    }


def preview_detail():
    payload = detail()
    payload['first_floor']['sub_post_list'] = {'UNREQUESTED_FIRST_FLOOR_PREVIEW': True}
    payload['post_list'][1]['sub_post_list'] = {
        'pid': '80002', 'tid': 12345, 'user': {'name': 'ACCOUNT_WRAPPER'},
        'sub_post_list': [
            {'id': '80003', 'tid': 12345, 'time': 1770000090,
             'content': [{'type': 0, 'text': '独立子回复人机'}],
             'author_id': 99881, 'author': {'portrait': 'ACCOUNT_PORTRAIT'},
             'title': 'UNREQUESTED_CHILD_TITLE', 'context': 'UNREQUESTED_CONTEXT',
             'sub_post_list': [{'id': 80006, 'text': 'UNREQUESTED_DESCENDANT'}]},
            {'id': 80004, 'time': '1770000120',
             'content': [{'type': '0', 'text': '另一条子回复'}]},
        ],
    }
    return payload


def search(ids=(12345,)):
    return {'no': 0, 'data': {'card_list': [
        {'cardStyle': 'thread', 'data': {'tid': tid, 'title': 'SEARCH_TITLE',
                                       'content': 'SEARCH_SUMMARY', 'time': 'SEARCH_TIME',
                                       'create_time': 'SEARCH_CREATE_TIME',
                                       'user': {'id': 99881, 'name_show': 'ACCOUNT_NAME'}}}
        for tid in ids
    ]}}


def test_pc_signatures_from_explicit_protocol_vectors():
    assert api.sign_pc_params({'subapp_type': 'pc', '_client_type': '20'}) == 'e9b101df871c39eedcf9a232c2d26ec8'
    fields = {'b': 2, 'a': '人机 &', 'sign': 'ignored', 'sig': 'ignored', 'missing': None}
    original = deepcopy(fields)
    assert api.sign_pc_params(fields) == '189e3d4daa0ff704fcabd221c6030950'
    assert fields == original
    assert api.build_sync_params() == {'subapp_type': 'pc', '_client_type': '20',
                                       'sign': 'e9b101df871c39eedcf9a232c2d26ec8'}


def test_request_builders_return_signed_normal_protocol_fields():
    assert api.ALLOWED_ROUTES == frozenset({('/mo/q/search/multsearch', 'GET'),
                                            ('/c/s/pc/sync', 'GET'), ('/c/f/pb/page_pc', 'POST')})
    params = api.build_search_params(' 人机 & 红温 ', 2)
    assert {k: v for k, v in params.items() if k != 'sign'} == {
        'subapp_type': 'pc', '_client_type': '20', 'word': ' 人机 & 红温 ',
        'pn': 2, 'rn': 20, 'st': '1', 'needbrand': 1, 'sug_type': 2, 'come_from': 'search'}
    assert params['sign'] == api.sign_pc_params(params)
    assert api.build_search_params('人机', 3, size=40)['rn'] == 40
    params = api.build_detail_params(12345, 4, 'EPHEMERAL_TBS')
    assert {k: v for k, v in params.items() if k != 'sign'} == {
        'subapp_type': 'pc', '_client_type': '20', 'kz': '12345', 'pn': 4,
        'tbs': 'EPHEMERAL_TBS', 'lz': 0, 'r': 2, 'mark_type': 0, 'back': 0,
        'fr': '', 'session_request_times': 1}
    assert params['sign'] == api.sign_pc_params(params)


@pytest.mark.parametrize('bad', [True, False, 0, -1, '1', 1.0, None])
def test_request_page_and_size_require_positive_integers(bad):
    with pytest.raises(ValueError):
        api.build_search_params('人机', bad)
    with pytest.raises(ValueError):
        api.build_search_params('人机', 1, size=bad)
    with pytest.raises(ValueError):
        api.build_detail_params('12345', bad, 'TBS')


@pytest.mark.parametrize('bad', [None, '', ' ', 1, True])
def test_query_and_tbs_must_be_nonempty_strings(bad):
    with pytest.raises(ValueError):
        api.build_search_params(bad, 1)
    with pytest.raises(ValueError, match='verified_session_tbs_required'):
        api.build_detail_params('12345', 1, bad)


@pytest.mark.parametrize('bad', [True, 1.0, {}, [], object()])
def test_signing_rejects_non_wire_values_without_echoing_them(bad):
    with pytest.raises(ValueError, match='^invalid_parameter_value$'):
        api.sign_pc_params({'sensitive': bad})


def test_search_keeps_all_real_navigation_not_summary_time_or_accounts():
    payload = search(range(100, 123))  # More than requested size; never truncate.
    payload['data'].update({'has_more': 1, 'current_page': '2', 'tbs': 'SESSION_TBS',
                            'cuid': 'ACCOUNT_CUID', 'total': 99999})
    first = payload['data']['card_list'][0]
    first['data'].update({'pid': 80001, 'floor': '3'})
    payload['data']['card_list'] += [deepcopy(first),
                                    {'cardStyle': 'forum', 'data': {'tid': '999'}},
                                    {'cardStyle': 'related_user', 'data': {'tid': '998'}}]
    original = deepcopy(payload)
    result = api.parse_search(payload)
    assert result['thread_ids'] == [str(n) for n in range(100, 123)]
    assert len(result['navigation']) == 23
    assert result['navigation'][0] == {'tid': '100', 'pid': '80001', 'floor': '3'}
    assert result['navigation'][1] == {'tid': '101'}
    assert result['pagination'] == {'has_more': 1, 'current_page': '2'}
    assert payload == original
    assert all(set(row) <= {'tid', 'pid', 'floor'} for row in result['navigation'])
    encoded = json.dumps(result)
    for secret in ('SEARCH_', 'ACCOUNT_', 'SESSION_', '99881', '99999'):
        assert secret not in encoded


def test_search_cardinfo_marker_and_distinct_floor_navigation():
    payload = search()
    card = payload['data']['card_list'][0]
    card['cardInfo'] = card.pop('cardStyle')
    card['data']['pid'] = 80001
    second = deepcopy(card)
    second['data']['pid'] = 80002
    payload['data']['card_list'].append(second)
    assert api.parse_search(payload) == {
        'thread_ids': ['12345'], 'navigation': [{'tid': '12345', 'pid': '80001'},
                                              {'tid': '12345', 'pid': '80002'}],
        'pagination': {}, 'thread_card_count': 2, 'unknown_card_count': 0}


@pytest.mark.parametrize('style', [None, 'forum', 'unrecognized'])
def test_cardinfo_thread_is_validated_even_when_cardstyle_is_present(style):
    payload = search()
    card = payload['data']['card_list'][0]
    card.update({'cardStyle': style, 'cardInfo': 'thread'})
    parsed = api.parse_search(payload)
    assert parsed['thread_ids'] == ['12345']
    assert parsed['thread_card_count'] == 1
    assert parsed['unknown_card_count'] == 0
    card['data'].pop('tid')
    with pytest.raises(ValueError):
        api.parse_search(payload)


@pytest.mark.parametrize('card', [
    {}, {'cardStyle': 'unrecognized'}, {'cardStyle': None},
    {'cardStyle': 'forum', 'cardInfo': 'unrecognized'},
])
def test_unknown_cards_remain_counted_even_with_explicit_search_end(card):
    payload = {'data': {'card_list': [card], 'has_more': False}}
    parsed = api.parse_search(payload)
    assert parsed['navigation'] == []
    assert parsed['pagination'] == {'has_more': False}
    assert parsed['thread_card_count'] == 0
    assert parsed['unknown_card_count'] == 1


@pytest.mark.parametrize('payload', [
    {}, {'data': {}}, {'data': {'card_list': None}},
    {'data': {'card_list': [None]}},
    {'data': {'card_list': [{'cardStyle': 'thread'}]}},
    {'data': {'card_list': [{'cardStyle': 'thread', 'data': {}}]}},
])
def test_malformed_search_cannot_be_misreported_as_empty(payload):
    with pytest.raises(ValueError):
        api.parse_search(payload)


@pytest.mark.parametrize('ids', [(), (12345,), tuple(range(100, 120))])
def test_missing_pagination_is_unknown_regardless_of_result_count(ids):
    payload = search(ids)
    payload['has_more'] = False  # Not the actual search data.has_more field.
    payload['data']['guessed_has_next'] = False
    assert api.parse_search(payload)['pagination'] == {}


@pytest.mark.parametrize('value', [False, True, 0, 1, '0', '1'])
def test_pagination_preserves_explicit_value_and_type(value):
    payload = search(())
    payload['data']['has_more'] = value
    parsed = api.parse_search(payload)['pagination']
    assert parsed['has_more'] == value
    assert type(parsed['has_more']) is type(value)


@pytest.mark.parametrize('value', [None, 2, -1, 'False', 'True', 'yes', [], {}, 0.0])
def test_invalid_pagination_flag_is_not_guessed(value):
    payload = search()
    payload['data']['has_more'] = value
    with pytest.raises(ValueError, match='invalid_has_more'):
        api.parse_search(payload)


BAD_IDS = [True, False, 0, -1, 1.0, '', '0', '01', '+1', '-1', ' 1', '1 ',
           '１２３', '١٢٣', '²', '1\n', '9' * 33, None, {}, []]


@pytest.mark.parametrize('bad', BAD_IDS)
def test_strict_ascii_positive_thread_comment_and_navigation_ids(bad):
    with pytest.raises(ValueError):
        api.build_detail_params(bad, 1, 'TBS')
    payload = search((bad,))
    with pytest.raises(ValueError):
        api.parse_search(payload)
    payload = detail()
    payload['thread']['id'] = bad
    payload['thread']['tid'] = bad
    payload['first_floor']['tid'] = bad
    with pytest.raises(ValueError):
        api.records_from_detail(payload)
    payload = detail()
    payload['post_list'][1]['id'] = bad
    with pytest.raises(ValueError):
        api.records_from_detail(payload)


@pytest.mark.parametrize('key', ['pid', 'floor'])
@pytest.mark.parametrize('bad', ['１２３', '0', True, {}, []])
def test_present_search_navigation_ids_are_not_invented_or_coerced(key, bad):
    payload = search()
    payload['data']['card_list'][0]['data'][key] = bad
    with pytest.raises(ValueError):
        api.parse_search(payload)


def test_detail_records_match_existing_receipt_whitelist_without_accounts():
    payload = detail()
    original = deepcopy(payload)
    root, comment = api.records_from_detail(payload)
    assert payload == original
    assert set(root) == {'kind', 'source_id', 'thread_id', 'parent_id', 'post_id', 'title',
                         'text', 'publication', 'source_url', 'body_source',
                         'body_truncated', 'total_replay_num'}
    assert set(comment) == {'kind', 'source_id', 'thread_id', 'parent_id', 'text', 'context',
                            'publication', 'source_url', 'sub_comment_count'}
    assert (root['kind'], root['source_id'], root['thread_id'], root['post_id']) == (
        'post', '12345', '12345', '80001')
    assert root['text'] == '主帖正文'
    assert root['publication'] == {'value': '1770000000', 'source': 'first_floor.time'}
    assert root['body_source'] == 'first_floor' and root['body_truncated'] is False
    assert root['total_replay_num'] == 1
    assert (comment['kind'], comment['source_id'], comment['thread_id'], comment['parent_id']) == (
        'comment', '80002', '12345', '')
    assert comment['publication'] == {'value': 1770000060, 'source': 'comment.time'}
    assert comment['context'] == '人机讨论\n主帖正文'
    assert comment['source_url'] == 'https://tieba.baidu.com/p/12345?pid=80002'
    assert comment['sub_comment_count'] == 3
    encoded = json.dumps([root, comment])
    for secret in ('ACCOUNT_', 'SESSION_', 'OTHER_THREAD_', '99881', 'UNREQUESTED_NESTED_'):
        assert secret not in encoded


@pytest.mark.parametrize('bad', [True, 0, '１２３', '01', {}, []])
def test_invalid_native_first_floor_pid_is_rejected(bad):
    payload = detail()
    payload['first_floor']['id'] = bad
    with pytest.raises(ValueError):
        api.records_from_detail(payload)


@pytest.mark.parametrize('floor', [1, '1'])
def test_first_floor_excluded_even_without_its_pid(floor):
    payload = detail()
    payload['first_floor'].pop('id')
    payload['post_list'][0]['floor'] = floor
    rows = api.records_from_detail(payload)
    assert rows[0]['post_id'] == ''
    assert [row['source_id'] for row in rows] == ['12345', '80002']


def test_first_floor_pid_alone_excludes_duplicate_without_floor_number():
    payload = detail()
    payload['post_list'][0].pop('floor')
    assert len(api.records_from_detail(payload)) == 2


@pytest.mark.parametrize('location', ['thread_tid', 'first_tid', 'comment_tid'])
def test_cross_thread_identity_conflicts_are_rejected(location):
    payload = detail()
    if location == 'thread_tid':
        payload['thread']['tid'] = '54321'
    elif location == 'first_tid':
        payload['first_floor']['tid'] = '54321'
    else:
        payload['post_list'][1]['tid'] = '54321'
    with pytest.raises(ValueError):
        api.records_from_detail(payload)


@pytest.mark.parametrize('fragment_type', [0, '0'])
def test_only_explicit_plain_text_fragment_types_are_kept(fragment_type):
    payload = detail()
    payload['first_floor']['content'] = [{'type': fragment_type, 'text': '正常正文人机'}]
    payload['post_list'][1]['content'] = [{'type': fragment_type, 'text': '正常评论人机'}]
    root, comment = api.records_from_detail(payload)
    assert root['text'] == '正常正文人机'
    assert comment['text'] == '正常评论人机'
    assert root['body_source'] == 'first_floor'
    assert root['body_truncated'] is False


@pytest.mark.parametrize('fragment', [
    {'type': 1, 'text': 'http://example.invalid/人机-anchor-unverified'},
    {'type': '1', 'text': '人机-unverified-link-anchor'},
    {'type': 2, 'text': '人机-emoticon-code'},
    {'type': 3, 'text': 'http://example.invalid/人机-image.png'},
    {'type': '3', 'text': 'http://example.invalid/人机-image.png'},
    {'type': 10, 'text': 'http://example.invalid/人机-audio.mp3'},
    {'type': 999, 'text': '人机-unknown-metadata'},
    {'text': '人机-missing-type'}, {'type': None, 'text': '人机-null-type'},
    {'type': False, 'text': '人机-bool-type'}, {'type': 0.0, 'text': '人机-float-type'},
    {'type': '０', 'text': '人机-unicode-type'},
])
def test_media_unknown_or_untyped_text_cannot_become_meme_body(fragment):
    payload = detail()
    payload['thread']['title'] = '媒体字段讨论'
    payload['first_floor']['content'] = [fragment]
    payload['post_list'][1]['content'] = [fragment]
    root, comment = api.records_from_detail(payload)
    assert root['text'] == comment['text'] == ''
    assert root['body_source'] == 'thread_title_only'
    assert root['body_truncated'] is True
    assert comment['context'] == '媒体字段讨论'
    assert '人机' not in json.dumps([root, comment], ensure_ascii=False)


def test_omitted_media_preserves_boundaries_instead_of_inventing_text_hit():
    payload = detail()
    payload['thread']['title'] = '片段边界讨论'
    content = [{'type': 0, 'text': '人'},
               {'type': 3, 'text': 'http://example.invalid/image.png'},
               {'type': 0, 'text': '机'}]
    payload['first_floor']['content'] = content
    payload['post_list'][1]['content'] = content
    root, comment = api.records_from_detail(payload)
    assert root['text'] == comment['text'] == '人\n机'
    assert '人机' not in root['text'] + comment['text']


@pytest.mark.parametrize('body', [None, '', '  ', [], [{'url': 'ACCOUNT_PORTRAIT'}],
                                  {'abstract': 'OTHER_THREAD_SUMMARY'}])
def test_missing_body_is_title_only_never_origin_thread_abstract(body):
    payload = detail()
    payload['first_floor']['content'] = body
    root, comment = api.records_from_detail(payload)
    assert root['text'] == ''
    assert root['title'] == '人机讨论'
    assert root['body_source'] == 'thread_title_only'
    assert root['body_truncated'] is True
    assert comment['context'] == '人机讨论'
    assert 'OTHER_THREAD_SUMMARY' not in json.dumps([root, comment])


@pytest.mark.parametrize('include_null', [False, True])
def test_missing_first_floor_preserves_thread_title_and_explicit_creation_time(include_null):
    payload = detail()
    payload.pop('first_floor')
    if include_null:
        payload['first_floor'] = None
    rows = api.records_from_detail(payload)
    assert rows[0]['post_id'] == ''
    assert rows[0]['body_source'] == 'thread_title_only'
    assert rows[0]['publication'] == {'value': 1767225600, 'source': 'thread.create_time'}
    assert len(rows) == 2


@pytest.mark.parametrize('page', [2, 4, '2', '4', None, True])
@pytest.mark.parametrize('first_floor', ['missing', 'null', 'missing_time'])
def test_later_or_unidentified_page_cannot_date_root_from_thread_create_time(page, first_floor):
    payload = detail()
    if first_floor == 'missing':
        payload.pop('first_floor')
    elif first_floor == 'null':
        payload['first_floor'] = None
    else:
        payload['first_floor'].pop('time')
    if page is None:
        payload.pop('page')
    else:
        payload['page']['current_page'] = page
    payload['post_list'] = payload['post_list'][1:]
    payload['thread']['create_time'] = payload['post_list'][0]['time']
    before = deepcopy(payload)
    root, comment = api.records_from_detail(payload)
    assert root['publication'] == {'value': None, 'source': 'thread.create_time'}
    assert comment['publication'] == {'value': 1770000060, 'source': 'comment.time'}
    assert comment['source_id'] == '80002'
    assert payload == before


@pytest.mark.parametrize('page', [1, '1'])
def test_explicit_first_page_retains_thread_creation_time_when_first_floor_missing(page):
    payload = detail()
    payload.pop('first_floor')
    payload['page']['current_page'] = page
    assert api.records_from_detail(payload)[0]['publication'] == {
        'value': 1767225600, 'source': 'thread.create_time'}


def test_later_page_retains_independently_observed_first_floor_time():
    payload = detail()
    payload['page']['current_page'] = 4
    payload['thread']['create_time'] = 1770000060
    assert api.records_from_detail(payload)[0]['publication'] == {
        'value': '1770000000', 'source': 'first_floor.time'}


def test_later_reply_time_cannot_promote_old_root_into_annual_window(monkeypatch):
    importer = load_file('_tieba_importer_later_page_time_contract', ROOT / 'scripts/import_tieba_year.py')
    def forbidden(*args, **kwargs):
        raise AssertionError('No database operation in later-page time contract test')
    monkeypatch.setattr(importer.sqlite3, 'connect', forbidden)
    monkeypatch.setattr(importer.store, 'connect', forbidden)
    envelope = {'batch': 'offline-only', 'query': '人机', 'collected_at': '2026-11-08T07:00:00+00:00'}
    first_page = detail()
    first_page['first_floor']['time'] = 1623720640
    old_root, old_reason = importer._record(api.records_from_detail(first_page)[0], envelope, {})
    later_page = detail()
    later_page['page']['current_page'] = 4
    later_page.pop('first_floor')
    later_page['post_list'] = later_page['post_list'][1:]
    later_page['thread']['create_time'] = 1772908495
    later_page['post_list'][0]['time'] = 1772908495
    root_raw, comment_raw = api.records_from_detail(later_page)
    later_root, later_reason = importer._record(root_raw, envelope, {})
    comment, comment_reason = importer._record(comment_raw, envelope, {})
    merged = importer._merge(old_root, later_root)
    assert old_reason == 'outside_window'
    assert later_reason == 'unknown_or_untrusted_publication'
    assert comment_reason is None
    assert merged['metadata']['published_date_shanghai'] == '2021-06-15'
    assert merged['metadata']['time_original'] == '1623720640'
    assert comment['metadata']['published_date_shanghai'] == '2026-03-08'
    assert old_root['metadata']['published_date_shanghai'] == '2021-06-15'


def test_body_text_mentions_captcha_without_becoming_platform_status():
    payload = detail()
    text = '今天讨论验证码：百度安全验证、访问过于频繁、请完成安全验证、请输入验证码后继续。'
    payload['thread']['title'] = '验证码不是平台状态'
    payload['first_floor']['content'] = [{'type': 0, 'text': text}]
    payload['post_list'][1]['content'] = text
    root, comment = api.records_from_detail(payload)
    assert root['text'] == comment['text'] == text
    assert root['title'] == '验证码不是平台状态'
    # No string scan of ordinary title/body/search text is a transport check.
    payload = search()
    payload['data']['card_list'][0]['data']['content'] = text
    assert api.parse_search(payload)['thread_ids'] == ['12345']


def test_only_explicit_publication_fields_not_bump_or_search_dates():
    payload = detail()
    payload['first_floor'].pop('time')
    payload['thread'].pop('create_time')
    payload['thread'].update({'last_reply_time': 1770000000, 'time': 1770000000})
    payload['post_list'][1].pop('time')
    payload['post_list'][1]['create_time'] = 1770000000
    assert all(row['publication']['value'] is None for row in api.records_from_detail(payload))
    payload['thread']['create_time'] = '1767225600000'
    assert api.records_from_detail(payload)[0]['publication'] == {
        'value': '1767225600000', 'source': 'thread.create_time'}


def test_nested_values_cannot_leak_via_publication_or_metrics():
    payload = detail()
    payload['first_floor']['time'] = {'tbs': 'SESSION_TBS'}
    payload['thread']['reply_num'] = 'ACCOUNT_NAME'
    payload['post_list'][1]['time'] = ['ACCOUNT_NAME']
    payload['post_list'][1]['sub_post_number'] = {'author_id': 99881}
    root, comment = api.records_from_detail(payload)
    assert root['publication']['value'] is comment['publication']['value'] is None
    assert 'total_replay_num' not in root
    assert 'sub_comment_count' not in comment
    assert 'ACCOUNT_' not in json.dumps([root, comment])


def test_importer_accepts_raw_epoch_and_preserves_tid_native_pid_distinction(monkeypatch):
    importer = load_file('_tieba_importer_contract_for_public_api', ROOT / 'scripts/import_tieba_year.py')
    def forbidden(*args, **kwargs):
        raise AssertionError('No database operation in adapter contract test')
    monkeypatch.setattr(importer.sqlite3, 'connect', forbidden)
    monkeypatch.setattr(importer.store, 'connect', forbidden)
    envelope = {'batch': 'offline-only', 'query': '人机', 'collected_at': '2026-11-04T13:00:00+00:00'}
    root, comment = [importer._record(row, envelope, {}) for row in api.records_from_detail(detail())]
    assert root[1] is comment[1] is None
    assert root[0]['post_id'] == comment[0]['post_id'] == '12345'
    assert root[0]['source_id'] == '12345' and comment[0]['source_id'] == '80002'
    assert root[0]['metadata']['tieba_post_id'] == '80001'
    assert root[0]['metadata']['time_original'] == '1770000000'
    assert root[0]['metadata']['published_precision'] == 'second'


def test_module_has_only_stdlib_dependencies_and_no_sdk_source_execution():
    tree = ast.parse(ADAPTER.read_text(encoding='utf-8'))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add(node.module)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {'open', 'eval', 'exec', 'compile', '__import__'}
    assert imports == {'__future__', 'hashlib', 're'}


def test_isolated_stdlib_only_execution_denies_sdk_network_browser_and_writes():
    program = r'''
import builtins, importlib.util, os, sys
path = sys.argv[1]
original_import = builtins.__import__
def guarded_import(name, *args, **kwargs):
    if name.split('.')[0] in {'external', 'media_platform', 'model', 'tools',
                             'pydantic', 'playwright', 'httpx', 'requests', 'aiotieba'}:
        raise AssertionError('SDK/transport import forbidden: ' + name)
    return original_import(name, *args, **kwargs)
builtins.__import__ = guarded_import

def audit(event, args):
    if event.startswith(('socket.', 'subprocess.', 'os.system', 'os.spawn')):
        raise AssertionError('transport/process side effect forbidden')
    if event == 'open':
        filename, mode, flags = args
        if any(sdk in str(filename).lower() for sdk in ('mediacrawler', 'aiotieba')):
            raise AssertionError('SDK file read forbidden')
        if (isinstance(mode, str) and any(char in mode for char in 'wax+')) or (
                isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)):
            raise AssertionError('file write forbidden')
sys.addaudithook(audit)
spec = importlib.util.spec_from_file_location('standalone_adapter', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert module.build_sync_params()['sign'] == 'e9b101df871c39eedcf9a232c2d26ec8'
assert module.build_search_params('人机', 1)['rn'] == 20
assert module.build_detail_params('123', 1, 'MEMORY_ONLY')['kz'] == '123'
assert module.parse_search({'data': {'card_list': []}})['pagination'] == {}
rows = module.records_from_detail({'thread': {'id': '123', 'title': '验证码讨论'},
    'first_floor': {'tid': '123', 'id': '456', 'time': '1770000000',
                    'content': [{'type': 0, 'text': '请完成安全验证只是正文'}]}})
assert rows[0]['text'] == '请完成安全验证只是正文'
assert rows[0]['publication']['value'] == '1770000000'
previews = module.preview_records_from_detail({'thread': {'id': '123'},
    'post_list': [{'id': '456', 'sub_post_list': {'pid': '456', 'sub_post_list': [
        {'id': '789', 'time': 1770000090, 'content': [{'type': 0, 'text': '独立预览'}]}
    ]}}]})
assert previews[0]['source_id'] == '789'
assert previews[0]['parent_id'] == '456'
assert previews[0]['publication'] == {'value': 1770000090, 'source': 'comment.time'}
assert previews[0]['body_source'] == 'embedded_preview'
print('stdlib-only; SDK, network, browser, and writes denied')
'''
    result = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', program, str(ADAPTER)],
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert 'stdlib-only; SDK, network, browser, and writes denied' in result.stdout


def test_preview_projection_is_separate_partial_whitelisted_and_pure():
    payload = preview_detail()
    original = deepcopy(payload)
    primary = api.records_from_detail(payload)
    previews = api.preview_records_from_detail(payload)
    assert payload == original
    assert api.records_from_detail(payload) == primary
    assert len(primary) == 2 and len(previews) == 2
    keys = {'kind', 'source_id', 'thread_id', 'parent_id', 'text',
            'publication', 'source_url', 'body_source'}
    assert all(set(row) == keys for row in previews)
    assert [(row['source_id'], row['parent_id'], row['thread_id']) for row in previews] == [
        ('80003', '80002', '12345'), ('80004', '80002', '12345')]
    assert previews[0]['text'] == '独立子回复人机'
    assert previews[1]['text'] == '另一条子回复'
    assert previews[0]['publication'] == {'value': 1770000090, 'source': 'comment.time'}
    assert previews[1]['publication'] == {'value': '1770000120', 'source': 'comment.time'}
    assert all(row['kind'] == 'comment' and row['body_source'] == 'embedded_preview' for row in previews)
    assert all(row['source_url'] == 'https://tieba.baidu.com/p/12345?pid=80002' for row in previews)
    encoded = json.dumps(previews, ensure_ascii=False)
    for excluded in ('ACCOUNT_', 'SESSION_', '99881', 'UNREQUESTED_', '人机讨论', '主帖正文'):
        assert excluded not in encoded


@pytest.mark.parametrize('empty', [None, {}, [], {'sub_post_list': []},
                                   {'pid': '80002', 'sub_post_list': []},
                                   {'pid': 80002, 'sub_post_list': None}])
def test_empty_previews_produce_no_records(empty):
    payload = preview_detail()
    payload['post_list'][1]['sub_post_list'] = empty
    assert api.preview_records_from_detail(payload) == []


def test_missing_previews_and_independent_first_floor_preview_are_not_collected():
    payload = preview_detail()
    payload['first_floor']['sub_post_list'] = payload['post_list'][1].pop('sub_post_list')
    assert api.preview_records_from_detail(payload) == []
    payload.pop('post_list')
    assert api.preview_records_from_detail(payload) == []


@pytest.mark.parametrize('wrapper', [
    [{'id': 80003, 'time': 1770000090, 'content': [{'type': 0, 'text': '人机'}]}],
    'UNKNOWN_ACCOUNT_WRAPPER', '', 0, False, {'pid': 80002},
    {'UNKNOWN_ACCOUNT_FIELD': []}, {'pid': 80002, 'sub_post_list': {}},
    {'pid': 80002, 'sub_post_list': {'id': 80003}},
    {'pid': 80002, 'sub_post_list': 'UNKNOWN_ACCOUNT_LIST'},
    {'pid': 80002, 'sub_post_list': False}, {'pid': 80002, 'sub_post_list': 0},
])
def test_nonempty_unknown_preview_structures_fail_without_echoing_data(wrapper):
    payload = preview_detail()
    payload['post_list'][1]['sub_post_list'] = wrapper
    with pytest.raises(ValueError, match=r'^invalid_preview_(wrapper|child_list)$') as error:
        api.preview_records_from_detail(payload)
    assert 'ACCOUNT' not in str(error.value)


@pytest.mark.parametrize('child', [None, True, 1, 'ACCOUNT_CHILD', []])
def test_nonobject_preview_child_is_rejected(child):
    payload = preview_detail()
    payload['post_list'][1]['sub_post_list']['sub_post_list'] = [child]
    with pytest.raises(ValueError, match='^invalid_preview_child$'):
        api.preview_records_from_detail(payload)


def test_nonempty_preview_requires_verified_wrapper_parent_pid():
    payload = preview_detail()
    del payload['post_list'][1]['sub_post_list']['pid']
    with pytest.raises(ValueError, match='^preview_wrapper_pid_required$'):
        api.preview_records_from_detail(payload)


@pytest.mark.parametrize('location', ['parent', 'wrapper', 'child'])
@pytest.mark.parametrize('bad', BAD_IDS)
def test_preview_ids_follow_strict_ascii_contract(location, bad):
    payload = preview_detail()
    parent = payload['post_list'][1]
    if location == 'parent':
        parent['id'] = bad
    elif location == 'wrapper':
        parent['sub_post_list']['pid'] = bad
    else:
        parent['sub_post_list']['sub_post_list'][0]['id'] = bad
    with pytest.raises(ValueError, match='^invalid_source_id$'):
        api.preview_records_from_detail(payload)


@pytest.mark.parametrize('location', ['parent_is_thread', 'wrapper', 'child_is_parent',
                                      'child_is_thread', 'child_is_other_floor'])
def test_conflicting_preview_identity_roles_are_rejected(location):
    payload = preview_detail()
    parent = payload['post_list'][1]
    child = parent['sub_post_list']['sub_post_list'][0]
    if location == 'parent_is_thread':
        parent['id'] = parent['sub_post_list']['pid'] = '12345'
    elif location == 'wrapper':
        parent['sub_post_list']['pid'] = '80001'
    elif location == 'child_is_parent':
        child['id'] = '80002'
    elif location == 'child_is_thread':
        child['id'] = '12345'
    else:
        child['id'] = '80001'
    with pytest.raises(ValueError, match='^preview_(parent_is_thread_id|wrapper_pid_mismatch|child_id_conflict)$'):
        api.preview_records_from_detail(payload)


def test_preview_cannot_reuse_native_first_floor_id_even_when_not_in_post_list():
    payload = preview_detail()
    payload['post_list'].pop(0)
    payload['post_list'][0]['sub_post_list']['sub_post_list'][0]['id'] = '80001'
    with pytest.raises(ValueError, match='^preview_child_id_conflict$'):
        api.preview_records_from_detail(payload)


def test_one_child_cannot_be_assigned_to_two_parent_floors():
    payload = preview_detail()
    another = deepcopy(payload['post_list'][1])
    another['id'] = another['sub_post_list']['pid'] = 80005
    payload['post_list'].append(another)
    with pytest.raises(ValueError, match='^preview_child_parent_mismatch$'):
        api.preview_records_from_detail(payload)


@pytest.mark.parametrize('location', ['thread', 'first_floor', 'parent', 'wrapper', 'child'])
def test_preview_checks_all_supplied_thread_identities(location):
    payload = preview_detail()
    parent = payload['post_list'][1]
    row = {'thread': payload['thread'], 'first_floor': payload['first_floor'],
           'parent': parent, 'wrapper': parent['sub_post_list'],
           'child': parent['sub_post_list']['sub_post_list'][0]}[location]
    row['tid'] = '54321'
    with pytest.raises(ValueError, match='^(thread_identity_not_verified|.*thread_id_mismatch|.*tid_mismatch)$'):
        api.preview_records_from_detail(payload)


@pytest.mark.parametrize('location', ['wrapper', 'child'])
@pytest.mark.parametrize('bad', [True, 0, '１２３', {}, []])
def test_optional_preview_thread_ids_are_not_coerced(location, bad):
    payload = preview_detail()
    wrapper = payload['post_list'][1]['sub_post_list']
    row = wrapper if location == 'wrapper' else wrapper['sub_post_list'][0]
    row['tid'] = bad
    with pytest.raises(ValueError, match='^invalid_source_id$'):
        api.preview_records_from_detail(payload)


@pytest.mark.parametrize('value, expected', [
    (None, None), ({'author_id': 99881}, None), ([], None), (True, None), (1.5, None),
    (0, 0), ('unknown', 'unknown'), (1770000090, 1770000090), ('1770000090', '1770000090'),
])
def test_preview_publication_keeps_only_own_raw_time_without_parent_fallback(value, expected):
    payload = preview_detail()
    payload['post_list'][1]['sub_post_list']['sub_post_list'][0]['time'] = value
    row = api.preview_records_from_detail(payload)[0]
    assert row['publication'] == {'value': expected, 'source': 'comment.time'}


def test_preview_missing_own_time_stays_unknown_even_with_other_time_fields():
    payload = preview_detail()
    child = payload['post_list'][1]['sub_post_list']['sub_post_list'][0]
    child.pop('time')
    child['create_time'] = child['last_time'] = 1770000090
    assert api.preview_records_from_detail(payload)[0]['publication'] == {
        'value': None, 'source': 'comment.time'}


@pytest.mark.parametrize('fragment_type', [1, 2, 3, 5, 18, 999, None, False, 0.0])
def test_preview_media_metadata_cannot_create_hits_or_join_plain_text(fragment_type):
    payload = preview_detail()
    child = payload['post_list'][1]['sub_post_list']['sub_post_list'][0]
    child['content'] = [{'type': 0, 'text': '人'},
                        {'type': fragment_type, 'text': 'MEDIA_ACCOUNT_人机'},
                        {'type': '0', 'text': '机'}]
    row = api.preview_records_from_detail(payload)[0]
    assert row['text'] == '人\n机'
    assert '人机' not in row['text'] and 'MEDIA_ACCOUNT_' not in row['text']


def test_preview_empty_or_media_only_content_does_not_borrow_parent_context():
    payload = preview_detail()
    children = payload['post_list'][1]['sub_post_list']['sub_post_list']
    children[0].pop('content')
    children[1]['content'] = [{'type': 3, 'text': 'MEDIA_ACCOUNT_人机'}]
    rows = api.preview_records_from_detail(payload)
    assert [row['text'] for row in rows] == ['', '']
    assert all('context' not in row and 'title' not in row for row in rows)


def test_preview_body_mentions_of_verification_are_not_platform_status():
    payload = preview_detail()
    payload['post_list'][1]['sub_post_list']['sub_post_list'][0]['content'] = [
        {'type': 0, 'text': '请完成安全验证只是评论人机'}]
    assert api.preview_records_from_detail(payload)[0]['text'] == '请完成安全验证只是评论人机'


def test_preview_receipt_identity_and_time_are_accepted_by_importer_in_memory(monkeypatch):
    importer = load_file('_preview_receipt_contract_only', ROOT / 'scripts/import_tieba_year.py')
    def forbidden(*args, **kwargs):
        raise AssertionError('database use forbidden')
    monkeypatch.setattr(importer.sqlite3, 'connect', forbidden)
    monkeypatch.setattr(importer.store, 'connect', forbidden)
    rows = api.preview_records_from_detail(preview_detail())
    envelope = {'batch': 'offline-only', 'query': '人机',
                'collected_at': '2026-11-04T12:00:00+08:00'}
    for raw in rows:
        record, reason = importer._record(raw, envelope, {'receipt_sha256': 'offline-fixture', 'record_index': 0})
        assert reason is None
        assert record['source_id'] == raw['source_id']
        assert record['parent_id'] == '80002' and record['post_id'] == '12345'
        assert record['metadata']['published_precision'] == 'second'
        assert record['metadata']['time_original'] == str(raw['publication']['value'])
