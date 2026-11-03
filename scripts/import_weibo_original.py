"""Import original Weibo JSONL posts and count the requested month's word forms."""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_weibo_original import KEYWORDS
from backend import store

START = datetime(2026, 9, 24, 16, tzinfo=timezone.utc)
END = datetime(2026, 10, 24, 16, tzinfo=timezone.utc)
BASELINE = 'deb62ccef38a4cb1a496e7088d220f4e'


def in_window(record):
    value = record.get('published_at')
    if not value:
        return False
    try:
        date = datetime.fromisoformat(value)
        return date.tzinfo is not None and START <= date < END
    except (ValueError, TypeError):
        return False


def frequency_rows(records):
    unique = {r['source_id']: r for r in records if r.get('kind') == 'post' and in_window(r)}
    total = len(unique)
    rows = []
    for keyword in KEYWORDS:
        counts = [r['text'].count(keyword) for r in unique.values()]
        posts = sum(n > 0 for n in counts)
        rows.append({'keyword': keyword, 'posts_with_wordform': posts,
                     'wordform_occurrences': sum(counts), 'sample_posts': total,
                     'per_1000_sample_posts': round(1000 * posts / total, 6) if total else None})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--job', required=True)
    parser.add_argument('--native-exit', type=int)
    args = parser.parse_args()
    if not re.fullmatch('[a-f0-9]{32}', args.job):
        parser.error('invalid job id')
    folder = ROOT / 'data' / 'crawler' / args.job
    output = folder / 'output'
    raw_count = invalid = outside = 0
    selected = {}
    native_records = {}
    memberships = {}
    queries = set()
    for path in sorted(output.rglob('*.jsonl')):
        with path.open(encoding='utf-8-sig') as handle:
            for line in handle:
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                except json.JSONDecodeError:
                    invalid += 1
                    continue
                if not isinstance(raw, dict) or 'note_id' not in raw or 'comment_id' in raw:
                    invalid += 1
                    continue
                raw_count += 1
                query = raw.get('source_keyword')
                if query in KEYWORDS:
                    queries.add(query)
                record = store.normalize(raw, 'wb', mode='real', batch=args.job, kind_hint='post')
                if not record or not record['source_id'].isdigit() or not record['published_at']:
                    invalid += 1
                    continue
                if not in_window(record):
                    outside += 1
                    continue
                ident = record['source_id']
                memberships.setdefault(ident, set())
                if query in KEYWORDS:
                    memberships[ident].add(query)
                if ident not in native_records or len(record['text']) > len(native_records[ident]['text']):
                    native_records[ident], selected[ident] = record, raw
    imported = store.import_records([(raw, 'post') for raw in selected.values()], 'wb', mode='real', batch=args.job)
    allowed = set(native_records)
    state_path = ROOT / 'data' / 'crawler' / 'windows' / BASELINE / 'state.json'
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding='utf-8'))
        for query in state['queries']:
            for ident in query['observations']:
                allowed.add(ident)
                memberships.setdefault(ident, set()).add(query['keyword'])
    with store.connect() as con:
        corpus = {r['source_id']: dict(r) for r in con.execute(
            "SELECT * FROM records WHERE data_mode='real' AND platform='wb' AND kind='post'")
            if r['source_id'] in allowed and in_window(dict(r))}
    for ident, record in native_records.items():
        if ident not in corpus or len(record['text']) > len(corpus[ident]['text']):
            corpus[ident] = record
    rows = frequency_rows(corpus.values())
    artifacts = ROOT / 'artifacts'
    with (artifacts / 'weibo-original-frequency.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    fields = ['source_id', 'url', 'published_at_utc', 'observed_query_keywords', 'likes', 'comments', 'shares', 'views']
    with (artifacts / 'weibo-original-post-index.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for ident, record in sorted(corpus.items(), key=lambda item: (item[1]['published_at'], item[0])):
            missing = set(json.loads(record['metadata']).get('metrics_missing', []))
            writer.writerow({'source_id': ident, 'url': f'https://m.weibo.cn/detail/{ident}',
                'published_at_utc': record['published_at'],
                'observed_query_keywords': json.dumps(sorted(memberships.get(ident, set())), ensure_ascii=False),
                **{key: '' if key in missing else record.get(key) for key in ['likes','comments','shares','views']}})
    log_path = folder / 'native.log'
    attempted = set(queries)
    if log_path.exists():
        log_bytes = log_path.read_bytes()
        encoding = 'utf-16' if log_bytes.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        for line in log_bytes.decode(encoding, errors='replace').splitlines():
            line = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', line)
            marker = 'Current search keyword: '
            if marker in line:
                candidate = line.split(marker, 1)[1].strip()
                if candidate in KEYWORDS:
                    attempted.add(candidate)
    report = {'mode': 'original_mediacrawler_weibo', 'job_id': args.job,
              'checked_at': datetime.now(timezone.utc).isoformat(),
              'native_exit': args.native_exit, 'planned_keywords': 30,
              'attempted_keywords': sorted(attempted), 'queries_with_returned_posts': sorted(queries),
              'native_rows': raw_count, 'invalid_rows': invalid, 'outside_window_rows': outside,
              'native_window_unique_posts': len(native_records), 'union_sample_posts': len(corpus),
              'earliest_sample_at': min((r['published_at'] for r in corpus.values()), default=None),
              'latest_sample_at': max((r['published_at'] for r in corpus.values()), default=None),
              'import_result': imported, 'window_complete': False, 'global_frequency': None,
              'frequency_basis': 'literal_wordforms_in_collected_unique_month_window_posts',
              'includes_previous_window_sample': True}
    (artifacts / 'weibo-original-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
