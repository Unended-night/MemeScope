"""Offline private-safe campaign post index. No body, author or crawler APIs."""
import argparse
import csv
import io
import json
import re
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = timezone(timedelta(hours=8))
LOWER = datetime(2026, 9, 25, tzinfo=LOCAL).astimezone(timezone.utc)
UPPER = datetime(2026, 10, 25, tzinfo=LOCAL).astimezone(timezone.utc)
METRICS = ('likes', 'comments', 'shares', 'views')
FIELDS = ('source_id', 'url', 'published_at_utc', 'published_at_shanghai', 'observed_query_keywords', *METRICS)


def aware(raw):
    try:
        stamp = datetime.fromisoformat(raw)
        return stamp.astimezone(timezone.utc) if stamp.utcoffset() is not None else None
    except (TypeError, ValueError, OverflowError):
        return None


def read_state(path, campaign):
    raw = path.read_bytes()
    state = json.loads(raw)
    if (state.get('id') != campaign or state.get('version') != 1
            or state.get('start_date') != '2026-09-25' or state.get('end_date') != '2026-10-24'
            or state.get('time_zone') != 'Asia/Shanghai'):
        raise ValueError('invalid_campaign_state')
    return state, raw


def rows_for_snapshot(state, db):
    observed = {}
    for query in state['queries']:
        for ident, raw in query['observations'].items():
            stamp = aware(raw)
            if not re.fullmatch(r'[0-9]{1,32}', str(ident)) or not stamp or not LOWER <= stamp < UPPER:
                continue
            prior = observed.get(ident)
            if prior and prior[0] != stamp:
                raise ValueError('conflicting_observation_dates')
            observed.setdefault(ident, (stamp, set()))[1].add(query['keyword'])
    rows = {}
    sql = "SELECT source_id,published_at,url,likes,comments,shares,views,metadata FROM records WHERE data_mode='real' AND platform='wb' AND kind='post' ORDER BY id"
    for row in db.execute(sql):
        ident, stamp = row['source_id'], aware(row['published_at'])
        member = observed.get(ident)
        if not member or not stamp or stamp != member[0] or not LOWER <= stamp < UPPER:
            continue
        if row['url'] != 'https://m.weibo.cn/detail/' + ident:
            raise ValueError('untrusted_source_url')
        if ident in rows:
            continue
        try:
            metadata = json.loads(row['metadata'])
            missing = metadata.get('metrics_missing', list(METRICS)) if isinstance(metadata, dict) else list(METRICS)
        except (TypeError, ValueError):
            missing = list(METRICS)
        if not isinstance(missing, list) or any(not isinstance(x, str) or x not in METRICS for x in missing):
            missing = list(METRICS)
        rows[ident] = {'source_id': ident, 'url': 'https://m.weibo.cn/detail/' + ident,
                       'published_at_utc': stamp.isoformat(), 'published_at_shanghai': stamp.astimezone(LOCAL).isoformat(),
                       'observed_query_keywords': json.dumps(sorted(member[1]), ensure_ascii=False)}
        for metric in METRICS:
            value = row[metric]
            rows[ident][metric] = value if metric not in missing and isinstance(value, int) and not isinstance(value, bool) and value >= 0 else ''
    return [rows[ident] for ident in sorted(rows, key=lambda ident: (rows[ident]['published_at_utc'], ident))]


def export_campaign(campaign, *, data=None, db_path=None, output=None, attempts=3, delay=0.2):
    """Write only after a single read-only DB snapshot has stable state brackets."""
    data = Path(data) if data is not None else ROOT / 'data'
    db_path = Path(db_path) if db_path is not None else data / 'memescope.sqlite3'
    output = Path(output) if output is not None else ROOT / 'artifacts' / 'window-month-post-index.csv'
    if not isinstance(campaign, str) or not re.fullmatch(r'[a-f0-9]{32}', campaign):
        return {'export_status': 'FAIL', 'failure_code': 'invalid_campaign_id'}
    if not isinstance(attempts, int) or isinstance(attempts, bool) or not 1 <= attempts <= 3:
        return {'export_status': 'FAIL', 'failure_code': 'invalid_attempt_limit'}
    state_path = data / 'crawler' / 'windows' / campaign / 'state.json'
    if not state_path.resolve().is_relative_to((data / 'crawler' / 'windows').resolve()):
        return {'export_status': 'FAIL', 'failure_code': 'invalid_state_path'}
    for attempt in range(attempts):
        try:
            state, before = read_state(state_path, campaign)
            with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                db.execute('PRAGMA query_only=ON')
                db.execute('BEGIN')
                db.execute('SELECT COUNT(*) FROM records').fetchone()
                rows = rows_for_snapshot(state, db)
                if state_path.read_bytes() != before:
                    rows = None
            if rows is not None:
                buffer = io.StringIO(newline='')
                writer = csv.DictWriter(buffer, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
                # Observe existing output before replacing it; no raw content printed.
                if output.exists():
                    output.read_bytes()
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(buffer.getvalue(), encoding='utf-8-sig', newline='')
                return {'export_status': 'PASS', 'rows': len(rows), 'snapshot_attempts': attempt + 1,
                        'snapshot_consistency': 'stable_read_only_snapshot', 'window_complete': False}
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            pass  # Do not disclose raw exceptions, metadata, bodies or logs.
        if attempt + 1 < attempts:
            time.sleep(delay)
    return {'export_status': 'INCONCLUSIVE', 'snapshot_attempts': attempts,
            'snapshot_consistency': 'active_snapshot_not_consistent', 'window_complete': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', required=True)
    args = parser.parse_args()
    result = export_campaign(args.campaign)
    print(json.dumps(result, ensure_ascii=True))
    return {'PASS': 0, 'FAIL': 1, 'INCONCLUSIVE': 2}[result['export_status']]


if __name__ == '__main__':
    sys.exit(main())
