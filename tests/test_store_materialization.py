"""Synthetic regression coverage for shared read materialization/projection."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import sqlite3
import threading

import pytest

from backend import annual, store


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'materialization.sqlite3')
    monkeypatch.setattr(annual, 'STATE_PATH', tmp_path / 'missing-state.json')
    catalog = [
        {'id': 'first', 'name': 'shared', 'aliases': ['shared'], 'category': 'A'},
        {'id': 'duplicate', 'name': 'shared', 'aliases': ['shared'], 'category': 'A'},
        {'id': 'beta', 'name': 'beta', 'aliases': ['beta'], 'category': 'B'},
        {'id': 'gamma', 'name': 'gamma', 'aliases': ['gamma'], 'category': 'B'},
    ]
    monkeypatch.setattr(store, 'load_catalog', lambda: deepcopy(catalog))
    store.init_db()
    with store.connect() as con:
        for mode in ('real', 'demo'):
            for suffix, platform, kind, published in [
                ('one', 'wb', 'post', '2026-01-02'),
                ('two', 'bili', 'post', '2026-01-01'),
                ('three', 'wb', 'comment', None),
                ('unmatched', 'unknown', 'post', None),
            ]:
                rid = mode + '-' + suffix
                con.execute('''INSERT INTO records
                    (id,platform,kind,source_id,text,context,url,published_at,collected_at,
                     likes,comments,shares,views,data_mode,query,batch,metadata)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (rid, platform, kind, rid, 'shared beta gamma', 'context',
                     'https://example.com/' + rid, published, '2026-10-26',
                     2, 3, 4, 99, mode, 'query', 'batch', '{}'))
            # Shared definitions and duplicate spans, tied counts, and NULL dates.
            for suffix, mid, term, start, end in [
                ('one', 'first', 'shared', 0, 6),
                ('one', 'duplicate', 'shared', 0, 6),
                ('two', 'beta', 'beta', 7, 11),
                ('three', 'gamma', 'gamma', 12, 17),
            ]:
                con.execute('INSERT INTO hits VALUES (?,?,?,?,?)',
                            (mode + '-' + suffix, mid, term, start, end))
    return catalog


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_projection_preserves_complete_outputs_order_and_full_default(isolated_store, monkeypatch, mode):
    full_records, full_hits = store.dataset(mode)
    small_records, small_hits = store.dataset(mode, statistics_only=True)
    assert list(full_records) == list(small_records)
    assert small_hits == full_hits  # Keep h.*, including term and ordering.
    fields = ['id', 'platform', 'kind', 'published_at', 'likes', 'comments', 'shares']
    assert small_records == {rid: {key: row[key] for key in fields}
                             for rid, row in full_records.items()}
    assert all(list(row) == fields for row in small_records.values())
    assert all({'text', 'context', 'url', 'metadata', 'views'} <= row.keys()
               for row in full_records.values())
    with pytest.raises(TypeError):
        store.dataset(mode, True)

    actual_dataset = store.dataset
    # Frozen legacy full records with the same original aggregate functions.
    monkeypatch.setattr(store, 'dataset', lambda requested, **kwargs: (full_records, full_hits))
    expected_catalog = store.catalog_with_stats(mode)
    expected_overview = store.overview(mode)
    calls = []

    def observed_dataset(requested='real', *, statistics_only=False):
        calls.append((requested, statistics_only))
        return actual_dataset(requested, statistics_only=statistics_only)

    monkeypatch.setattr(store, 'dataset', observed_dataset)
    actual_catalog = store.catalog_with_stats(mode)
    actual_overview = store.overview(mode)
    assert calls == [(mode, True), (mode, True)]
    # JSON byte equality also exercises list order, tied top entries, and key order.
    assert json.dumps(actual_catalog) == json.dumps(expected_catalog)
    assert json.dumps(actual_overview) == json.dumps(expected_overview)
    assert actual_catalog[0]['stats'] == actual_catalog[1]['stats']
    assert actual_overview['total_mentions'] == 3
    assert [row['id'] for row in actual_overview['top']] == ['duplicate', 'first', 'beta', 'gamma']


@pytest.mark.parametrize('statistics_only', [False, True])
@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_both_projections_hold_one_snapshot(isolated_store, monkeypatch, statistics_only, mode):
    reader = store.connect()
    inserted = False

    class ConcurrentRead:
        def __enter__(self):
            reader.__enter__()
            return self

        def __exit__(self, *args):
            return reader.__exit__(*args)

        def execute(self, sql, args=()):
            nonlocal inserted
            if sql.startswith('SELECT h.') and not inserted:
                with sqlite3.connect(store.DB_PATH) as writer:
                    writer.execute('''INSERT INTO records
                        (id,platform,kind,source_id,text,collected_at,data_mode)
                        VALUES ('new','wb','post','new','shared','2026-10-26',?)''', (mode,))
                    writer.execute("INSERT INTO hits VALUES('new','first','shared',0,6)")
                inserted = True
            return reader.execute(sql, args)

    monkeypatch.setattr(store, 'connect', lambda: ConcurrentRead())
    try:
        records, hits = store.dataset(mode, statistics_only=statistics_only)
        assert inserted
        assert 'new' not in records
        assert len(records) == len(hits) == 4
        assert all(hit['record_id'] in records for hit in hits)
    finally:
        reader.close()
    with sqlite3.connect(store.DB_PATH) as check:
        assert check.execute("SELECT count(*) FROM hits WHERE record_id='new'").fetchone()[0] == 1


def test_dataset_and_annual_exclude_each_other(isolated_store, monkeypatch):
    entered_dataset = threading.Event()
    release_dataset = threading.Event()
    second_attempt = threading.Event()
    entered_annual_connection = threading.Event()
    original_store_connect = store.connect
    original_sqlite_connect = sqlite3.connect

    class ObservedLock:
        def __init__(self):
            self.lock = threading.RLock()
            self.attempts = 0

        def __enter__(self):
            self.attempts += 1
            if self.attempts == 2:
                second_attempt.set()
            self.lock.acquire()
            return self

        def __exit__(self, *args):
            self.lock.release()

    def gated_store_connect():
        entered_dataset.set()
        assert release_dataset.wait(5)
        return original_store_connect()

    def observed_sqlite_connect(*args, **kwargs):
        if kwargs.get('uri'):
            assert '?mode=ro' in args[0]
            entered_annual_connection.set()
        return original_sqlite_connect(*args, **kwargs)

    monkeypatch.setattr(store, 'READ_MATERIALIZATION_LOCK', ObservedLock())
    monkeypatch.setattr(store, 'connect', gated_store_connect)
    monkeypatch.setattr(sqlite3, 'connect', observed_sqlite_connect)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(store.dataset)
        try:
            assert entered_dataset.wait(5)
            second = pool.submit(annual._rows)
            assert second_attempt.wait(5)
            assert not entered_annual_connection.is_set()
        finally:
            release_dataset.set()
        assert first.result()[0]
        assert second.result()
    assert entered_annual_connection.is_set()


def assert_lock_free_from_other_thread():
    def probe():
        acquired = store.READ_MATERIALIZATION_LOCK.acquire(timeout=1)
        if acquired:
            store.READ_MATERIALIZATION_LOCK.release()
        return acquired
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(probe).result()


@pytest.mark.parametrize('loader', ['dataset', 'annual'])
def test_lock_released_after_query_exception(isolated_store, monkeypatch, loader):
    class FailingConnection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, args=()):
            if sql == 'BEGIN':
                return []
            raise RuntimeError('synthetic query failure')

    if loader == 'dataset':
        monkeypatch.setattr(store, 'connect', lambda: FailingConnection())
        operation = store.dataset
    else:
        monkeypatch.setattr(sqlite3, 'connect', lambda *a, **kw: FailingConnection())
        operation = annual._rows
    with pytest.raises(RuntimeError, match='synthetic query failure'):
        operation()
    assert_lock_free_from_other_thread()


def test_lock_is_reentrant_and_released_before_aggregation(isolated_store, monkeypatch):
    with store.READ_MATERIALIZATION_LOCK:
        assert store.dataset()[0]
        assert annual._rows()
    original_stats = store.compute_stats

    def observed_stats(*args):
        assert_lock_free_from_other_thread()
        return original_stats(*args)

    monkeypatch.setattr(store, 'compute_stats', observed_stats)
    store.catalog_with_stats()
    original_counter = store.Counter

    def observed_counter(*args, **kwargs):
        assert_lock_free_from_other_thread()
        return original_counter(*args, **kwargs)

    monkeypatch.setattr(store, 'Counter', observed_counter)
    store.overview('real')
    original_day, original_spans = annual.published_day, annual._spans

    def observed_day(row):
        assert_lock_free_from_other_thread()
        return original_day(row)

    def observed_spans(*args):
        assert_lock_free_from_other_thread()
        return original_spans(*args)

    monkeypatch.setattr(annual, 'published_day', observed_day)
    monkeypatch.setattr(annual, '_spans', observed_spans)
    assert annual.monthly_examples('first', '2026-01')['matched_posts'] == 1
