"""Offline date example representation; synthetic posts, never live evidence."""
from test_window_sampling import isolated, card, START, END
from backend import window_sampling as windows


def examine(state, cards):
    windows.begin_page(state, 0)
    selected, observed, signature, ids, outcome = windows.inspect_page(state, 0, {'cards': cards}, cards)
    windows.finish_page(state, 0, observed, signature, ids, outcome)
    return state['queries'][0]


def test_full_outside_examples_reserve_slots_for_new_relations(isolated):
    state = windows.create(START, END, 1)
    q = examine(state, [card(i, '2026-10-25T00:00:00+00:00') for i in range(1, 5)])
    assert len(q['date_examples']) == 4
    q = examine(state, [card(5), card(6, '2026-07-20T03:00:00+00:00')])
    assert len(q['date_examples']) == 4
    assert {e['relation'] for e in q['date_examples']} == {'after_window', 'in_window', 'before_window'}
    assert {e['source_id'] for e in q['date_examples']} == {'1', '2', '5', '6'}
    assert q['dated_candidates_recorded'] == 6
    assert set(q['observations']) == {'5'}
    assert q['pages_scanned'] == 2 and q['next_page'] == 3
    assert windows.report(state)['window_complete'] is False


def test_existing_relation_preserves_first_source_evidence(isolated):
    state = windows.create(START, END, 1)
    q = examine(state, [card(i) for i in range(1, 5)])
    originals = [dict(e) for e in q['date_examples']]
    q = examine(state, [card(5)])
    assert q['date_examples'] == originals
    assert q['dated_candidates_recorded'] == 5
    assert set(q['observations']) == {'1', '2', '3', '4', '5'}


def test_unknown_date_never_evicts_trusted_evidence(isolated):
    state = windows.create(START, END, 1)
    q = examine(state, [card(i) for i in range(1, 5)])
    originals = [dict(e) for e in q['date_examples']]
    unknown = card(5)
    unknown['mblog']['created_at'] = 'today'
    q = examine(state, [unknown])
    assert q['date_examples'] == originals
    assert q['dated_candidates_recorded'] == 4
    assert q['unknown_dates'] == 1
    assert '5' not in q['observations']
