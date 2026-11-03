"""Strictly local read-only campaign audit; never calls crawler/job/network APIs."""
import argparse
import json
import math
import re
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store, window_sampling as windows


class AuditFailure(Exception):
    pass


def require(condition, code):
    if not condition:
        raise AuditFailure(code)


def aware(raw):
    try:
        stamp = datetime.fromisoformat(raw)
        return stamp.astimezone(timezone.utc) if stamp.utcoffset() is not None else None
    except (TypeError, ValueError, OverflowError):
        return None


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def owned(root, ident, name):
    require(isinstance(ident, str) and re.fullmatch(r'[a-f0-9]{32}', ident), 'invalid_owned_id')
    path = root / ident / name
    require(path.resolve().is_relative_to(root.resolve()), 'invalid_owned_path')
    return path


def bundle(cid, data):
    paths = {}
    def capture(path, optional=False):
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            if not optional:
                raise
            raw = None
        paths[path] = raw
        return json.loads(raw) if raw is not None else None
    state = capture(owned(data / 'crawler' / 'windows', cid, 'state.json'))
    require(state.get('id') == cid and state.get('version') == 1, 'invalid_state')
    jobs = []
    for jid in state['jobs']:
        job = capture(owned(data / 'crawler', jid, 'job.json'))
        guard = capture(owned(data / 'crawler', jid, 'guard-state.json'), True)
        jobs.append((jid, job, guard if guard is not None else job.get('guard')))
    return state, jobs, paths


def unchanged(paths):
    for path, raw in paths.items():
        try:
            after = path.read_bytes()
        except FileNotFoundError:
            after = None
        if after != raw:
            return False
    return True


class ReportDB:
    """Serve window report its text projection from the SAME pinned snapshot."""
    def __init__(self, db, ids):
        self.db, self.ids = db, ids
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def execute(self, sql):
        require(sql == "SELECT source_id,text,published_at FROM records WHERE data_mode='real' AND platform='wb' AND kind='post'", 'unexpected_report_query')
        return [r for r in self.db.execute("SELECT id,source_id,text,published_at FROM records WHERE data_mode='real' AND platform='wb' AND kind='post'") if r['id'] in self.ids]


def inspect(state, jobs, db):
    require(state['source_count'] == state['query_count'] == len(state['queries']) == 30, 'original_30_required')
    require(state['start_date'] == '2026-09-25' and state['end_date'] == '2026-10-24'
            and state['time_zone'] == 'Asia/Shanghai', 'campaign_window_mismatch')
    lower, upper = windows.bounds(state['start_date'], state['end_date'])
    observed = {}
    for q in state['queries']:
        for ident, raw in q['observations'].items():
            stamp = aware(raw)
            if re.fullmatch(r'[0-9]{1,32}', str(ident)) and stamp and lower <= stamp < upper:
                require(ident not in observed or observed[ident] == stamp, 'conflicting_observed_dates')
                observed[ident] = stamp
    samples, selected = {}, set()
    for row in db.execute("SELECT id,source_id,published_at,url FROM records WHERE data_mode='real' AND platform='wb' AND kind='post' ORDER BY id"):
        ident, stamp = row['source_id'], aware(row['published_at'])
        if ident not in observed or not stamp or stamp != observed[ident] or not lower <= stamp < upper:
            continue
        require(row['url'] == 'https://m.weibo.cn/detail/' + ident, 'untrusted_source_url')
        if ident not in samples:
            samples[ident] = {k: row[k] for k in ('source_id', 'published_at', 'url')}
            selected.add(row['id'])
    with patch.object(store, 'connect', lambda: ReportDB(db, selected)):
        report = windows.report(state)
    n = len(samples)
    require(report['imported_observed_posts'] == report['statistics']['sample_denominator_posts'] == n, 'denominator_mismatch')
    require(report['window_complete'] is False and report['statistics']['global_frequency'] is None, 'false_month_completion')
    for q, term in zip(report['queries'], report['statistics']['per_term']):
        count, freq = term['records_with_wordform'], term['sample_per_1000']
        require(count is None or integer(count) and 0 <= count <= n, 'invalid_wordform_count')
        expected = round(1000 * count / n, 3) if n and q['pages_scanned'] and count is not None else None
        require(freq == expected and (freq is None or math.isfinite(freq) and 0 <= freq <= 1000), 'invalid_per_1000')
    allowed = {'time_original', 'time_missing', 'metrics_missing', 'sample_source', 'content_type'}
    for row in db.execute('SELECT metadata FROM records'):
        try:
            meta = json.loads(row['metadata'])
        except (TypeError, ValueError):
            raise AuditFailure('invalid_metadata') from None
        require(isinstance(meta, dict) and set(meta) <= allowed, 'metadata_privacy_fields')
        # Historical demo/pilot metadata values differ; privacy is checked by
        # allowed field names, not by requiring today's normalizer schema.
        require(all(not isinstance(value, dict) for value in meta.values()), 'metadata_privacy_fields')
        require(not isinstance(meta.get('metrics_missing'), list) or all(isinstance(x, str) and x in {'likes', 'comments', 'shares', 'views'} for x in meta['metrics_missing']), 'invalid_metadata')
    safe_jobs, gaps, missing = [], [], []
    previous_finish = None
    require(len(state['jobs']) == len(set(state['jobs'])), 'duplicate_jobs')
    for index, (jid, job, guard) in enumerate(jobs):
        require(job.get('id') == jid and job.get('campaign_id') == state['id'] and job.get('collection_mode') == 'window' and job.get('platform') == 'wb', 'job_ownership_mismatch')
        limits = job.get('limits') or {}
        budget = limits.get('request_budget')
        require(integer(budget) and 1 <= budget <= 12 and integer(limits.get('max_comments')) and limits['max_comments'] == 0, 'invalid_job_limits')
        created, finished = aware(job.get('created_at')), aware(job.get('finished_at'))
        require(created is not None, 'invalid_job_timestamp')
        if index:
            require(previous_finish is not None, 'unfinished_prior_job')
            gap = (created - previous_finish).total_seconds()
            require(gap >= 60, 'job_interval_under_60_seconds')
            gaps.append(gap)
        require(not job.get('finished_at') or finished is not None and finished >= created, 'invalid_job_timestamp')
        previous_finish = finished
        if not finished and job.get('status') not in {'starting', 'running'}:
            missing.append('terminal_finish_unavailable')
        safe_guard = None
        if not isinstance(guard, dict) or 'requests' not in guard or 'comments' not in guard:
            missing.append('guard_evidence_unavailable')
        else:
            require(integer(guard['requests']) and 0 <= guard['requests'] <= budget, 'api_limit_exceeded')
            require(integer(guard['comments']) and guard['comments'] == 0, 'comments_detected')
            safe_guard = {k: guard[k] for k in ('requests', 'comments')}
        safe_jobs.append({'id': jid, 'status': job.get('status'), 'created_at': created.isoformat(), 'finished_at': finished.isoformat() if finished else None, 'guard': safe_guard})
    safe = {k: report[k] for k in ('id', 'status', 'start_date', 'end_date', 'time_zone', 'source_count', 'query_count', 'queried_count', 'search_pages', 'visible_queries_ended', 'returned_candidate_posts', 'outside_window_candidates_by_query', 'observed_posts', 'imported_observed_posts', 'unimported_observed_posts', 'unconfirmed_pages', 'window_complete', 'statistics')}
    safe['queries'] = [{k: q.get(k) for k in ('keyword', 'pages_scanned', 'next_page', 'status', 'observed_posts', 'outside_window', 'unknown_dates', 'earliest_seen_at', 'latest_seen_at', 'before_window', 'after_window', 'dated_candidates_recorded', 'candidate_ids_without_date_diagnostics')} for q in report['queries']]
    return {'campaign': safe, 'jobs': safe_jobs, 'source_examples': list(samples.values())[:8],
            'mode_counts': [dict(r) for r in db.execute('SELECT data_mode,kind,COUNT(*) AS count FROM records GROUP BY data_mode,kind')],
            'verified_window_import_denominator': True, 'verified_real_demo_isolation': True,
            'verified_metadata_privacy': True, 'verified_job_limits': not missing,
            'verified_finished_job_intervals': not missing, 'job_intervals_seconds': gaps,
            'incomplete_reasons': sorted(set(missing))}


def audit_campaign(cid, *, data=None, db_path=None, attempts=3, delay=0.2):
    data = Path(data) if data is not None else store.DATA
    db_path = Path(db_path) if db_path is not None else store.DB_PATH
    require(integer(attempts) and 1 <= attempts <= 3, 'invalid_attempt_limit')
    for attempt in range(attempts):
        try:
            state, jobs, paths = bundle(cid, data)
            failure = None
            with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                db.execute('PRAGMA query_only=ON')
                db.execute('BEGIN')
                db.execute('SELECT COUNT(*) FROM records').fetchone()
                try:
                    result = inspect(state, jobs, db)
                except AuditFailure as exc:
                    failure = str(exc)
                if unchanged(paths):
                    if failure:
                        return {'audit_status': 'FAIL', 'failure_code': failure, 'snapshot_attempts': attempt + 1, 'window_complete': False}
                    result.update(audit_status='INCONCLUSIVE' if result['incomplete_reasons'] else 'PASS', snapshot_consistency='stable_read_only_snapshot', snapshot_attempts=attempt + 1, checked_at=datetime.now(timezone.utc).isoformat(), note='Local snapshot only; no source pages, profiles, credentials, logs or crawler APIs. PASS never means whole-month completion.')
                    return result
        except AuditFailure as exc:
            return {'audit_status': 'FAIL', 'failure_code': str(exc), 'snapshot_attempts': attempt + 1, 'window_complete': False}
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            pass
        if attempt + 1 < attempts:
            time.sleep(delay)
    return {'audit_status': 'INCONCLUSIVE', 'snapshot_consistency': 'active_snapshot_not_consistent', 'snapshot_attempts': attempts, 'window_complete': False, 'verified_window_import_denominator': False, 'note': 'Bounded reads did not establish a consistent snapshot; no PASS claimed.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', required=True)
    parser.add_argument('--check-only', action='store_true', help='Do not write artifacts')
    args = parser.parse_args()
    audit = audit_campaign(args.campaign)
    if not args.check_only:
        target = ROOT / 'artifacts' / 'window-month-audit.json'
        if target.exists():
            target.read_text(encoding='utf-8')
        target.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
        path = ROOT / 'artifacts' / 'window-month-report.md'
        if path.exists():
            path.read_text(encoding='utf-8')
        report = audit.get('campaign')
        lines = ['# 原表前30词月窗离线审计', '', f"- 审计：{audit['audit_status']}。", '- window_complete=false；首页核验数不是整月完成数。', '- 本地只读快照；不访问来源页、浏览器、凭据、日志或采集API。']
        if report:
            lines += [f"- 上海窗口：{report['start_date']}—{report['end_date']}；至少一页核验{report['queried_count']}/30词，搜索页{report['search_pages']}，可信导入分母N={report['imported_observed_posts']}。", '', '| 主词 | 每千样本帖 |', '|---|---:|']
            lines += [f"| {t['keyword']} | {t['sample_per_1000'] if t['sample_per_1000'] is not None else '未知'} |" for t in report['statistics']['per_term']]
            lines += ['', report['statistics']['methodology'], '', '## 逐词分页覆盖', '', '| 主词 | 已提交页 | 下页 | 当前状态 | 本查询窗内唯一帖 | 窗外候选（按词） | 未知日期 |', '|---|---:|---:|---|---:|---:|---:|']
            lines += [f"| {q['keyword']} | {q['pages_scanned']} | {q['next_page']} | {q['status']} | {q['observed_posts']} | {q['outside_window']} | {q['unknown_dates']} |" for q in report['queries']]
            lines += ['', '## 候选日期诊断（UTC，不是整月覆盖范围）', '', '旧记录缺确切日期时保留缺口；不从帖子ID推算日期。—表示证据未知，不代表0。', '', '| 主词 | 最早可信候选UTC | 最晚可信候选UTC | 已留存日期数 | 缺日期诊断ID数 |', '|---|---|---|---:|---:|']
            lines += [f"| {q['keyword']} | {q.get('earliest_seen_at') or '—'} | {q.get('latest_seen_at') or '—'} | {q.get('dated_candidates_recorded') if q.get('dated_candidates_recorded') is not None else '—'} | {q.get('candidate_ids_without_date_diagnostics') if q.get('candidate_ids_without_date_diagnostics') is not None else '—'} |" for q in report['queries']]
            lines += ['', '## 公开帖子日期证据（仅来源和日期，不含账号或正文）', '']
            lines += [f"- [{s['source_id']}]({s['url']})：{s['published_at']}。" for s in audit.get('source_examples', [])]
        else:
            lines += ['- 未取得一致快照或发现失败，不伪造PASS。']
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    report = audit.get('campaign', {})
    print(json.dumps({'audit_status': audit['audit_status'], 'snapshot_attempts': audit['snapshot_attempts'], 'queried': report.get('queried_count'), 'pages': report.get('search_pages'), 'imported': report.get('imported_observed_posts'), 'window_complete': False, 'jobs': len(audit.get('jobs', [])), 'failure_code': audit.get('failure_code')}, ensure_ascii=True))
    return {'PASS': 0, 'FAIL': 1, 'INCONCLUSIVE': 2}[audit['audit_status']]


if __name__ == '__main__':
    sys.exit(main())
