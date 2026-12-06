"""Offline, append-only qualification of sanitized normal-browser Douyin captions.

No transport, cookies, signing, browser actions or schema changes. A saved source
line is a credential-free projection, NOT the original full network response.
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

MAX_TARGET = 100  # Bounded pilot, not an authorized 100,000-record campaign.
METHOD = 'normal-browser-search-pilot-v1'
SOURCE = 'douyin-year/normal-browser-search-pilot'
CAMPAIGN_METHOD = 'normal-browser-search-campaign-v1'
CAMPAIGN_SOURCE = 'douyin-year/normal-browser-search-campaign'


def qualified_count(con, *, campaign=False):
    return con.execute("""SELECT count(*) FROM records r WHERE platform='dy'
        AND kind='post' AND data_mode='real'
        AND julianday(published_at)>=julianday(?) AND julianday(published_at)<julianday(?)
        AND EXISTS(SELECT 1 FROM hits h WHERE h.record_id=r.id)
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,
                         '$.sample_source') IN (?,?)
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,
                         '$.catalog_sha256')=?
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,
                         '$.time_source')='create_time'""",
        (START.isoformat(), END.isoformat(), SOURCE,
         CAMPAIGN_SOURCE if campaign else SOURCE, ORIGINAL_CATALOG_SHA256)).fetchone()[0]


def prepare(raw, catalog, *, source_file, source_line, source_sha256, campaign=False):
    methods = (METHOD, CAMPAIGN_METHOD) if campaign else (METHOD,)
    if not isinstance(raw, dict) or raw.get('collection_method') not in methods:
        return None, 'unsupported_collection_method'
    is_formal = raw['collection_method'] == CAMPAIGN_METHOD
    ident, body, stamp = raw.get('aweme_id'), raw.get('desc'), raw.get('create_time')
    if not isinstance(ident, str) or not re.fullmatch(r'[0-9]{1,32}', ident):
        return None, 'invalid_video_identity'
    if not isinstance(body, str) or not body.strip():
        return None, 'missing_own_caption'
    if len(body) > 100000:
        return None, 'text_exceeds_schema_limit'
    query = raw.get('source_keyword')
    targets = [item for item in catalog if isinstance(query, str)
               and query.casefold() in {alias.casefold() for alias in item['aliases']}]
    # Match the query literal, not a different alias that shares its definition.
    if not targets or not store.find_matches(body, [{'id': 'query', 'aliases': [query]}]):
        return None, 'own_caption_missing_query_alias'
    if type(stamp) is not int or not 10**9 < stamp < 10**11:
        return None, 'unknown_publication'
    try:
        published = datetime.fromtimestamp(stamp, timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None, 'unknown_publication'
    if not START <= published < END:
        return None, 'outside_annual_window'
    if not isinstance(raw.get('response_sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', raw['response_sha256']):
        return None, 'missing_response_hash'
    safe = dict(source_id='video:' + ident, post_id='video:' + ident, desc=body,
                create_time=stamp, source_keyword=query,
                aweme_url='https://www.douyin.com/video/' + ident)
    batch = 'douyin-year-20251026-20261025-' + ('campaign' if is_formal else 'pilot')
    rec = store.normalize(safe, 'dy', batch=batch)
    meta = json.loads(rec['metadata'])
    meta.update(sample_source=CAMPAIGN_SOURCE if is_formal else SOURCE,
                evidence_role='literal_candidate',
                time_source='create_time', catalog_sha256=ORIGINAL_CATALOG_SHA256,
                source_file=source_file, source_line=source_line,
                source_line_sha256=source_sha256, response_sha256=raw['response_sha256'],
                text_sha256=hashlib.sha256(rec['text'].encode('utf-8')).hexdigest(),
                source_evidence_type='sanitized_browser_response_projection',
                source_text_completeness='search_caption_not_independently_verified_full_video_content')
    rec['metadata'] = json.dumps(meta, ensure_ascii=False)
    hits = [hit for item in catalog for hit in store.find_matches(rec['text'], [item])]
    return (rec, hits), None


def source_files(jobs, *, campaign=False):
    files = []
    for job in jobs:
        job = Path(job).resolve()
        prefixes = ('douyin-browser-pilot-', 'douyin-browser-campaign-') if campaign else ('douyin-browser-pilot-',)
        if job.parent != (ROOT / 'data/crawler').resolve() or not job.name.startswith(prefixes):
            raise ValueError('expected_owned_douyin_browser_job')
        files.extend(sorted(job.glob('search_own_captions*.jsonl')))
        files.extend(sorted(job.glob('search-*.jsonl')))
    return files


def import_files(files, *, db_path, catalog, target=MAX_TARGET, campaign=False):
    if campaign:
        if target is not None:
            raise ValueError('formal_campaign_uses_finite_page_plan_not_pilot_record_cap')
    elif type(target) is not int or not 1 <= target <= MAX_TARGET:
        raise ValueError('target_must_be_1_to_100')
    counts, pending = Counter(), []
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=rw', uri=True, timeout=30)
    try:
        for path in files:
            path = Path(path)
            try:
                name = path.resolve().relative_to(ROOT).as_posix()
            except ValueError:
                name = path.name
            with path.open('rb') as stream:
                end = path.stat().st_size
                while stream.tell() < end:
                    line_number = counts['file_line'] = counts['file_line'] + 1
                    line = stream.readline(end - stream.tell())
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
                    prepared, reason = prepare(raw, catalog, source_file=name,
                        source_line=line_number, source_sha256=hashlib.sha256(line).hexdigest(),
                        campaign=campaign)
                    if reason:
                        counts[reason] += 1
                    else:
                        pending.append(prepared)
            counts['file_line'] = 0
        counts.pop('file_line', None)
        with con:
            con.execute('BEGIN IMMEDIATE')
            total = qualified_count(con, campaign=campaign)
            for rec, hits in pending:
                if target is not None and total >= target:
                    break
                # Respect older untyped imports as well; never rewrite them.
                ident = rec['source_id'].split(':', 1)[1]
                if con.execute("SELECT 1 FROM records WHERE platform='dy' AND kind='post' AND data_mode='real' AND source_id IN (?,?)",
                               (rec['source_id'], ident)).fetchone():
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
            counts['database_qualified_records'] = qualified_count(con, campaign=campaign)
            counts['target_reached'] = target is not None and counts['database_qualified_records'] >= target
    finally:
        con.close()
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('jobs', type=Path, nargs='+')
    parser.add_argument('--target', type=int)
    parser.add_argument('--campaign', action='store_true', help='Explicit formal campaign; original pilot limits remain the default.')
    args = parser.parse_args()
    target = args.target if args.target is not None else (None if args.campaign else MAX_TARGET)
    result = import_files(source_files(args.jobs, campaign=args.campaign), db_path=store.DB_PATH,
                          catalog=load_original_catalog(), target=target, campaign=args.campaign)
    print(json.dumps(dict(result, network_requests_sent=0)))


if __name__ == '__main__':
    main()
