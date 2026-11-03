"""Offline crash/replay regressions; only synthetic posts and temporary SQLite/files.

Nothing in this module connects to Chrome or reads an existing campaign.  The
Windows integration test runs the actual main() lock in two processes, with
ordinary files (never subprocess.PIPE) for child output.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, closing
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import uuid

import pytest

from backend import store
from scripts import run_weibo_year as year


OBSERVED = '2026-10-26T01:00:00+08:00'
ATTEMPT = 'a' * 32
REPOSITORY = Path(__file__).resolve().parents[1]


class SimulatedCrash(BaseException):
    """Bypass the network-exception handler without terminating any real process."""


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def db_rows():
    with closing(store.connect()) as con:
        return [dict(row) for row in con.execute('SELECT * FROM records')]


def sample_result():
    return {
        'posts': [{'id': '100000001', 'text': 'offline 人机 recovery fixture',
                   'date_title': '2025年11月15日 12:34', 'date_text': '',
                   'date_href': 'https://example.invalid/synthetic-public-date',
                   'likes': '2', 'comments': None, 'shares': '0', 'truncated': False}],
        'cards': 1, 'no_results': False, 'next': None, 'page_count': None,
        'http_status': 200, 'challenge': False, 'login': False,
    }


def arguments(**overrides):
    # collect() is called directly; zero interval is only for these offline tests.
    return SimpleNamespace(**dict(
        dict(initialize_only=False, resume_after_login=False,
             retry_interrupted=False, interval=0), **overrides))


def run_collect(**overrides):
    async def bounded():
        await asyncio.wait_for(year.collect(arguments(**overrides)), timeout=5)
    asyncio.run(bounded())


@pytest.fixture()
def offline(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    folder = data / 'weibo_year'
    folder.mkdir(parents=True)
    for module, values in (
        (year, {'ROOT': tmp_path, 'FOLDER': folder, 'STATE': folder / 'state.json'}),
        (store, {'ROOT': tmp_path, 'DATA': data, 'DB_PATH': data / 'offline.sqlite3',
                 'CATALOG_PATH': data / 'catalog.json'}),
    ):
        for name, value in values.items():
            monkeypatch.setattr(module, name, value)
    catalog = [{'id': 'offline-meme', 'name': '人机', 'aliases': ['人机']}]
    monkeypatch.setattr(store, 'load_catalog', lambda: deepcopy(catalog))
    monkeypatch.setattr(year, 'now', lambda: OBSERVED)
    attempt_ids = iter(range(1, 100))
    monkeypatch.setattr(uuid, 'uuid4', lambda: uuid.UUID(int=next(attempt_ids)))
    store.init_db()
    events = []
    page = SimpleNamespace()

    async def close():
        events.append('close_page')

    async def new_page():
        events.append('new_page')
        return page

    page.close = close
    browser = SimpleNamespace(contexts=[SimpleNamespace(new_page=new_page)])
    playwright_marker = object()

    @asynccontextmanager
    async def playwright():
        events.append('enter_playwright')
        yield playwright_marker
        events.append('exit_playwright')

    async def owned(pw):
        assert pw is playwright_marker
        events.append('owned_browser')
        return browser

    async def forbidden_fetch(*_args, **_kwargs):
        pytest.fail('Unexpected fetch: this recovery test must remain offline')

    monkeypatch.setattr(year, 'async_playwright', playwright)
    monkeypatch.setattr(year, 'owned_browser', owned)
    monkeypatch.setattr(year, 'fetch_page', forbidden_fetch)
    state = year.initial_state()
    state['tasks'] = [year.task('人机', datetime(2025, 11, 1, tzinfo=year.TZ),
                                datetime(2025, 12, 1, tzinfo=year.TZ), 0)]
    year.checkpoint(state)
    return SimpleNamespace(root=tmp_path, folder=folder, events=events,
                           page=page, forbidden_fetch=forbidden_fetch)


def prepare_inflight(*, receipt=True, status='interrupted'):
    state = read_json(year.STATE)
    task = state['tasks'][0]
    url = year.make_url(task)
    state.update(status=status, request_count=1, in_flight={
        'id': ATTEMPT, 'task_id': task['id'], 'page': 1, 'url': url,
        'started_at': OBSERVED})
    year.checkpoint(state)
    path = year.FOLDER / 'responses' / f'{ATTEMPT}.json'
    if receipt:
        path.parent.mkdir(exist_ok=True)
        result = sample_result()
        result['posts'][0].pop('date_href')
        year.atomic_json(path, dict(attempt_id=ATTEMPT, task_id=task['id'], url=url,
                                   observed_at=OBSERVED, result=result))
    return path


def test_bounded_run_commits_then_pauses_without_new_fetch(offline):
    prepare_inflight(receipt=True)
    run_collect(max_pages=1)
    state = read_json(year.STATE)
    assert state['status'] == 'paused'
    assert state['pause_reason'] == 'max_pages_reached'
    assert state['in_flight'] is None
    assert state['request_count'] == 1
    assert state['tasks'][0]['pages'] == 1
    assert len(db_rows()) == 1


@pytest.mark.parametrize('limit', [0, -1, 1.5, True])
def test_bounded_run_rejects_invalid_limit_before_io(offline, limit):
    before = year.STATE.read_bytes()
    with pytest.raises(ValueError, match='max_pages'):
        run_collect(max_pages=limit)
    assert year.STATE.read_bytes() == before
    assert offline.events == []


def test_bounded_run_does_not_erase_platform_failure(offline, monkeypatch):
    async def blocked(*_args):
        raise RuntimeError('platform_verification_or_login_required')
    monkeypatch.setattr(year, 'fetch_page', blocked)
    run_collect(max_pages=1)
    state = read_json(year.STATE)
    assert state['status'] == 'needs_verification'
    assert state['last_error'] == 'platform_verification_or_login_required'
    assert state['in_flight'] is not None
    assert not state.get('pause_reason')


def test_explicit_task_selection_ignores_earlier_unselected_task(offline, monkeypatch):
    state = read_json(year.STATE)
    selected = state['tasks'][0]
    selected['order'] = 9
    other = year.task('人机', datetime(2025, 10, 26, tzinfo=year.TZ), datetime(2025, 11, 1, tzinfo=year.TZ), 0)
    state['tasks'].append(other)
    year.checkpoint(state)
    async def fetch(_page, url):
        assert url == year.make_url(selected)
        return sample_result()
    monkeypatch.setattr(year, 'fetch_page', fetch)
    run_collect(task_id=[selected['id']], max_pages=1)
    result = read_json(year.STATE)
    assert result['status'] == 'paused'
    assert result['request_count'] == 1
    assert result['tasks'][0]['pages'] == 1
    assert result['tasks'][1]['pages'] == 0


@pytest.mark.parametrize('ids', [[], ['missing'], 'not-a-list'])
def test_invalid_task_selection_cannot_fall_back_to_global_queue(offline, ids):
    before = year.STATE.read_bytes()
    with pytest.raises(ValueError, match='task_id'):
        run_collect(task_id=ids, max_pages=1)
    assert year.STATE.read_bytes() == before
    assert offline.events == []


def test_selected_resolved_tasks_pause_without_claiming_global_completion(offline):
    state = read_json(year.STATE)
    selected = state['tasks'][0]
    selected['status'] = 'visible_end'
    year.checkpoint(state)
    run_collect(task_id=[selected['id']])
    result = read_json(year.STATE)
    assert result['status'] == 'paused'
    assert result['pause_reason'] == 'selected_tasks_exhausted'
    assert result['request_count'] == 0


def assert_one_committed_page(state):
    assert state['status'] == 'visible_search_exhausted'
    assert state['in_flight'] is None
    assert state['request_count'] == 1
    assert state['tasks'][0]['status'] == 'visible_end'
    assert state['tasks'][0]['pages'] == state['tasks'][0]['posts'] == 1
    assert state['saved_observations'] == 1
    assert len(db_rows()) == 1


@pytest.mark.parametrize('retry_interrupted', [False, True])
def test_saved_receipt_replays_without_fetch_and_keeps_observed_time(
        offline, retry_interrupted):
    receipt = prepare_inflight()
    original = receipt.read_bytes()
    run_collect(retry_interrupted=retry_interrupted)
    state = read_json(year.STATE)
    assert_one_committed_page(state)
    assert state['last_committed_attempt'] == ATTEMPT
    assert state['imported_posts'] == 1 and state['existing_posts'] == 0
    assert receipt.read_bytes() == original
    row = db_rows()[0]
    assert row['collected_at'] == OBSERVED
    assert json.loads(row['metadata'])['annual_last_observed_at'] == OBSERVED
    assert read_jsonl(offline.folder / 'observations.jsonl')[0]['attempt_id'] == ATTEMPT
    assert read_jsonl(offline.folder / 'pages.jsonl')[0]['attempt_id'] == ATTEMPT
    assert offline.events.count('close_page') == 1


def test_unconfirmed_request_refuses_without_explicit_retry(offline):
    prepare_inflight(receipt=False)
    before = read_json(year.STATE)['in_flight']
    run_collect()
    state = read_json(year.STATE)
    assert state['status'] == 'interrupted'
    assert state['last_error'] == 'unconfirmed_request_requires_explicit_retry'
    assert state['in_flight'] == before
    assert state['request_count'] == 1 and state['tasks'][0]['pages'] == 0
    assert not state.get('unconfirmed_requests')
    assert db_rows() == []
    assert not (offline.folder / 'observations.jsonl').exists()


@pytest.mark.parametrize('status', ['interrupted', 'needs_verification'])
def test_explicit_retry_refetches_only_the_unconfirmed_page(offline, monkeypatch, status):
    prepare_inflight(receipt=False, status=status)
    previous = read_json(year.STATE)['in_flight']
    calls = []

    async def fetch(page, url):
        calls.append(url)
        assert len(calls) == 1 and page is offline.page
        durable = read_json(year.STATE)
        assert durable['request_count'] == 2
        assert durable['unconfirmed_requests'] == 1
        assert durable['in_flight']['id'] != previous['id']
        assert durable['in_flight']['page'] == previous['page']
        assert url == previous['url'] == durable['in_flight']['url']
        return sample_result()

    monkeypatch.setattr(year, 'fetch_page', fetch)
    run_collect(retry_interrupted=True, resume_after_login=(status == 'needs_verification'))
    state = read_json(year.STATE)
    assert len(calls) == 1
    assert state['in_flight'] is None and state['request_count'] == 2
    assert state['status'] == 'visible_search_exhausted'
    assert state['tasks'][0]['pages'] == 1 and len(db_rows()) == 1
    assert not (offline.folder / 'responses' / f'{ATTEMPT}.json').exists()


@pytest.mark.parametrize('initialize_only', [False, True])
@pytest.mark.parametrize('retry_interrupted', [False, True])
def test_needs_verification_gate_precedes_browser_and_replay(
        offline, initialize_only, retry_interrupted):
    prepare_inflight(status='needs_verification')
    before = year.STATE.read_bytes()
    with pytest.raises(RuntimeError, match='--resume-after-login'):
        run_collect(initialize_only=initialize_only, retry_interrupted=retry_interrupted)
    assert year.STATE.read_bytes() == before
    assert offline.events == []
    assert db_rows() == []


def test_explicit_login_resume_replays_confirmed_receipt_without_fetch(offline):
    prepare_inflight(status='needs_verification')
    run_collect(resume_after_login=True)
    assert_one_committed_page(read_json(year.STATE))


def test_login_resume_alone_does_not_authorize_unconfirmed_refetch(offline):
    prepare_inflight(receipt=False, status='needs_verification')
    run_collect(resume_after_login=True)
    state = read_json(year.STATE)
    assert state['status'] == 'interrupted'
    assert state['last_error'] == 'unconfirmed_request_requires_explicit_retry'
    assert state['in_flight']['id'] == ATTEMPT
    assert state['request_count'] == 1 and db_rows() == []


@pytest.mark.parametrize('error, expected_status, expected_error', [
    ('platform_verification_or_login_required', 'needs_verification',
     'platform_verification_or_login_required'),
    ('navigation failed net::ERR_CONNECTION_RESET', 'interrupted',
     'network_ERR_CONNECTION_RESET'),
])
def test_fetch_failure_persists_intent_and_next_run_does_not_fetch(
        offline, monkeypatch, error, expected_status, expected_error):
    calls = []

    async def fetch(_page, _url):
        calls.append(1)
        assert len(calls) == 1
        assert read_json(year.STATE)['in_flight']['page'] == 1
        raise RuntimeError(error)

    monkeypatch.setattr(year, 'fetch_page', fetch)
    run_collect()
    state = read_json(year.STATE)
    assert state['status'] == expected_status and state['last_error'] == expected_error
    assert state['request_count'] == 1 and state['in_flight']
    assert not (offline.folder / 'responses').exists()
    monkeypatch.setattr(year, 'fetch_page', offline.forbidden_fetch)
    if expected_status == 'needs_verification':
        with pytest.raises(RuntimeError, match='--resume-after-login'):
            run_collect(retry_interrupted=True)
    else:
        run_collect()
    assert len(calls) == 1 and db_rows() == []


@pytest.mark.parametrize('through_main', [False, True], ids=['collect', 'windows-main'])
@pytest.mark.parametrize('status', ['needs_verification', 'paused'])
def test_page_close_failure_preserves_stop_state(offline, monkeypatch, status, through_main):
    if through_main and sys.platform != 'win32':
        pytest.skip('main() uses the actual Windows campaign lock')
    calls = []

    async def close_failure():
        raise RuntimeError('offline_page_close_failure')

    async def denied_fetch(_page, _url):
        calls.append(1)
        assert len(calls) == 1
        raise RuntimeError('platform_http_429')

    monkeypatch.setattr(offline.page, 'close', close_failure)
    if status == 'needs_verification':
        monkeypatch.setattr(year, 'fetch_page', denied_fetch)
    else:
        # The campaign root is the fixture's temp directory, never the live STOP.
        (offline.folder / 'STOP').write_text('offline fixture', encoding='utf-8')
    with pytest.raises(RuntimeError, match='offline_page_close_failure'):
        if through_main:
            monkeypatch.setattr(sys, 'argv', ['offline-close-failure'])
            year.main()
        else:
            run_collect()
    state = read_json(year.STATE)
    assert state['status'] == status
    assert db_rows() == []
    if status == 'needs_verification':
        assert calls == [1] and state['request_count'] == 1 and state['in_flight']
        assert state['last_error'] == 'platform_http_429'
        before = year.STATE.read_bytes()
        monkeypatch.setattr(year, 'fetch_page', offline.forbidden_fetch)
        with pytest.raises(RuntimeError, match='--resume-after-login'):
            run_collect(retry_interrupted=True)
        assert year.STATE.read_bytes() == before
    else:
        assert calls == [] and state['request_count'] == 0
        assert state['last_error'] is None


def install_power_loss(patch, point):
    """Suppress finally's checkpoint too, modeling durable disk at abrupt death.

    A normal Python exception alone is not a power-loss simulation: collect's
    finally block would otherwise save partially changed in-memory state.
    """
    atomic, checkpoint = year.atomic_json, year.checkpoint
    importer, advance = year.import_records, year.advance_task
    lost_power = False

    def crash():
        nonlocal lost_power
        lost_power = True
        raise SimulatedCrash(point)

    def write(path, value):
        atomic(path, value)
        if point == 'after_receipt' and path.parent.name == 'responses':
            crash()

    def save(state):
        if lost_power:
            raise SimulatedCrash(point)
        checkpoint(state)
        if point == 'after_checkpoint' and state.get('last_committed_attempt'):
            crash()

    def import_records(records, **kwargs):
        if point == 'before_import':
            crash()
        counts = importer(records, **kwargs)
        if point == 'after_import':
            crash()
        return counts

    def advance_task(*args):
        advance(*args)
        if point == 'after_advance':
            crash()

    patch.setattr(year, 'atomic_json', write)
    patch.setattr(year, 'checkpoint', save)
    patch.setattr(year, 'import_records', import_records)
    patch.setattr(year, 'advance_task', advance_task)


@pytest.mark.parametrize('point', [
    'after_receipt', 'before_import', 'after_import', 'after_advance', 'after_checkpoint',
])
def test_durable_crash_boundaries_recover_one_db_identity_without_refetch(
        offline, monkeypatch, point):
    calls = []

    async def fetch(_page, url):
        calls.append(url)
        assert len(calls) == 1
        assert read_json(year.STATE)['in_flight']['url'] == url
        return sample_result()

    with monkeypatch.context() as fault:
        fault.setattr(year, 'fetch_page', fetch)
        install_power_loss(fault, point)
        with pytest.raises(SimulatedCrash, match=point):
            run_collect()
    before = read_json(year.STATE)
    receipts = list((offline.folder / 'responses').glob('*.json'))
    assert len(receipts) == 1
    receipt = read_json(receipts[0])
    assert 'date_href' not in receipt['result']['posts'][0]
    assert receipt['observed_at'] == OBSERVED
    assert len(db_rows()) == (0 if point in {'after_receipt', 'before_import'} else 1)
    if point == 'after_checkpoint':
        assert before['in_flight'] is None and before['tasks'][0]['pages'] == 1
    else:
        assert before['in_flight']['id'] == receipt['attempt_id']
        assert before['tasks'][0]['pages'] == 0
    run_collect()  # The fixture's forbidden_fetch is restored here.
    state = read_json(year.STATE)
    assert_one_committed_page(state)
    assert state['last_committed_attempt'] == receipt['attempt_id']
    assert len(calls) == 1
    assert {row['source_id'] for row in db_rows()} == {'100000001'}
    # Raw append-only observations may repeat an attempt after replay; durable
    # source identities and task advancement above must still be exactly once.
    observations = read_jsonl(offline.folder / 'observations.jsonl')
    assert {row['attempt_id'] for row in observations} == {receipt['attempt_id']}
    assert all('date_href' not in row['post'] for row in observations)
    pages = read_jsonl(offline.folder / 'pages.jsonl')
    assert {row['attempt_id'] for row in pages} == {receipt['attempt_id']}


def test_crash_before_receipt_replace_preserves_unconfirmed_intent(offline, monkeypatch):
    replace = year.os.replace

    async def fetch(_page, _url):
        return sample_result()

    def before_replace(source, destination):
        if Path(destination).parent.name == 'responses':
            assert Path(source).exists()
            raise SimulatedCrash('before_receipt_replace')
        return replace(source, destination)

    with monkeypatch.context() as fault:
        fault.setattr(year, 'fetch_page', fetch)
        fault.setattr(year.os, 'replace', before_replace)
        with pytest.raises(SimulatedCrash, match='before_receipt_replace'):
            run_collect()
    state = read_json(year.STATE)
    receipt = offline.folder / 'responses' / f"{state['in_flight']['id']}.json"
    assert not receipt.exists()
    assert receipt.with_suffix('.json.tmp').exists()
    run_collect()
    state = read_json(year.STATE)
    assert state['last_error'] == 'unconfirmed_request_requires_explicit_retry'
    assert state['request_count'] == 1 and db_rows() == []


def test_import_counter_survives_db_commit_before_state_commit(offline, monkeypatch):
    async def fetch(_page, _url):
        return sample_result()

    with monkeypatch.context() as fault:
        fault.setattr(year, 'fetch_page', fetch)
        install_power_loss(fault, 'after_import')
        with pytest.raises(SimulatedCrash):
            run_collect()
    assert len(db_rows()) == 1 and read_json(year.STATE)['imported_posts'] == 0
    run_collect()
    state = read_json(year.STATE)
    assert_one_committed_page(state)
    assert state['imported_posts'] == 1 and state['existing_posts'] == 0


def test_exception_after_advance_reconciles_receipt_before_declaring_exhaustion(
        offline, monkeypatch):
    advance = year.advance_task

    async def fetch(_page, _url):
        return sample_result()

    def fail_after_advance(*args):
        advance(*args)
        raise SimulatedCrash('after_advance_with_finally')

    with monkeypatch.context() as fault:
        fault.setattr(year, 'fetch_page', fetch)
        fault.setattr(year, 'advance_task', fail_after_advance)
        with pytest.raises(SimulatedCrash):
            run_collect()
    crashed = read_json(year.STATE)
    assert crashed['tasks'][0]['status'] == 'pending' and crashed['in_flight']
    assert crashed['tasks'][0]['pages'] == crashed['saved_observations'] == 0
    run_collect()
    state = read_json(year.STATE)
    assert_one_committed_page(state)
    assert state['imported_posts'] == 1 and state['existing_posts'] == 0


@pytest.mark.parametrize('point', ['after_advance', 'before_page_checkpoint'])
def test_interruption_before_page_commit_does_not_skip_or_refetch_page(
        offline, monkeypatch, point):
    first_task = read_json(year.STATE)['tasks'][0]
    first_url = year.make_url(first_task)
    second_url = year.make_url(dict(first_task, page=2))
    calls = []
    first = sample_result()
    first['next'] = second_url

    async def fetch_first(_page, url):
        calls.append(url)
        assert calls == [first_url]
        return deepcopy(first)

    checkpoint, advance = year.checkpoint, year.advance_task

    def advance_then_fail(*args):
        advance(*args)
        raise SimulatedCrash(point)

    def checkpoint_or_fail(state):
        if state.get('last_committed_attempt'):
            raise SimulatedCrash(point)
        checkpoint(state)

    with monkeypatch.context() as fault:
        fault.setattr(year, 'fetch_page', fetch_first)
        if point == 'after_advance':
            fault.setattr(year, 'advance_task', advance_then_fail)
        else:
            fault.setattr(year, 'checkpoint', checkpoint_or_fail)
        with pytest.raises(SimulatedCrash, match=point):
            run_collect()
    crashed = read_json(year.STATE)
    assert crashed['in_flight']['page'] == crashed['tasks'][0]['page'] == 1
    assert crashed['tasks'][0]['pages'] == crashed['saved_observations'] == 0
    assert crashed['imported_posts'] == 0 and len(db_rows()) == 1

    async def fetch_second(_page, url):
        calls.append(url)
        assert calls == [first_url, second_url]
        # Page 1 was replayed and durably advanced without another fetch.
        current = read_json(year.STATE)
        assert current['tasks'][0]['page'] == 2 and current['tasks'][0]['pages'] == 1
        assert current['saved_observations'] == current['imported_posts'] == 1
        second = sample_result()
        second['posts'][0]['id'] = '100000002'
        return second

    monkeypatch.setattr(year, 'fetch_page', fetch_second)
    run_collect()
    state = read_json(year.STATE)
    assert calls == [first_url, second_url]
    assert state['status'] == 'visible_search_exhausted' and state['in_flight'] is None
    assert state['request_count'] == state['tasks'][0]['pages'] == 2
    assert state['saved_observations'] == state['imported_posts'] == 2
    assert state['existing_posts'] == 0 and len(db_rows()) == 2
    assert state['tasks'][0]['error'] is None


def sample_record():
    record, reason = year.to_record(sample_result()['posts'][0], '人机', ('人机',), OBSERVED)
    assert reason is None
    return record


def ledger_rows():
    with closing(store.connect()) as con:
        if not con.execute("SELECT name FROM sqlite_master WHERE name='weibo_year_import_attempts'").fetchone():
            return []
        return [dict(row) for row in con.execute('SELECT * FROM weibo_year_import_attempts')]


def test_attempt_ledger_reuses_counts_without_reapplying_post(offline):
    record = sample_record()
    assert year.import_records([record], attempt_id=ATTEMPT) == {
        'imported_posts': 1, 'existing_posts': 0}
    original_row = db_rows()[0]
    observed_meta = json.loads(record['metadata'])
    observed_meta['annual_last_observed_at'] = '2026-10-26T02:00:00+08:00'
    changed = dict(record, text=record['text'] + ' modified synthetic content', likes=99,
                   collected_at=observed_meta['annual_last_observed_at'],
                   metadata=json.dumps(observed_meta))
    assert year.import_records([changed], attempt_id=ATTEMPT) == {
        'imported_posts': 1, 'existing_posts': 0}
    assert db_rows()[0] == original_row
    assert year.import_records([changed], attempt_id='b' * 32) == {
        'imported_posts': 0, 'existing_posts': 1}
    updated = db_rows()[0]
    assert updated['text'] == changed['text'] and updated['likes'] == 99
    assert json.loads(updated['metadata'])['annual_last_observed_at'] == observed_meta['annual_last_observed_at']
    # Replaying the older receipt must not erase the newer annual observation.
    assert year.import_records([record], attempt_id=ATTEMPT)['imported_posts'] == 1
    assert db_rows()[0] == updated
    assert len(ledger_rows()) == 2


def test_attempt_ledger_counts_a_preexisting_external_import_as_existing(offline):
    record = sample_record()
    external_meta = {key: value for key, value in json.loads(record['metadata']).items()
                     if not key.startswith('annual_')}
    external = dict(record, batch='offline-external', metadata=json.dumps(external_meta))
    assert year.save_matched([external]) == {'imported_posts': 1, 'existing_posts': 0}
    assert ledger_rows() == []  # Default monthly imports never create a ledger.
    expected = {'imported_posts': 0, 'existing_posts': 1}
    assert year.import_records([record], attempt_id=ATTEMPT) == expected
    assert year.import_records([record], attempt_id=ATTEMPT) == expected
    assert len(db_rows()) == len(ledger_rows()) == 1
    row = db_rows()[0]
    assert row['batch'] == 'offline-external'
    assert json.loads(row['metadata'])['annual_campaign'] == year.CAMPAIGN
    assert json.loads(row['metadata'])['annual_last_observed_at'] == OBSERVED


def test_ledger_insert_failure_rolls_back_post_and_attempt_together(offline, monkeypatch):
    connect = store.connect

    class FailLedgerInsert:
        def __init__(self):
            self.con = connect()

        def __enter__(self):
            self.con.__enter__()
            return self

        def __exit__(self, *args):
            try:
                return self.con.__exit__(*args)
            finally:
                self.con.close()

        def execute(self, sql, *args):
            if sql.startswith('INSERT INTO weibo_year_import_attempts'):
                raise RuntimeError('offline_ledger_insert_failure')
            return self.con.execute(sql, *args)

    record = sample_record()
    with monkeypatch.context() as fault:
        fault.setattr(store, 'connect', FailLedgerInsert)
        with pytest.raises(RuntimeError, match='offline_ledger_insert_failure'):
            year.import_records([record], attempt_id=ATTEMPT)
    assert db_rows() == [] and ledger_rows() == []
    assert year.import_records([record], attempt_id=ATTEMPT) == {
        'imported_posts': 1, 'existing_posts': 0}
    assert len(db_rows()) == len(ledger_rows()) == 1


@pytest.mark.parametrize('same_attempt', [False, True])
def test_concurrent_annual_imports_serialize_count_decisions(offline, same_attempt):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    barrier = Barrier(2)
    record = sample_record()
    attempts = [ATTEMPT, ATTEMPT if same_attempt else 'b' * 32]

    def import_one(attempt):
        barrier.wait(timeout=5)
        return year.save_matched([record], annual_attempt_id=attempt)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(import_one, attempt) for attempt in attempts]
        counts = [future.result(timeout=10) for future in futures]
    assert len(db_rows()) == 1
    if same_attempt:
        assert counts == [{'imported_posts': 1, 'existing_posts': 0}] * 2
        assert len(ledger_rows()) == 1
    else:
        assert sum(row['imported_posts'] for row in counts) == 1
        assert sum(row['existing_posts'] for row in counts) == 1
        assert len(ledger_rows()) == 2


# Importing the runner is inert; every writable root and every possible collection
# entry point is replaced before calling main().  No shell, pipe, browser, or DB.
LOCK_CHILD = r'''
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from scripts import run_weibo_year as year
from backend import store
root = Path(sys.argv[2])
year.ROOT = store.ROOT = root
year.FOLDER = root / 'data' / 'weibo_year'
year.STATE = year.FOLDER / 'state.json'
store.DATA = root / 'data'
store.DB_PATH = store.DATA / 'offline.sqlite3'
store.CATALOG_PATH = store.DATA / 'catalog.json'
def forbidden(*args, **kwargs):
    raise AssertionError('Unexpected real collector entry in isolated lock child')
year.owned_browser = year.async_playwright = year.fetch_page = forbidden
store.init_db = store.connect = store.load_catalog = forbidden
async def collect(args):
    (root / 'child-entered-collect').write_text('offline', encoding='utf-8')
year.collect = collect
sys.argv = ['offline-lock-child', '--initialize-only']
try:
    year.main()
except (RuntimeError, OSError) as exc:
    (root / 'child-result.json').write_text(json.dumps({
        'type': type(exc).__name__, 'message': str(exc)}), encoding='utf-8')
    raise SystemExit(23)
(root / 'child-result.json').write_text('{"type": "success"}', encoding='utf-8')
'''


@pytest.mark.skipif(sys.platform != 'win32', reason='Actual Windows msvcrt byte-range lock')
def test_windows_main_lock_rejects_second_process_and_releases(offline, monkeypatch):
    results = []

    def contender():
        # Ordinary temp file handles are deliberately used instead of PIPE or
        # capture_output; each child is bounded and subprocess.run reaps it.
        with (offline.root / 'child-stdout.txt').open('ab') as out, \
                (offline.root / 'child-stderr.txt').open('ab') as err:
            return subprocess.run(
                [sys.executable, '-B', '-c', LOCK_CHILD, str(REPOSITORY), str(offline.root)],
                cwd=offline.root, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'},
                stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=15, check=False)

    async def holder(_args):
        result = contender()
        results.append(result.returncode)
        assert result.returncode == 23, read_json(offline.root / 'child-result.json')
        assert not (offline.root / 'child-entered-collect').exists()
        error = read_json(offline.root / 'child-result.json')
        # Windows can reject the preliminary read of the locked byte before the
        # runner reaches LK_NBLCK; either failure must prevent collect().
        assert error['type'] in {'PermissionError', 'RuntimeError', 'OSError'}
        if error['type'] == 'RuntimeError':
            assert error['message'] == 'Annual campaign is already running'

    monkeypatch.setattr(year, 'collect', holder)
    monkeypatch.setattr(sys, 'argv', ['offline-lock-holder', '--initialize-only'])
    before = year.STATE.read_bytes()
    year.main()  # The pytest process holds the real temporary campaign lock.
    assert results == [23] and year.STATE.read_bytes() == before
    after_release = contender()
    assert after_release.returncode == 0
    assert read_json(offline.root / 'child-result.json') == {'type': 'success'}
    assert (offline.root / 'child-entered-collect').read_text(encoding='utf-8') == 'offline'
    assert (offline.folder / 'runner.lock').read_bytes() == b'0'
    assert db_rows() == [] and offline.events == []
