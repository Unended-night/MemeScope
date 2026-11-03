"""Explicitly authorized continuation of an existing thirty-query month campaign.
The CLI sequences bounded batches without changing dates or synthesizing posts.
Transport recovery requires separate bulk authorization and a finite review cap;
platform risk never authorizes recovery or a whole-site completeness claim.
"""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:8765'
TARGET = ROOT / 'artifacts' / 'wb-window-month-continuation.json'
MAX_TRANSPORT_REVIEWS = 3


def save(report, batches, reason, recovery=None):
    public = dict(report)
    public['queries'] = [{k: v for k, v in q.items() if k != 'unknown_date_examples'} for q in report['queries']]
    value = {'checked_at': datetime.now(timezone.utc).isoformat(), 'campaign': public,
             'batches': batches, 'stop_reason': reason,
             'scope': 'User-authorized original30 monthly pagination; bounded requests and rolling-day quota still apply; not a whole-site census.'}
    if recovery is not None:
        value['transport_recovery'] = recovery
    if TARGET.exists():
        json.loads(TARGET.read_text(encoding='utf-8'))
    TARGET.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'status': report['status'], 'queried': report['queried_count'], 'queries': report['query_count'],
                      'pages': report['search_pages'], 'imported_posts': report['imported_observed_posts'],
                      'reason': reason, 'date_ranges': [{'keyword': q['keyword'], 'earliest': q.get('earliest_seen_at'),
                                                       'latest': q.get('latest_seen_at')} for q in report['queries']
                                                      if q.get('earliest_seen_at')]}, ensure_ascii=True), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorized-month-continuation', action='store_true')
    parser.add_argument('--campaign', required=True)
    parser.add_argument('--review-initial-transport', action='store_true', help='Explicit initial review only; backend still requires positive transport evidence')
    parser.add_argument('--authorized-bounded-transport-recovery', action='store_true',
                        help='Prior direct human authorization for at most 3 transport review attempts this run, including initial review; no per-failure prompts')
    parser.add_argument('--max-batches', type=int, default=30, help='Local run upper bound, never a monthly completeness claim')
    args = parser.parse_args(argv)
    if not args.authorized_month_continuation or not 1 <= args.max_batches <= 30:
        parser.error('Requires direct monthly continuation authorization and a bounded 1..30 batch run.')
    batches, active_id = [], None
    recovery = {
        'bulk_human_authorization': {
            'authorized': args.authorized_bounded_transport_recovery,
            'authorized_at': datetime.now(timezone.utc).isoformat() if args.authorized_bounded_transport_recovery else None,
            'source': 'direct_human_authorization_cli_flag',
            'scope': {'campaign_id': args.campaign, 'start_date': '2026-09-25', 'end_date': '2026-10-24',
                      'source_count': 30, 'max_transport_reviews_this_run': MAX_TRANSPORT_REVIEWS,
                      'max_owned_cdp_startup_reviews_this_run': 1,
                      'only_positive_backend_verified_owned_cdp_pre_api_startup': True,
                      'only_positive_backend_verified_no_response_transport': True, 'one_replay_per_page': True,
                      'no_platform_risk_recovery': True, 'no_proxy_or_relogin': True},
            'new_human_choice_per_failure': False,
        },
        'max_review_attempts': MAX_TRANSPORT_REVIEWS,
        'review_attempts': [],
        'startup_recovery': {'max_review_attempts': 1, 'review_attempts': []},
    }
    reviewed_pages = set()

    def checkpoint(reason):
        save(report, batches, reason, recovery)

    def review_transport(api, initial=False):
        """One strictly checked review API call; refusal never launches a batch."""
        nonlocal report
        if not initial and not args.authorized_bounded_transport_recovery:
            checkpoint('transport_recovery_not_authorized_no_followup_requests')
            return False
        allowed = {'transport_interrupted', 'risk_stopped'} if initial else {'transport_interrupted'}
        if report['status'] not in allowed:
            checkpoint('not_transport_interrupted_no_automatic_review')
            return False
        if any(q.get('status') == 'request_unconfirmed' and (index, q.get('next_page')) in reviewed_pages
               for index, q in enumerate(report['queries'])):
            checkpoint('transport_same_page_repeat_no_followup_requests')
            return False
        if len(recovery['review_attempts']) >= MAX_TRANSPORT_REVIEWS:
            checkpoint('transport_review_run_limit_reached_no_followup_requests')
            return False
        attempt = {'requested_at': datetime.now(timezone.utc).isoformat(),
                   'authorization_source': 'prior_bulk_human_authorization' if args.authorized_bounded_transport_recovery else 'explicit_initial_review_flag',
                   'new_human_choice_per_failure': False, 'initial': initial}
        recovery['review_attempts'].append(attempt)
        checkpoint('bounded_transport_review_requested')
        try:
            response = api.post('/api/crawler/windows/' + args.campaign + '/transport-review',
                                json={'risk_acknowledged': True})
        except httpx.HTTPError:
            attempt['outcome'] = 'local_api_transport_failure'
            checkpoint('transport_review_api_failure_no_followup_requests')
            return False
        if response.status_code != 200:
            attempt.update(outcome='backend_refused', http_status=response.status_code)
            checkpoint('transport_review_refused_no_followup_requests')
            return False
        result = response.json()
        review, next_report = result.get('review'), result.get('campaign')
        if (not isinstance(review, dict) or not isinstance(next_report, dict)
                or next_report.get('id') != args.campaign or next_report.get('status') != 'ready'
                or review.get('campaign_id') != args.campaign
                or not review.get('job_id') or not review.get('reviewed_at')):
            attempt['outcome'] = 'invalid_review_response'
            checkpoint('transport_review_response_invalid_no_followup_requests')
            return False
        key = (review.get('index'), review.get('page'))
        if key in reviewed_pages:
            attempt['outcome'] = 'repeated_page_authorization_refused_locally'
            checkpoint('transport_same_page_repeat_no_followup_requests')
            return False
        reviewed_pages.add(key)
        attempt.update(outcome='backend_verified_transport_review',
                       review={k: review.get(k) for k in ['campaign_id', 'job_id', 'index', 'page', 'error_class', 'reviewed_at', 'prior_request_outcome']})
        report = next_report
        checkpoint('bulk_authorized_transport_review_no_new_per_failure_human_choice' if args.authorized_bounded_transport_recovery
                   else 'human_authorized_initial_transport_review_no_history_erased')
        return True

    def startup_candidate():
        return (args.authorized_bounded_transport_recovery and report['status'] == 'review'
                and report.get('last_job_status') == 'failed' and report.get('unconfirmed_pages') == 0)

    def review_startup(api):
        attempts = recovery['startup_recovery']['review_attempts']
        if not startup_candidate():
            return False
        if attempts:
            checkpoint('startup_review_run_limit_reached_no_followup_requests')
            return False
        attempt = {'requested_at': datetime.now(timezone.utc).isoformat(),
                   'authorization_source': 'prior_bulk_human_authorization', 'new_human_choice_per_failure': False}
        attempts.append(attempt)
        checkpoint('owned_cdp_startup_review_requested_no_page_replay')
        try:
            response = api.post('/api/crawler/windows/' + args.campaign + '/startup-review',
                                json={'risk_acknowledged': True})
        except httpx.HTTPError:
            attempt['outcome'] = 'local_api_transport_failure'
            checkpoint('startup_review_api_failure_no_followup_requests')
            return False
        if response.status_code != 200:
            attempt.update(outcome='backend_refused', http_status=response.status_code)
            checkpoint('startup_review_refused_no_followup_requests')
            return False
        result = response.json()
        review, next_report = result.get('review'), result.get('campaign')
        if (not isinstance(review, dict) or not isinstance(next_report, dict)
                or next_report.get('id') != args.campaign or next_report.get('status') != 'ready'
                or review.get('campaign_id') != args.campaign or not review.get('job_id')
                or not review.get('reviewed_at') or review.get('kind') != 'owned_cdp_startup_failure_before_api'
                or review.get('requests') != 0 or review.get('search_pages') != 0):
            attempt['outcome'] = 'invalid_review_response'
            checkpoint('startup_review_response_invalid_no_followup_requests')
            return False
        attempt.update(outcome='backend_verified_owned_cdp_startup_review', review=review)
        nonlocal report
        report = next_report
        checkpoint('bulk_authorized_owned_cdp_startup_recovery_no_page_authorization_consumed')
        return True

    with httpx.Client(base_url=BASE, timeout=20, headers={'Origin': BASE}, follow_redirects=False) as api:
        response = api.get('/api/crawler/windows/' + args.campaign)
        response.raise_for_status()
        report = response.json()
        if report['source_count'] != 30 or report['query_count'] != 30 or report['start_date'] != '2026-09-25' or report['end_date'] != '2026-10-24':
            raise ValueError('Existing original30/fixed month scope does not match; no collection starts.')
        reviewed_pages.update((r.get('index'), r.get('page')) for r in report.get('transport_reviews', [])
                              if isinstance(r, dict) and isinstance(r.get('index'), int) and isinstance(r.get('page'), int))
        checkpoint('monthly_scope_and_bulk_authorization_recorded_no_collection_yet')
        try:
            if args.review_initial_transport and not review_transport(api, initial=True):
                return 2
            for _ in range(args.max_batches):
                if startup_candidate() and not review_startup(api):
                    return 2
                if report['status'] == 'transport_interrupted':
                    if not review_transport(api):
                        return 2
                if report['status'] not in {'ready', 'budget_paused'}:
                    checkpoint('not_resumable_no_automatic_review_or_retry')
                    return 2
                status = api.get('/api/crawler/status')
                status.raise_for_status()
                history = status.json()['jobs']
                latest = max((j.get('finished_at') or j['created_at'] for j in history), default=None)
                if latest:
                    wait = max(0, 64-(datetime.now(timezone.utc)-datetime.fromisoformat(latest)).total_seconds())
                    if wait:
                        time.sleep(wait)
                # Complete remaining first pages, then continue round-robin deeper pages.
                # Neither first_round_complete nor old timestamps end monthly pagination.
                missing = sum(q['pages_scanned'] == 0 and q['status'] == 'pending' for q in report['queries'])
                page_budget = min(11, missing) if missing else 11
                started = api.post('/api/crawler/windows/' + args.campaign + '/resume',
                                   json={'risk_acknowledged': True, 'search_page_budget': page_budget})
                if started.status_code != 200:
                    checkpoint('local_preflight_' + str(started.status_code) + '_' + started.text[:300])
                    return 2
                job = started.json()['job']
                active_id = job['id']
                save(started.json()['campaign'], batches, 'bounded_batch_running', recovery)
                for _ in range(90):
                    time.sleep(10)
                    response = api.get('/api/crawler/jobs/' + active_id)
                    response.raise_for_status()
                    job = response.json()
                    if job.get('finished_at'):
                        break
                else:
                    api.post('/api/crawler/jobs/' + active_id + '/stop').raise_for_status()
                    active_id = None
                    raise TimeoutError('Owned collector monitor wait expired; no retry')
                active_id = None
                response = api.get('/api/crawler/windows/' + args.campaign)
                response.raise_for_status()
                report = response.json()
                batches.append({k: job.get(k) for k in ['id', 'status', 'created_at', 'finished_at', 'guard', 'import_result']})
                checkpoint('bounded_batch_finished_month_not_assumed_complete')
                if job['status'] == 'transport_interrupted' and report['status'] == 'transport_interrupted':
                    if not args.authorized_bounded_transport_recovery:
                        checkpoint('collector_stop_no_followup_requests')
                        return 2
                    # Recovery is consumed only when another bounded batch can run.
                    continue
                if job['status'] == 'failed' and startup_candidate():
                    continue
                if job['status'] != 'completed' or report['status'] not in {'ready', 'budget_paused'}:
                    checkpoint('collector_stop_no_followup_requests')
                    return 2
            checkpoint('run_batch_budget_reached_month_not_assumed_complete')
            return 2
        except BaseException:
            if active_id:
                try:
                    api.post('/api/crawler/jobs/' + active_id + '/stop').raise_for_status()
                except Exception:
                    pass
            checkpoint('local_runner_failure_no_retry')
            raise


if __name__ == '__main__':
    raise SystemExit(main())
