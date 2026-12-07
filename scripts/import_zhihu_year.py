"""Offline, append-only qualification of original MediaCrawler Zhihu JSONL.

No HTTP, browser, login, signing, retries or pagination code lives here.
The native exports remain private source evidence; only sanitized posts enter SQL.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts.xhs_year import START, END, ORIGINAL_CATALOG_SHA256, load_original_catalog

MAX_TARGET = 100_000


def qualified_count(con):
    return con.execute("""SELECT count(*) FROM records r WHERE platform='zhihu'
        AND kind='post' AND data_mode='real'
        AND julianday(published_at)>=julianday(?) AND julianday(published_at)<julianday(?)
        AND EXISTS(SELECT 1 FROM hits h WHERE h.record_id=r.id)
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,
                         '$.sample_source') IN ('zhihu-year/native-main', 'zhihu-year/native-filtered-search')
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,
                         '$.catalog_sha256')=?
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,
                         '$.time_source')='created_time'""",
        (START.isoformat(), END.isoformat(), ORIGINAL_CATALOG_SHA256)).fetchone()[0]


def snapshot_lines(path):
    """Read only the bytes present on opening, not a moving writer's tail."""
    with path.open('rb') as handle:
        end = path.stat().st_size
        while handle.tell() < end:
            line = handle.readline(end - handle.tell())
            if not line:
                break
            yield line


def prepare(raw, catalog, *, batch, source_file, source_line, source_sha256):
    method = raw.get('collection_method')
    filtered = method == 'native-filtered-search-v1'
    search_filter = {k: raw.get('search_' + k) for k in ('sort', 'type', 'time')} if filtered else None
    if method is not None and (not filtered or search_filter['sort'] not in ('', 'upvoted_count', 'created_time')
            or search_filter['type'] not in ('answer', 'article') or search_filter['time'] != 'a_year'):
        return None, 'unsupported_native_search_filter'
    kind = raw.get('content_type')
    ident = str(raw.get('content_id') or '')
    if kind not in {'answer', 'article'} or not re.fullmatch(r'[0-9]+', ident):
        return None, 'unsupported_type_or_identity'
    body = raw.get('content_text')
    title = raw.get('title', '')
    if not isinstance(body, str) or not isinstance(title, str) or not body.strip():
        return None, 'missing_own_body'
    if len(body) + len(title) + 1 > 100000:
        return None, 'text_exceeds_schema_limit'
    query = raw.get('source_keyword')
    target_catalog = [item for item in catalog if isinstance(query, str)
                      and query.casefold() in {a.casefold() for a in item['aliases']}]
    if not target_catalog or not store.find_matches(body, target_catalog):
        return None, 'own_body_missing_query_alias'
    stamp = raw.get('created_time')
    if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not 1e9 < stamp < 1e11:
        return None, 'unknown_publication'
    published = datetime.fromtimestamp(stamp, timezone.utc)
    if not START <= published < END:
        return None, 'outside_annual_window'
    # Do not count question titles as the answer's own words. Keep title only
    # as context for answers; articles' titles belong to the article itself.
    safe = {'content_type': kind, 'content_id': ident, 'content_text': body,
            'title': title if kind == 'article' else '',
            'context': title if kind == 'answer' else '',
            'created_time': stamp, 'source_keyword': query}
    if kind == 'article':
        safe['content_url'] = f'https://zhuanlan.zhihu.com/p/{ident}'
    else:
        question = str(raw.get('question_id') or '')
        if not re.fullmatch(r'[0-9]+', question):
            return None, 'missing_question_identity'
        safe['content_url'] = f'https://www.zhihu.com/question/{question}/answer/{ident}'
    for key in ('voteup_count', 'comment_count'):
        value = raw.get(key)
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            safe[key] = value
    rec = store.normalize(safe, 'zhihu', batch=batch)
    metadata = json.loads(rec['metadata'])
    metadata.update(sample_source='zhihu-year/native-filtered-search' if filtered else 'zhihu-year/native-main',
                    evidence_role='literal_candidate',
                    catalog_sha256=ORIGINAL_CATALOG_SHA256, time_source='created_time',
                    source_file=source_file, source_line=source_line,
                    source_line_sha256=source_sha256,
                    text_sha256=hashlib.sha256(rec['text'].encode()).hexdigest(),
                    collection_time_source='offline_import_time',
                    source_text_completeness='as_returned_by_native_search_not_independently_verified')
    if filtered:
        metadata['native_search_filter'] = search_filter
        metadata['collection_entrypoint'] = 'scripts/run_zhihu_filtered.py'
    rec['metadata'] = json.dumps(metadata, ensure_ascii=False)
    hits = [h for item in catalog for h in store.find_matches(rec['text'], [item])]
    return (rec, hits), None


def import_files(files, *, db_path, catalog, target=MAX_TARGET):
    if not 1 <= target <= MAX_TARGET:
        raise ValueError(f'target_must_be_1_to_{MAX_TARGET}')
    counts = Counter()
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=rw', uri=True, timeout=30)
    try:
        # Source validation can scan a large export. Do not block the live
        # collector's writer while parsing, hashing, or matching old lines.
        total = qualified_count(con)
        pending = []
        pending_ids = set()
        for path in files:
            if total + len(pending) >= target:
                break
            path = Path(path)
            try:
                source = path.resolve().relative_to(ROOT).as_posix()
            except ValueError:
                source = path.name  # Temporary fixtures need not be in repo.
            for line_number, line in enumerate(snapshot_lines(path), 1):
                if total + len(pending) >= target:
                    break
                if not line.endswith(b'\n'):
                    counts['deferred_partial_line'] += 1
                    continue
                if not line.strip():
                    continue
                counts['raw_lines'] += 1
                try:
                    raw = json.loads(line)
                except (ValueError, UnicodeError):
                    counts['invalid_json'] += 1
                    continue
                if not isinstance(raw, dict):
                    counts['invalid_json_object'] += 1
                    continue
                prepared, reason = prepare(raw, catalog, batch='zhihu-year-20251026-20261025',
                    source_file=source, source_line=line_number,
                    source_sha256=hashlib.sha256(line).hexdigest())
                if reason:
                    counts[reason] += 1
                    continue
                rec, hits = prepared
                if rec['id'] in pending_ids or con.execute(
                        'SELECT 1 FROM records WHERE id=?', (rec['id'],)).fetchone():
                    counts['existing_source'] += 1
                    continue
                pending.append((rec, hits))
                pending_ids.add(rec['id'])
        with con:
            con.execute('BEGIN IMMEDIATE')
            # Another importer may have committed during validation. Recheck
            # both the shared cap and each identity under the write lock.
            total = qualified_count(con)
            for rec, hits in pending:
                if total >= target:
                    break
                if con.execute('SELECT 1 FROM records WHERE id=?', (rec['id'],)).fetchone():
                    counts['existing_source'] += 1
                    continue
                cols = list(rec)
                con.execute(f"INSERT INTO records ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
                            [rec[k] for k in cols])
                for hit in hits:
                    con.execute('INSERT INTO hits VALUES (?,?,?,?,?)',
                        (rec['id'], hit['meme_id'], hit['term'], hit['start'], hit['end']))
                total += 1
                counts['inserted'] += 1
            counts['database_qualified_records'] = qualified_count(con)
            counts['target_reached'] = counts['database_qualified_records'] >= target
    finally:
        con.close()
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('jobs', nargs='+', type=Path, help='Owned native job directories below data/crawler')
    parser.add_argument('--target', type=int, default=MAX_TARGET)
    args = parser.parse_args()
    files = []
    for job in args.jobs:
        job = job.resolve()
        if job.parent != (ROOT / 'data/crawler').resolve() or not job.name.startswith('zhihu-native-'):
            parser.error('Expected an owned data/crawler/zhihu-native-* job')
        files.extend(sorted((job / 'output/zhihu/jsonl').glob('search_contents_*.jsonl')))
    result = import_files(files, db_path=store.DB_PATH, catalog=load_original_catalog(), target=args.target)
    print(json.dumps({'checked_at': datetime.now(timezone.utc).isoformat(),
                      'network_requests_sent': 0, 'files_read': len(files), **result}, ensure_ascii=True))


if __name__ == '__main__':
    main()
