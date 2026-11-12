"""Independent read-only annual Tieba data export. No collection or API actions.

Every input is explicit. One query-only 128-page SQLite in-memory backup supplies
both authoritative data and coverage. The separately captured catalog/checkpoint
are NOT atomic with that SQL snapshot. Only an authorized caller may run a real
export; tests must use fake inputs in a temporary directory.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import csv
import hashlib
import html
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import audit_tieba_campaign as audit
from scripts import report_tieba_campaign as coverage
from scripts import tieba_campaign_state as progress

SCHEMA = 'memescope.tieba.annual-data-export.v1'
CSV_FIELDS = ('id', 'platform', 'kind', 'source_id', 'post_id', 'parent_id', 'url',
              'text', 'context', 'published_at', 'collected_at', 'query', 'batch',
              'publication_date_shanghai', 'publication_precision', 'batch_scope',
              'recorded_query_ids_lower_bound', 'metadata')
HIT_FIELDS = ('record_id', 'meme_id', 'term', 'start', 'end')


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def _finish(handle):
    handle.flush()
    os.fsync(handle.fileno())


def _write(path, value, *, raw=False):
    with Path(path).open('xb') as handle:
        handle.write(value if raw else (_json(value) + '\n').encode('utf-8'))
        _finish(handle)


def csv_text(value):
    """Every string gets one apostrophe; stripping exactly one reverses it.

    This also escapes pre-existing apostrophes, formula triggers, tabs/CR and
    numeric source IDs. CSV is a reading view, not the typed authority.
    """
    if value is None:
        return ''
    if isinstance(value, str):
        return "'" + value
    if isinstance(value, (dict, list)):
        return "'" + _json(value)
    if isinstance(value, bytes):
        return "'" + _json(_json_value(value))
    return value


def _json_value(value):
    # SQLite BLOB cannot be represented as a JSON primitive. The storage type
    # map disambiguates this explicit lossless byte encoding from a real object.
    if isinstance(value, bytes):
        return {'sqlite_blob_base64': base64.b64encode(value).decode('ascii')}
    return value


def _columns(con, table):
    return [row[1] for row in con.execute(f'PRAGMA table_info({audit._quoted(table)})')]


def _typed_rows(con, table, *, where='', order=''):
    columns = _columns(con, table)
    if not columns:
        raise ValueError('required_table_missing: ' + table)
    projection = ','.join([*(audit._quoted(col) for col in columns),
                           *(f'typeof({audit._quoted(col)})' for col in columns)])
    sql = f'SELECT {projection} FROM {audit._quoted(table)} {where} {order}'
    for row in con.execute(sql):
        n = len(columns)
        yield dict(zip(columns, row[:n])), dict(zip(columns, row[n:]))


def _csv(path, rows, fields):
    count = 0
    with Path(path).open('x', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({key: csv_text(row.get(key)) for key in fields})
            count += 1
        _finish(handle)
    return count


def _file_info(path, count, unit, format):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
            size += len(chunk)
    return {'sha256': digest.hexdigest(), 'bytes': size, 'count': count,
            'count_unit': unit, 'format': format}


def _inputs(catalog_path, state_path):
    capture_started = audit._now()
    catalog_raw = Path(catalog_path).read_bytes()
    checkpoint_raw = Path(state_path).read_bytes()
    capture_finished = audit._now()
    catalog, checkpoint = json.loads(catalog_raw), json.loads(checkpoint_raw)
    digest = hashlib.sha256(catalog_raw).hexdigest()
    plan = checkpoint['plan']
    progress.validate_frozen(plan, catalog, progress._original_plan(catalog), catalog_sha256=digest)
    counts = (len(catalog), len({row['name'] for row in catalog}), len(plan['queries']))
    if counts != (150, 139, 143):
        raise ValueError('export_requires_150_definitions_139_names_143_queries')
    return catalog_raw, checkpoint_raw, catalog, checkpoint, {
        'started_at': capture_started, 'finished_at': capture_finished,
        'not_atomic_with_database': True,
        'catalog_source': str(Path(catalog_path).resolve()), 'catalog_sha256': digest,
        'checkpoint_source': str(Path(state_path).resolve()),
        'checkpoint_sha256': hashlib.sha256(checkpoint_raw).hexdigest(),
        'checkpoint_updated_at': checkpoint.get('runtime', {}).get('updated_at')}


def export_data(*, database, state_path, catalog_path, directory):
    """Explicit authorized export; NEVER call with production inputs in tests.

    An existing directory is rejected before reading any input. Failure leaves a
    fenced partial directory; only manifest.json + its SHA mark a finished export.
    No input or previous output is ever overwritten, initialized, or repaired.
    """
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    started = audit._now()
    _write(directory / 'EXPORT-STARTED.json', {'schema': SCHEMA, 'started_at': started,
        'status': 'started; require final manifest.json and manifest.sha256',
        'window_complete': False, 'nested_replies_complete': False})
    catalog_raw, checkpoint_raw, catalog, checkpoint, capture = _inputs(catalog_path, state_path)
    _write(directory / 'catalog.json', catalog_raw, raw=True)
    files = {}
    def register(name, count, unit, format):
        files[name] = _file_info(directory / name, count, unit, format)
    register('EXPORT-STARTED.json', 1, 'json_document', 'json')
    register('catalog.json', len(catalog), 'definitions', 'json')
    by_keyword = {row['keyword'].casefold(): qid for qid, row in checkpoint['plan']['queries'].items()}
    del checkpoint
    eligible, evidence = set(), {}
    scopes = Counter({'campaign': 0, 'legacy_non_campaign': 0})
    kinds = Counter({'post': 0, 'comment': 0})
    dates = {key: Counter() for key in ('all', 'campaign', 'legacy_non_campaign')}
    with audit.memory_snapshot(database) as (con, snapshot):
        if con.execute('PRAGMA query_only').fetchone()[0] != 1 or snapshot['backup_pages_per_step'] != 128:
            raise ValueError('requires_query_only_128_page_memory_backup')
        with (directory / 'records.jsonl').open('x', encoding='utf-8', newline='') as jl, \
                (directory / 'records.csv').open('x', encoding='utf-8-sig', newline='') as cs:
            writer = csv.DictWriter(cs, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for record, types in _typed_rows(con, 'records',
                    where="WHERE platform='tieba' AND data_mode='real'", order='ORDER BY id'):
                day = audit._publication_day(record['kind'], record['published_at'], record['metadata'])
                evidence[record['id']] = day
                if day is None or not progress.WINDOW[0] <= day <= progress.WINDOW[1]:
                    continue
                if record['id'] in eligible:
                    raise ValueError('duplicate_export_record_identity')
                eligible.add(record['id'])
                meta = json.loads(record['metadata'])
                pub = audit.publication({'value': meta.get('time_original'), 'source': meta.get('time_source'),
                                         'timezone': meta.get('source_timezone')}, record['kind'])
                scope = 'campaign' if record.get('batch') == coverage.CAMPAIGN else 'legacy_non_campaign'
                qids = list(dict.fromkeys(by_keyword[obs['query'].casefold()]
                    for obs in meta.get('observations', []) if isinstance(obs, dict)
                    and obs.get('batch') == coverage.CAMPAIGN and isinstance(obs.get('query'), str)
                    and obs['query'].casefold() in by_keyword))
                derived = {'publication_date_shanghai': day, 'publication_precision': pub['published_precision'],
                           'validated_original_publication': pub, 'batch_scope': scope,
                           'recorded_query_ids_lower_bound': qids}
                jl.write(_json({'record': {key: _json_value(value) for key, value in record.items()},
                                'sqlite_storage_types': types, 'derived': derived}) + '\n')
                view = {**record, **derived}
                writer.writerow({key: csv_text(view.get(key)) for key in CSV_FIELDS})
                scopes[scope] += 1
                kinds[record['kind']] += 1
                dates['all'][day] += 1
                dates[scope][day] += 1
            _finish(jl)
            _finish(cs)
        register('records.jsonl', len(eligible), 'records', 'jsonl')
        register('records.csv', len(eligible), 'records', 'csv_reading_view')
        hits_count, records_with_hits = 0, set()
        hits_catalog = Counter({'in_original_catalog': 0, 'outside_original_catalog': 0})
        catalog_ids = {row['id'] for row in catalog}
        with (directory / 'hits.jsonl').open('x', encoding='utf-8', newline='') as jl, \
                (directory / 'hits.csv').open('x', encoding='utf-8-sig', newline='') as cs:
            writer = csv.DictWriter(cs, fieldnames=HIT_FIELDS)
            writer.writeheader()
            for hit, types in _typed_rows(con, 'hits', order='ORDER BY record_id,meme_id,start,end'):
                if hit['record_id'] not in eligible:
                    continue
                jl.write(_json({'hit': {key: _json_value(value) for key, value in hit.items()},
                                'sqlite_storage_types': types}) + '\n')
                writer.writerow({key: csv_text(hit.get(key)) for key in HIT_FIELDS})
                hits_count += 1
                records_with_hits.add(hit['record_id'])
                hits_catalog['in_original_catalog' if hit['meme_id'] in catalog_ids else 'outside_original_catalog'] += 1
            _finish(jl)
            _finish(cs)
        register('hits.jsonl', hits_count, 'literal_hit_relationships', 'jsonl')
        register('hits.csv', hits_count, 'literal_hit_relationships', 'csv_reading_view')
        report = coverage.coverage_report(database=database, state_path=state_path, catalog_path=catalog_path,
                    _snapshot=(con, snapshot), _input_bytes=(catalog_raw, checkpoint_raw))
        if report['publication_distribution']['within_window_records'] != len(eligible):
            raise ValueError('same_snapshot_record_coverage_count_mismatch')
        _write(directory / 'coverage.json', report)
        register('coverage.json', 1, 'json_document', 'json')
        for name in ('definitions', 'queries', 'source_gaps'):
            rows = report[name]
            filename = name.replace('_', '-') + '.jsonl'
            with (directory / filename).open('x', encoding='utf-8', newline='') as handle:
                for row in rows:
                    handle.write(_json(row) + '\n')
                _finish(handle)
            register(filename, len(rows), name, 'jsonl')
            fields = list(dict.fromkeys(key for row in rows for key in row))
            if not fields:
                fields = ['scope', 'query_id', 'keyword', 'thread_id', 'status', 'reason',
                          'source_url', 'automatic_retry_allowed']
            csv_name = name.replace('_', '-') + '.csv'
            register(csv_name, _csv(directory / csv_name, rows, fields), name, 'csv_reading_view')
        distribution = audit._coverage(eligible, evidence)
        global_distribution = audit._coverage(set(evidence), evidence)
        database_counts = dict(report['database_counts'])
        snapshot_info = dict(snapshot)
    manifest = {'schema': SCHEMA, 'at': snapshot_info['finished_at'],
        'at_meaning': 'UTC time backup completed; logical snapshot point lies within backup start/finish interval',
        'export_started_at': started, 'export_finished_at': audit._now(),
        'output_directory': str(directory), 'database_snapshot': snapshot_info,
        'input_capture': capture, 'checkpoint_not_atomic_with_database': True,
        'scope': report['scope'], 'batch': coverage.CAMPAIGN,
        'counts': {'annual_records': len(eligible), 'literal_hit_relationships': hits_count,
                   'annual_records_with_stored_literal_hits': len(records_with_hits),
                   'annual_records_without_stored_literal_hits': len(eligible) - len(records_with_hits),
                   'records_by_batch_scope': dict(scopes), 'records_by_kind': dict(kinds),
                   'hits_catalog_membership': dict(hits_catalog), 'database_tables_all_sources': database_counts},
        'annual_publication_distribution': distribution,
        'all_real_tieba_publication_distribution': global_distribution,
        'records_by_date_by_batch_scope': {key: dict(sorted(value.items())) for key, value in dates.items()},
        'window_complete': False, 'nested_replies_complete': False, 'semantic_confirmation': False,
        'export_artifacts_complete': True, 'files': files,
        'integrity': 'SHA256/byte counts cover every preceding output; manifest.sha256 separately hashes manifest.json (no circular self hash)',
        'methodology': report['methodology'] + [
            'records.jsonl preserves every original SQLite column and its typeof; metadata remains its exact original SQLite string. BLOB values have explicit lossless base64 encoding.',
            'Dataset and hits and coverage use the identical query-only memory connection; no second SQL backup. Catalog/checkpoint bytes are captured separately, NOT atomic with SQL.',
            'campaign means records.batch exactly equals the fixed campaign; legacy_non_campaign includes any other/null batch regardless of later observations.',
            'CSV is only a reading view: every string value has one leading apostrophe, remove exactly one to recover the original string; JSONL is unchanged. Import long IDs as TEXT.',
            'CSV blank/null, SQLite types, publication precision, and authoritative original evidence must be taken from JSONL. No dates inferred from collection, parent, quoted, or search time.',
            'Annual data includes related/context-only records without stored literal hits; do not equate every corpus record with a keyword hit.',
            'Saved hit positions/terms are literal candidates, not recomputed semantic confirmations, search totals, platform frequency, or full coverage.']}
    readme = '\n'.join(['# 贴吧固定年度原始数据（进行中只读快照）', '',
        f"- UTC SQL backup完成：{manifest['at']}；128页/步、query-only，仅一次内存一致backup。",
        '- SQL与catalog/断点分别捕获，非原子；确切逻辑快照时刻只知位于SQL backup开始/完成区间。',
        '- 固定inclusive上海年度2025-10-26—2026-10-25，150定义/139名称/143 queryID；全部定义ID/重复名称独立保留。',
        f'- 自身原发表证据合格年度记录：{len(eligible)}；原字面hits关系：{hits_count}。',
        f'- records.batch精确分层：{_json(dict(scopes))}；legacy_non_campaign不是本批次新增。',
        '- records.jsonl是权威：record原全部SQLite列（metadata原字符串），sqlite_storage_types原类型；derived明确为验证后日期/精度及观察归属下界。',
        '- BLOB用sqlite_blob_base64对象加blob类型映射无损表示；非有限JSON数字拒绝，不静默改写。',
        '- CSV仅安全阅读视图：**所有字符串**前置一个单引号（包括本来有单引号的字符串、=,+,-,@、tab/CR、URL/正文及长ID）。读取时去掉恰好一个前置单引号可还原原字符串，JSONL完全未改。',
        '- CSV长source/post/parent ID必须按TEXT导入；空值、SQLite存储类型和日期精度以JSONL及其自身原发表证据为准。',
        '- 年度语料包含相关帖子/上下文/context-only但无已保存字面hits的记录，不代表每条都正文命中；有/无原hits记录数在manifest独立列出。',
        '- hits.jsonl保留这些dataset记录的全部原hits列及关系；不能将字面候选当语义确认、全网频次或总搜索量。',
        '- coverage.json / definitions.jsonl / queries.jsonl / source-gaps.jsonl及相应三个CSV与dataset使用同一SQL快照；CSV嵌套值为JSON字符串，再统一前置单引号。断点非SQL原子，观察计数仅插入时下界，不是ACK。',
        '- 全年完整性与完整楼中楼均false；源缺口/preview/done不能升级为真实完成或API28证明。不获取采集API、不停止/重启/打开浏览器。',
        '- EXPORT-STARTED.json不是成功证明；仅最终manifest.json与manifest.sha256存在且全部文件SHA/数量吻合才是完整导出工件（不代表完整年度数据）。', ''])
    table = ['## 查询概览（不同定义/查询计数不可直接相加）', '',
             '| queryID | 关键字 | 可见状态 | 候选线程 | 年度精确字面候选记录 |',
             '| --- | --- | --- | ---: | ---: |']
    for row in report['queries']:
        keyword = html.escape(row['keyword']).replace('|', '\\|').replace('\r', ' ').replace('\n', ' ')
        table.append(f"| {row['query_id']} | {keyword} | {row['visible_status']} | "
                     f"{row['candidate_threads']} | {row['annual_exact_keyword_literal_candidate_records']} |")
    readme += '\n'.join(table) + '\n'
    _write(directory / 'README.md', readme.encode('utf-8'), raw=True)
    register('README.md', 1, 'readme_document', 'markdown')
    manifest['export_finished_at'] = audit._now()
    _write(directory / 'manifest.json', manifest)
    digest = hashlib.sha256((directory / 'manifest.json').read_bytes()).hexdigest()
    _write(directory / 'manifest.sha256', (digest + '  manifest.json\n').encode('ascii'), raw=True)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = export_data(database=args.db, state_path=args.state, catalog_path=args.catalog, directory=args.out_dir)
    print(_json({'output_directory': manifest['output_directory'], 'at': manifest['at'],
                 'counts': manifest['counts'], 'window_complete': False, 'nested_replies_complete': False}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
