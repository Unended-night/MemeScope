"""Synthetic saved-body traceability regressions; no DB or network."""
import copy
from datetime import datetime
import hashlib
import json

import pytest

from scripts.audit_weibo_year_traceability import trace

CUTOFF = datetime.fromisoformat('2026-10-26T01:00:00+08:00')


def post(text='正文', source_id='1001', current=True, day='2026-06-05'):
    return {'source_id': source_id, 'text': text, 'published_date_shanghai': day, 'current_campaign': current}


def payload(text='正文'):
    return {'url': 'https://s.weibo.com/weibo?q=test&timescope=custom:2026-06-01-0:2026-07-01-0',
            'observed_at': '2026-10-26T00:30:00+08:00',
            'result': {'http_status': 200, 'challenge': False, 'login': False, 'no_results': False,
                       'posts': [{'id': '1001', 'text': text, 'date_title': '2026-06-05 12:00', 'date_text': ''}]}}


def receipt(value, name='fixture.json'):
    return name, json.dumps(value, ensure_ascii=False).encode('utf-8')


def test_exact_body_hashes_cohort_boundary_and_input_nonmutation():
    records = [post('正文\u2028仍是同一帖'), post(source_id='1002', current=False)]
    saved = payload(records[0]['text'])
    before = copy.deepcopy((records, saved))
    name, blob = receipt(saved)
    result = trace(records, [(name, blob)], CUTOFF)
    assert result['campaign_posts'] == result['traced_source_and_day'] == 1
    assert result['other_real_posts_not_audited'] == 1
    assert result['body_status_counts'] == {'exact_body': 1}
    assert result['evidence'][0]['receipt_sha256'] == hashlib.sha256(blob).hexdigest()
    assert (records, saved) == before


@pytest.mark.parametrize('saved,raw,kind', [
    ('完整正文', '完整', 'stored_extends_receipt'), ('完整', '完整正文', 'receipt_extends_stored'),
    ('甲正文', '乙正文', 'different_body'), ('字 面', '字面', 'different_body'),
    ('正文', '', 'different_body'),
])
def test_body_relations_are_not_cleaned_or_called_exact(saved, raw, kind):
    result = trace([post(saved)], [receipt(payload(raw))], CUTOFF)
    assert result['body_status_counts'] == {kind: 1}


def test_exact_receipt_is_preferred_over_different_version():
    result = trace([post()], [receipt(payload('不同'), 'old.json'), receipt(payload(), 'exact.json')], CUTOFF)
    assert result['evidence'][0]['receipt'] == 'exact.json'


@pytest.mark.parametrize('gate', ['login', 'challenge', 'http_status', 'no_results'])
def test_gates_and_recommendations_cannot_prove_posts(gate):
    saved = payload()
    saved['result'][gate] = 403 if gate == 'http_status' else True
    result = trace([post()], [receipt(saved)], CUTOFF)
    assert result['untraced_source_ids'] == ['1001']
    if gate == 'no_results':
        assert result['ignored_recommendation_cards'] == 1 and result['issues'] == []
    else:
        assert len(result['issues']) == 1


@pytest.mark.parametrize('url', ['http://s.weibo.com/weibo?q=x&timescope=custom:x',
    'https://evil.example/weibo?q=x&timescope=custom:x',
    'https://s.weibo.com/other?q=x&timescope=custom:x',
    'https://u:p@s.weibo.com/weibo?q=x&timescope=custom:x',
    'https://s.weibo.com/weibo?q=x'])
def test_invalid_request_provenance_rejected(url):
    saved = payload(); saved['url'] = url
    result = trace([post()], [receipt(saved)], CUTOFF)
    assert result['untraced_source_ids'] == ['1001'] and len(result['issues']) == 1


def test_observation_after_snapshot_not_used():
    saved = payload(); saved['observed_at'] = '2026-10-26T01:01:00+08:00'
    result = trace([post()], [receipt(saved)], CUTOFF)
    assert result['receipts_after_snapshot_skipped'] == 1
    assert result['untraced_source_ids'] == ['1001']


def test_naive_observation_rejected_and_receipt_is_atomic():
    saved = payload(); saved['observed_at'] = '2026-10-26T00:30:00'
    assert trace([post()], [receipt(saved)], CUTOFF)['issues']
    saved = payload(); saved['result']['posts'].append({'id': '1002'})
    result = trace([post()], [receipt(saved)], CUTOFF)
    assert result['untraced_source_ids'] == ['1001'] and result['issues']


def test_request_year_does_not_supply_publication_year():
    saved = payload(); saved['result']['posts'][0]['date_title'] = ''
    saved['result']['posts'][0]['date_text'] = '06月05日 12:00'
    saved['url'] = saved['url'].replace('2026-06-01', '2025-06-01').replace('2026-07-01', '2025-07-01')
    result = trace([post(day='2025-06-05')], [receipt(saved)], CUTOFF)
    assert result['untraced_source_ids'] == ['1001']
    assert result['date_disagreements'][0]['observed_date'] == '2026-06-05'


def test_duplicate_snapshot_ids_and_naive_cutoff_refused():
    with pytest.raises(ValueError, match='not unique'):
        trace([post(), post()], [], CUTOFF)
    with pytest.raises(ValueError, match='offset'):
        trace([post()], [], CUTOFF.replace(tzinfo=None))
