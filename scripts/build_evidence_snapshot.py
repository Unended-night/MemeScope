"""Build an offline evidence snapshot from an explicit static SQLite backup.

Never collect, initialize, checkpoint, reindex or write the source database.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from itertools import combinations, product
import json
import os
from pathlib import Path
import sqlite3
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import annual, evidence
from scripts.audit_tieba_campaign import _publication_day

SCHEMA = '''
PRAGMA journal_mode=DELETE;
PRAGMA foreign_keys=ON;
PRAGMA user_version=1;
CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE definitions(meme_id TEXT PRIMARY KEY,ordinal INTEGER UNIQUE NOT NULL,name TEXT NOT NULL,aliases_json TEXT NOT NULL);
CREATE TABLE contents(sha256 TEXT PRIMARY KEY,text TEXT NOT NULL);
CREATE TABLE evidence_records(
 record_id TEXT PRIMARY KEY,platform TEXT NOT NULL,role TEXT NOT NULL,source_id TEXT,
 thread_id TEXT NOT NULL,thread_key TEXT NOT NULL,post_id TEXT,parent_id TEXT,
 published_at TEXT,published_day TEXT NOT NULL,month TEXT NOT NULL,collected_at TEXT,
 url TEXT,query TEXT,batch TEXT,text_sha TEXT NOT NULL REFERENCES contents(sha256),
 context_sha TEXT REFERENCES contents(sha256),record_sha TEXT NOT NULL,
 flags_json TEXT NOT NULL,provenance_json TEXT NOT NULL,metrics_json TEXT NOT NULL);
CREATE INDEX record_filter ON evidence_records(platform,role,month,record_id);
CREATE INDEX record_thread ON evidence_records(thread_key);
CREATE TABLE evidence_hits(record_id TEXT NOT NULL REFERENCES evidence_records(record_id),
 meme_id TEXT NOT NULL REFERENCES definitions(meme_id),term TEXT NOT NULL,start INTEGER NOT NULL,end INTEGER NOT NULL,
 PRIMARY KEY(record_id,meme_id,start,end));
CREATE INDEX hit_definition ON evidence_hits(meme_id,record_id);
CREATE TABLE summary_cube(platform_filter TEXT,role_filter TEXT,month_filter TEXT,payload_json TEXT NOT NULL,
 PRIMARY KEY(platform_filter,role_filter,month_filter));
CREATE TABLE item_cube(platform_filter TEXT,role_filter TEXT,month_filter TEXT,meme_id TEXT,ordinal INTEGER NOT NULL,payload_json TEXT NOT NULL,
 PRIMARY KEY(platform_filter,role_filter,month_filter,meme_id));
CREATE TABLE example_pool(platform_filter TEXT,role_filter TEXT,month_filter TEXT,meme_id TEXT,rank INTEGER,record_id TEXT REFERENCES evidence_records(record_id),
 PRIMARY KEY(platform_filter,role_filter,month_filter,meme_id,rank));
CREATE TABLE pair_cube(platform_filter TEXT,role_filter TEXT,month_filter TEXT,left_id TEXT,right_id TEXT,
 shared_records INTEGER NOT NULL,supporting_threads INTEGER NOT NULL,same_form_overlap INTEGER NOT NULL,
 PRIMARY KEY(platform_filter,role_filter,month_filter,left_id,right_id));
CREATE INDEX pair_rank ON pair_cube(platform_filter,role_filter,month_filter,supporting_threads DESC,shared_records DESC);
CREATE TABLE pair_example_pool(platform_filter TEXT,role_filter TEXT,month_filter TEXT,left_id TEXT,right_id TEXT,rank INTEGER,record_id TEXT REFERENCES evidence_records(record_id),
 PRIMARY KEY(platform_filter,role_filter,month_filter,left_id,right_id,rank));
'''


def now():
    return datetime.now(timezone.utc).isoformat()


def object_metadata(value):
    try:
        result = json.loads(value or '{}')
        return result if isinstance(result, dict) else {}
    except (ValueError, TypeError):
        return {}


def source_fingerprint(source):
    """Observe only the DB and its SQLite sidecars, including their exact bytes."""
    result = {}
    for suffix in ('', '-wal', '-shm', '-journal'):
        path = Path(str(source) + suffix)
        if path.exists():
            before = path.stat()
            digest = evidence.file_sha(path)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('static_source_changed_during_hash')
            result[suffix or 'database'] = {'bytes': after.st_size, 'mtime_ns': after.st_mtime_ns, 'sha256': digest}
    if 'database' not in result:
        raise ValueError('explicit_static_source_missing')
    for suffix in ('-wal', '-journal'):
        if result.get(suffix, {}).get('bytes', 0):
            raise ValueError('static_source_has_nonempty_' + suffix[1:])
    return result


def atomic_json(path, value):
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    with temporary.open('xb') as stream:
        stream.write(evidence.canonical(value))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def roles(row, meta):
    if row['kind'] == 'post':
        return 'post'
    if row['kind'] != 'comment':
        return 'unknown'
    if row['platform'] == 'wb':
        return 'floor'
    if meta.get('body_source') == 'embedded_preview' or meta.get('reply_collection_scope') == 'preview_only':
        return 'preview'
    return 'unknown' if row.get('parent_id') else 'floor'


def scopes(platform, role, month):
    roles_ = ['all', role] if role != 'unknown' else ['all']
    return product(['all', platform], roles_, ['all', month])


def provenance(meta):
    shas = set()
    observations = meta.get('observations', [])
    if isinstance(observations, list):
        for observation in observations:
            digest = observation.get('receipt_sha256') if isinstance(observation, dict) else None
            if isinstance(digest, str) and len(digest) == 64 and all(c in '0123456789abcdef' for c in digest):
                shas.add(digest)
    sources = []
    for source in meta.get('context_sources', []) if isinstance(meta.get('context_sources'), list) else []:
        if not isinstance(source, dict):
            continue
        safe = {key: source[key] for key in ('kind', 'source_id', 'published_date_shanghai', 'published_precision',
                                             'within_annual_window', 'receipt_sha256')
                if key in source and (source[key] is None or isinstance(source[key], (str, int, float, bool)))}
        sources.append(safe)
    return {'receipt_sha256s': sorted(shas), 'context_sources': sources,
            **{key: meta.get(key) if meta.get(key) is None or isinstance(meta.get(key), (str, int, float, bool)) else None
               for key in ('time_original', 'time_source', 'source_timezone', 'published_precision',
                           'body_source', 'reply_collection_scope')}}


def record_flags(row, meta, role):
    return {'title_only': row['kind'] == 'post' and meta.get('body_source') == 'thread_title_only',
            'body_incomplete': meta.get('body_truncated') is True or meta.get('body_source') == 'thread_title_only',
            'context_missing': not bool(row.get('context')),
            'context_truncated': meta.get('context_truncated') is True,
            'unknown_role': role == 'unknown', 'media_complete': False,
            'media_note': '仅保存已提取纯文本，不提供完整原网页、多媒体或完整回复树。'}


def metrics(row, meta):
    declared = meta.get('metrics_missing')
    missing = declared if isinstance(declared, list) else None
    result = {}
    for key in ('likes', 'comments', 'shares', 'views'):
        if missing is not None and key in missing:
            result[key] = {'value': None, 'status': 'missing'}
        elif missing is not None and isinstance(row.get(key), (int, float)):
            result[key] = {'value': row[key], 'status': 'reported'}
        else:
            result[key] = {'value': None, 'status': 'provenance_unknown'}
    return result


def clean_url(raw, platform):
    from urllib.parse import urlsplit, urlunsplit
    try:
        parsed = urlsplit(raw or '')
        hosts = {'tieba': {'tieba.baidu.com'}, 'wb': {'weibo.com', 'www.weibo.com', 'weibo.cn', 'm.weibo.cn', 'm.weibo.com'}}
        if (parsed.scheme not in ('http', 'https') or parsed.hostname not in hosts[platform]
                or parsed.username or parsed.password or parsed.port not in (None, 80, 443)):
            return None
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, '', ''))
    except (ValueError, TypeError):
        return None


def _quality(counter):
    return {key: counter[key] for key in ('title_only', 'body_incomplete', 'context_missing', 'context_truncated', 'unknown_role')}


def _store_record(con, row, role, meta, hits):
    text, context = row['text'], row.get('context') or ''
    text_sha = hashlib.sha256(text.encode('utf-8')).hexdigest()
    context_sha = hashlib.sha256(context.encode('utf-8')).hexdigest() if context else None
    for digest, content in ((text_sha, text), (context_sha, context)):
        if digest is not None:
            con.execute('INSERT OR IGNORE INTO contents VALUES (?,?)', (digest, content))
    thread = (row.get('source_id') if row['kind'] == 'post' else row.get('post_id')) or meta.get('thread_id')
    unknown_thread = not bool(thread)
    thread = str(thread or row['id'])
    thread_key = row['platform'] + (':record:' if unknown_thread else ':thread:') + thread
    flags = record_flags(row, meta, role)
    flags['thread_unknown'] = unknown_thread
    values = {'record_id': row['id'], 'platform': row['platform'], 'role': role, 'source_id': row['source_id'],
              'thread_id': thread, 'thread_key': thread_key, 'post_id': row.get('post_id'), 'parent_id': row.get('parent_id'),
              'published_at': row.get('published_at'), 'published_day': row['day'], 'month': row['day'][:7],
              'collected_at': row.get('collected_at'), 'url': clean_url(row.get('url'), row['platform']),
              'query': row.get('query'), 'batch': row.get('batch'), 'text_sha': text_sha, 'context_sha': context_sha,
              'flags_json': evidence.canonical(flags).decode('utf-8'),
              'provenance_json': evidence.canonical(provenance(meta)).decode('utf-8'),
              'metrics_json': evidence.canonical(metrics(row, meta)).decode('utf-8')}
    record_sha = hashlib.sha256(evidence.canonical({'record': values, 'hits': hits})).hexdigest()
    values['record_sha'] = record_sha
    columns = list(values)
    con.execute(f"INSERT INTO evidence_records ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", list(values.values()))
    con.executemany('INSERT INTO evidence_hits VALUES (?,?,?,?,?)',
                    [(row['id'], h['meme_id'], h['term'], h['start'], h['end']) for h in hits])
    return thread_key


def build_snapshot(source_database, output_root, *, catalog_path=evidence.CATALOG_PATH,
                   review_path=evidence.REVIEW_PATH, publish=True):
    """Explicit static source -> entirely new derivative; failures never publish CURRENT."""
    source, output = Path(source_database).resolve(), Path(output_root).resolve()
    catalog_path, review_path = Path(catalog_path).resolve(), Path(review_path).resolve()
    if source.is_relative_to(ROOT / 'data'):
        raise ValueError('source_must_be_static_backup_outside_live_data')
    if output.is_relative_to(source.parent) or output.is_relative_to(ROOT / 'data') or output.is_relative_to(catalog_path.parent) or output.is_relative_to(review_path.parent):
        raise ValueError('output_must_be_outside_source_and_protected_data')
    source_before = source_fingerprint(source)
    catalog_bytes, review_bytes = catalog_path.read_bytes(), review_path.read_bytes()
    catalog = json.loads(catalog_bytes)
    if (not isinstance(catalog, list) or len(catalog) != 150 or len({item['id'] for item in catalog}) != 150
            or not all(isinstance(item.get('aliases'), list) and all(isinstance(a, str) for a in item['aliases']) for item in catalog)):
        raise ValueError('requires_original_150_definitions_and_aliases')
    aliases = {item['id']: {alias.casefold() for alias in item['aliases']} for item in catalog}
    snapshot_id = 'ev1-' + uuid.uuid4().hex
    folder = output / snapshot_id
    folder.mkdir(parents=True, exist_ok=False)
    database = folder / 'evidence.sqlite3'
    built_at, read_started = now(), now()
    source_con = sqlite3.connect(source.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=5)
    source_con.row_factory = sqlite3.Row
    source_con.execute('PRAGMA query_only=ON')
    source_con.execute('BEGIN')
    target = sqlite3.connect(database)
    target.executescript(SCHEMA)
    cubes, items = defaultdict(Counter), defaultdict(Counter)
    display_pool, pair_pool = defaultdict(list), defaultdict(list)
    pairs, pair_threads, overlaps = Counter(), defaultdict(set), set()
    exclusions = Counter()
    logical = hashlib.sha256()
    try:
        with target:
            target.executemany('INSERT INTO definitions VALUES (?,?,?,?)',
                               [(item['id'], ordinal, item['name'], evidence.canonical(item['aliases']).decode('utf-8')) for ordinal, item in enumerate(catalog)])
            hit_map = defaultdict(list)
            for hit in source_con.execute("SELECT h.record_id,h.meme_id,h.term,h.start,h.end FROM hits h JOIN records r ON r.id=h.record_id WHERE r.data_mode='real' AND r.platform IN ('wb','tieba') ORDER BY h.record_id,h.meme_id,h.start,h.end"):
                value = dict(hit)
                logical.update(evidence.canonical({'hit': value}) + b'\n')
                hit_map[value['record_id']].append(value)
            for raw in source_con.execute("SELECT * FROM records WHERE data_mode='real' AND platform IN ('wb','tieba') ORDER BY id"):
                row = dict(raw)
                logical.update(evidence.canonical({'record': row}) + b'\n')
                meta = object_metadata(row.get('metadata'))
                day = annual.published_day(row) if row['platform'] == 'wb' else _publication_day(row['kind'], row.get('published_at'), row.get('metadata'))
                day = day.isoformat() if hasattr(day, 'isoformat') else day
                if day is None:
                    exclusions[row['platform'] + ':unknown_or_inconsistent_publication'] += 1
                    continue
                if not evidence.START <= day <= evidence.END:
                    exclusions[row['platform'] + ':outside_window'] += 1
                    continue
                if not isinstance(row.get('text'), str):
                    raise ValueError('source_record_text_not_string')
                row['day'] = day
                role = roles(row, meta)
                flags, measured = record_flags(row, meta, role), metrics(row, meta)
                valid = []
                for hit in hit_map.pop(row['id'], []):
                    mid, term, start, end = (hit[key] for key in ('meme_id', 'term', 'start', 'end'))
                    if mid not in aliases:
                        exclusions['hits:unknown_definition'] += 1
                        continue
                    if (not isinstance(term, str) or term.casefold() not in aliases[mid]
                            or type(start) is not int or type(end) is not int or not 0 <= start < end <= len(row['text'])
                            or row['text'][start:end] != term):
                        exclusions['hits:invalid_span_or_alias'] += 1
                        continue
                    valid.append(hit)
                by_mid = defaultdict(list)
                for hit in valid:
                    by_mid[hit['meme_id']].append(hit)
                spans = {(h['start'], h['end'], h['term']) for h in valid}
                keys = list(scopes(row['platform'], role, day[:7]))
                for key in keys:
                    c = cubes[key]
                    c['denominator_records'] += 1
                    c[{'post': 'posts', 'floor': 'floors', 'preview': 'previews'}.get(role, 'unknown_role')] += 1
                    for flag in ('title_only', 'body_incomplete', 'context_missing', 'context_truncated'):
                        c[flag] += bool(flags[flag])
                    c['day:' + day] += 1
                    for metric, measurement in measured.items():
                        c['metric:' + metric + ':' + measurement['status']] += 1
                    if valid:
                        c['literal_records'] += 1
                        c['literal_occurrences'] += len(spans)
                        c['stored_hit_rows'] += len(valid)
                        c['record_definition_pairs'] += len(by_mid)
                if not valid:
                    continue
                thread_key = _store_record(target, row, role, meta, valid)
                for mid, word_hits in by_mid.items():
                    for key in keys:
                        c = items[(*key, mid)]
                        c['matched_records'] += 1
                        c['occurrences'] += len({(h['start'], h['end'], h['term']) for h in word_hits})
                        c[{'post': 'posts', 'floor': 'floors', 'preview': 'previews'}.get(role, 'unknown_role')] += 1
                        c['with_context'] += bool(row.get('context'))
                        for flag in ('title_only', 'body_incomplete', 'context_missing', 'context_truncated'):
                            c[flag] += bool(flags[flag])
                        pool = display_pool[(*key, mid)]
                        if len(pool) < 12:
                            pool.append(row['id'])
                for left, right in combinations(sorted(by_mid), 2):
                    left_spans = {(h['start'], h['end'], h['term']) for h in by_mid[left]}
                    right_spans = {(h['start'], h['end'], h['term']) for h in by_mid[right]}
                    for key in keys:
                        pair_key = (*key, left, right)
                        pairs[pair_key] += 1
                        pair_threads[pair_key].add(thread_key)
                        if left_spans & right_spans:
                            overlaps.add(pair_key)
                        if len(pair_pool[pair_key]) < 6:
                            pair_pool[pair_key].append(row['id'])
            read_finished = now()
            source_con.close()
            source_con = None
            all_keys = list(product(('all', 'wb', 'tieba'), ('all', 'post', 'floor', 'preview'), ['all', *evidence.MONTHS]))
            for key in all_keys:
                c = cubes[key]
                denominator = c['denominator_records']
                summary = {name: c[name] for name in ('denominator_records', 'literal_records', 'literal_occurrences',
                                                      'stored_hit_rows', 'record_definition_pairs', 'posts', 'floors', 'previews')}
                summary.update(sample_status='sampled' if denominator else 'no_sample', quality=_quality(c),
                               days_with_samples=sum(k.startswith('day:') for k in c),
                               missing_metrics={metric: c['metric:' + metric + ':missing'] for metric in ('likes', 'comments', 'shares', 'views')},
                               unknown_metrics={metric: c['metric:' + metric + ':provenance_unknown'] for metric in ('likes', 'comments', 'shares', 'views')},
                               nonzero_definitions=sum(items[(*key, item['id'])]['matched_records'] > 0 for item in catalog))
                if not denominator:
                    for field in ('literal_records', 'literal_occurrences', 'stored_hit_rows', 'record_definition_pairs', 'nonzero_definitions'):
                        summary[field] = None
                target.execute('INSERT INTO summary_cube VALUES (?,?,?,?)', (*key, evidence.canonical(summary).decode('utf-8')))
                for ordinal, item in enumerate(catalog):
                    counter = items[(*key, item['id'])]
                    payload = {'meme_id': item['id'], 'name': item['name'],
                               **{field: counter[field] for field in ('matched_records', 'occurrences', 'posts', 'floors', 'previews', 'with_context', 'title_only')},
                               'sample_status': summary['sample_status'], 'quality': _quality(counter)}
                    if not denominator:
                        payload['matched_records'] = payload['occurrences'] = None
                    target.execute('INSERT INTO item_cube VALUES (?,?,?,?,?,?)', (*key, item['id'], ordinal, evidence.canonical(payload).decode('utf-8')))
            for key, pool in display_pool.items():
                target.executemany('INSERT INTO example_pool VALUES (?,?,?,?,?,?)', [(*key, rank, rid) for rank, rid in enumerate(pool)])
            for key, count in pairs.items():
                target.execute('INSERT INTO pair_cube VALUES (?,?,?,?,?,?,?,?)', (*key, count, len(pair_threads[key]), key in overlaps))
                target.executemany('INSERT INTO pair_example_pool VALUES (?,?,?,?,?,?,?)', [(*key, rank, rid) for rank, rid in enumerate(pair_pool[key])])
            catalog_sha = hashlib.sha256(catalog_bytes).hexdigest()
            review_sha = hashlib.sha256(review_bytes).hexdigest()
            target.executemany('INSERT INTO meta VALUES (?,?)', [('schema_version', str(evidence.SCHEMA_VERSION)),
                ('snapshot_id', snapshot_id), ('catalog_sha256', catalog_sha), ('review_sha256', review_sha),
                ('source_logical_sha256', logical.hexdigest()), ('literal_match_method', evidence.MATCH_METHOD),
                ('window_start', evidence.START), ('window_end', evidence.END)])
        if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or target.execute('PRAGMA foreign_key_check').fetchone() is not None:
            raise ValueError('derived_snapshot_integrity_failed')
        expected_records = cubes[('all', 'all', 'all')]['literal_records']
        if target.execute('SELECT count(*) FROM evidence_records').fetchone()[0] != expected_records:
            raise ValueError('derived_snapshot_count_mismatch')
        target.close()
        target = None
        if source_fingerprint(source) != source_before or catalog_path.read_bytes() != catalog_bytes or review_path.read_bytes() != review_bytes:
            raise ValueError('source_or_frozen_bindings_changed')
        manifest = {'schema_version': evidence.SCHEMA_VERSION, 'snapshot_id': snapshot_id, 'status': 'ready',
                    'built_at': built_at, 'source_read_started_at': read_started, 'source_read_finished_at': read_finished,
                    'literal_match_method': evidence.MATCH_METHOD, 'catalog_sha256': catalog_sha, 'review_sha256': review_sha,
                    'source_database_sha256': source_before['database']['sha256'], 'source_files': source_before,
                    'source_logical_sha256': logical.hexdigest(), 'source_mode': 'explicit_static_backup_immutable_read_only',
                    'database_bytes': database.stat().st_size, 'database_sha256': evidence.file_sha(database),
                    'window': {'start': evidence.START, 'end': evidence.END, 'timezone': 'Asia/Shanghai', 'months': annual.months()},
                    'excluded': dict(sorted(exclusions.items())),
                    'methodology': {'literal_match_method': evidence.MATCH_METHOD,
                        'denominator': '所选范围可信日期真实记录去重数，包含未命中上下文记录；unknown role只在all中。',
                        'counts': 'matched_records按词条和记录去重；literal_occurrences跨定义同字符span去重；stored_hit_rows保留定义重复。',
                        'evidence_scope': '仅正文中的已存且校验通过的原词形命中，不匹配context，不使用query标签补计。',
                        'sampling': '关键词搜索和不完整分页样本，不是总体频率或代表性趋势；展示例句不是统计抽样。'},
                    'warnings': ['年度语料尚未证明采完；字面候选不是已消歧梗义。',
                                 '首尾月不足整月；只读既有纯文本，缺失媒体、标题正文和完整回复树不得补写。',
                                 '原句内容SHA与回执SHA分开；缺回执SHA不推断或合成。']}
        atomic_json(folder / 'manifest.json', manifest)
        if publish:
            atomic_json(output / 'CURRENT.json', {'schema_version': evidence.SCHEMA_VERSION, 'snapshot_id': snapshot_id})
        return manifest
    finally:
        if source_con is not None:
            source_con.close()
        if target is not None:
            target.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-static-db', required=True, type=Path)
    parser.add_argument('--output-root', type=Path, default=evidence.SNAPSHOT_ROOT)
    parser.add_argument('--catalog', type=Path, default=evidence.CATALOG_PATH)
    parser.add_argument('--review', type=Path, default=evidence.REVIEW_PATH)
    parser.add_argument('--no-publish', action='store_true')
    args = parser.parse_args(argv)
    result = build_snapshot(args.source_static_db, args.output_root, catalog_path=args.catalog,
                            review_path=args.review, publish=not args.no_publish)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
