"""Temporary SQLite/state/job fixtures only; no platform or collector access."""
import copy
import json
import sqlite3
import pytest
from backend import store, window_sampling as windows
from scripts import verify_window_month as audit

CID, JID = 'a' * 32, 'b' * 32
STAMP = '2026-10-01T00:00:00+00:00'


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    data, db = tmp_path / 'data', tmp_path / 'db.sqlite3'
    monkeypatch.setattr(store, 'DATA', data)
    monkeypatch.setattr(store, 'DB_PATH', db)
    monkeypatch.setattr(store, 'load_catalog', lambda: [{'id': 'term', 'aliases': ['fixtureword']}])
    store.init_db()
    queries = [{'keyword': 'fixtureword' if i == 0 else f'term{i}', 'meme_ids': ['term'] if i == 0 else [f'm{i}'],
                'source_rows': [i + 3], 'aliases_omitted': [], 'next_page': 2, 'pages_scanned': 1,
                'status': 'in_progress', 'outside_window': 0, 'unknown_dates': 0,
                'unknown_date_examples': [], 'seen_ids': [], 'observations': {}} for i in range(30)]
    state = {'version': 1, 'id': CID, 'start_date': '2026-09-25', 'end_date': '2026-10-24',
             'time_zone': 'Asia/Shanghai', 'source_count': 30, 'query_count': 30, 'created_at': STAMP,
             'status': 'running', 'warning': '', 'ordering': '', 'native_date_filter_verified': False,
             'jobs': [JID], 'queries': queries, 'inflight': None,
             'last_job_message': 'PRIVATE_SENTINEL'}
    job = {'id': JID, 'campaign_id': CID, 'collection_mode': 'window', 'platform': 'wb',
           'status': 'completed', 'created_at': '2026-10-25T01:00:00+00:00',
           'finished_at': '2026-10-25T01:03:00+00:00',
           'limits': {'max_comments': 0, 'request_budget': 12},
           'guard': {'requests': 12, 'comments': 0, 'risk': 'PRIVATE_SENTINEL'},
           'import_result': {'warnings': ['PRIVATE_SENTINEL']}}
    def save():
        path = data / 'crawler' / 'windows' / CID / 'state.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state), encoding='utf-8')
        for jid, value in owned_jobs.items():
            path = data / 'crawler' / jid / 'job.json'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value), encoding='utf-8')
    owned_jobs = {JID: job}
    save()
    def add(ident, stamp=STAMP, mode='real', kind='post', platform='wb', duplicate=False):
        raw = {'source_id': ident, 'id': ident, 'text': 'fixtureword fixtureword', 'published_at': stamp,
               'url': 'https://m.weibo.cn/detail/' + ident, 'kind': kind}
        store.import_records([(raw, '')], platform, mode, batch='2025pilot')
        if duplicate:
            with store.connect() as con:
                cols = [r[1] for r in con.execute('PRAGMA table_info(records)')]
                row = dict(con.execute('SELECT * FROM records WHERE source_id=?', (ident,)).fetchone())
                row['id'] = 'duplicate'
                con.execute(f"INSERT INTO records ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", [row[c] for c in cols])
    def run():
        save()
        return audit.audit_campaign(CID, data=data, db_path=db, delay=0)
    return state, job, owned_jobs, add, run, data, db, save


def test_n0_unknown_and_private_output(fixture):
    result = fixture[4]()
    assert result['audit_status'] == 'PASS'
    assert result['campaign']['statistics']['sample_denominator_posts'] == 0
    assert all(t['sample_per_1000'] is None for t in result['campaign']['statistics']['per_term'])
    assert 'PRIVATE_SENTINEL' not in json.dumps(result)
    assert result['campaign']['window_complete'] is False


def test_distinct_observed_imported_aware_window_not_batch(fixture):
    state, _, _, add, run, *_ = fixture
    state['queries'][0]['observations'] = {'1': STAMP, '2': STAMP, '3': STAMP, '4': STAMP,
                                         '5': STAMP, '6': STAMP, '7': STAMP, '8': '2026-10-01',
                                         '9': '2026-10-24T16:00:00+00:00', '10': '2026-09-24T16:00:00+00:00'}
    state['queries'][1]['observations'] = {'1': STAMP}
    add('1', duplicate=True)
    add('2', mode='demo')
    add('3', kind='comment')
    add('4', platform='xhs')
    add('5', stamp='2025-11-18T00:00:00+00:00')
    add('6', stamp='2026-10-01')
    add('8')
    add('9', stamp='2026-10-24T16:00:00+00:00')
    add('10', stamp='2026-09-24T16:00:00+00:00')
    add('11')  # imported, not campaign observed
    result = run()
    assert result['audit_status'] == 'PASS'
    assert result['campaign']['imported_observed_posts'] == 2
    term = result['campaign']['statistics']['per_term'][0]
    assert term['records_with_wordform'] == 2
    assert term['wordform_occurrences'] == 4
    assert term['sample_per_1000'] == 1000
    assert {s['source_id'] for s in result['source_examples']} == {'1', '10'}


@pytest.mark.parametrize('field,value,code', [('requests', 13, 'api_limit_exceeded'), ('requests', True, 'api_limit_exceeded'), ('comments', 1, 'comments_detected')])
def test_guard_failures(fixture, field, value, code):
    fixture[1]['guard'][field] = value
    result = fixture[4]()
    assert result['audit_status'] == 'FAIL' and result['failure_code'] == code


def test_missing_guard_not_fabricated_zero(fixture):
    del fixture[1]['guard']
    assert fixture[4]() ['audit_status'] == 'INCONCLUSIVE'


@pytest.mark.parametrize('gap,expected', [(59, 'FAIL'), (60, 'PASS')])
def test_finished_job_interval(fixture, gap, expected):
    job = copy.deepcopy(fixture[1])
    jid = 'c' * 32
    job.update(id=jid, created_at=f'2026-10-25T01:03:{gap:02d}+00:00' if gap == 59 else '2026-10-25T01:04:00+00:00', finished_at='2026-10-25T01:10:00+00:00')
    fixture[0]['jobs'].append(jid)
    fixture[2][jid] = job
    assert fixture[4]() ['audit_status'] == expected


def test_metadata_failure_no_private_values(fixture):
    fixture[3]('1')
    with sqlite3.connect(fixture[6]) as db:
        db.execute('UPDATE records SET metadata=?', (json.dumps({'username': 'PRIVATE_SENTINEL'}),))
    result = fixture[4]()
    assert result['failure_code'] == 'metadata_privacy_fields'
    assert 'PRIVATE_SENTINEL' not in json.dumps(result)


def test_changed_snapshot_bounded_and_no_false_pass(fixture, monkeypatch):
    sleeps = []
    monkeypatch.setattr(audit, 'unchanged', lambda paths: False)
    monkeypatch.setattr(audit.time, 'sleep', sleeps.append)
    result = fixture[4]()
    assert result['audit_status'] == 'INCONCLUSIVE' and result['snapshot_attempts'] == 3
    assert len(sleeps) == 2 and not result['verified_window_import_denominator']


def test_retries_once_and_stabilizes(fixture, monkeypatch):
    calls = iter([False, True])
    monkeypatch.setattr(audit, 'unchanged', lambda paths: next(calls))
    result = fixture[4]()
    assert result['audit_status'] == 'PASS' and result['snapshot_attempts'] == 2


def test_read_only_connection_and_same_db_snapshot(fixture, monkeypatch):
    state, _, _, add, run, _, dbpath, _ = fixture
    state['queries'][0]['observations'] = {'1': STAMP, '2': STAMP}
    add('1')
    with sqlite3.connect(dbpath) as con:
        con.execute('PRAGMA journal_mode=WAL')
    original = audit.inspect
    def inspect(state, jobs, db):
        with pytest.raises(sqlite3.OperationalError):
            db.execute('DELETE FROM records')
        add('2')  # concurrent importer commits after snapshot was pinned
        return original(state, jobs, db)
    monkeypatch.setattr(audit, 'inspect', inspect)
    before = (fixture[5] / 'crawler' / 'windows' / CID / 'state.json').read_bytes()
    result = run()
    assert result['audit_status'] == 'PASS' and result['campaign']['imported_observed_posts'] == 1
    assert before != b''
    assert (fixture[5] / 'crawler' / windows.WINDOWS.name / CID / 'state.json').exists()
