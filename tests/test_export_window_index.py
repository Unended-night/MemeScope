"""Synthetic private-safe export regressions; no live DB or platform access."""
import csv
import json
import sqlite3
import pytest
from scripts import export_window_index as index

CID = 'a' * 32
STAMP = '2026-10-01T00:00:00+00:00'


@pytest.fixture
def fixture(tmp_path):
    data, dbpath, output = tmp_path / 'data', tmp_path / 'db.sqlite3', tmp_path / 'index.csv'
    state = {'id': CID, 'version': 1, 'start_date': '2026-09-25', 'end_date': '2026-10-24',
             'time_zone': 'Asia/Shanghai', 'queries': [{'keyword': 'termA', 'observations': {}},
                                                    {'keyword': 'termB', 'observations': {}}]}
    path = data / 'crawler' / 'windows' / CID / 'state.json'
    path.parent.mkdir(parents=True)
    def save():
        path.write_text(json.dumps(state), encoding='utf-8')
    save()
    with sqlite3.connect(dbpath) as con:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute('CREATE TABLE records (id TEXT, source_id TEXT, published_at TEXT, url TEXT, likes INTEGER, comments INTEGER, shares INTEGER, views INTEGER, metadata TEXT, data_mode TEXT, platform TEXT, kind TEXT, text TEXT, username TEXT, user_id TEXT)')
    def add(ident, stamp=STAMP, mode='real', platform='wb', kind='post', missing=(), metrics=(0, 9, 2, 99), duplicate=False):
        with sqlite3.connect(dbpath) as con:
            con.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (ident + ('dup' if duplicate else ''), ident, stamp, 'https://m.weibo.cn/detail/' + ident,
                         *metrics, json.dumps({'metrics_missing': list(missing), 'cookie': 'PRIVATE_SENTINEL'}),
                         mode, platform, kind, 'PRIVATE_SENTINEL', 'PRIVATE_SENTINEL', 'PRIVATE_SENTINEL'))
    def run():
        save()
        result = index.export_campaign(CID, data=data, db_path=dbpath, output=output, delay=0)
        rows = list(csv.DictReader(output.open(encoding='utf-8-sig', newline=''))) if output.exists() else []
        return result, rows
    return state, add, run, path, dbpath, output


def test_privacy_metrics_membership_and_no_fixed_cap(fixture):
    state, add, run, _, _, output = fixture
    for i in range(1, 16):
        ident = str(i)
        state['queries'][0]['observations'][ident] = STAMP
        add(ident, missing=('comments', 'views') if i == 1 else ())
    state['queries'][1]['observations']['1'] = STAMP
    add('1', duplicate=True)
    result, rows = run()
    assert result['export_status'] == 'PASS' and result['rows'] == len(rows) == 15
    assert 'PRIVATE_SENTINEL' not in output.read_text(encoding='utf-8-sig')
    first = next(r for r in rows if r['source_id'] == '1')
    assert json.loads(first['observed_query_keywords']) == ['termA', 'termB']
    assert first['likes'] == '0' and first['shares'] == '2' and first['comments'] == first['views'] == ''
    assert first['published_at_shanghai'] == '2026-10-01T08:00:00+08:00'
    assert json.loads(next(r for r in rows if r['source_id'] == '2')['observed_query_keywords']) == ['termA']


def test_aware_matching_window_and_intersection(fixture):
    state, add, run, *_ = fixture
    for i in range(1, 10):
        state['queries'][0]['observations'][str(i)] = STAMP
    add('1')
    add('2', mode='demo')
    add('3', platform='xhs')
    add('4', kind='comment')
    add('5', stamp='2025-11-18T00:00:00+00:00')
    add('6', stamp='2026-10-01')
    add('7', stamp='2026-10-02T00:00:00+00:00')
    add('10')  # imported but not observed
    for ident, stamp in [('11', '2026-09-24T16:00:00+00:00'), ('12', '2026-10-24T16:00:00+00:00'), ('13', '2026-10-01')]:
        state['queries'][0]['observations'][ident] = stamp
        add(ident, stamp=STAMP if ident == '13' else stamp)
    result, rows = run()
    assert result['export_status'] == 'PASS'
    assert {r['source_id'] for r in rows} == {'1', '11'}


def test_readonly_pinned_snapshot(fixture, monkeypatch):
    state, add, run, _, _, _ = fixture
    state['queries'][0]['observations'] = {'1': STAMP, '2': STAMP}
    add('1')
    original = index.rows_for_snapshot
    def read(state, db):
        with pytest.raises(sqlite3.OperationalError):
            db.execute('DELETE FROM records')
        add('2')
        return original(state, db)
    monkeypatch.setattr(index, 'rows_for_snapshot', read)
    result, rows = run()
    assert result['export_status'] == 'PASS' and len(rows) == 1


def test_unstable_snapshot_keeps_existing_output_and_bounded_retry(fixture, monkeypatch):
    state, _, run, path, _, output = fixture
    output.write_text('previous-index', encoding='utf-8')
    calls, sleeps = [], []
    original = index.rows_for_snapshot
    def change(state, db):
        calls.append(True)
        path.write_text(json.dumps(state) + ' ' * len(calls), encoding='utf-8')
        return original(state, db)
    monkeypatch.setattr(index, 'rows_for_snapshot', change)
    monkeypatch.setattr(index.time, 'sleep', sleeps.append)
    result, _ = run()
    assert result['export_status'] == 'INCONCLUSIVE' and result['snapshot_attempts'] == 3
    assert len(calls) == 3 and len(sleeps) == 2
    assert output.read_text(encoding='utf-8') == 'previous-index'


def test_absent_db_not_created(fixture):
    state, _, _, _, dbpath, output = fixture
    absent = dbpath.parent / 'absent.sqlite3'
    result = index.export_campaign(CID, data=fixture[3].parents[3], db_path=absent, output=output, delay=0)
    assert result['export_status'] == 'INCONCLUSIVE' and not absent.exists() and not output.exists()
