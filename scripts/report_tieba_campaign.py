"""Read-only, partial Tieba annual coverage export; no transport or resume actions.

Counts are DISTINCT stored identities, not semantic frequency or platform coverage.
Publication is revalidated by the existing auditor. Query observations are an
insert-time lower bound: append-only deduplication need not update old metadata.
The checkpoint and query-only in-memory SQL backup are separate snapshots.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import nullcontext
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import audit_tieba_campaign as audit
from scripts import tieba_campaign_state as progress

CAMPAIGN = 'tieba-year-20251026-20261025'


def now():
    return datetime.now(timezone.utc).isoformat()


def coverage_report(*, database, state_path, catalog_path, _snapshot=None, _input_bytes=None):
    """Read named inputs, or use a paired caller-owned SQL snapshot/input capture.

    The private pair never opens files, creates another backup, or closes the
    supplied connection. Catalog/checkpoint capture remains non-atomic with SQL.
    """
    if (_snapshot is None) != (_input_bytes is None):
        raise ValueError('snapshot_and_input_bytes_must_be_provided_together')
    started = now()
    if _input_bytes is None:
        catalog_raw = Path(catalog_path).read_bytes()
    else:
        catalog_raw, checkpoint_raw = _input_bytes
    catalog = json.loads(catalog_raw)
    if _input_bytes is None:
        checkpoint_raw = Path(state_path).read_bytes()
    checkpoint = json.loads(checkpoint_raw)
    plan = checkpoint['plan']
    digest = hashlib.sha256(catalog_raw).hexdigest()
    progress.validate_frozen(plan, catalog, progress._original_plan(catalog), catalog_sha256=digest)
    status = progress.completion_summary(plan)
    queries = {row['query_id']: row for item in status['memes'] for row in item['queries']}
    by_keyword = {row['keyword'].casefold(): qid for qid, row in queries.items()}
    evidence = {}
    literal = defaultdict(set)
    exact_literal = defaultdict(set)
    observations = defaultdict(set)
    kinds = Counter()
    with (audit.memory_snapshot(database) if _snapshot is None else nullcontext(_snapshot)) as (con, snapshot):
        for ident, kind, published_at, metadata in con.execute(
                "SELECT id,kind,published_at,metadata FROM records WHERE platform='tieba' AND data_mode='real'"):
            day = audit._publication_day(kind, published_at, metadata)
            evidence[ident] = day
            kinds[kind] += 1
            if day is None or not progress.WINDOW[0] <= day <= progress.WINDOW[1]:
                continue
            meta = json.loads(metadata)
            for observation in meta.get('observations', []):
                if not isinstance(observation, dict) or observation.get('batch') != CAMPAIGN:
                    continue
                keyword = observation.get('query')
                qid = by_keyword.get(keyword.casefold()) if isinstance(keyword, str) else None
                if qid is not None:
                    observations[qid].add(ident)
        for ident, meme_id, term in con.execute(
                "SELECT DISTINCT h.record_id,h.meme_id,h.term FROM hits h JOIN records r ON r.id=h.record_id "
                "WHERE r.platform='tieba' AND r.data_mode='real'"):
            day = evidence[ident]
            if day is None or not progress.WINDOW[0] <= day <= progress.WINDOW[1]:
                continue
            literal[meme_id].add(ident)
            qid = by_keyword.get(term.casefold()) if isinstance(term, str) else None
            if qid is not None and meme_id in queries[qid]['meme_ids']:
                exact_literal[qid].add(ident)
        database_counts = {table: con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                           for table in ('records', 'hits', 'analysis_runs')}
    query_rows = []
    thread_queries = defaultdict(list)
    for qid, row in queries.items():
        threads = row['details']['threads']
        for tid in threads:
            thread_queries[tid].append(qid)
        query_rows.append({
            'query_id': qid, 'keyword': row['keyword'], 'meme_ids': row['meme_ids'],
            'visible_status': row['status'], 'search': row['search'],
            'candidate_threads': len(threads),
            'detail_status': row['details']['status'],
            'detail_status_counts': dict(Counter(item['status'] for item in threads.values())),
            'imported_detail_pages': sum(item['receipt_count'] for item in threads.values()),
            'preview_status': row['preview_backfill']['status'],
            'preview_status_counts': dict(Counter(item['status'] for item in row['preview_backfill']['items'].values())),
            'observed_unread_tails': row['observed_unread_tails'],
            'annual_exact_keyword_literal_candidate_records': len(exact_literal[qid]),
            'recorded_query_observation_records_lower_bound': len(observations[qid]),
            'literal_publication_distribution': audit._coverage(exact_literal[qid], evidence),
            'publication_distribution_population': 'annual_eligible_literal_candidates_only',
            'window_complete': False,
        })
    names = {item['id']: item['name'] for item in catalog}
    definition_rows = [{
        'meme_id': row['meme_id'], 'name': names[row['meme_id']],
        'query_ids': [query['query_id'] for query in row['queries']],
        'visible_status': row['status'],
        'annual_literal_candidate_records': len(literal[row['meme_id']]),
        'publication_distribution': audit._coverage(literal[row['meme_id']], evidence),
        'publication_distribution_population': 'annual_eligible_literal_candidates_only',
        'window_complete': False,
    } for row in status['memes']]
    runtime = checkpoint.get('runtime', {})
    blocks = plan.get('source_blocks', {})
    manual_deferrals = runtime.get('manual_source_deferrals', [])
    manual_by_thread = defaultdict(list)
    for entry in manual_deferrals:
        manual_by_thread[entry['thread_id']].append(entry)
    effective_protections = {}
    for tid in dict.fromkeys([*plan['threads'], *blocks, *manual_by_thread]):
        blocked_reason = progress._blocked_source(plan, tid)
        if not blocked_reason and tid not in manual_by_thread:
            continue
        thread_reason = plan['threads'].get(tid, {}).get('reason')
        sources = []
        if thread_reason in progress.BLOCKED_SOURCES:
            sources.append('plan.threads.reason')
        if tid in blocks:
            sources.append('plan.source_blocks')
        if tid in manual_by_thread:
            sources.append('runtime.manual_source_deferrals')
        effective_protections[tid] = {
            'protection_sources': sources, 'plan_source_block_reason': blocks.get(tid),
            'thread_reason_block': thread_reason if thread_reason in progress.BLOCKED_SOURCES else None,
            'runtime_manual_deferrals': manual_by_thread.get(tid, []),
            'effective_reason': blocked_reason or manual_by_thread[tid][0].get('reason'),
            'automatic_retry_allowed': False,
        }
    gaps = []
    for tid, thread in plan['threads'].items():
        if thread['status'] not in ('error', 'limited') and tid not in effective_protections:
            continue
        protected_only = thread['status'] not in ('error', 'limited')
        protection = effective_protections.get(tid, {})
        gaps.append({'scope': 'source_block' if protected_only else 'detail',
                     'thread_id': tid, 'query_ids': thread_queries.get(tid, []),
                     'status': 'protected' if protected_only else thread['status'],
                     'detail_status': thread['status'],
                     'reason': protection.get('effective_reason') if protected_only else thread['reason'],
                     'source_block_reason': blocks.get(tid),
                     'protection_sources': protection.get('protection_sources', []),
                     'runtime_manual_deferrals': manual_by_thread.get(tid, []),
                     'next_page': thread['next_page'],
                     'imported_page_count': len(thread['read_pages']),
                     'automatic_retry_allowed': False, 'source_url': f'https://tieba.baidu.com/p/{tid}'})
    for tid, protection in effective_protections.items():
        if tid not in plan['threads']:
            gaps.append({'scope': 'source_block', 'thread_id': tid, 'query_ids': thread_queries.get(tid, []),
                         'status': 'protected', 'reason': protection['effective_reason'],
                         'source_block_reason': blocks.get(tid), **protection,
                         'automatic_retry_allowed': False, 'source_url': f'https://tieba.baidu.com/p/{tid}'})
    for qid, row in queries.items():
        if row['search']['status'] in ('error', 'limited'):
            gaps.append({'scope': 'search', 'query_id': qid, 'keyword': row['keyword'],
                         **row['search'], 'automatic_retry_allowed': False})
    for key, item in status['preview_backfill']['items'].items():
        if item['status'] in ('error', 'limited'):
            gaps.append({'scope': 'preview', 'preview_key': key, **item,
                         'source_block_reason': blocks.get(item['thread_id']), 'automatic_retry_allowed': False})
    for tid, tail in status['observed_unread_tails'].items():
        gaps.append({'scope': 'observed_unread_tail', 'query_ids': thread_queries.get(tid, []), **tail,
                     'detail_status': plan['threads'][tid]['status'],
                     'source_block_reason': blocks.get(tid),
                     'protection_sources': effective_protections.get(tid, {}).get('protection_sources', []),
                     'runtime_manual_deferrals': manual_by_thread.get(tid, []),
                     'automatic_retry_allowed': False, 'source_url': f'https://tieba.baidu.com/p/{tid}'})
    return {
        'schema': 'memescope.tieba.coverage-snapshot.v1', 'report_started_at': started,
        'report_finished_at': now(), 'partial_snapshot': True,
        'scope': {'definitions': len(catalog), 'distinct_names': len({item['name'] for item in catalog}),
                  'queries': len(queries), 'window': list(progress.WINDOW), 'timezone': progress.TIMEZONE,
                  'catalog_sha256': digest, 'frozen_plan_verified': True},
        'checkpoint_snapshot': {'source': str(Path(state_path).resolve()),
                                'sha256': hashlib.sha256(checkpoint_raw).hexdigest(),
                                'updated_at': runtime.get('updated_at'), 'runtime_status': runtime.get('status'),
                                'not_atomic_with_database': True,
                                'receipt_status_counts': dict(Counter(item['status'] for item in plan['receipts'].values()))},
        'database_snapshot': snapshot, 'database_counts': database_counts,
        'real_tieba_by_kind': dict(kinds), 'publication_distribution': audit._coverage(set(evidence), evidence),
        'queue': {'search_status_counts': dict(Counter(row['search']['status'] for row in queries.values())),
                  'thread_status_counts': dict(Counter(row['status'] for row in plan['threads'].values())),
                  'preview_status_counts': status['preview_backfill']['counts'],
                  'visible_work_done': status['visible_work_done'],
                  'primary_visible_work_done': status['primary_visible_work_done'],
                  'search_visible_end': status['search_visible_end'],
                  'observed_unread_tails': status['observed_unread_tails']},
        'source_protections': dict(blocks), 'source_protections_scope': 'plan.source_blocks_only',
        'runtime_manual_source_deferrals': manual_deferrals,
        'effective_source_protections': effective_protections,
        'effective_source_protections_scope': 'source_specific_ensure_source_allowed_checks_only',
        'source_gaps': gaps,
        'definitions': definition_rows, 'queries': query_rows,
        'nested_replies_complete': False, 'window_complete': False,
        'methodology': [
            '仅real/tieba，按每条记录自己的原始发表字段复核上海年度窗口；未知/不一致及窗口外日期单列，不计入年度候选。',
            '年度候选为COUNT DISTINCT记录身份；同一记录可属于多个定义，150定义数字不可相加为独立总量；字面命中不是语义确认。',
            '逐查询字面候选按已保存hits.term与keyword大小写折叠精确相等，不表示该搜索返回量或全平台频率。',
            'query观察仅来自插入时保存的本campaign metadata.observations，去重重采不改旧行，因此是下界；本报告不逐回执SHA复审，也不据此计真实ACK。',
            '详情done仅指当前已发现线程可见页；preview仅为预览，待采任务与来源缺口分别列示；不是全年或完整楼中楼。',
            'source_deleted仅原有原因字段，不据其推断API28；API4/350008及来源缺口不是ACK，禁取及人工暂缓不自动重试。',
            '逐查询/定义日期分布仅覆盖已筛选合格年度字面候选子集，其unknown/outside为0是筛选结果，不能证明对应全部候选没有坏日期；全局发表分布另计所有real/tieba记录。',
            'source_protections仅plan.source_blocks登记；effective_source_protections按原_blocked_source及runtime人工暂缓去重汇总来源级保护，不包含平台门禁或全局运行暂停。',
            '已观察未读尾部在JSON及缺口CSV保留preview_task_id/page/next_page/receipt关联，仅来自原状态汇总；本报告不重验该回执SHA，不猜测新页。',
            '缺口automatic_retry_allowed=false表示当前自动采集策略不重试；非来源保护项可另经明确授权审查，不代表永久不可恢复，本报告不执行retry事件。',
            '断点与只读SQLite备份分别取样，允许运行中小幅领先/滞后；此报告不是旧库逐列保全审计。',
        ],
    }


def write_new(path, text, *, encoding='utf-8'):
    with Path(path).open('x', encoding=encoding, newline='') as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())


def export_report(report, directory):
    """Exclusive new output directory; never overwrite an earlier report."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    write_new(directory / 'report.json', json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    for label, rows, fields in (
        ('queries', report['queries'], ('query_id', 'keyword', 'meme_ids', 'visible_status', 'search',
          'candidate_threads', 'detail_status_counts', 'imported_detail_pages', 'preview_status_counts',
          'annual_exact_keyword_literal_candidate_records', 'recorded_query_observation_records_lower_bound', 'window_complete')),
        ('definitions', report['definitions'], ('meme_id', 'name', 'query_ids', 'visible_status',
          'annual_literal_candidate_records', 'window_complete')),
        ('source-gaps', report['source_gaps'], ('scope', 'query_id', 'query_ids', 'keyword', 'thread_id',
          'preview_key', 'preview_task_id', 'status', 'detail_status', 'reason', 'source_block_reason',
          'protection_sources', 'runtime_manual_deferrals', 'page', 'next_page', 'receipt',
          'imported_page_count', 'receipt_count', 'automatic_retry_allowed', 'source_url')),
    ):
        path = directory / (label + '.csv')
        with path.open('x', encoding='utf-8-sig', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
            writer.writeheader()
            for row in rows:
                writer.writerow({key: json.dumps(row[key], ensure_ascii=False, allow_nan=False)
                                 if isinstance(row.get(key), (dict, list)) else row.get(key, '') for key in fields})
            handle.flush()
            os.fsync(handle.fileno())
    scope, pub, queue = report['scope'], report['publication_distribution'], report['queue']
    lines = ['# 贴吧近一年覆盖与来源缺口（进行中快照）', '',
             f"- 上海年度窗口：{scope['window'][0]}—{scope['window'][1]}；{scope['definitions']}定义 / {scope['distinct_names']}名称 / {scope['queries']}查询。",
             f"- 断点观察：{report['checkpoint_snapshot']['updated_at']}；SQL备份完成：{report['database_snapshot']['finished_at']}（均为UTC，非原子）。",
             f"- 自身发表证据合格年度记录：**{pub['within_window_records']:,}**；未知/不一致：{pub['unknown_or_inconsistent_publication_records']}；窗口外：{pub['outside_window_records']}。",
             f"- 搜索状态：{json.dumps(queue['search_status_counts'], ensure_ascii=False)}；详情状态：{json.dumps(queue['thread_status_counts'], ensure_ascii=False)}；预览：{json.dumps(queue['preview_status_counts'], ensure_ascii=False)}。",
             f"- plan.source_blocks登记：{len(report['source_protections'])}；runtime人工暂缓记录：{len(report['runtime_manual_source_deferrals'])}；有效来源级保护去重数：{len(report['effective_source_protections'])}；缺口条目：{len(report['source_gaps'])}（不同scope可指同一来源，不能相加为独立帖子数）。",
             '- **仍在采集；window_complete=false；完整楼中楼未证明。**', '',
             '## 可访问导出', '',
             f"[{scope['queries']}查询状态和年度字面候选](<{(directory / 'queries.csv').resolve().as_posix()}>) · [{scope['definitions']}定义覆盖](<{(directory / 'definitions.csv').resolve().as_posix()}>) · [来源缺口](<{(directory / 'source-gaps.csv').resolve().as_posix()}>) · [完整JSON（含逐月/逐日分布及证据口径）](<{(directory / 'report.json').resolve().as_posix()}>)", '',
             '## 口径', '', '- 状态：pending=待采；done=当前已发现可见项完成；limited=限度未尽；error=保留缺口。共享线程/定义可重复出现在不同查询，分页统计不可相加为独立总量。'] + ['- ' + text for text in report['methodology']]
    lines += ['', '## 逐查询概览', '', '| 查询ID | 关键词 | 可见状态 | 已导入搜索页 | 候选线程 | 年度精确词形候选记录 |', '|---|---|---|---:|---:|---:|']
    for row in report['queries']:
        keyword = row['keyword'].replace('|', '\\|').replace('\n', ' ')
        lines.append(f"| {row['query_id']} | {keyword} | {row['visible_status']} | {row['search']['receipt_count']} | {row['candidate_threads']} | {row['annual_exact_keyword_literal_candidate_records']} |")
    write_new(directory / 'README.md', '\n'.join(lines) + '\n')
    return directory


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    report = coverage_report(database=args.db, state_path=args.state, catalog_path=args.catalog)
    directory = export_report(report, args.out_dir)
    print(json.dumps({'output': str(directory), 'scope': report['scope'], 'queue': report['queue'],
                      'publication_distribution': {key: value for key, value in report['publication_distribution'].items()
                                                   if key not in ('records_by_date', 'records_by_month')},
                      'source_gaps': len(report['source_gaps']), 'window_complete': False}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
