"""Explicitly authorized first round only: <=3 batches, <=30 first search pages.
Never a whole-site crawl. Only local API calls here; actual platform calls remain guarded.
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:8765'
TARGET = ROOT / 'artifacts' / 'wb-window-first30-test.json'


def persist(report, batches, stop_reason):
    safe = dict(report)
    safe['queries'] = [{k: v for k, v in query.items() if k != 'unknown_date_examples'} for query in report.get('queries', [])]
    audit = {'url': BASE, 'checked_at': datetime.now(timezone.utc).isoformat(),
             'scope': 'Authorized original first30 entries, 2026-09-25..2026-10-24 Asia/Shanghai; first search page round only, <=3 bounded batches, no retries.',
             'campaign': safe, 'batches': batches, 'stop_reason': stop_reason,
             'not_whole_site_or_complete_window': True,
             'note': 'No synthetic records, comment enrichment, profile data, credentials or raw crawler exports included.'}
    if TARGET.exists():
        json.loads(TARGET.read_text(encoding='utf-8'))
    TARGET.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'artifact': str(TARGET), 'campaign_id': report.get('id'), 'status': report.get('status'),
                      'queried_count': report.get('queried_count'), 'query_count': report.get('query_count'),
                      'observed_posts': report.get('observed_posts'), 'imported_observed_posts': report.get('imported_observed_posts'),
                      'search_pages': report.get('search_pages'), 'stop_reason': stop_reason}, ensure_ascii=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorized-first-round', action='store_true', help='Required explicit first30/window test authorization; not an unlimited queue')
    args = parser.parse_args()
    if not args.authorized_first_round:
        parser.error('Requires explicit first-round authorization; no collection was started.')
    batches, report, stop_reason = [], {}, 'not_started'
    with httpx.Client(base_url=BASE, timeout=15, headers={'Origin': BASE}) as api:
        preview = api.get('/api/crawler/window-plan', params={'limit': 30, 'start_date': '2026-09-25', 'end_date': '2026-10-24'})
        preview.raise_for_status()
        if preview.json()['source_count'] != 30 or preview.json()['query_count'] > 30:
            raise RuntimeError('Unexpected preview; no collection started')
        active_job_id = None
        try:
            for batch_number in range(3):
                if batch_number == 0:
                    response = api.post('/api/crawler/windows', json={'limit': 30, 'start_date': '2026-09-25', 'end_date': '2026-10-24',
                                                                    'risk_acknowledged': True, 'search_page_budget': 11})
                else:
                    remaining = sum(q['pages_scanned'] == 0 for q in report['queries'])
                    if not remaining:
                        break
                    response = api.post(f"/api/crawler/windows/{report['id']}/resume", json={'risk_acknowledged': True, 'search_page_budget': min(11, remaining)})
                response.raise_for_status()  # No retry of POST or platform requests.
                started = response.json()
                report, job = started['campaign'], started['job']
                active_job_id = job['id']
                persist(report, batches, f'batch_{batch_number+1}_running')
                for _ in range(90):  # Bounded read-only local polling; collector has independent600s timeout.
                    time.sleep(10)
                    response = api.get(f'/api/crawler/jobs/{active_job_id}')
                    response.raise_for_status()
                    job = response.json()
                    if job.get('finished_at'):
                        break
                else:
                    api.post(f'/api/crawler/jobs/{active_job_id}/stop').raise_for_status()
                    raise RuntimeError('Bounded local status wait ended; owned job stopped, no retry')
                active_job_id = None
                result = api.get(f"/api/crawler/windows/{report['id']}")
                result.raise_for_status()
                report = result.json()
                batches.append({k: job.get(k) for k in ['id', 'status', 'collection_mode', 'campaign_id', 'created_at', 'finished_at', 'message', 'guard', 'import_result']})
                if job['status'] != 'completed' or report['status'] in {'risk_stopped', 'review'}:
                    stop_reason = 'guarded_stop_no_retry'
                    persist(report, batches, stop_reason)
                    break
                if report['first_round_complete']:
                    stop_reason = 'first_round_observed_not_complete_window'
                    persist(report, batches, stop_reason)
                    break
                finished = datetime.fromisoformat(job['finished_at'])
                gap = max(0, 64-(datetime.now(timezone.utc)-finished).total_seconds())
                persist(report, batches, 'explicit_first_round_next_bounded_batch_after_gap')
                time.sleep(gap)  # Mandatory >=60s cross-task gap, not an API retry/backoff.
            else:
                stop_reason = 'three_batch_test_cap_no_more_requests'
                persist(report, batches, stop_reason)
        except BaseException as exc:
            stop_reason = 'local_test_stopped_' + type(exc).__name__
            if active_job_id:
                try:
                    api.post(f'/api/crawler/jobs/{active_job_id}/stop').raise_for_status()
                except Exception:
                    pass
            persist(report, batches, stop_reason)
            raise
    return 0 if report.get('first_round_complete') and stop_reason == 'first_round_observed_not_complete_window' else 2


if __name__ == '__main__':
    raise SystemExit(main())
