"""Position counts and Shanghai dates across catalog and detail read paths."""
import json

import pytest

from backend import store


@pytest.fixture
def catalog_db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'ROOT', tmp_path)
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'statistics.sqlite3')
    monkeypatch.setattr(store, 'CATALOG_PATH', tmp_path / 'catalog.json')
    catalog = [
        {'id': 'm001', 'name': '甲乙', 'aliases': ['甲乙', 'A']},
        {'id': 'm002', 'name': '甲', 'aliases': ['甲', 'a']},
        {'id': 'm003', 'name': '丙', 'aliases': ['丙']},
        {'id': 'm004', 'name': '丙', 'aliases': ['丁']},
    ]
    for item in catalog:
        item.update(category='测试', original_meaning='', current_meaning='')
    store.CATALOG_PATH.write_text(json.dumps(catalog), encoding='utf-8')
    store.init_db()
    with store.connect() as con:
        con.executemany('''INSERT INTO records
            (id,platform,kind,source_id,text,collected_at,published_at,data_mode)
            VALUES (?,'wb','post','test','甲乙甲丙丁','2026-02-02',?,'demo')''', [
                ('z', '2025-12-31T16:00:00Z'), ('y', '2025-12-31T15:59:59+00:00'),
                ('x', '2026-01-01T00:30:00+09:00'), ('w', '2026-01-01T23:30:00'),
                ('v', '2026-01-02'), ('u', None), ('t', 'invalid')])
        con.executemany('INSERT INTO hits VALUES (?,?,?,?,?)', [
            ('z', 'm001', '甲乙', 0, 2), ('z', 'm002', '甲乙', 0, 2),
            ('z', 'm002', '甲', 0, 1), ('z', 'm002', '甲', 2, 3),
            ('y', 'm001', '甲乙', 0, 2), ('x', 'm002', '甲', 2, 3),
            ('w', 'm003', '丙', 3, 4), ('v', 'm004', '丁', 4, 5),
            ('u', 'm001', '甲乙', 0, 2), ('t', 'm002', '甲', 2, 3)])


def test_shanghai_series_counts_distinct_positions_and_omits_unknown_dates(catalog_db):
    cards, compact = store.catalog_cards('demo')
    detail = store.detail('m002', 'demo')['meme']['stats']
    items, full = store.catalog_with_overview('demo')
    assert compact == full == store.overview('demo')
    assert compact['total_mentions'] == 9
    assert compact['series'] == [{'date': '2025-12-31', 'count': 2},
                                 {'date': '2026-01-01', 'count': 4},
                                 {'date': '2026-01-02', 'count': 1}]
    assert detail == items[1]['stats'] == items[0]['stats']
    assert detail['mentions'] == cards[1]['stats']['mentions'] == 7
    assert detail['series'] == [{'date': '2025-12-31', 'count': 2},
                                {'date': '2026-01-01', 'count': 3}]
    assert (detail['coverage_start'], detail['coverage_end']) == ('2025-12-31', '2026-01-01')


def test_ranking_uses_card_counts_once_per_alias_group_or_name(catalog_db):
    cards, compact = store.catalog_cards('demo')
    assert compact['top'] == [{'id': 'm001', 'name': '甲乙', 'count': 7},
                              {'id': 'm003', 'name': '丙', 'count': 1}]
    assert [item['stats']['mentions'] for item in cards] == [7, 7, 1, 1]
    assert store.overview('demo')['top'] == compact['top']


def test_representative_is_stable_when_only_secondary_alias_has_hits(catalog_db):
    with store.connect() as con:
        con.execute("DELETE FROM hits WHERE meme_id != 'm002'")
    cards, compact = store.catalog_cards('demo')
    assert [item['stats']['mentions'] for item in cards] == [5, 5, 0, 0]
    assert compact['top'] == [{'id': 'm001', 'name': '甲乙', 'count': 5}]
    assert store.overview('demo') == compact
