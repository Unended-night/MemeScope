from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from backend import annotation_stats, community, main, research, store
from backend.read_cache import ProjectionCache


@pytest.fixture(autouse=True)
def isolate_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(annotation_stats, '_FILE', tmp_path / 'summary.json')
    monkeypatch.setattr(annotation_stats, '_CACHE', ProjectionCache(maxsize=1))


@pytest.mark.parametrize('journal', ['wal', 'delete'])
def test_annotation_cache(tmp_path, monkeypatch, journal):
    path = tmp_path / 'records.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', path)
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'connect', Mock(wraps=store.connect))
    with closing(sqlite3.connect(path)) as writer:
        writer.execute('PRAGMA journal_mode=' + journal)
        writer.execute('CREATE TABLE records(query TEXT, is_meme INTEGER, is_malicious INTEGER)')
        writer.executemany('INSERT INTO records VALUES(?,?,?)', [
            (' b', 1, 1), ('b ', 0, 1), ('a', 1, 0), ('a', 0, 0),
            (' ', 1, 1), (None, 0, 0), ('b', 0, None), ('a', 2, 0)])
        writer.commit()
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: main.annotation_counts(), range(4)))
        assert results == [{'total': 8, 'cells': [2, 1, 1, 2], 'terms': [
            {'term': 'a', 'samples': 2, 'cells': [1, 0, 1, 0]},
            {'term': 'b', 'samples': 2, 'cells': [0, 1, 0, 1]}]}] * 4
        results[0]['terms'].clear()
        assert main.annotation_counts() == results[1]
        assert store.connect.call_count == 1
        monkeypatch.setattr(annotation_stats, '_CACHE', ProjectionCache(maxsize=1))
        assert main.annotation_counts() == results[1]
        assert store.connect.call_count == 1
        writer.execute("UPDATE records SET is_meme=0 WHERE query=' b'")
        writer.commit()
        assert main.annotation_counts()['cells'] == [2, 2, 1, 1]
        assert store.connect.call_count == 2


def test_annotation_columns_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'old.sqlite3')
    with closing(store.connect()) as db:
        db.execute('CREATE TABLE records AS SELECT 1 AS id')
    expected = {'total': 1, 'cells': [0] * 4, 'terms': []}
    assert main.annotation_counts() == expected
    for broken in ('{', '{"data":{},"digest":"invalid"}'):
        annotation_stats._FILE.write_text(broken, encoding='utf-8')
        monkeypatch.setattr(annotation_stats, '_CACHE', ProjectionCache(maxsize=1))
        assert main.annotation_counts() == expected


def test_unstable_database_does_not_publish_a_snapshot(monkeypatch):
    monkeypatch.setattr(annotation_stats, '_signature', Mock(side_effect=[(i,) for i in range(8)]))
    aggregate = Mock(return_value={'total': 0, 'cells': [0] * 4, 'terms': []})
    monkeypatch.setattr(annotation_stats, '_aggregate', aggregate)
    main.annotation_counts()
    main.annotation_counts()
    assert aggregate.call_count == 2
    assert not annotation_stats._FILE.exists()


def test_research_is_separate_from_community_graph():
    report = main.research_charts()
    assert 'graph' not in report and 'records' not in report
    assert len(report['monthly']) == 11
    assert sum(m['posts'] for m in report['monthly']) == 66730
    assert report['monthly'][0]['low_support'] and report['monthly'][0]['jaccard'] is None
    assert len(report['models']) == 4
    assert all(row['low'] < row['auc'] < row['high'] for row in report['models'])
    assert {c['name'] for c in report['curves']} == {'神金', '内卷', '巧乐兹（张雪峰的）', '我要验牌', '鸡你太美'}
    assert all(len(c['values']) == 11 for c in report['curves'])
    nodes = {n['id']: n['name'] for n in report['nodes']}
    assert sum('trend' in edge for edge in report['edges']) == 21
    assert len(nodes) == 35 and len(report['edges']) == 415
    for edge in report['edges']:
        assert nodes[edge['source']] != nodes[edge['target']]
        assert edge['weight'] >= 10
        if 'trend' in edge:
            assert len(edge['trend']) == 11 and sum(edge['trend']) == edge['weight']
    pair = next(e for e in report['edges'] if (e['source'], e['target']) == ('m037', 'm142'))
    assert pair['weight'] == 291 and pair['trend'][0] == 9


def test_research_does_not_serve_stale_or_incomplete_tables(tmp_path, monkeypatch):
    path = tmp_path / 'classification.json'
    original = research._PATHS['models'].read_bytes()
    path.write_bytes(original)
    monkeypatch.setitem(research._PATHS, 'models', path)
    monkeypatch.setattr(research, '_CACHE', ProjectionCache(maxsize=1))
    first = main.research_charts()
    first['models'].clear()
    assert len(main.research_charts()['models']) == 4
    path.write_text('[]', encoding='utf-8')
    with pytest.raises(main.HTTPException) as error:
        main.research_charts()
    assert error.value.status_code == 503
    path.unlink()
    with pytest.raises(main.HTTPException) as error:
        main.research_charts()
    assert error.value.status_code == 503
    path.write_bytes(original)
    assert len(main.research_charts()['models']) == 4


def test_community_graph_preserves_source_and_catalog_ids():
    original = json.loads(community._GRAPH.read_bytes())
    graph = community.community_graph()
    assert {k: graph[k] for k in original} == original
    assert (len(graph['nodes']), len(graph['edges']), len(graph['panels'])) == (183, 471, 11)
    ids = {n['id'] for n in graph['nodes']}
    assert all(a in ids and b in ids for a, b, *_ in graph['edges'])
    records = {r['id']: r['name'] for r in graph['records']}
    assert len(records) == 150
    assert records == {r['id']: r['name'] for r in store.load_catalog()}
    assert all(records[n['id']] == n['name'] for n in graph['nodes'] if not n['external'])
    grouped = [r for n in graph['nodes'] for r in n.get('grouped', [])]
    assert len(grouped) == 11
    assert all(records[r['id']] == r['name'] and r['id'] not in ids for r in grouped)
    assert len(records.keys() - ids) == 22


def test_graph_links_for_cards_and_details(monkeypatch):
    names = {'m016': '老六', 'm071': '老六', 'm100': '给', 'm074': '米'}
    items = [dict(id=mid, name=name, category='测试', original_meaning='', current_meaning='',
                  stats=dict(mentions=1, trend_pct=None, heat_score=1)) for mid, name in names.items()]
    monkeypatch.setattr(store, 'catalog_cards', lambda mode: (items, {}))
    monkeypatch.setattr(store, 'detail', lambda mid, mode: {'meme': {'id': mid, 'name': names[mid]}})
    links = {'m016': 'm016', 'm071': 'm016', 'm100': None, 'm074': None}
    assert {item['id']: item['graph_id'] for item in main.memes(cards=True)['items']} == links
    for mid, node in links.items():
        assert main.meme_detail(mid)['meme']['graph_id'] == node
    # Broken graph assets should not disable the dictionary.
    monkeypatch.setattr(community, '_GRAPH', store.ROOT / 'does-not-exist.json')
    assert all(item['graph_id'] is None for item in main.memes(cards=True)['items'])
    with pytest.raises(main.HTTPException) as error:
        main.community_graph()
    assert error.value.status_code == 503
