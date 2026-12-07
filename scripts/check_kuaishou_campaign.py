"""Read-only Kuaishou campaign counts/ownership, optional full provenance/body audit."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from scripts import kuaishou_browser as browser, kuaishou_year as year, own_text_policy as policy
from scripts.xhs_year import load_original_catalog, ORIGINAL_CATALOG_SHA256


def audit(con, catalog):
    sources, errors = {}, []
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM records WHERE platform='ks' AND kind='post' AND data_mode='real'").fetchall()
    for row in rows:
        try:
            meta = json.loads(row['metadata'])
            assert meta.get('own_text_policy') == policy.VERSION
            assert meta.get('catalog_sha256') == ORIGINAL_CATALOG_SHA256
            path = (ROOT / meta['source_file']).resolve()
            assert path.parent.parent == (ROOT / 'data/crawler').resolve()
            assert path.parent.name.startswith(('kuaishou-browser-100-', 'kuaishou-browser-campaign-'))
            assert path.name.startswith('search-') and path.suffix == '.jsonl'
            if path not in sources:
                receipt = json.loads(path.with_name(path.name.replace('search-', 'page-')).with_suffix('.json').read_text(encoding='utf-8'))
                sources[path] = year.verify_projection(path, receipt, query=receipt['query'],
                    method=year.PILOT_METHOD if path.parent.name.startswith('kuaishou-browser-100-') else year.METHOD).splitlines(keepends=True)
            line = sources[path][meta['source_line'] - 1]
            assert meta['source_line_sha256'] == hashlib.sha256(line).hexdigest()
            raw = json.loads(line)
            result, reason = year.prepare(raw, catalog, source_file=meta['source_file'], source_line=meta['source_line'], line=line)
            assert reason is None and result is not None
            rec, expected_hits = result
            for key in ('id', 'platform', 'kind', 'data_mode', 'source_id', 'post_id', 'text', 'context', 'url', 'published_at', 'query'):
                assert row[key] == rec[key], key
            assert not policy.was_excluded(con, 'ks', row['source_id'])
            actual_hits = [dict(h) for h in con.execute('SELECT meme_id,term,start,end FROM hits WHERE record_id=? ORDER BY meme_id,start,end', (row['id'],))]
            assert sorted(expected_hits, key=lambda h: (h['meme_id'], h['start'], h['end'])) == actual_hits
            body = policy.masked_body(row['text'])
            for hit in actual_hits:
                assert row['text'][hit['start']:hit['end']].casefold() == hit['term'].casefold()
                assert body[hit['start']:hit['end']].casefold() == hit['term'].casefold()
            assert all(meta.get(k) == v for k, v in policy.policy_metadata(row['text'], expected_hits).items())
            assert meta['text_sha256'] == hashlib.sha256(row['text'].encode()).hexdigest()
            assert meta['response_sha256'] == raw['response_sha256']
        except Exception as error:
            errors.append(dict(record_sha256=hashlib.sha256(row['id'].encode()).hexdigest(), error_type=type(error).__name__))
    duplicates = con.execute("SELECT source_id,count(*) FROM records WHERE platform='ks' AND kind='post' AND data_mode='real' GROUP BY source_id HAVING count(*)>1").fetchall()
    return dict(records_audited=len(rows), verified_projection_files=len(sources), error_count=len(errors),
                errors=errors, duplicate_source_groups=len(duplicates),
                audit_scope='source_date_identity_all_catalog_body_rules_not_human_semantic_confirmation')


def inspect(job=None, *, full_audit=False):
    if job is None:
        active = json.loads((browser.OUT / 'active-job.json').read_text(encoding='utf-8'))
        job = ROOT / active['job']
    job = Path(job).resolve()
    if job.parent != (ROOT / 'data/crawler').resolve() or not job.name.startswith('kuaishou-browser-campaign-'):
        raise ValueError('unowned_campaign_job')
    state = json.loads((job / 'state.json').read_text(encoding='utf-8'))
    with sqlite3.connect(store.DB_PATH.resolve().as_uri() + '?mode=ro', uri=True, timeout=30) as con:
        con.execute('PRAGMA query_only=ON')
        con.execute('BEGIN')
        qualified = year.qualified_count(con)
        platform_counts = {r[0]: r[1] for r in con.execute("SELECT platform,count(*) FROM records WHERE data_mode='real' GROUP BY platform")}
        audit_result = audit(con, load_original_catalog()) if full_audit else None
    snap = browser.snapshot(job)
    fresh = browser.now()
    pid = state.get('worker_pid')
    single = bool(pid and browser.single_worker(snap, pid))
    age = (fresh - datetime.fromisoformat(state['updated_at_utc'])).total_seconds()
    window = browser.background_windows(snap, allow_hide=False) if snap['browser_verified'] else None
    return dict(checked_at_utc=fresh.isoformat(), job=job.relative_to(ROOT).as_posix(), status=state.get('status'),
        stop_reason=state.get('stop_reason'), stop_diagnostic=state.get('stop_diagnostic'), error_type=state.get('error_type'),
        database_qualified_records=qualified, record_target=year.TARGET, real_platform_counts=platform_counts,
        query_index=state.get('query_index'), page_index=state.get('page_index'),
        normal_search_or_scroll_actions=state.get('normal_search_or_scroll_actions', 0),
        state_age_seconds=round(age, 3), state_count_may_lag_inflight_page=state.get('database_qualified_records') != qualified,
        exact_single_collector_chain_verified=single, worker_process_count=len(snap['workers']),
        importer_process_count=len(snap['importers']), browser_verified=snap['browser_verified'],
        dedicated_browser_hidden=bool(window and not any(w['visible'] for w in window['dedicated_browser_windows'])),
        unrelated_windows_not_modified=True, database_writes=0, new_platform_requests=0,
        audit=audit_result)


def persist_inspection(report):
    directory = browser.OUT / 'inspections'
    directory.mkdir(parents=True, exist_ok=True)
    latest = directory / 'latest.json'
    previous = json.loads(latest.read_text(encoding='utf-8')) if latest.exists() else None
    report['previous_inspection_at_utc'] = previous.get('checked_at_utc') if previous else None
    report['delta_qualified_records'] = (report['database_qualified_records'] - previous['database_qualified_records']) if previous else None
    report['delta_normal_search_or_scroll_actions'] = (report['normal_search_or_scroll_actions'] - previous['normal_search_or_scroll_actions']) if previous else None
    report['inspection_database_writes'] = 0
    report['inspection_platform_requests'] = 0
    stamp = datetime.fromisoformat(report['checked_at_utc']).strftime('%Y%m%dT%H%M%S%fZ')
    browser.write_json(directory / f"campaign-{stamp}.json", report)
    browser.write_json(latest, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', type=Path)
    parser.add_argument('--audit', action='store_true')
    args = parser.parse_args()
    report = persist_inspection(inspect(args.job, full_audit=args.audit))
    print(json.dumps(report, ensure_ascii=True))
    return 2 if report['audit'] and (report['audit']['error_count'] or report['audit']['duplicate_source_groups']) else 0


if __name__ == '__main__':
    raise SystemExit(main())
