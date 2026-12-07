"""Original-year KS body candidates: provenance, exclusions, dedup and 100000 cap."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from backend import store
from scripts import own_text_policy as policy
from scripts.xhs_year import START, END, WINDOW, ORIGINAL_CATALOG_SHA256

METHOD = 'normal-browser-kuaishou-campaign-v2'
PILOT_METHOD = 'normal-browser-kuaishou-pilot-v1'
SOURCE = 'kuaishou-year/normal-browser-body-campaign-v2'
PILOT_SOURCE = 'kuaishou-year/normal-browser-search-pilot100-v1'
TARGET = 100000


def qualified_count(con):
    return con.execute('''SELECT count(*) FROM records r
        WHERE platform='ks' AND kind='post' AND data_mode='real'
        AND julianday(published_at)>=julianday(?) AND julianday(published_at)<julianday(?)
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,'$.sample_source') IN (?,?)
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,'$.catalog_sha256')=?
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,'$.time_source')='photo.timestamp_epoch_milliseconds'
        AND json_extract(CASE WHEN json_valid(metadata) THEN metadata ELSE '{}' END,'$.own_text_policy')=?
        AND EXISTS(SELECT 1 FROM hits WHERE record_id=r.id)''',
        (START.isoformat(), END.isoformat(), SOURCE, PILOT_SOURCE, ORIGINAL_CATALOG_SHA256, policy.VERSION)).fetchone()[0]


def prepare(raw, catalog, *, source_file, source_line, line):
    if not isinstance(raw, dict) or raw.get('collection_method') not in (METHOD, PILOT_METHOD):
        return None, 'unsupported_method'
    ident, text, stamp = raw.get('photo_id'), raw.get('desc'), raw.get('public_timestamp')
    if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', ident):
        return None, 'invalid_identity'
    if not isinstance(text, str) or not text.strip():
        return None, 'missing_own_caption'
    if len(text) > 100000:
        return None, 'caption_exceeds_schema'
    query = raw.get('source_keyword')
    if not isinstance(query, str) or not any(query.casefold() == a.casefold() for r in catalog for a in r['aliases']):
        return None, 'unknown_query'
    if type(stamp) is not int or not 10**12 <= stamp < 10**13:
        return None, 'unknown_timestamp_unit'
    published = datetime.fromtimestamp(stamp / 1000, timezone.utc)
    if not START <= published < END:
        return None, 'outside_annual_window'
    sha = raw.get('response_sha256')
    if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{64}', sha):
        return None, 'missing_response_sha'
    rec = store.normalize(dict(source_id='video:' + ident, post_id='video:' + ident,
        desc=text, published_at=published.isoformat(), source_keyword=query,
        video_url='https://www.kuaishou.com/short-video/' + ident), 'ks',
        batch='kuaishou-year-20251026-20261025-body-campaign')
    hits = policy.body_hits(rec['text'], catalog)
    if not hits:
        return None, 'no_original_catalog_match_in_human_body'
    metadata = json.loads(rec['metadata'])
    metadata.update(sample_source=SOURCE if raw['collection_method'] == METHOD else PILOT_SOURCE,
        evidence_role='literal_body_candidate', catalog_sha256=ORIGINAL_CATALOG_SHA256,
        time_source='photo.timestamp_epoch_milliseconds', publication_timestamp=stamp,
        source_file=source_file, source_line=source_line,
        source_line_sha256=hashlib.sha256(line).hexdigest(), response_sha256=sha,
        text_sha256=hashlib.sha256(rec['text'].encode('utf-8')).hexdigest(),
        source_evidence_type='sanitized_browser_response_projection',
        source_text_completeness='search_caption_not_verified_full_video_transcript',
        **policy.policy_metadata(rec['text'], hits))
    rec['metadata'] = json.dumps(metadata, ensure_ascii=False)
    return (rec, hits), None


def import_content(content, *, source_file, catalog, db_path=None, target=TARGET):
    db_path = store.DB_PATH if db_path is None else db_path
    if type(target) is not int or not 0 < target <= TARGET:
        raise ValueError('target_outside_authorized_100000_cap')
    pending, counters = [], Counter()
    for number, line in enumerate(content.splitlines(keepends=True), 1):
        if not line.endswith(b'\n'):
            raise ValueError('incomplete_projection_line')
        counters['projection_rows'] += 1
        value, reason = prepare(json.loads(line), catalog, source_file=source_file, source_line=number, line=line)
        if reason:
            counters[reason] += 1
        else:
            pending.append(value)
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=rw', uri=True, timeout=30)
    try:
        con.execute('BEGIN IMMEDIATE')
        count = qualified_count(con)
        for rec, hits in pending:
            ident = rec['source_id'].split(':', 1)[1]
            if policy.was_excluded(con, 'ks', rec['source_id']) or policy.was_excluded(con, 'ks', ident):
                counters['previously_excluded_source'] += 1
                continue
            if con.execute("SELECT 1 FROM records WHERE platform='ks' AND kind='post' AND data_mode='real' AND source_id IN (?,?)", (ident, rec['source_id'])).fetchone():
                counters['existing_source'] += 1
                continue
            if count >= target:
                counters['target_cap_not_inserted'] += 1
                continue
            columns = list(rec)
            con.execute(f"INSERT INTO records ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", [rec[k] for k in columns])
            for h in hits:
                con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (rec['id'], h['meme_id'], h['term'], h['start'], h['end']))
            counters['inserted'] += 1
            count += 1
        counters['database_qualified_records'] = qualified_count(con)
        if counters['database_qualified_records'] > target:
            raise ValueError('qualified_cap_exceeded')
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()
    return dict(counters)


def verify_projection(source, receipt, *, query, method=METHOD):
    content = source.read_bytes()
    if (receipt.get('query') != query or type(receipt.get('http_status')) is not int
            or receipt.get('http_status') != 200 or type(receipt.get('api_result')) is not int
            or receipt.get('api_result') != 1
            or not isinstance(receipt.get('response_sha256'), str)
            or not re.fullmatch(r'[0-9a-f]{64}', receipt['response_sha256'])
            or receipt.get('endpoint_path') not in ('/rest/v/search/feed', '/graphql')
            or receipt.get('source_filename', source.name) != source.name
            or receipt.get('source_projection_sha256') != hashlib.sha256(content).hexdigest()
            or receipt.get('own_caption_rows') != len(content.splitlines())):
        raise ValueError('saved_page_provenance_mismatch')
    for line in content.splitlines(keepends=True):
        raw = json.loads(line)
        if (not line.endswith(b'\n') or raw.get('source_keyword') != query
                or raw.get('collection_method') != method
                or raw.get('response_sha256') != receipt.get('response_sha256')):
            raise ValueError('saved_projection_provenance_mismatch')
    return content


def reconcile_pilot(job, catalog, *, db_path=None):
    """Re-evaluate existing projections locally; no old collector is executed."""
    db_path = store.DB_PATH if db_path is None else db_path
    job = Path(job).resolve()
    if job.parent != (store.ROOT / 'data/crawler').resolve() or not job.name.startswith('kuaishou-browser-100-'):
        raise ValueError('unowned_pilot_job')
    manifest = json.loads((job / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('catalog_sha256') != ORIGINAL_CATALOG_SHA256:
        raise ValueError('pilot_catalog_mismatch')
    counters, pages = Counter(), 0
    for index, query in enumerate(manifest['plan']):
        source, receipt = job / f'search-q{index:03d}-p000.jsonl', job / f'page-q{index:03d}-p000.json'
        if not receipt.exists():
            if source.exists():
                raise ValueError('orphan_pilot_projection')
            break
        value = json.loads(receipt.read_text(encoding='utf-8'))
        legacy_first = (index == 0 and value.get('job') == job.relative_to(store.ROOT).as_posix()
                        and value.get('catalog_sha256') == ORIGINAL_CATALOG_SHA256
                        and value.get('window') == WINDOW)
        if (value.get('query_index', 0 if legacy_first else None) != index
                or value.get('page_index', 0 if legacy_first else None) != 0):
            raise ValueError('pilot_page_position_mismatch')
        content = verify_projection(source, value, query=query, method=PILOT_METHOD)
        report = import_content(content, source_file=source.relative_to(store.ROOT).as_posix(), catalog=catalog, db_path=db_path)
        counters.update({k: v for k, v in report.items() if k != 'database_qualified_records'})
        pages += 1
    with sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True) as con:
        count = qualified_count(con)
    return dict(counters, verified_pages=pages, database_qualified_records=count, new_platform_requests=0)
