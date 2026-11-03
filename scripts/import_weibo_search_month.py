"""Offline import of native weibo-search FEEDS and a literal-matching month sample.

Run: .venv/Scripts/python.exe -B scripts/import_weibo_search_month.py --job <32hex>
Only reads that job's output/*.jsonl, existing records and campaign observation IDs.
Does not import crawler SDKs, read logs/cookies/profiles, or make network requests.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from backend import store
from scripts.run_weibo_original import KEYWORDS

BASELINE = 'deb62ccef38a4cb1a496e7088d220f4e'
PREVIOUS_NATIVE = 'da1ada8c4df44424bdef6b6e63e3cee1'
START_DATE = date(2026, 9, 25)
END_DATE = date(2026, 10, 24)
# Shanghai is UTC+08:00 throughout this 2026 window; no tzdata dependency needed.
SHANGHAI = timezone(timedelta(hours=8), 'Asia/Shanghai')
METRICS = ('likes', 'comments', 'shares', 'views')
PRECISION = {'unknown': 0, 'day': 1, 'minute': 2, 'second': 3}


def publication(value, *, native=False, metadata=None):
    """Never invent an instant for a day. Native naive clock values assume Shanghai."""
    metadata = metadata or {}
    if metadata.get('published_precision') == 'day' and not value:
        value = metadata.get('published_date_shanghai')
    text = str(value or '').strip()
    empty = {'published_date_shanghai': None, 'published_at_utc': None,
             'precision': 'unknown'}
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', text):
        try:
            day = date.fromisoformat(text)
        except ValueError:
            return empty
        return dict(empty, published_date_shanghai=day.isoformat(), precision='day')
    if not text:
        return empty
    try:
        instant = datetime.fromisoformat(text.replace('Z', '+00:00'))
        if instant.tzinfo is None:
            if not native:
                return empty
            instant = instant.replace(tzinfo=SHANGHAI)
        local = instant.astimezone(SHANGHAI)
        precision = metadata.get('published_precision')
        if precision not in {'minute', 'second'}:
            precision = 'second' if re.search(r'[T ]\d{2}:\d{2}:\d{2}', text) else 'minute'
        return {'published_date_shanghai': local.date().isoformat(),
                'published_at_utc': instant.astimezone(timezone.utc).isoformat(),
                'precision': precision}
    except (ValueError, OverflowError):
        return empty


def in_window(record):
    day = record['publication']['published_date_shanghai']
    return day is not None and START_DATE.isoformat() <= day <= END_DATE.isoformat()


def read_metadata(record):
    try:
        value = json.loads(record.get('metadata') or '{}')
        return value if isinstance(value, dict) else {}
    except (ValueError, TypeError):
        return {}


def native_record(raw, job):
    if not isinstance(raw, dict) or not isinstance(raw.get('weibo'), dict):
        return None
    post = raw['weibo']
    ident, text = str(post.get('id') or ''), post.get('text')
    if not ident.isdigit() or not isinstance(text, str) or not text.strip():
        return None
    info = publication(post.get('created_at'), native=True)
    # Whitelist fields before normalization: no author, UID, profile or raw metadata.
    safe = {'id': ident, 'text': text,
            'likes': post.get('attitudes_count'), 'comments': post.get('comments_count'),
            'shares': post.get('reposts_count')}
    rec = store.normalize(safe, 'wb', mode='real', batch=job, kind_hint='post')
    rec['published_at'] = info['published_at_utc']
    rec['publication'] = info
    meta = read_metadata(rec)
    meta.update({'time_original': str(post.get('created_at') or '').strip(),
                 'time_missing': info['precision'] == 'unknown',
                 'published_date_shanghai': info['published_date_shanghai'],
                 'published_precision': info['precision'],
                 'sample_source': 'weibo-search/native FEEDS',
                 'weibo_search_created_at_original': str(post.get('created_at') or '').strip(),
                 'weibo_search_date_precision': info['precision'],
                 'weibo_search_published_date_shanghai': info['published_date_shanghai']})
    rec['metadata'] = json.dumps(meta, ensure_ascii=False)
    rec['url'] = f'https://m.weibo.cn/detail/{ident}'
    return rec


def stored_record(row):
    rec = dict(row)
    meta = read_metadata(rec)
    rec['publication'] = publication(rec.get('published_at'), metadata=meta)
    # Some legacy generic imports turn date-only inputs into naive midnight.
    # Recognize the original date instead of upgrading that synthetic clock.
    original = str(meta.get('time_original') or '').strip()
    if (not rec.get('published_at') or rec['publication']['precision'] == 'unknown') and re.fullmatch(r'\d{4}-\d{2}-\d{2}', original):
        rec['publication'] = publication(original)
        rec['published_at'] = None
    return rec


def merge_record(old, new):
    """One body per source ID, longer body preferred; known precise dates survive."""
    if old is None:
        return new
    result = dict(old)
    if len(new['text']) > len(old['text']):
        result['text'] = new['text']
    old_meta, new_meta = read_metadata(old), read_metadata(new)
    old_missing = set(old_meta.get('metrics_missing', METRICS))
    new_missing = set(new_meta.get('metrics_missing', METRICS))
    for metric in METRICS:
        if metric not in new_missing:
            result[metric] = new[metric]
    old_info, new_info = old['publication'], new['publication']
    if (old_info['precision'] == 'unknown' or
            (old_info['precision'] == 'day' and PRECISION[new_info['precision']] > 1)):
        result['publication'] = new_info
        result['published_at'] = new_info['published_at_utc']
        old_meta['time_original'] = new_meta.get('time_original', '')
    old_meta.update({key: value for key, value in new_meta.items() if key.startswith('weibo_search_')})
    chosen = result['publication']
    old_meta.update({'metrics_missing': [key for key in METRICS if key in old_missing & new_missing],
                     'published_date_shanghai': chosen['published_date_shanghai'],
                     'published_precision': chosen['precision'],
                     'time_missing': chosen['precision'] == 'unknown'})
    result['metadata'] = json.dumps(old_meta, ensure_ascii=False)
    return result


def baseline_ids(root):
    path = root / 'data' / 'crawler' / 'windows' / BASELINE / 'state.json'
    if not path.exists():
        return set()
    state = json.loads(path.read_text(encoding='utf-8'))
    return {str(ident) for query in state.get('queries', [])
            for ident in query.get('observations', {}) if str(ident).isdigit()}


def literal_counts(text):
    # Literal substring counts, independently non-overlapping for each word.
    # No aliases, semantic classification or search-query memberships added.
    return {word: text.count(word) for word in KEYWORDS if word in text}


def save_matched(records, annual_attempt_id=None):
    """Save rows, optionally committing annual replay counts in the same transaction.

    The default monthly-import behavior is unchanged. An annual attempt is a
    durable receipt UUID, not a source ID: replay returns its original counts
    without applying the rows again. BEGIN IMMEDIATE serializes the ledger check
    with other SQLite writers, so preexisting/new counts are never guessed from
    a separate preflight query.
    """
    if annual_attempt_id is not None and not re.fullmatch(r'[a-f0-9]{32}', annual_attempt_id):
        raise ValueError('annual_attempt_id must be 32 lowercase hexadecimal characters')
    counts = Counter()
    catalog = store.load_catalog()
    with store.connect() as con:
        if annual_attempt_id is not None:
            con.execute('BEGIN IMMEDIATE')
            con.execute('''CREATE TABLE IF NOT EXISTS weibo_year_import_attempts (
                attempt_id TEXT PRIMARY KEY, imported_posts INTEGER NOT NULL,
                existing_posts INTEGER NOT NULL)''')
            committed = con.execute(
                'SELECT imported_posts,existing_posts FROM weibo_year_import_attempts WHERE attempt_id=?',
                (annual_attempt_id,)).fetchone()
            if committed is not None:
                return dict(committed)
        for rec in records:
            values = {key: value for key, value in rec.items() if key != 'publication'}
            existing = con.execute('SELECT * FROM records WHERE id=?', (values['id'],)).fetchone()
            if existing:
                # Existing real timestamps must not be overwritten by any new observation.
                values = merge_record(stored_record(existing), rec)
                values.pop('publication', None)
                if stored_record(existing)['publication']['precision'] in {'minute', 'second'}:
                    values['published_at'] = existing['published_at']
                if annual_attempt_id is not None:
                    meta, observed_meta = read_metadata(values), read_metadata(rec)
                    meta.update({key: observed_meta[key] for key in
                                 ('annual_campaign', 'annual_last_observed_at') if key in observed_meta})
                    values['metadata'] = json.dumps(meta, ensure_ascii=False)
                con.execute('UPDATE records SET text=?,published_at=?,likes=?,comments=?,shares=?,views=?,metadata=? WHERE id=?',
                            (values['text'], values['published_at'], *(values[k] for k in METRICS),
                             values['metadata'], values['id']))
                counts['existing_posts'] += 1
                if existing['text'] == values['text']:
                    continue
                con.execute('DELETE FROM hits WHERE record_id=?', (values['id'],))
            else:
                keys = list(values)
                con.execute(f"INSERT INTO records ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})",
                            [values[key] for key in keys])
                counts['imported_posts'] += 1
            for match in store.find_matches(values['text'], catalog):
                con.execute('INSERT OR IGNORE INTO hits VALUES (?,?,?,?,?)',
                            (values['id'], match['meme_id'], match['term'], match['start'], match['end']))
        if annual_attempt_id is not None:
            con.execute('INSERT INTO weibo_year_import_attempts VALUES (?,?,?)',
                        (annual_attempt_id, counts['imported_posts'], counts['existing_posts']))
    return {key: counts[key] for key in ('imported_posts', 'existing_posts')}


def export_sample(root, candidates, matched, report):
    artifacts = root / 'artifacts'
    artifacts.mkdir(parents=True, exist_ok=True)
    word_posts, occurrences = Counter(), Counter()
    for rec in matched:
        counts = literal_counts(rec['text'])
        word_posts.update(counts.keys())
        occurrences.update(counts)
    fields = ['keyword', 'posts_with_wordform', 'wordform_occurrences',
              'matched_window_unique', 'all_window_candidates', 'per_1000_matched_posts']
    with (artifacts / 'weibo-month-matching-frequency.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for word in KEYWORDS:
            writer.writerow({'keyword': word, 'posts_with_wordform': word_posts[word],
                             'wordform_occurrences': occurrences[word],
                             'matched_window_unique': len(matched), 'all_window_candidates': len(candidates),
                             'per_1000_matched_posts': round(1000 * word_posts[word] / len(matched), 6) if matched else None})
    fields = ['source_id', 'url', 'published_date_shanghai', 'published_at_utc',
              'precision', 'matched_keywords', *METRICS]
    with (artifacts / 'weibo-month-matching-post-index.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for rec in sorted(matched, key=lambda r: (r['publication']['published_date_shanghai'], r['source_id'])):
            missing = set(read_metadata(rec).get('metrics_missing', METRICS))
            writer.writerow({'source_id': rec['source_id'], 'url': f"https://m.weibo.cn/detail/{rec['source_id']}",
                             **rec['publication'],
                             'matched_keywords': json.dumps(list(literal_counts(rec['text'])), ensure_ascii=False),
                             **{key: '' if key in missing else rec.get(key) for key in METRICS}})
    (artifacts / 'weibo-month-matching-report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


def run(job, root=None):
    if not re.fullmatch(r'[a-f0-9]{32}', job):
        raise ValueError('job must be 32 lowercase hexadecimal characters')
    root = Path(root or ROOT).resolve()
    output = root / 'data' / 'crawler' / job / 'output'
    if not output.is_dir():
        raise ValueError('job output directory does not exist')
    allowed = baseline_ids(root)
    store.init_db()
    unique = {}
    with store.connect() as con:
        for row in con.execute("SELECT * FROM records WHERE platform='wb' AND kind='post' AND data_mode='real'"):
            if row['source_id'] in allowed or row['batch'] in {PREVIOUS_NATIVE, job}:
                rec = stored_record(row)
                unique[rec['source_id']] = merge_record(unique.get(rec['source_id']), rec)
    legacy_count = len(unique)
    counts = Counter()
    files = sorted(output.glob('*.jsonl'))
    if not files:
        raise ValueError('job output has no native FEEDS *.jsonl files')
    for path in files:
        with path.open(encoding='utf-8-sig') as handle:
            for line in handle:
                if not line.strip():
                    continue
                counts['native_rows'] += 1
                try:
                    rec = native_record(json.loads(line), job)
                except (ValueError, TypeError):
                    rec = None
                if rec is None:
                    counts['invalid_rows'] += 1
                    continue
                if rec['publication']['precision'] == 'unknown':
                    counts['unknown_date_rows'] += 1
                elif not in_window(rec):
                    counts['outside_window_rows'] += 1
                if rec['source_id'] in unique:
                    counts['duplicate_source_rows'] += 1
                unique[rec['source_id']] = merge_record(unique.get(rec['source_id']), rec)
    candidates = [rec for rec in unique.values() if in_window(rec)]
    matched = [rec for rec in candidates if literal_counts(rec['text'])]
    imported = save_matched(matched)
    report = {'mode': 'weibo_search_offline_month_literal_matching', 'job_id': job,
              'exported_at_utc': datetime.now(timezone.utc).isoformat(),
              'earliest_matched_date_shanghai': min((r['publication']['published_date_shanghai'] for r in matched), default=None),
              'latest_matched_date_shanghai': max((r['publication']['published_date_shanghai'] for r in matched), default=None),
              'window_start_date': START_DATE.isoformat(), 'window_end_date_inclusive': END_DATE.isoformat(),
              'time_zone': 'Asia/Shanghai', 'planned_keywords': KEYWORDS,
              'legacy_and_existing_job_unique_posts': legacy_count, 'baseline_observed_source_ids': len(allowed),
              **{key: counts[key] for key in ('native_rows', 'invalid_rows', 'unknown_date_rows',
                                             'outside_window_rows', 'duplicate_source_rows')},
              'all_window_candidates': len(candidates), 'matched_window_unique': len(matched),
              'unmatched_window_candidates': len(candidates) - len(matched),
              'matched_precision_counts': dict(Counter(rec['publication']['precision'] for rec in matched)),
              'import_result': imported, 'window_complete': False, 'globalfreq': None,
              'frequency_basis': 'nonoverlapping_literal_substring_occurrences_per_keyword_in_unique_matching_posts',
              'denominator_scope': 'matched-window-unique',
              'candidate_scope': 'all-window-candidates',
              'limitations': ['Only collected public-search samples; visibility is inherited, not independently verified.',
                             'Native naive clock values assume Shanghai; day-only dates are not original timestamps.',
                             'Upstream HTML text cleaning and absent full-text nodes may truncate text.',
                             'Source-reported zero counts are preserved; upstream may already have converted missing labels to zero.',
                             'Unmatched or out-of-window stored records are retained, not deleted.']}
    export_sample(root, candidates, matched, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', required=True)
    args = parser.parse_args()
    report = run(args.job)
    print(json.dumps({'all_window_candidates': report['all_window_candidates'],
                      'matched_window_unique': report['matched_window_unique'],
                      'import_result': report['import_result'], 'window_complete': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
