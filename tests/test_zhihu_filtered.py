"""Offline scheduling fixtures; never import or contact MediaCrawler here."""
import asyncio
import builtins
import json
import os
from pathlib import Path
import sqlite3
import sys

import httpx
import pytest

from backend import store
from scripts import import_zhihu_year as importer
from scripts import run_zhihu_filtered as runner


CATALOG = [{'id': 'm001', 'name': '偷感', 'aliases': ['偷感', '有偷感']},
           {'id': 'm002', 'name': '另义', 'aliases': ['偷感', '偷感／另义']}]


def test_plan_uses_original_aliases_and_native_filter_values():
    plan = runner.build_plan(CATALOG)
    assert {p['keyword'] for p in plan} == {'偷感', '有偷感'}
    assert len(plan) == 12
    assert {p['sort'] for p in plan} == {'', 'upvoted_count', 'created_time'}
    assert {p['type'] for p in plan} == {'answer', 'article'}
    assert {p['time'] for p in plan} == {'a_year'}
    assert all(p['meme_ids'] == ['m001', 'm002'] for p in plan if p['keyword'] == '偷感')


def test_empty_pages_still_wait_and_advance_durable_cursor():
    events = []
    state = {'task_index': 0, 'next_page': 1}

    async def fetch(task, page):
        events.append(('fetch', task['keyword'], page))
        return []

    async def save(rows, task):
        raise AssertionError('empty result must not be saved')

    async def pause(seconds):
        events.append(('pause', seconds))

    def checkpoint():
        events.append(('checkpoint', state['task_index'], state['next_page']))

    plan = runner.build_plan(CATALOG)[:2]
    result = asyncio.run(runner.collect_pages(plan, state, fetch=fetch, save=save,
        checkpoint=checkpoint, stop=lambda: False, pause=pause, interval=3, max_pages=10))
    assert result == 'plan_exhausted'
    assert events == [('pause', 3), ('fetch', plan[0]['keyword'], 1), ('checkpoint', 1, 1),
                      ('pause', 3), ('fetch', plan[1]['keyword'], 1), ('checkpoint', 2, 1)]


def test_save_failure_replays_same_page_and_never_skips_evidence():
    state = {'task_index': 0, 'next_page': 2}

    async def fetch(task, page):
        assert page == 2
        return [{'content_id': '123'}]

    async def save(rows, task):
        raise OSError('fixture write failure')

    async def pause(seconds):
        pass

    with pytest.raises(OSError, match='fixture write failure'):
        asyncio.run(runner.collect_pages(runner.build_plan(CATALOG), state, fetch=fetch,
            save=save, checkpoint=lambda: None, stop=lambda: False, pause=pause,
            interval=3, max_pages=10))
    assert state == {'task_index': 0, 'next_page': 2}


def test_target_stops_before_any_more_network_requests():
    async def unexpected(*args):
        raise AssertionError('must not fetch, save, or sleep after reaching target')

    result = asyncio.run(runner.collect_pages(runner.build_plan(CATALOG),
        {'task_index': 0, 'next_page': 1}, fetch=unexpected, save=unexpected,
        checkpoint=lambda: None, stop=lambda: True, pause=unexpected, interval=3, max_pages=10))
    assert result == 'target_reached'


def test_request_error_is_not_retried_by_outer_loop():
    calls = []
    state = {'task_index': 0, 'next_page': 1}

    async def fetch(task, page):
        calls.append(page)
        raise RuntimeError('native authentication/refusal fixture')

    async def noop(*args):
        pass

    with pytest.raises(RuntimeError, match='native authentication/refusal fixture'):
        asyncio.run(runner.collect_pages(runner.build_plan(CATALOG), state, fetch=fetch,
            save=noop, checkpoint=lambda: None, stop=lambda: False, pause=noop,
            interval=3, max_pages=10))
    assert calls == [1] and state == {'task_index': 0, 'next_page': 1}


@pytest.mark.parametrize('wrapped', [False, True])
def test_transport_timeout_recovers_same_page_without_exiting(wrapped):
    state = {'task_index': 0, 'next_page': 2}
    calls, saved, waits, snapshots = [], [], [], []

    async def fetch(task, page):
        calls.append(page)
        if len(calls) <= 7:
            error = httpx.ReadTimeout('fixture transport timeout')
            if wrapped:
                # Native tenacity raises RetryError from its final exception.
                wrapper = type('RetryError', (Exception,), {'__module__': 'tenacity'})
                raise wrapper('fixture native wrapper') from error
            raise error
        return [{'content_id': '123'}]

    async def save(rows, task):
        saved.extend(rows)

    async def pause(seconds):
        waits.append(seconds)

    result = asyncio.run(runner.collect_pages(runner.build_plan(CATALOG)[:1], state,
        fetch=fetch, save=save, checkpoint=lambda: snapshots.append(dict(state)),
        stop=lambda: bool(saved), pause=pause, interval=3, max_pages=10))
    assert result == 'target_reached' and calls == [2] * 8
    assert saved == [{'content_id': '123'}] and state['next_page'] == 3
    assert waits == [3, 15, 3, 30, 3, 60, 3, 120, 3, 240, 3, 300, 3, 300, 3]
    assert all((s['task_index'], s['next_page']) == (0, 2) for s in snapshots[:-1])
    assert all(s['status'] == 'recovering_network' for s in snapshots[:-1])
    assert state['status'] == 'collecting' and state['network_recovery_attempts'] == 7
    assert 'network_retry_at_utc' not in state


@pytest.mark.parametrize('status', [401, 403, 429])
@pytest.mark.parametrize('wrapped', [False, True])
def test_http_refusals_never_enter_transport_recovery(status, wrapped):
    state = {'task_index': 0, 'next_page': 1}
    calls = []
    request = httpx.Request('GET', 'https://fixture.invalid/')

    async def fetch(task, page):
        calls.append(page)
        error = httpx.HTTPStatusError('fixture refusal', request=request,
            response=httpx.Response(status, request=request))
        if wrapped:
            wrapper = type('RetryError', (Exception,), {'__module__': 'tenacity'})
            raise wrapper('fixture native refusal') from error
        raise error

    async def noop(*args):
        pass

    with pytest.raises(Exception) as caught:
        asyncio.run(runner.collect_pages(runner.build_plan(CATALOG), state,
            fetch=fetch, save=noop, checkpoint=lambda: None, stop=lambda: False,
            pause=noop, interval=3, max_pages=10))
    assert runner.transport_error_type(caught.value) is None
    assert calls == [1] and state == {'task_index': 0, 'next_page': 1}


def test_target_reached_during_network_backoff_prevents_another_request():
    state = {'task_index': 0, 'next_page': 1}
    calls, reached = [], []

    async def fetch(task, page):
        calls.append(page)
        raise httpx.ReadTimeout('fixture timeout')

    async def pause(seconds):
        if seconds > 3:
            reached.append(True)

    async def save(*args):
        raise AssertionError('failed request cannot be saved')

    result = asyncio.run(runner.collect_pages(runner.build_plan(CATALOG), state,
        fetch=fetch, save=save, checkpoint=lambda: None, stop=lambda: bool(reached),
        pause=pause, interval=3, max_pages=10))
    assert result == 'target_reached' and calls == [1]
    assert (state['task_index'], state['next_page']) == (0, 1)


def test_filtered_import_has_truthful_provenance_and_shared_cap(tmp_path, monkeypatch):
    db = tmp_path / 'test.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', db)
    store.init_db()
    original = {'content_type': 'answer', 'content_id': '123', 'question_id': '456',
                'content_text': '这句话有偷感', 'title': '', 'source_keyword': '偷感',
                'created_time': 1761408000}
    filtered = {**original, 'content_id': '124',
                'collection_method': 'native-filtered-search-v1',
                'search_sort': 'upvoted_count', 'search_type': 'answer', 'search_time': 'a_year'}
    path = tmp_path / 'native.jsonl'
    path.write_text(json.dumps(original) + '\n' + json.dumps(filtered) + '\n', encoding='utf-8')
    report = importer.import_files([path], db_path=db, catalog=CATALOG, target=2)
    assert report['database_qualified_records'] == 2 and report['target_reached'] is True
    with sqlite3.connect(db) as con:
        metadata = json.loads(con.execute("SELECT metadata FROM records WHERE source_id='answer:124'").fetchone()[0])
    assert metadata['sample_source'] == 'zhihu-year/native-filtered-search'
    assert metadata['native_search_filter'] == {'sort': 'upvoted_count', 'type': 'answer', 'time': 'a_year'}
    assert metadata['source_text_completeness'] == 'as_returned_by_native_search_not_independently_verified'


def test_resume_isolates_partial_tail_without_losing_first_replayed_row(tmp_path, monkeypatch):
    db = tmp_path / 'test.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', db)
    store.init_db()
    job = tmp_path / 'job'
    output = job / 'output/zhihu/jsonl/search_contents_test.jsonl'
    output.parent.mkdir(parents=True)
    partial = b'{"interrupted":'
    output.write_bytes(partial)
    runner.recover_exports(job, CATALOG)
    assert output.read_bytes() == partial + b'\n'
    raw = {'content_type': 'answer', 'question_id': '456', 'content_text': '有偷感',
           'title': '', 'source_keyword': '偷感', 'created_time': 1761408000}
    with output.open('ab') as handle:
        for ident in ('123', '124'):
            handle.write((json.dumps({**raw, 'content_id': ident}) + '\n').encode())
    report = runner.recover_exports(job, CATALOG)
    assert report['inserted'] == 2 and report['invalid_json'] == 1
    assert output.read_bytes().startswith(partial + b'\n')


def test_resume_imports_saved_evidence_before_starting_native_session(tmp_path, monkeypatch):
    db = tmp_path / 'test.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', db)
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'TARGET', 1)
    monkeypatch.setattr(runner, 'load_original_catalog', lambda: CATALOG)
    store.init_db()
    job = tmp_path / 'data/crawler/zhihu-native-filtered-test'
    output = job / 'output/zhihu/jsonl/search_contents_test.jsonl'
    output.parent.mkdir(parents=True)
    runner.write_json(job / 'launch.json', {'query_plan': runner.build_plan(CATALOG), 'max_pages': 10})
    runner.write_json(job / 'state.json', {'task_index': 0, 'next_page': 1})
    raw = {'content_type': 'answer', 'content_id': '123', 'question_id': '456',
           'content_text': '有偷感', 'title': '', 'source_keyword': '偷感', 'created_time': 1761408000}
    output.write_bytes(json.dumps(raw).encode())  # Complete JSON but missing its final newline.
    state = runner.run(job, resume=True)
    assert state['status'] == 'target_reached' and state['database_qualified_records'] == 1
    assert state['task_index'] == 0  # No native request or cursor advancement was necessary.
    assert output.read_bytes().endswith(b'\n')


def test_native_initialization_failure_records_state_and_restores_process(tmp_path, monkeypatch):
    db = tmp_path / 'test.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', db)
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'NATIVE', tmp_path / 'native')
    monkeypatch.setattr(runner, 'load_original_catalog', lambda: CATALOG)
    (tmp_path / 'native').mkdir()
    store.init_db()
    original_import = builtins.__import__

    def failing_import(name, *args, **kwargs):
        if name == 'config':
            raise ImportError('fixture native initialization failure')
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', failing_import)
    job = tmp_path / 'data/crawler/zhihu-native-filtered-init-failure'
    cwd, search_path = Path.cwd(), list(sys.path)
    try:
        with pytest.raises(ImportError, match='fixture native initialization failure'):
            runner.run(job)
        state = json.loads((job / 'state.json').read_text(encoding='utf-8'))
        assert state['status'] == 'blocked_native_or_local_error'
        assert state['error_type'] == 'ImportError'
        assert Path.cwd() == cwd and sys.path == search_path
    finally:
        os.chdir(cwd)
        sys.path[:] = search_path


def test_worker_lock_rejects_overlap_and_releases_without_deleting_file(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    with runner.worker_lock():
        with pytest.raises(OSError):
            with runner.worker_lock():
                raise AssertionError('overlapping collector acquired the lock')
    with runner.worker_lock():
        assert (tmp_path / 'artifacts/zhihu-year/filtered-worker.lock').exists()


def test_expanded_worker_continues_after_ten_thousand_and_stops_at_new_target():
    state = {'task_index': 0, 'next_page': 1, 'database_qualified_records': 10000}
    calls = []

    async def fetch(task, page):
        calls.append(page)
        return [{'content_id': '123'}]

    async def save(rows, task):
        state['database_qualified_records'] = 100000

    async def pause(seconds):
        pass

    result = asyncio.run(runner.collect_pages(runner.build_plan(CATALOG), state,
        fetch=fetch, save=save, checkpoint=lambda: None,
        stop=lambda: state['database_qualified_records'] >= runner.TARGET,
        pause=pause, interval=3, max_pages=10))
    assert runner.TARGET == 100000
    assert calls == [1] and result == 'target_reached'
    assert state['next_page'] == 2


def test_resume_updates_old_target_without_resetting_cursor(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'load_original_catalog', lambda: CATALOG)
    monkeypatch.setattr(runner, 'recover_exports', lambda job, catalog:
        {'database_qualified_records': 100000, 'target_reached': True})
    job = tmp_path / 'data/crawler/zhihu-native-filtered-target-upgrade'
    job.mkdir(parents=True)
    runner.write_json(job / 'launch.json', {'query_plan': runner.build_plan(CATALOG),
        'max_pages': 10, 'target_qualified_records': 10000})
    runner.write_json(job / 'state.json', {'task_index': 4, 'next_page': 8,
        'status': 'target_reached', 'database_qualified_records': 10000, 'error_type': 'RetryError'})
    state = runner.run(job, resume=True)
    manifest = json.loads((job / 'launch.json').read_text(encoding='utf-8'))
    assert manifest['target_qualified_records'] == 100000
    assert state['target_qualified_records'] == 100000
    assert (state['task_index'], state['next_page']) == (4, 8)
    assert state['status'] == 'target_reached'
    assert 'error_type' not in state
    assert manifest['transport_recovery']['enabled'] is True
    assert manifest['transport_recovery']['refusals_retried'] is False


def test_filtered_import_rejects_unrecognized_filters():
    raw = {'content_type': 'answer', 'content_id': '123', 'question_id': '456',
           'content_text': '有偷感', 'title': '', 'source_keyword': '偷感',
           'created_time': 1761408000, 'collection_method': 'native-filtered-search-v1',
           'search_sort': 'SECRET', 'search_type': 'answer', 'search_time': 'a_year'}
    value, reason = importer.prepare(raw, CATALOG, batch='test', source_file='test.jsonl',
        source_line=1, source_sha256='a' * 64)
    assert value is None and reason == 'unsupported_native_search_filter'
