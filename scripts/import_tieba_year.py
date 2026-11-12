"""Offline, append-only import of explicitly selected Tieba receipt-v1 files.

No crawler imports/network, recursive discovery, database initialization or global
reindexing. Dry-run never opens a database. Apply requires an explicit existing
SQLite database; only new real/tieba identities and their literal hits are added.

Receipt contract::
    {"schema": "memescope.tieba.receipt.v1", "platform": "tieba",
     "batch": "tieba-20261104", "query": "人机",
     "collected_at": "2026-11-04T20:00:00+08:00", "records": [
       {"kind": "post", "source_id": "123", "thread_id": "123",
        "title": "标题", "text": "正文", "parent_id": "",
        "publication": {"value": 1767225600, "source": "first_floor.time"}}
     ]}

Comments use kind=comment, their own source_id and publication; thread_id is
mandatory. Native floor post_id is optional and retained in metadata, whereas
records.post_id is the enclosing thread ID, as required by the application's
existing relationships. Include observed thread/parent records in the selected
receipts (even outside the window) to ground context. Arbitrary context fields
and author/account metadata are never copied. Context is not matched for hits.

Usage: python -B scripts/import_tieba_year.py --receipt new-receipt.json
       Add --apply --db path/to/existing.sqlite3 only for an authorized import.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from backend import store

SCHEMA = 'memescope.tieba.receipt.v1'
START, END = date(2025, 10, 26), date(2026, 10, 25)
SHANGHAI = timezone(timedelta(hours=8), 'Asia/Shanghai')
TIME_SOURCES = {
    'post': {'first_floor.time', 'thread.create_time', 'thread.publication_text'},
    'comment': {'comment.time', 'comment.publication_text'},
}
PRECISION = {'unknown': 0, 'day': 1, 'minute': 2, 'second': 3,
             'millisecond': 4, 'fractional_second': 5}


def source_id(value):
    """No synthesized identity, float coercion, signed ID or bool-as-int."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return ''
    value = str(value)
    return value if re.fullmatch(r'[1-9][0-9]{0,31}', value) else ''


def publication(value, kind):
    """Accept only an explicit publication field, never last-reply/search time."""
    if (not isinstance(value, dict) or not isinstance(value.get('source'), str)
            or value['source'] not in TIME_SOURCES[kind]):
        return None
    raw = value.get('value')
    if isinstance(raw, bool) or not isinstance(raw, (str, int)):
        return None
    text = str(raw).strip()
    source_zone = value.get('timezone')
    if source_zone is not None and not isinstance(source_zone, str):
        return None
    try:
        if re.fullmatch(r'\d{10}|\d{13}', text):
            epoch = int(text)
            milliseconds = len(text) == 13
            point = datetime.fromtimestamp(epoch / (1000 if milliseconds else 1), timezone.utc)
            precision = 'millisecond' if milliseconds else 'second'
            source_zone = 'UTC'
        elif re.fullmatch(r'\d{4}-\d{2}-\d{2}', text):
            if source_zone not in {'Asia/Shanghai', '+08:00'}:
                return None
            day = date.fromisoformat(text)
            return {'published_at': None, 'published_date_shanghai': day.isoformat(),
                    'published_precision': 'day', 'source_timezone': 'Asia/Shanghai',
                    'time_original': text, 'time_source': value['source']}
        elif re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?', text):
            point = datetime.fromisoformat(text.replace('Z', '+00:00'))
            if point.tzinfo is None:
                if source_zone not in {'Asia/Shanghai', '+08:00'}:
                    return None
                point = point.replace(tzinfo=SHANGHAI)
                source_zone = 'Asia/Shanghai'
            else:
                source_zone = text[-6:] if not text.endswith('Z') else 'UTC'
            precision = ('fractional_second' if re.search(r':\d{2}\.\d+', text)
                         else 'second' if re.search(r'[ T]\d{2}:\d{2}:\d{2}', text) else 'minute')
        else:
            return None
        day = point.astimezone(SHANGHAI).date()
        return {'published_at': point.astimezone(timezone.utc).isoformat(),
                'published_date_shanghai': day.isoformat(), 'published_precision': precision,
                'source_timezone': source_zone, 'time_original': text,
                'time_source': value['source']}
    except (ValueError, OverflowError, OSError):
        return None


def _collected(value):
    if not isinstance(value, str):
        raise ValueError('receipt_collected_at_requires_explicit_timezone')
    try:
        point = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if point.tzinfo is None:
            raise ValueError('missing_timezone')
        return point.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError) as exc:
        raise ValueError('receipt_collected_at_requires_explicit_timezone') from exc


def _provenance(raw):
    """Only routing facts; no arbitrary nested values, headers or URLs."""
    if not isinstance(raw, dict):
        return {}
    result = {}
    if isinstance(raw.get('page'), int) and not isinstance(raw['page'], bool) and raw['page'] > 0:
        result['page'] = raw['page']
    if isinstance(raw.get('request_kind'), str) and raw['request_kind'] in {'thread_detail', 'thread_comments', 'sub_comments', 'html_detail', 'api_detail'}:
        result['request_kind'] = raw['request_kind']
    for key in ('thread_id', 'post_id'):
        if source_id(raw.get(key)):
            result[key] = source_id(raw[key])
    route = raw.get('route')
    if isinstance(route, str) and re.fullmatch(r'/c/f/(?:pb|frs)/[a-z_]+', route):
        result['route'] = route
    return result


def _record(raw, envelope, observation):
    if (not isinstance(raw, dict) or not isinstance(raw.get('kind'), str)
            or raw['kind'] not in TIME_SOURCES):
        return None, 'invalid_kind'
    kind = raw['kind']
    ident, thread = source_id(raw.get('source_id')), source_id(raw.get('thread_id'))
    if not ident or not thread or (kind == 'post' and ident != thread):
        return None, 'invalid_source_identity'
    parent_raw = raw.get('parent_id', '')
    parent = '' if parent_raw in ('', None, 0, '0') else source_id(parent_raw)
    post_raw = raw.get('post_id', '')
    native_post = '' if post_raw in ('', None) else source_id(post_raw)
    if (parent_raw not in ('', None, 0, '0') and not parent) or (post_raw not in ('', None) and not native_post):
        return None, 'invalid_relationship'
    if parent == ident or (kind == 'post' and parent):
        return None, 'invalid_relationship'
    url = raw.get('source_url', '')
    if url:
        if not isinstance(url, str) or re.search(r'[\x00-\x20\x7f\\]', url):
            return None, 'invalid_source_url'
        try:
            parsed = urlsplit(url)
            if (parsed.scheme not in {'http', 'https'} or parsed.hostname != 'tieba.baidu.com'
                    or parsed.username or parsed.password or parsed.port not in (None, 80, 443)
                    or parsed.path.rstrip('/') != f'/p/{thread}'):
                return None, 'invalid_source_url'
        except ValueError:
            return None, 'invalid_source_url'
    text, title = raw.get('text', ''), raw.get('title', '')
    if not isinstance(text, str) or not isinstance(title, str):
        return None, 'invalid_text'
    if kind == 'comment':
        title = ''  # A surrounding thread title is context, not comment text.
    if not text.strip() and not title.strip():
        return None, 'empty_text'
    safe = {'id': ident, 'source_id': ident, 'post_id': thread, 'parent_id': parent,
            'text': text, 'title': title, 'url': f'https://tieba.baidu.com/p/{thread}'}
    for key in ('likes', 'comments', 'shares', 'views', 'total_replay_num', 'sub_comment_count'):
        if isinstance(raw.get(key), (int, float, str)) and not isinstance(raw[key], bool):
            safe[key] = raw[key]
    rec = store.normalize(safe, 'tieba', mode='real', batch=envelope['batch'], kind_hint=kind)
    info = publication(raw.get('publication'), kind)
    rec['published_at'] = info['published_at'] if info else None
    rec['collected_at'], rec['query'] = envelope['collected_at'], envelope['query']
    meta = json.loads(rec['metadata'])
    meta.update(info or {'published_precision': 'unknown', 'published_date_shanghai': None})
    meta.update({'time_missing': info is None, 'sample_source': 'tieba-year/receipt-v1',
                 'thread_id': thread, 'tieba_post_id': native_post,
                 'annual_window': [START.isoformat(), END.isoformat()],
                 'observations': [observation], 'body_truncated': raw.get('body_truncated') is True
                 or len(text) > 100000 or len(rec['text']) >= 100000})
    if kind == 'post' and isinstance(raw.get('body_source'), str) and raw['body_source'] in {'first_floor', 'thread_title_only'}:
        meta['body_source'] = raw['body_source']
    elif kind == 'comment' and raw.get('body_source') == 'embedded_preview':
        meta['body_source'] = 'embedded_preview'
        meta['reply_collection_scope'] = 'preview_only'
    rec['metadata'] = meta  # Serialized only at the persistence boundary.
    if not info:
        reason = 'unknown_or_untrusted_publication'
    elif not START.isoformat() <= info['published_date_shanghai'] <= END.isoformat():
        reason = 'outside_window'
    else:
        reason = None
    return rec, reason


def _matches(text, catalog):
    # Keep all original definition IDs, including multiple definitions of one name.
    return [match for item in catalog for match in store.find_matches(text, [item])]


def _related(left, right):
    if left['post_id'] != right['post_id'] or left['id'] == right['id']:
        return False
    return (left['kind'] == 'post' or right['kind'] == 'post'
            or left['parent_id'] == right['source_id'] or right['parent_id'] == left['source_id'])


def _merge(left, right):
    """Merge observations of one identity; never invent composite body text."""
    lm, rm = left['metadata'], right['metadata']
    if left['post_id'] != right['post_id'] or (left['parent_id'] and right['parent_id'] and left['parent_id'] != right['parent_id']):
        raise ValueError('conflicting_source_relationship')
    ld, rd = lm.get('published_date_shanghai'), rm.get('published_date_shanghai')
    if ld and rd and ld != rd:
        raise ValueError('conflicting_source_publication_day')
    if lm.get('tieba_post_id') and rm.get('tieba_post_id') and lm['tieba_post_id'] != rm['tieba_post_id']:
        raise ValueError('conflicting_native_post_id')
    chosen = dict(right if len(right['text']) > len(left['text']) else left)
    meta = dict(chosen['metadata'])
    observations = lm['observations'] + [row for row in rm['observations'] if row not in lm['observations']]
    # Time is a separately observed fact; missing dates cannot erase known dates.
    time_record = max((left, right), key=lambda row: PRECISION[row['metadata']['published_precision']])
    for key in ('published_date_shanghai', 'published_precision', 'source_timezone', 'time_original', 'time_source', 'time_missing'):
        if key in time_record['metadata']:
            meta[key] = time_record['metadata'][key]
    chosen['published_at'] = time_record['published_at']
    chosen['parent_id'] = left['parent_id'] or right['parent_id']
    meta['tieba_post_id'] = lm['tieba_post_id'] or rm['tieba_post_id']
    meta['observations'] = observations
    chosen['metadata'] = meta
    return chosen


def prepare_receipts(paths, *, catalog=None):
    """Read precisely the named JSON receipts; return a plan without opening DB."""
    catalog = store.load_catalog() if catalog is None else catalog
    if not isinstance(catalog, list) or len({row['id'] for row in catalog}) != len(catalog):
        raise ValueError('catalog_requires_distinct_original_ids')
    paths = list(paths)
    if not paths:
        raise ValueError('at_least_one_receipt_required')
    rows, counts, rejected = {}, Counter(), []
    seen_files = set()
    for value in paths:
        path = Path(value).resolve()
        if path in seen_files:
            continue
        seen_files.add(path)
        if not path.is_file() or path.suffix.lower() != '.json':
            raise ValueError('receipt_requires_explicit_json_file')
        payload = path.read_bytes()
        envelope = json.loads(payload.decode('utf-8-sig'))
        if (not isinstance(envelope, dict) or envelope.get('schema') != SCHEMA
                or envelope.get('platform') != 'tieba' or not isinstance(envelope.get('records'), list)):
            raise ValueError('invalid_tieba_receipt_schema')
        batch, query = envelope.get('batch'), envelope.get('query', '')
        if not isinstance(batch, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', batch):
            raise ValueError('invalid_receipt_batch')
        if not isinstance(query, str):
            raise ValueError('invalid_receipt_query')
        envelope = {**envelope, 'collected_at': _collected(envelope.get('collected_at'))}
        digest = hashlib.sha256(payload).hexdigest()
        for index, raw in enumerate(envelope['records']):
            observation = {'receipt_sha256': digest, 'record_index': index,
                           'batch': batch, 'query': query, 'collected_at': envelope['collected_at'],
                           'provenance': {**_provenance(envelope.get('provenance')),
                                          **_provenance(raw.get('provenance') if isinstance(raw, dict) else None)}}
            rec, reason = _record(raw, envelope, observation)
            counts['observations'] += 1
            if reason:
                counts[reason] += 1
                rejected.append({'receipt_sha256': digest, 'record_index': index, 'reason': reason})
            if rec is None:
                continue
            if rec['id'] in rows:
                counts['duplicate_observations'] += 1
                rows[rec['id']] = _merge(rows[rec['id']], rec)
            else:
                rows[rec['id']] = rec
    eligible = {ident: row for ident, row in rows.items()
                if row['metadata'].get('published_date_shanghai')
                and START.isoformat() <= row['metadata']['published_date_shanghai'] <= END.isoformat()}
    matches = {ident: _matches(row['text'], catalog) for ident, row in eligible.items()}
    literal = [row for ident, row in eligible.items() if matches[ident]]
    by_thread, literal_by_thread = {}, {}
    for row in rows.values():
        by_thread.setdefault(row['post_id'], []).append(row)
    for row in literal:
        literal_by_thread.setdefault(row['post_id'], []).append(row)
    selected = []
    for ident, row in eligible.items():
        supports = [candidate for candidate in literal_by_thread.get(row['post_id'], []) if _related(row, candidate)]
        if not matches[ident] and not supports:
            counts['unmatched_unrelated_records'] += 1
            continue
        row['metadata']['evidence_role'] = 'literal_candidate' if matches[ident] else 'context_only'
        row['metadata']['literal_meme_ids'] = sorted({hit['meme_id'] for hit in matches[ident]})
        row['metadata']['context_for'] = [{'kind': item['kind'], 'source_id': item['source_id']}
                                        for item in supports] if not matches[ident] else []
        context = []
        if row['kind'] == 'comment':
            context = [candidate for candidate in by_thread[row['post_id']]
                       if (candidate['kind'] == 'post' or (candidate['kind'] == 'comment'
                            and row['parent_id'] == candidate['source_id']))]
        context_text = '\n\n'.join(candidate['text'] for candidate in context)
        row['context'] = context_text[:30000]
        row['metadata']['context_truncated'] = len(context_text) > 30000
        row['metadata']['context_sources'] = [
            {'kind': candidate['kind'], 'source_id': candidate['source_id'],
             'published_date_shanghai': candidate['metadata'].get('published_date_shanghai'),
             'published_precision': candidate['metadata']['published_precision'],
             'within_annual_window': candidate['id'] in eligible,
             'receipt_sha256': candidate['metadata']['observations'][0]['receipt_sha256']}
            for candidate in context]
        selected.append((row, matches[ident]))
    counts['unique_observed_records'] = len(rows)
    counts['eligible_dated_records'] = len(eligible)
    counts['planned_records'] = len(selected)
    counts['literal_candidates'] = sum(bool(hits) for _, hits in selected)
    counts['context_only_records'] = len(selected) - counts['literal_candidates']
    counts['planned_hits'] = sum(len(hits) for _, hits in selected)
    return {'window': [START.isoformat(), END.isoformat()], 'timezone': 'Asia/Shanghai',
            'catalog_count': len(catalog), 'receipt_count': len(seen_files),
            'counts': dict(counts), 'rejected': rejected, 'records': selected}


def import_receipts(paths, *, db_path=None, apply=False, catalog=None):
    """Append new Tieba rows atomically. Existing records/hits remain untouched."""
    plan = prepare_receipts(paths, catalog=catalog)
    report = {key: value for key, value in plan.items() if key != 'records'}
    report.update({'mode': 'apply' if apply else 'dry-run', 'inserted_records': 0,
                   'inserted_posts': 0, 'inserted_comments': 0, 'inserted_hits': 0,
                   'existing_records': 0, 'existing_text_differs': 0})
    if not apply:
        return report
    if db_path is None:
        raise ValueError('apply_requires_explicit_existing_database')
    path = Path(db_path).resolve()
    # mode=rw will never create a database. All receipt validation already passed.
    con = sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        with con:
            con.execute('BEGIN IMMEDIATE')
            for rec, hits in plan['records']:
                existing = con.execute('SELECT platform,data_mode,kind,source_id,text FROM records WHERE id=?', (rec['id'],)).fetchone()
                if existing:
                    if (existing['platform'], existing['data_mode'], existing['kind'], existing['source_id']) != ('tieba', 'real', rec['kind'], rec['source_id']):
                        raise ValueError('existing_identity_collision')
                    report['existing_records'] += 1
                    report['existing_text_differs'] += existing['text'] != rec['text']
                    continue
                saved = {**rec, 'metadata': json.dumps(rec['metadata'], ensure_ascii=False)}
                columns = list(saved)
                con.execute(f"INSERT INTO records ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", [saved[key] for key in columns])
                for hit in hits:
                    con.execute('INSERT INTO hits (record_id,meme_id,term,start,end) VALUES (?,?,?,?,?)',
                                (rec['id'], hit['meme_id'], hit['term'], hit['start'], hit['end']))
                report['inserted_records'] += 1
                report['inserted_posts' if rec['kind'] == 'post' else 'inserted_comments'] += 1
                report['inserted_hits'] += len(hits)
    finally:
        con.close()
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', action='append', required=True, help='One explicit new JSON receipt; repeat as needed')
    parser.add_argument('--db', help='Existing SQLite database; required with --apply')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--apply', action='store_true')
    modes.add_argument('--dry-run', action='store_true', help='Default; never opens the database')
    args = parser.parse_args(argv)
    if args.apply and not args.db:
        parser.error('--apply requires --db pointing to an existing database')
    report = import_receipts(args.receipt, db_path=args.db, apply=args.apply)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == '__main__':
    main()
