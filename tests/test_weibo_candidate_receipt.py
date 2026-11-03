"""Synthetic-only receipt roundtrip: no live reads or production mutations."""
from copy import deepcopy
import json
import socket
import pytest
from scripts import probe_weibo_missing_days as pilot
from scripts.weibo_candidate_receipt import FIELDS, MetadataError, static_metadata
from scripts.weibo_static_html import parse_html

BODY = ('<!doctype html><html><body><div class="card-wrap" mid="100001">'
        '<div class="card-feed"><div class="content">'
        '<p class="txt" node-type="feed_list_content">人机测试样本</p>'
        '<div class="from"><a href="https://weibo.com/1/100001" '
        'title="2026-08-02 12:30">2026-08-02 12:30</a></div>'
        '</div></div></div></body></html>').encode('utf-8')
TASK = pilot.task('2026-08-02', '人机')
URL = pilot.make_url(TASK)
PLAN = {'aliases': [{'meme_id': 'm001', 'aliases': ['人机']}]}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*a, **kw):
        raise AssertionError('network forbidden in synthetic metadata tests')
    monkeypatch.setattr(socket, 'create_connection', forbidden)


def result(body=BODY):
    value = parse_html(body, content_type='text/html; charset=utf-8')
    value.update(http_status=200, final_url=URL)
    return value


def receipt(value):
    return dict(version=1, plan_sha256='a'*64, attempt_id='a01', task=TASK, url=URL,
                started_at='2026-10-26T18:00:00+08:00', completed_at='2026-10-26T18:00:01+08:00',
                result=value, error=None, final_url=value['final_url'])


def test_real_parser_metadata_survives_projection_and_json_roundtrip():
    raw = result()
    assert raw['status'] == 'posts'
    raw.update(raw_html='PRIVATE', cookies='PRIVATE', headers={'SECRET': 'PRIVATE'})
    safe = pilot.safe_result(raw)
    assert all(safe[k] == raw[k] for k in FIELDS)
    assert 'PRIVATE' not in json.dumps(safe)
    rebuilt = json.loads(pilot.json_bytes(receipt(safe)))
    attempt = {k: rebuilt[k] for k in ('task', 'url', 'started_at')}
    attempt['id'] = rebuilt['attempt_id']
    pilot.validate_receipt(rebuilt, attempt, 'a'*64)
    outcome = pilot.interpret(rebuilt, PLAN)
    assert outcome['status'] == 'first_page_observed'
    assert outcome['eligible_count'] == 1
    assert outcome['observations'][0]['published_date_shanghai'] == '2026-08-02'
    assert pilot.safe_result(safe) == safe


@pytest.mark.parametrize('missing', FIELDS)
def test_partial_metadata_rejected(missing):
    raw = result(); del raw[missing]
    with pytest.raises(MetadataError): static_metadata(raw)
    with pytest.raises(pilot.SafetyError): pilot.safe_result(raw)


@pytest.mark.parametrize('key,bad', [
    ('source', 'authenticated_browser'), ('acquisition', 'browser_dom'),
    ('parser_version', 'v2'), ('response_body_sha256', 'A'*64),
    ('response_body_sha256', '1'*63), ('response_body_bytes', True),
    ('response_body_bytes', -1), ('response_body_bytes', 2**53),
    ('response_body_bytes', 0), ('response_body_bytes', 2*1024*1024+1),
    ('should_halt', 'false'), ('should_halt', True), ('status', 'unknown'),
    ('reason', 'cookie=PRIVATE'), ('reason', 'x'*102), ('live_enabled', True),
    ('integrated', True), ('no_results', True), ('no_results', None),
    ('http_status', True), ('http_status', 302), ('http_status', 600),
    ('http_status', '200'), ('challenge', 'false'), ('login', True),
    ('posts', []), ('final_url', None),
])
def test_contradictory_metadata_rejected(key, bad):
    raw = result(); raw[key] = bad
    with pytest.raises(MetadataError): static_metadata(raw)


@pytest.mark.parametrize('body', [b'<html><body></body></html>',
    b'<html><body><div class="card-no-result">none</div></body></html>', b''])
def test_unknown_or_no_results_never_authorizes_second_query(body):
    safe = pilot.safe_result(result(body))
    assert safe['should_halt'] is True and safe['no_results'] is None
    assert pilot.interpret(receipt(safe), PLAN)['status'] == 'needs_review'
    assert pilot.interpret(receipt(safe), PLAN)['eligible_count'] == 0


@pytest.mark.parametrize('status', [301,302,303,307,308,401,403,418,429,500])
def test_platform_status_survives_valid_or_invalid_metadata(status):
    raw = result(b''); raw['http_status'] = status
    safe = pilot.safe_result(raw)
    assert pilot.interpret(receipt(safe), PLAN)['status'] == 'platform_stopped'
    del raw['response_body_sha256']
    with pytest.raises(pilot.SafetyError, match='platform_http_'):
        pilot.safe_result(raw)


@pytest.mark.parametrize('key', ['login', 'challenge'])
def test_platform_flags_halt_even_when_metadata_corrupt(key):
    raw = result(b''); raw[key] = True
    assert pilot.interpret(receipt(pilot.safe_result(raw)), PLAN)['status'] == 'platform_stopped'
    del raw['source']
    with pytest.raises(pilot.SafetyError, match='platform_verification_or_login_required'):
        pilot.safe_result(raw)


def test_replay_rejects_corrupt_static_group_without_accepting_posts():
    raw = result(); raw['response_body_sha256'] = 'bad'
    assert pilot.interpret(receipt(raw), PLAN)['status'] == 'needs_review'


def test_legacy_unlabelled_receipts_keep_original_shape():
    raw = result()
    for key in FIELDS: raw.pop(key)
    assert static_metadata(raw) == {}
    assert pilot.safe_result(raw) == raw
    assert pilot.interpret(receipt(raw), PLAN)['status'] == 'first_page_observed'


def test_scope_mismatch_still_platform_stop():
    raw = result(); raw['final_url'] = 'https://s.weibo.com/login'
    assert pilot.interpret(receipt(pilot.safe_result(raw)), PLAN)['status'] == 'platform_stopped'
