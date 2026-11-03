"""Offline month continuation and publication-date diagnostics; no platform calls."""
from copy import deepcopy
import pytest
from test_window_sampling import isolated, card, START, END
from backend import window_sampling as windows


def test_date_evidence_both_window_sides_and_in_window(isolated):
    state = windows.create(START, END, 30)
    cards = [card(1, '2026-07-20T03:00:00+00:00'), card(2, '2026-10-25T00:00:00+00:00'), card(3)]
    windows.begin_page(state, 0)
    selected, observed, signature, ids, outcome = windows.inspect_page(state, 0, {'cards': cards}, cards)
    windows.finish_page(state, 0, observed, signature, ids, outcome)
    assert [c['mblog']['id'] for c in selected] == ['3']
    query = windows.report(windows.load(state['id']))['queries'][0]
    assert query['earliest_seen_at'] == '2026-07-20T03:00:00+00:00'
    assert query['latest_seen_at'] == '2026-10-25T00:00:00+00:00'
    assert query['before_window'] == query['after_window'] == 1
    assert query['dated_candidates_recorded'] == 3
    assert query['candidate_ids_without_date_diagnostics'] == 0
    assert [e['relation'] for e in query['date_examples']] == ['before_window', 'after_window', 'in_window']
    assert query['pages_scanned'] == 1 and outcome == 'in_progress'
    assert windows.report(state)['window_complete'] is False


def test_legacy_exclusions_do_not_gain_fabricated_dates(isolated):
    state = windows.create(START, END, 30)
    state['queries'][0].update(seen_ids=['5357917164537245'], outside_window=1, pages_scanned=1)
    result = windows.report(state)['queries'][0]
    assert result['earliest_seen_at'] is result['latest_seen_at'] is None
    assert result['before_window'] is result['after_window'] is None
    assert result['date_examples'] == []
    assert result['candidate_ids_without_date_diagnostics'] == 1


def failed_state():
    state = windows.create(START, END, 30)
    state['jobs'] = ['a'*32]
    state['status'] = 'risk_stopped'
    state['cursor'] = 15
    state['inflight'] = {'index': 15, 'page': 1}
    state['queries'][15]['status'] = 'request_unconfirmed'
    windows.save(state)
    return state


def test_review_only_authorizes_one_pending_page_preserves_counts(isolated):
    state = failed_state()
    original = deepcopy(state['queries'])
    reviewed = windows.review_transport(state['id'], 'a'*32, 'httpx.RemoteProtocolError')
    assert reviewed['status'] == 'ready' and reviewed['cursor'] == 15 and reviewed['inflight'] is None
    assert reviewed['queries'][15]['status'] == 'pending'
    for old, new in zip(original, reviewed['queries']):
        assert {k: v for k, v in old.items() if k != 'status'} == {k: v for k, v in new.items() if k != 'status'}
    review = reviewed['transport_reviews'][0]
    assert review['campaign_id'] == state['id'] and review['job_id'] == 'a'*32
    assert review['prior_request_outcome'] == 'unconfirmed_no_response'
    reviewed.update(status='transport_interrupted', inflight={'index': 15, 'page': 1})
    reviewed['jobs'].append('b'*32)
    windows.save(reviewed)
    with pytest.raises(ValueError, match='已有一次'):
        windows.review_transport(state['id'], 'b'*32, 'httpx.RemoteProtocolError')


@pytest.mark.parametrize('error', ['httpx.HTTPStatusError', 'RuntimeError', 'Captcha', ''])
def test_review_rejects_non_transport_error_classes(isolated, error):
    state = failed_state()
    with pytest.raises(ValueError, match='传输错误'):
        windows.review_transport(state['id'], 'a'*32, error)
    assert windows.load(state['id'])['inflight'] == {'index': 15, 'page': 1}


def test_review_rejects_wrong_job(isolated):
    state = failed_state()
    with pytest.raises(ValueError, match='最新'):
        windows.review_transport(state['id'], 'b'*32, 'httpx.RemoteProtocolError')
