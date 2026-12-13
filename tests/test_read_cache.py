"""Projection cache regressions use TEMP files/SQLite only, no server lifecycle."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import gc
import json
from pathlib import Path
import sqlite3
import threading

import pytest

from backend import annual, store, zhihu_annual
from backend.read_cache import ProjectionCache, database_sources, source_signature


@pytest.fixture
def cache_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'source.sqlite3')
    monkeypatch.setattr(store, 'CATALOG_PATH', tmp_path / 'catalog.json')
    monkeypatch.setattr(annual, 'STATE_PATH', tmp_path / 'state.json')
    monkeypatch.setattr(store, '_STATISTICS_CACHE', ProjectionCache(6))
    monkeypatch.setattr(annual, '_REPORT_CACHE', ProjectionCache(4))
    catalog = [{'id': 'm001', 'name': '绿茶', 'aliases': ['绿茶'], 'category': '测试',
                'original_meaning': '茶', 'current_meaning': '候选网络义', 'provenance': {'row': 1}},
               {'id': 'm002', 'name': '普通', 'aliases': ['普通'], 'category': '测试',
                'original_meaning': '普通', 'current_meaning': '待核实', 'provenance': {'row': 2}}]
    store.CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False), encoding='utf-8')
    state = {'campaign_id': 'synthetic', 'start_date': '2025-10-26', 'end_date': '2026-10-25',
             'status': 'paused', 'updated_at': '2026-11-01', 'tasks': [], 'keywords': []}
    annual.STATE_PATH.write_text(json.dumps(state), encoding='utf-8')
    store.init_db()
    with sqlite3.connect(store.DB_PATH) as con:
        for mode, likes in [('real', 1), ('demo', 20)]:
            con.execute('''INSERT INTO records
                (id,platform,kind,source_id,text,url,published_at,collected_at,likes,data_mode,batch,metadata)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
                (mode, 'wb', 'post', mode, '绿茶', 'https://example.org/' + mode,
                 '2026-10-01', '2026-11-01', likes, mode, 'synthetic', '{}'))
            con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (mode, 'm001', '绿茶', 0, 2))
    # Keep one handle alive so GC of short-lived readers cannot checkpoint WAL
    # and change source identity between assertions about cache reuse.
    try:
        yield catalog, state
    finally:
        con.close()


def test_cache_hit_returns_independent_nested_projection_and_is_bounded(tmp_path):
    source = tmp_path / 'source'
    source.write_bytes(b'one')
    cache, calls = ProjectionCache(2), []
    def build():
        calls.append(1)
        return {'items': [{'aliases': ['literal']}], 'series': [1]}
    signature = lambda: source_signature((source,))
    first = cache.get('key', signature, build)
    first['items'][0]['aliases'].clear()
    second = cache.get('key', signature, build)
    second['series'].clear()
    assert cache.get('key', signature, build) == {'items': [{'aliases': ['literal']}], 'series': [1]}
    assert len(calls) == 1
    cache.get('two', signature, build)
    cache.get('three', signature, build)
    assert len(cache._entries) == 2
    cache.get('key', signature, build)
    assert len(calls) == 4


def test_failure_and_unstable_computation_are_not_cached(tmp_path):
    source = tmp_path / 'source'
    source.write_bytes(b'a')
    cache, calls = ProjectionCache(2), []
    signature = lambda: source_signature((source,))
    def failing():
        calls.append('failure')
        raise ValueError('synthetic failure')
    for _ in range(2):
        with pytest.raises(ValueError, match='synthetic'):
            cache.get('key', signature, failing)
    marks = []
    def unstable():
        calls.append('unstable')
        source.write_bytes(source.read_bytes() + b'x')
        return {'value': 1}
    for _ in range(2):
        cache.get('key', signature, unstable, mark_revision=lambda value, stamp: marks.append(stamp))
    assert calls == ['failure', 'failure', 'unstable', 'unstable']
    assert marks == [None, None] and not cache._entries and not cache._inflight


@pytest.mark.parametrize('suffix', ['-wal', '-journal'])
def test_nonempty_sidecar_invalidates_same_size_source_without_checkpoint(tmp_path, suffix):
    database = tmp_path / 'source.sqlite3'
    database.write_bytes(b'stable database')
    sidecar = Path(str(database) + suffix)
    signature = lambda: source_signature(database_sources(database), required=(database,))
    before = signature()
    sidecar.write_bytes(b'')
    assert signature() == before
    sidecar.write_bytes(b'pending changes')
    assert signature() != before
    cache, calls = ProjectionCache(1), []
    build = lambda: calls.append(1) or {'value': 1}
    cache.get('key', signature, build)
    sidecar.write_bytes(b'different changes')
    cache.get('key', signature, build)
    assert len(calls) == 2
    sidecar.unlink()  # TEMP-only sidecar.
    assert signature() == before


def test_same_key_misses_coalesce_without_locking_unrelated_keys(tmp_path):
    source = tmp_path / 'source'
    source.write_bytes(b'a')
    cache, entered, release, calls = ProjectionCache(4), threading.Event(), threading.Event(), []
    signature = lambda: source_signature((source,))
    def build():
        calls.append(1)
        entered.set()
        assert release.wait(5)
        return {'nested': [1]}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(cache.get, 'same', signature, build) for _ in range(3)]
        try:
            assert entered.wait(5)
            other = pool.submit(cache.get, 'other', signature, lambda: {'independent': True})
            assert other.result(timeout=5) == {'independent': True}
        finally:
            release.set()
        values = [future.result(timeout=5) for future in futures]
    assert len(calls) == 1 and values == [{'nested': [1]}] * 3
    values[0]['nested'].clear()
    assert values[1]['nested'] == [1]


def test_missing_or_unreadable_required_source_disables_cache(tmp_path, monkeypatch):
    source = tmp_path / 'missing'
    cache, calls = ProjectionCache(1), []
    signature = lambda: source_signature((source,), required=(source,))
    for _ in range(2):
        cache.get('key', signature, lambda: calls.append(1) or {'value': 1})
    assert len(calls) == 2
    source.write_bytes(b'present')
    original = Path.stat
    def denied(path, *args, **kwargs):
        if path == source:
            raise PermissionError('synthetic read denial')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'stat', denied)
    assert signature() is None


def test_catalog_hit_modes_and_nested_mutation_isolation(cache_sources, monkeypatch):
    original, calls = store.dataset, []
    def observed(mode, **kwargs):
        calls.append(mode)
        return original(mode, **kwargs)
    monkeypatch.setattr(store, 'dataset', observed)
    first = store.catalog_with_overview('real')
    pristine = deepcopy(first)
    first[0].sort(key=lambda item: item['id'], reverse=True)
    first[0][0]['aliases'].append('corruption')
    first[1]['top'].clear()
    assert store.catalog_with_overview('real') == pristine
    gc.collect()
    demo = store.catalog_with_overview('demo')
    assert demo[0][0]['stats']['interactions'] == 20
    assert store.catalog_with_overview('real')[0][0]['stats']['interactions'] == 1
    assert calls == ['real', 'demo']


def test_actual_wal_update_invalidates_catalog_and_annual_at_same_record_count(cache_sources):
    first_items, first_overview = store.catalog_with_overview('real')
    first_report = annual.report()
    with sqlite3.connect(store.DB_PATH) as writer:
        before_main = store.DB_PATH.stat()
        writer.execute("UPDATE records SET likes=77 WHERE id='real'")
        writer.commit()
        after_main = store.DB_PATH.stat()
        assert (before_main.st_size, before_main.st_mtime_ns) == (after_main.st_size, after_main.st_mtime_ns)
        assert Path(str(store.DB_PATH) + '-wal').stat().st_size > 0
        updated_items, updated_overview = store.catalog_with_overview('real')
        updated_report = annual.report()
        assert updated_items[0]['stats']['interactions'] == 77
        assert updated_overview['total_posts'] == first_overview['total_posts'] == 1
        assert updated_report['summary']['sample_posts'] == first_report['summary']['sample_posts'] == 1
        assert updated_report['data_revision'] != first_report['data_revision']
    assert first_items[0]['stats']['interactions'] == 1


def test_catalog_file_changes_invalidate_both_projections(cache_sources):
    catalog, _ = cache_sources
    first = annual.report()
    store.catalog_with_overview('real')
    catalog[0]['name'] = '更新目录名'
    store.CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False), encoding='utf-8')
    assert store.catalog_with_overview('real')[0][0]['name'] == '更新目录名'
    following = annual.report()
    assert following['items'][0]['name'] == '更新目录名'
    assert following['data_revision'] != first['data_revision']


def test_annual_hit_scope_state_and_alias_overlay_do_not_change_catalog_revision(cache_sources, monkeypatch):
    _, state = cache_sources
    original, calls = annual._build_report, []
    def observed(cohort):
        calls.append(cohort)
        return original(cohort)
    monkeypatch.setattr(annual, '_build_report', observed)
    first = annual.report('all')
    assert isinstance(first['data_revision'], str)
    pristine = deepcopy(first)
    first['items'][0]['daily_posts'].clear()
    first['coverage'].append({'bad': True})
    assert annual.report('all') == pristine
    campaign = annual.report('campaign')
    assert campaign['cohort']['scope'] == 'campaign'
    assert campaign['data_revision'] == pristine['data_revision']
    assert calls == ['all', 'campaign']
    state['updated_at'], state['request_count'] = '2026-11-14T20:00:00+08:00', 23
    annual.STATE_PATH.write_text(json.dumps(state), encoding='utf-8')
    updated = annual.report('all')
    assert updated['campaign']['request_count'] == 23
    assert updated['data_revision'] == pristine['data_revision']
    monkeypatch.setitem(annual.ALIAS_EVIDENCE, 'm001', {'alias': '茶茶', 'original_alias': '绿茶'})
    overlay = annual.report('all')
    assert overlay['items'][0]['aliases'] == ['绿茶', '茶茶']
    assert overlay['data_revision'] == pristine['data_revision']
    assert calls == ['all', 'campaign', 'all', 'all']


def test_zhihu_report_reuses_projection_until_hits_or_catalog_change(cache_sources, tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'ROOT', tmp_path)
    catalog, _ = cache_sources
    with sqlite3.connect(store.DB_PATH) as writer:
        writer.execute("UPDATE records SET platform='zhihu', published_at='2026-01-01T00:00:00+08:00'")
        writer.commit()
        first = zhihu_annual.report()
        assert first['summary']['sample_posts'] == first['summary']['occurrences'] == 1
        assert zhihu_annual.report() == first  # same generation, not a fresh scan
        writer.execute("INSERT INTO hits VALUES ('real', 'm001', '绿茶', 2, 4)")
        writer.commit()
        updated = zhihu_annual.report()
        assert updated['summary']['occurrences'] == 2
        assert updated['summary']['matched_records'] == 1
        catalog[0]['name'] = '更新目录名'
        store.CATALOG_PATH.write_text(json.dumps(catalog), encoding='utf-8')
        assert zhihu_annual.report()['items'][0]['name'] == '更新目录名'


def test_unstable_annual_returns_null_revision_and_recomputes(cache_sources, monkeypatch):
    original, calls = annual._build_report, []
    def changed(cohort):
        calls.append(1)
        result = original(cohort)
        if len(calls) == 1:
            annual.STATE_PATH.write_text(annual.STATE_PATH.read_text(encoding='utf-8') + ' ', encoding='utf-8')
        return result
    monkeypatch.setattr(annual, '_build_report', changed)
    assert annual.report()['data_revision'] is None
    stable = annual.report()
    assert isinstance(stable['data_revision'], str)
    assert annual.report() == stable and len(calls) == 2
