"""Bounded detail materialization and shared snapshot; synthetic SQLite only."""
import json
import sqlite3

import pytest

from backend import store
from test_detail_snapshot import isolated_detail, legacy_detail
from test_semantic_review import bundle
from test_store_materialization import assert_lock_free_from_other_thread


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_examples_and_parents_share_statistics_snapshot(isolated_detail, monkeypatch, mode):
    expected = legacy_detail('m001', mode)
    original = store.connect
    reader = original()
    inserted = False

    class ConcurrentRead:
        def __enter__(self):
            reader.__enter__()
            return self

        def __exit__(self, *args):
            return reader.__exit__(*args)

        def execute(self, sql, args=()):
            nonlocal inserted
            # Commit changes AFTER stats/hits but BEFORE either body query.
            if sql.startswith('SELECT * FROM records') and not inserted:
                with sqlite3.connect(store.DB_PATH) as writer:
                    writer.execute('UPDATE records SET text=?,likes=? WHERE id=?',
                                   ('new child', 9000, mode + '-child'))
                    writer.execute('UPDATE records SET text=? WHERE id=?',
                                   ('new saved parent', mode + '-parent-post'))
                    writer.execute('INSERT INTO hits VALUES (?,?,?,?,?)',
                                   (mode + '-child', 'm001', 'new', 20, 23))
                inserted = True
            return reader.execute(sql, args)

    monkeypatch.setattr(store, 'connect', lambda: ConcurrentRead())
    try:
        actual = store.detail('m001', mode)
        assert inserted
        assert json.dumps(actual) == json.dumps(expected)
    finally:
        reader.close()
    monkeypatch.setattr(store, 'connect', original)
    following = store.detail('m001', mode)
    assert following['meme']['stats']['mentions'] == expected['meme']['stats']['mentions'] + 1
    assert following['meme']['stats']['interactions'] > expected['meme']['stats']['interactions']
    child = next(row for row in following['examples'] if row['text'] == 'new child')
    assert child['context'].startswith('new saved parent\n')


def test_only_selected_bodies_and_required_parents_are_materialized(isolated_detail, monkeypatch):
    original = store.connect
    materialized = []

    class ObservedRead:
        def __init__(self):
            self.con = original()

        def __enter__(self):
            self.con.__enter__()
            return self

        def __exit__(self, *args):
            try:
                return self.con.__exit__(*args)
            finally:
                self.con.close()

        def execute(self, sql, args=()):
            cursor = self.con.execute(sql, args)
            if sql.startswith('SELECT *') or sql.startswith('SELECT id,platform,kind,source_id,text'):
                rows = list(cursor)
                materialized.append((sql, rows))
                return rows
            return cursor

    monkeypatch.setattr(store, 'connect', ObservedRead)
    result = store.detail('m001', 'real')
    assert [len(rows) for _, rows in materialized] == [12, 2]
    assert {row['id'] for row in materialized[1][1]} == {'real-parent-post', 'real-parent-comment'}
    assert result['meme']['stats']['matched_records'] == 14  # Not limited with examples.


@pytest.mark.parametrize('query_prefix', ['SELECT * FROM records', 'SELECT id,platform,kind,source_id,text'])
def test_detail_releases_lock_when_selective_read_fails(isolated_detail, monkeypatch, query_prefix):
    original = store.connect
    reader = original()

    class FailingRead:
        def __enter__(self):
            reader.__enter__()
            return self

        def __exit__(self, *args):
            return reader.__exit__(*args)

        def execute(self, sql, args=()):
            if sql.startswith(query_prefix):
                raise RuntimeError('synthetic selective read failure')
            return reader.execute(sql, args)

    monkeypatch.setattr(store, 'connect', lambda: FailingRead())
    try:
        with pytest.raises(RuntimeError, match='synthetic selective read failure'):
            store.detail('m001', 'real')
        assert_lock_free_from_other_thread()
    finally:
        reader.close()


def test_detail_releases_lock_before_statistics_and_review(isolated_detail, monkeypatch):
    stats, review = store.compute_stats, store._semantic_detail

    def checked_stats(*args):
        assert_lock_free_from_other_thread()
        return stats(*args)

    def checked_review(*args, **kwargs):
        assert_lock_free_from_other_thread()
        return review(*args, **kwargs)

    monkeypatch.setattr(store, 'compute_stats', checked_stats)
    monkeypatch.setattr(store, '_semantic_detail', checked_review)
    assert store.detail('m001', 'real')['review_meta']['status'] == 'ready'
