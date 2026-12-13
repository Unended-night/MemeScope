"""Versioned detail projections: TEMP synthetic SQLite, no server lifecycle."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import sqlite3
import threading

import pytest

from backend import store
from test_detail_snapshot import isolated_detail, legacy_detail
from test_semantic_review import bundle


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_different_words_share_statistics_and_do_not_cache_raw_datasets(isolated_detail, monkeypatch, mode):
    original, reads, queries = store._read_dataset, [], []
    connect = store.connect

    def observed(con, requested, statistics_only):
        reads.append((requested, statistics_only))
        return original(con, requested, statistics_only)

    def traced():
        con = connect()
        con.set_trace_callback(queries.append)
        return con

    monkeypatch.setattr(store, '_read_dataset', observed)
    monkeypatch.setattr(store, 'connect', traced)
    first = store.detail('m001', mode)
    second = store.detail('m002', mode)
    duplicate = store.detail('m003', mode)
    assert reads == [(mode, True)]
    assert first['examples'] == duplicate['examples']
    assert second['meme']['stats']['matched_records'] == 16
    assert sum(sql.startswith('SELECT h.') for sql in queries) == 1
    projection = next(iter(store._DETAIL_STATISTICS_CACHE._entries.values()))
    assert set(projection) == {'stats', 'example_ids'}
    assert len(projection['stats']) == 150
    assert all(len(ids) <= 12 for ids in projection['example_ids'].values())
    assert 'text' not in projection and 'records' not in projection and 'hits' not in projection
    assert all(isinstance(rid, str) for ids in projection['example_ids'].values() for rid in ids)


def test_catalog_list_prewarms_detail_without_another_dataset_read(isolated_detail, monkeypatch):
    original, calls = store._read_dataset, []

    def observed(con, mode, statistics_only):
        calls.append((mode, statistics_only))
        return original(con, mode, statistics_only)

    monkeypatch.setattr(store, '_read_dataset', observed)
    items, overview = store.catalog_with_overview('real')
    result = store.detail('m001', 'real')
    assert calls == [('real', True)]
    assert result['meme'] == next(item for item in items if item['id'] == 'm001')
    assert overview['total_mentions'] > 0
    assert len(result['examples']) == 12


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_card_click_reads_only_selected_group(isolated_detail, monkeypatch, tmp_path, mode):
    monkeypatch.setattr(store, 'ROOT', tmp_path)
    expected = {mid: legacy_detail(mid, mode) for mid in ('m001', 'm002', 'm003', 'm150')}
    store.catalog_cards(mode)
    monkeypatch.setattr(store, '_read_dataset', lambda *_: pytest.fail('unexpected full dataset read'))
    for mid, original in expected.items():
        assert store.detail(mid, mode) == original
    with sqlite3.connect(store.DB_PATH) as writer:
        writer.execute("UPDATE records SET likes=999 WHERE id=?", (mode + '-child',))
    store.catalog_cards(mode)
    assert store.detail('m001', mode)['meme']['stats']['interactions'] > expected['m001']['meme']['stats']['interactions']


def test_cache_results_are_private_and_modes_are_separate(isolated_detail, monkeypatch):
    original, modes = store._read_dataset, []

    def observed(con, mode, statistics_only):
        modes.append(mode)
        return original(con, mode, statistics_only)

    monkeypatch.setattr(store, '_read_dataset', observed)
    expected = deepcopy(store.detail('m001', 'real'))
    changed = store.detail('m001', 'real')
    changed['meme']['stats']['series'].clear()
    changed['meme']['aliases'].clear()
    changed['examples'][0]['text'] = 'mutated caller output'
    assert store.detail('m001', 'real') == expected
    demo = store.detail('m001', 'demo')
    assert demo['meme']['stats']['data_mode'] == 'demo'
    assert all(row['data_mode'] == 'demo' for row in demo['examples'])
    assert modes == ['real', 'demo']


def test_committed_wal_changes_refresh_stats_and_examples(isolated_detail, monkeypatch):
    original, calls = store._read_dataset, []

    def observed(con, mode, statistics_only):
        calls.append(1)
        return original(con, mode, statistics_only)

    monkeypatch.setattr(store, '_read_dataset', observed)
    first = store.detail('m001', 'real')
    writer = sqlite3.connect(store.DB_PATH)
    try:
        writer.execute('PRAGMA wal_autocheckpoint=0')
        writer.execute("UPDATE records SET text='new child',likes=888 WHERE id='real-child'")
        writer.execute("INSERT INTO hits VALUES ('real-child','m001','new',30,33)")
        writer.commit()
        second = store.detail('m001', 'real')
        assert len(calls) == 2
        assert second['meme']['stats']['mentions'] == first['meme']['stats']['mentions'] + 1
        assert second['meme']['stats']['interactions'] > first['meme']['stats']['interactions']
        assert any(row['text'] == 'new child' for row in second['examples'])
        assert store.detail('m002', 'real')['meme']['stats']['matched_records'] == 16
        assert len(calls) == 2
    finally:
        writer.close()


def test_warm_cache_and_body_reads_share_one_snapshot(isolated_detail, monkeypatch):
    expected = store.detail('m001', 'real')
    connect = store.connect
    reader = connect()
    inserted = False

    class ConcurrentRead:
        def __enter__(self):
            reader.__enter__()
            return self

        def __exit__(self, *args):
            return reader.__exit__(*args)

        def execute(self, sql, args=()):
            nonlocal inserted
            if sql.startswith('SELECT * FROM records') and not inserted:
                with sqlite3.connect(store.DB_PATH) as writer:
                    writer.execute("UPDATE records SET text='new body',likes=999 WHERE id='real-child'")
                    writer.execute("UPDATE records SET text='new parent' WHERE id='real-parent-post'")
                    writer.execute("INSERT INTO hits VALUES ('real-child','m001','new',30,33)")
                inserted = True
            return reader.execute(sql, args)

    monkeypatch.setattr(store, 'connect', lambda: ConcurrentRead())
    try:
        assert store.detail('m001', 'real') == expected
        assert inserted
    finally:
        reader.close()
    monkeypatch.setattr(store, 'connect', connect)
    next_read = store.detail('m001', 'real')
    assert next_read['meme']['stats']['mentions'] == expected['meme']['stats']['mentions'] + 1
    assert any(row['text'] == 'new body' and row['context'].startswith('new parent\n')
               for row in next_read['examples'])


def test_change_across_snapshot_anchor_is_coherent_and_not_cached(isolated_detail, monkeypatch):
    expected = legacy_detail('m001', 'real')
    connect = store.connect
    reader = connect()
    written = False

    class AnchorChange:
        def __enter__(self):
            reader.__enter__()
            return self

        def __exit__(self, *args):
            return reader.__exit__(*args)

        def execute(self, sql, args=()):
            nonlocal written
            cursor = reader.execute(sql, args)
            if sql == 'SELECT id FROM records LIMIT 1' and not written:
                with sqlite3.connect(store.DB_PATH) as writer:
                    writer.execute("UPDATE records SET text='new body',likes=999 WHERE id='real-child'")
                    writer.execute("INSERT INTO hits VALUES ('real-child','m001','new',30,33)")
                written = True
            return cursor

    monkeypatch.setattr(store, 'connect', lambda: AnchorChange())
    try:
        assert json.dumps(store.detail('m001', 'real')) == json.dumps(expected)
        assert written
        assert not store._DETAIL_STATISTICS_CACHE._entries
    finally:
        reader.close()
    monkeypatch.setattr(store, 'connect', connect)
    after = store.detail('m001', 'real')
    assert after['meme']['stats']['mentions'] == expected['meme']['stats']['mentions'] + 1


def test_concurrent_different_words_coalesce_a_projection_miss(isolated_detail, monkeypatch):
    original, entered, release = store._read_dataset, threading.Event(), threading.Event()
    calls = []

    def observed(con, mode, statistics_only):
        calls.append(1)
        entered.set()
        assert release.wait(10)
        return original(con, mode, statistics_only)

    monkeypatch.setattr(store, '_read_dataset', observed)
    with ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(store.detail, 'm001', 'real')
        assert entered.wait(10)
        others = [pool.submit(store.detail, mid, 'real') for mid in ['m002', 'm003']]
        release.set()
        results = [first.result(timeout=15), *(future.result(timeout=15) for future in others)]
    assert len(calls) == 1
    assert [r['meme']['stats']['matched_records'] for r in results] == [14, 16, 14]


def test_covering_read_preserves_legacy_insertion_and_hit_order(isolated_detail):
    with store.connect() as con:
        records, hits = store._read_dataset(con, 'real', True)
        expected_records = list(con.execute("SELECT id FROM records WHERE data_mode='real' ORDER BY rowid"))
        expected_hits = [dict(r) for r in con.execute("SELECT h.* FROM hits h JOIN records r ON r.id=h.record_id WHERE r.data_mode='real' ORDER BY r.rowid,h.meme_id,h.start,h.end")]
        plans = [tuple(r) for r in con.execute('EXPLAIN QUERY PLAN SELECT ' + store.STATISTICS_COLUMNS + ",rowid FROM records WHERE data_mode='real'")]
    assert list(records) == [row['id'] for row in expected_records]
    assert hits == expected_hits
    assert all('_rowid' not in row for row in [*records.values(), *hits])
    assert any('COVERING INDEX record_statistics' in str(row) for row in plans)
