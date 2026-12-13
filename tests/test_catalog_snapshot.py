"""Request-owned catalog/overview snapshots; synthetic catalog and temporary WAL only.

The legacy helpers freeze the old calculations and response assembly, not the
new projection helpers, so complete JSON comparisons catch value/order drift.
"""
from collections import Counter, defaultdict
from contextlib import contextmanager
from copy import deepcopy
import json
import math
import sqlite3

import pytest
from fastapi.testclient import TestClient
from starlette.responses import JSONResponse

from backend import store
from backend.main import app
from test_store_materialization import assert_lock_free_from_other_thread


@pytest.fixture
def isolated_catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'catalog-snapshot.sqlite3')
    monkeypatch.setattr(store, 'CATALOG_PATH', tmp_path / 'catalog.json')
    catalog = [
        {'id': 'first', 'name': '共同词', 'aliases': ['Shared', '共同词'], 'category': '甲'},
        {'id': 'duplicate', 'name': '共同词', 'aliases': ['shared'], 'category': '甲'},
        {'id': 'beta', 'name': 'Beta', 'aliases': ['beta'], 'category': '乙'},
        {'id': 'gamma', 'name': 'Gamma', 'aliases': ['gamma'], 'category': '乙'},
    ]
    catalog += [{'id': f'm{i:03}', 'name': f'词条{i:03}', 'aliases': [f'词条{i:03}'],
                 'category': '丙'} for i in range(4, 150)]
    for item in catalog:
        item.update(original_meaning='Original ' + item['id'], current_meaning='Current ' + item['id'],
                    provenance={'file': 'synthetic-only.xlsx', 'row': len(item['id'])},
                    source_status='未核实')
    store.CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False), encoding='utf-8')
    store.init_db()
    with store.connect() as con:
        for mode in ('real', 'demo'):
            rows = [('one', 'wb', 'post', '2026-01-02', None),
                    ('two', 'bili', 'post', '2026-01-01', '{malformed'),
                    ('three', 'wb', 'comment', None, '{}'),
                    ('unmatched', 'unknown', 'post', None, '[]')]
            rows += [(f'top{i:02}', 'wb', 'post', '2026-01-03', '{}') for i in range(4, 17)]
            for suffix, platform, kind, published, metadata in rows:
                rid = mode + '-' + suffix
                con.execute('''INSERT INTO records
                    (id,platform,kind,source_id,text,context,url,published_at,collected_at,
                     likes,comments,shares,views,data_mode,metadata)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (rid, platform, kind, rid, 'shared beta gamma ' + mode, 'context',
                     'https://example.org/' + rid, published, '2026-11-03',
                     2 if mode == 'real' else 23, 3, 4, 99, mode, metadata))
            hits = [('one', 'first', 'Shared', 0, 6),
                    ('one', 'duplicate', 'Shared', 0, 6),
                    ('two', 'beta', 'beta', 7, 11),
                    ('three', 'gamma', 'gamma', 12, 17)]
            hits += [(f'top{i:02}', f'm{i:03}', f'词条{i:03}', 0, 5) for i in range(4, 17)]
            if mode == 'real':
                hits += [('one', 'first', 'shared', 18, 24), ('two', 'first', 'shared', 18, 24)]
            for suffix, mid, term, start, end in hits:
                con.execute('INSERT INTO hits VALUES (?,?,?,?,?)',
                            (mode + '-' + suffix, mid, term, start, end))
    return catalog


@pytest.fixture
def client(isolated_catalog):
    # No lifespan: never initialize the real DB, configure/stop the collector,
    # read credentials, or start a server. The fixture already created temp WAL.
    client = TestClient(app)
    yield client
    client.close()


def test_compact_cards_keep_order_and_unfiltered_statistics(client, monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'ROOT', tmp_path)
    params = {'include_overview': True, 'q': 'shared', 'sort': 'frequency'}
    full = client.get('/api/memes', params=params).json()
    params['cards'] = True
    compact = client.get('/api/memes', params=params).json()
    assert compact['catalog_count'] == 150 and compact['total'] == 2
    assert compact['overview'] == full['overview']
    assert compact['categories'] == full['categories']
    assert [item['id'] for item in compact['items']] == [item['id'] for item in full['items']]
    for item, original in zip(compact['items'], full['items']):
        assert item['stats'] == {k: original['stats'][k] for k in ('mentions', 'trend_pct')}
        assert 'aliases' not in item and 'provenance' not in item


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_cards_skip_detail_materialization(client, monkeypatch, tmp_path, mode):
    monkeypatch.setattr(store, 'ROOT', tmp_path)
    expected, overview = store.catalog_with_overview(mode)
    monkeypatch.setattr(store, 'catalog_with_overview', lambda _: pytest.fail('unnecessary detail projection'))
    cards, summary = store.catalog_cards(mode)
    assert summary == overview
    for item, card in zip(expected, cards, strict=True):
        assert card['id'] == item['id']
        assert card['stats'] == {k: item['stats'][k] for k in ('mentions', 'trend_pct', 'heat_score')}


def test_card_cache_reuse_corruption_and_new_source(client, monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'ROOT', tmp_path)
    params = {'cards': True, 'include_overview': True}
    first = client.get('/api/memes', params=params).json()
    path = tmp_path / 'artifacts/read-cache/catalog-real.json'
    assert path.is_file()
    with monkeypatch.context() as patch:
        patch.setattr(store, '_STATISTICS_CACHE', store.ProjectionCache(maxsize=6))
        patch.setattr(store, 'connect', lambda: pytest.fail('expected a disk hit'))
        assert client.get('/api/memes', params=params).json() == first
    path.write_bytes(b'{')
    monkeypatch.setattr(store, '_STATISTICS_CACHE', store.ProjectionCache(maxsize=6))
    assert client.get('/api/memes', params=params).json() == first
    assert json.loads(path.read_bytes())['data'][1] == first['overview']
    commit_update('real')
    updated = client.get('/api/memes', params=params).json()
    assert updated['overview']['total_posts'] == first['overview']['total_posts'] + 1
    assert updated['overview'] == client.get('/api/overview').json()
    catalog = store.load_catalog()
    catalog[0]['name'] = '更新后的名称'
    store.CATALOG_PATH.write_text(json.dumps(catalog), encoding='utf-8')
    result = client.get('/api/memes', params={'cards': True, 'q': '更新后的名称'}).json()
    assert 'overview' not in result and result['total'] == 1
    assert result['items'][0]['name'] == '更新后的名称'


def legacy_catalog(catalog, records, hits, mode):
    by_meme = defaultdict(list)
    for hit in hits:
        by_meme[hit['meme_id']].append(hit)
    stats = {}
    for item in catalog:
        aliases = {a.casefold() for a in item['aliases']}
        ids = {m['id'] for m in catalog if aliases.intersection(a.casefold() for a in m['aliases'])}
        item_hits = [h for mid in ids for h in by_meme[mid]]
        spans = {(h['record_id'], h['start'], h['end']) for h in item_hits}
        rows = [records[rid] for rid in {h['record_id'] for h in item_hits}]
        dates = Counter(records[rid]['published_at'][:10] for rid, _, _ in spans if records[rid]['published_at'])
        platforms = Counter(store.PLATFORMS.get(r['platform'], r['platform']) for r in rows)
        stats[item['id']] = {'mentions': len(spans), 'matched_records': len(rows),
            'posts': sum(r['kind'] == 'post' for r in rows),
            'interactions': sum(r['likes'] + r['comments'] + r['shares'] for r in rows),
            'heat_score': None, 'trend_pct': None,
            'series': [{'date': d, 'count': c} for d, c in sorted(dates.items())],
            'platforms': [{'name': n, 'count': c} for n, c in platforms.items()],
            'data_mode': mode, 'coverage_start': min(dates) if dates else None,
            'coverage_end': max(dates) if dates else None}
    largest = max((s['matched_records'] for s in stats.values()), default=0)
    for current in stats.values():
        if current['matched_records'] and largest:
            current['heat_score'] = round(100 * math.log1p(current['matched_records']) / math.log1p(largest), 1)
    return [dict(item, stats=stats[item['id']]) for item in catalog]


def legacy_overview(catalog, records, hits, mode):
    # Fixture dates are calendar days; 'first' and 'duplicate' share one
    # alias group whose stable representative is the first catalog entry.
    spans = {(h['record_id'], h['start'], h['end']) for h in hits}
    dates = Counter(records[rid]['published_at'] for rid, _, _ in spans if records[rid]['published_at'])
    platforms = Counter(store.PLATFORMS.get(r['platform'], r['platform']) for r in records.values())
    by_id = {m['id']: m for m in catalog}
    ranked_spans = dict.fromkeys(('first' if h['meme_id'] == 'duplicate' else h['meme_id'],
                                  h['record_id'], h['start'], h['end']) for h in hits)
    counts = Counter(mid for mid, *_ in ranked_spans)
    cats = Counter(by_id[h['meme_id']]['category'] for h in hits)
    return {'data_mode': mode, 'total_mentions': len(spans),
            'total_posts': sum(r['kind'] == 'post' for r in records.values()),
            'total_comments': sum(r['kind'] == 'comment' for r in records.values()),
            'coverage_start': min(dates) if dates else None, 'coverage_end': max(dates) if dates else None,
            'series': [{'date': d, 'count': c} for d, c in sorted(dates.items())],
            'platforms': [{'name': n, 'count': c} for n, c in platforms.items()],
            'categories': [{'name': n, 'count': c} for n, c in cats.items()],
            'top': [{'id': mid, 'name': by_id[mid]['name'], 'count': c} for mid, c in counts.most_common(12)],
            'methodology': store.METHODOLOGY}


def legacy_response(mode, q='', category='', sort='heat'):
    catalog = store.load_catalog()
    with store.connect() as con:
        con.execute('BEGIN')
        records = {r['id']: dict(r) for r in con.execute(
            'SELECT * FROM records INDEXED BY record_mode WHERE data_mode=?', (mode,))}
        hits = [dict(h) for h in con.execute(
            'SELECT h.* FROM hits h JOIN records r INDEXED BY record_mode ON r.id=h.record_id WHERE r.data_mode=?', (mode,))]
    all_items = legacy_catalog(catalog, records, hits, mode)
    overview = legacy_overview(catalog, records, hits, mode)
    items = all_items
    if q.strip():
        query = q.casefold().strip()
        items = [m for m in items if query in (' '.join([m['name'], *m['aliases'], m['original_meaning'], m['current_meaning']])).casefold()]
    if category:
        items = [m for m in items if m['category'] == category]
    if sort == 'name':
        items.sort(key=lambda m: m['name'])
    else:
        items.sort(key=lambda m: (m['stats']['heat_score'] or -1) if sort == 'heat' else m['stats']['mentions'], reverse=True)
    return {'items': items, 'total': len(items), 'categories': sorted({m['category'] for m in all_items}), 'data_mode': mode}, overview


@pytest.mark.parametrize('mode', ['real', 'demo'])
@pytest.mark.parametrize('filters', [
    {}, {'sort': 'name'}, {'sort': 'frequency'}, {'q': ' ShArEd '},
    {'q': '共同词', 'sort': 'name'}, {'q': 'original beta'}, {'q': 'current gamma'},
    {'q': '   '}, {'category': '乙', 'sort': 'frequency'},
    {'q': 'beta', 'category': '甲'}, {'category': 'not-a-category'}, {'q': 'no-match'},
])
def test_complete_api_bytes_match_old_projections_and_filters_keep_whole_overview(client, mode, filters):
    expected, expected_overview = legacy_response(mode, **filters)
    params = {'data_mode': mode, **filters}
    ordinary = client.get('/api/memes', params=params)
    standalone = client.get('/api/overview', params={'data_mode': mode})
    combined = client.get('/api/memes', params={**params, 'include_overview': 'true'})
    assert ordinary.status_code == standalone.status_code == combined.status_code == 200
    assert ordinary.content == JSONResponse(expected).body
    assert standalone.content == JSONResponse(expected_overview).body
    assert combined.content == JSONResponse({**expected, 'overview': expected_overview}).body
    assert len(expected_overview['top']) == 12
    assert expected['categories'] == ['丙', '乙', '甲']
    assert combined.headers['cache-control'] == 'no-store'
    assert list(combined.json()) == ['items', 'total', 'categories', 'data_mode', 'overview']


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_combined_materializes_once_and_shares_identity_outside_lock(client, monkeypatch, mode):
    expected, expected_overview = legacy_response(mode)
    load, dataset, connect = store.load_catalog, store.dataset, store.connect
    catalog_projection, overview_projection = store._catalog_with_stats, store._overview
    catalogs, snapshots, calls, queries, connections, projections = [], [], [], [], [], []

    def observed_load():
        catalog = load()
        catalogs.append(catalog)
        return catalog

    def observed_dataset(requested='real', *, statistics_only=False):
        calls.append((requested, statistics_only))
        result = dataset(requested, statistics_only=statistics_only)
        snapshots.append(result)
        return result

    @contextmanager
    def observed_connect():
        con = connect()
        con.set_trace_callback(queries.append)
        connections.append(con)
        try:
            with con:
                yield con
        finally:
            con.close()

    def checked_projection(name, projection):
        def checked(catalog, records, hits, requested):
            assert_lock_free_from_other_thread()
            assert catalog is catalogs[0]
            assert records is snapshots[0][0] and hits is snapshots[0][1]
            assert all(list(row) == store.STATISTICS_COLUMNS.split(',') for row in records.values())
            assert all(rid.startswith(mode + '-') for rid in records)
            before = deepcopy((catalog, records, hits))
            result = projection(catalog, records, hits, requested)
            assert (catalog, records, hits) == before
            projections.append(name)
            return result
        return checked

    monkeypatch.setattr(store, 'load_catalog', observed_load)
    monkeypatch.setattr(store, 'dataset', observed_dataset)
    monkeypatch.setattr(store, 'connect', observed_connect)
    monkeypatch.setattr(store, '_catalog_with_stats', checked_projection('catalog', catalog_projection))
    monkeypatch.setattr(store, '_overview', checked_projection('overview', overview_projection))
    response = client.get('/api/memes', params={'include_overview': 'true', 'data_mode': mode})
    assert response.content == JSONResponse({**expected, 'overview': expected_overview}).body
    assert len(catalogs) == len(snapshots) == len(connections) == 1
    assert calls == [(mode, True)]
    assert projections == ['catalog', 'overview']
    assert sum(sql == 'BEGIN' for sql in queries) == 1
    assert sum(sql.startswith('SELECT ' + store.STATISTICS_COLUMNS + ',rowid AS _rowid FROM records') for sql in queries) == 1
    assert sum(sql.startswith('SELECT h.') for sql in queries) == 1
    assert sum(sql.startswith('SELECT ') for sql in queries) == 2


@pytest.mark.parametrize('include', [None, 'false', '0', 'off'])
def test_overview_is_opt_in_and_default_does_not_compute_it(client, monkeypatch, include):
    expected, _ = legacy_response('real')
    def forbidden(*args, **kwargs):
        pytest.fail('default/false must not load or project overview')
    monkeypatch.setattr(store, 'catalog_with_overview', forbidden)
    monkeypatch.setattr(store, '_overview', forbidden)
    params = {} if include is None else {'include_overview': include}
    response = client.get('/api/memes', params=params)
    assert response.status_code == 200
    assert response.content == JSONResponse(expected).body
    assert list(response.json()) == ['items', 'total', 'categories', 'data_mode']


@pytest.mark.parametrize('path,params', [
    ('/api/memes', {'data_mode': 'fake'}),
    ('/api/memes', {'data_mode': 'fake', 'include_overview': 'true'}),
    ('/api/overview', {'data_mode': 'fake'}),
    ('/api/memes', {'sort': 'bad', 'include_overview': 'true'}),
    ('/api/memes', {'include_overview': 'maybe'}),
    ('/api/memes', {'include_overview': '2'}),
    ('/api/memes', {'include_overview': ''}),
])
def test_invalid_query_is_rejected_before_materialization(client, monkeypatch, path, params):
    def forbidden(*args, **kwargs):
        pytest.fail('invalid query performed a read')
    monkeypatch.setattr(store, 'load_catalog', forbidden)
    monkeypatch.setattr(store, 'dataset', forbidden)
    monkeypatch.setattr(store, 'connect', forbidden)
    assert client.get(path, params=params).status_code == 422


def test_openapi_documents_optional_boolean(client):
    parameters = client.get('/openapi.json').json()['paths']['/api/memes']['get']['parameters']
    include = next(p for p in parameters if p['name'] == 'include_overview')
    assert include['in'] == 'query' and include['required'] is False
    assert include['schema']['type'] == 'boolean' and include['schema']['default'] is False


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_empty_mode_keeps_full_catalog_and_empty_overview(client, mode):
    with sqlite3.connect(store.DB_PATH) as con:
        con.execute('DELETE FROM hits WHERE record_id IN (SELECT id FROM records WHERE data_mode=?)', (mode,))
        con.execute('DELETE FROM records WHERE data_mode=?', (mode,))
    expected, overview = legacy_response(mode)
    response = client.get('/api/memes', params={'include_overview': 'true', 'data_mode': mode})
    assert response.content == JSONResponse({**expected, 'overview': overview}).body
    assert expected['total'] == 150
    assert all(item['stats']['heat_score'] is None for item in expected['items'])
    assert overview['total_mentions'] == overview['total_posts'] == overview['total_comments'] == 0
    assert overview['series'] == overview['categories'] == overview['platforms'] == overview['top'] == []
    assert overview['coverage_start'] is overview['coverage_end'] is None


def commit_update(mode):
    """Simulate an external collector connection, always against fixture temp DB."""
    with sqlite3.connect(store.DB_PATH) as writer:
        writer.execute('UPDATE records SET likes=800,published_at=? WHERE id=?',
                       ('2026-02-05', mode + '-one'))
        writer.execute('''INSERT INTO records
            (id,platform,kind,source_id,text,collected_at,published_at,data_mode)
            VALUES (?,?,?,?,?,?,?,?)''',
            (mode + '-new', 'xhs', 'post', 'new', 'Shared', '2026-11-03', '2026-03-09', mode))
        writer.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (mode + '-new', 'first', 'Shared', 0, 6))


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_following_request_reads_external_updates_and_does_not_leak_modes(client, mode):
    params = {'include_overview': 'true', 'data_mode': mode}
    other = 'demo' if mode == 'real' else 'real'
    other_before = client.get('/api/memes', params={**params, 'data_mode': other}).content
    before = client.get('/api/memes', params=params).json()
    commit_update(mode)
    after = client.get('/api/memes', params=params)
    expected, overview = legacy_response(mode)
    assert after.content == JSONResponse({**expected, 'overview': overview}).body
    assert after.json()['overview']['total_mentions'] == before['overview']['total_mentions'] + 1
    assert after.json()['overview']['total_posts'] == before['overview']['total_posts'] + 1
    assert after.json()['overview']['coverage_end'] == '2026-03-09'
    old_stats = next(m['stats'] for m in before['items'] if m['id'] == 'first')
    new_stats = next(m['stats'] for m in after.json()['items'] if m['id'] == 'first')
    assert new_stats['interactions'] > old_stats['interactions']
    assert client.get('/api/memes', params={**params, 'data_mode': other}).content == other_before
    assert client.get('/api/overview', params={'data_mode': mode}).json() == overview


def test_following_request_reloads_catalog_and_response_mutation_is_local(client, isolated_catalog):
    first = store.catalog_with_overview('real')
    first[0][0]['aliases'].append('mutated alias')
    first[0][0]['stats']['series'].clear()
    first[1]['top'].clear()
    isolated_catalog[0]['name'] = 'Updated synthetic catalog'
    store.CATALOG_PATH.write_text(json.dumps(isolated_catalog, ensure_ascii=False), encoding='utf-8')
    expected, overview = legacy_response('real')
    response = client.get('/api/memes?include_overview=true')
    assert response.content == JSONResponse({**expected, 'overview': overview}).body
    item = next(m for m in response.json()['items'] if m['id'] == 'first')
    assert item['name'] == 'Updated synthetic catalog'
    assert 'mutated alias' not in item['aliases'] and item['stats']['series']
    assert next(m for m in overview['top'] if m['id'] == 'first')['name'] == item['name']


@pytest.mark.parametrize('mode', ['real', 'demo'])
def test_combined_keeps_records_and_hits_in_one_wal_snapshot(client, monkeypatch, mode):
    expected, overview = legacy_response(mode)
    original_connect = store.connect
    inserted = False
    readers = []

    class ConcurrentRead:
        def __init__(self):
            self.reader = original_connect()
            readers.append(self.reader)

        def __enter__(self):
            self.reader.__enter__()
            return self

        def __exit__(self, *args):
            try:
                return self.reader.__exit__(*args)
            finally:
                self.reader.close()

        def execute(self, sql, args=()):
            nonlocal inserted
            # The records SELECT has materialized; commit before the hits SELECT.
            if sql.startswith('SELECT h.') and not inserted:
                commit_update(mode)
                inserted = True
            return self.reader.execute(sql, args)

    monkeypatch.setattr(store, 'connect', ConcurrentRead)
    try:
        response = client.get('/api/memes', params={'include_overview': 'true', 'data_mode': mode})
        assert inserted and len(readers) == 1
        assert response.content == JSONResponse({**expected, 'overview': overview}).body
    finally:
        monkeypatch.setattr(store, 'connect', original_connect)
    following = client.get('/api/memes', params={'include_overview': 'true', 'data_mode': mode})
    new_expected, new_overview = legacy_response(mode)
    assert following.content == JSONResponse({**new_expected, 'overview': new_overview}).body
    assert new_overview['total_mentions'] == overview['total_mentions'] + 1
    assert new_overview['total_posts'] == overview['total_posts'] + 1
