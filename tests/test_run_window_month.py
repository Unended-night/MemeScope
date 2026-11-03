"""Offline CLI runner tests: mocked local API, no native crawler or service calls."""
from copy import deepcopy
from datetime import datetime, timezone
import json

import httpx
import pytest

from scripts import run_window_month as runner

CID = 'c' * 32


def report(status='ready', failure=(0, 2)):
    value = {'id': CID, 'source_count': 30, 'query_count': 30,
             'start_date': '2026-09-25', 'end_date': '2026-10-24',
             'status': status, 'queried_count': 30, 'search_pages': 30,
             'imported_observed_posts': 13, 'window_complete': False,
             'queries': [{'keyword': 'synthetic-' + str(i), 'pages_scanned': 1,
                          'status': 'in_progress', 'next_page': 2,
                          'unknown_date_examples': [{'time_original': 'synthetic omitted value'}]}
                         for i in range(30)], 'transport_reviews': []}
    if status in {'transport_interrupted', 'risk_stopped'}:
        index, page = failure
        value['queries'][index].update(status='request_unconfirmed', next_page=page)
    return value


class FakeApi:
    def __init__(self, initial=None, events=(), review_refused=False, quota=False, startup_refused=False):
        self.startup_refused = startup_refused
        self.current = deepcopy(initial or report())
        self.events = list(events)
        self.review_refused = review_refused
        self.quota = quota
        self.calls = []
        self.jobs = {}
        self.reviewed_pages = set()
        self.history = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def response(self, method, path, value, status=200):
        return httpx.Response(status, json=deepcopy(value), request=httpx.Request(method, runner.BASE + path))

    def get(self, path):
        self.calls.append(('GET', path, None))
        if path == '/api/crawler/windows/' + CID:
            return self.response('GET', path, self.current)
        if path == '/api/crawler/status':
            return self.response('GET', path, {'jobs': self.history})
        if path.startswith('/api/crawler/jobs/'):
            jid = path.rsplit('/', 1)[-1]
            job, event = self.jobs[jid]
            status = event.get('status', 'completed')
            self.current['status'] = event.get('campaign_status', 'budget_paused' if status == 'completed' else status)
            if event.get('startup'):
                self.current.update(status='review', last_job_status='failed', unconfirmed_pages=0)
            if status == 'transport_interrupted':
                index, page = event.get('failure', (0, 2))
                self.current['queries'][index].update(status='request_unconfirmed', next_page=page)
            return self.response('GET', path, job)
        pytest.fail('unexpected GET ' + path)

    def post(self, path, json):
        self.calls.append(('POST', path, deepcopy(json)))
        if path.endswith('/startup-review'):
            if self.startup_refused:
                return self.response('POST', path, {'detail': 'strict startup proof refused'}, 409)
            assert self.current['status'] == 'review' and self.current['last_job_status'] == 'failed'
            entry = {'campaign_id': CID, 'job_id': 'startup-failed-job',
                     'reviewed_at': datetime.now(timezone.utc).isoformat(),
                     'kind': 'owned_cdp_startup_failure_before_api', 'requests': 0, 'search_pages': 0,
                     'new_human_choice_per_failure': False}
            self.current['status'] = 'ready'
            return self.response('POST', path, {'campaign': self.current, 'review': entry})
        if path.endswith('/transport-review'):
            if self.review_refused:
                return self.response('POST', path, {'detail': 'strict backend refused'}, 409)
            pending = [(i, q['next_page']) for i, q in enumerate(self.current['queries']) if q['status'] == 'request_unconfirmed']
            assert len(pending) == 1
            key = pending[0]
            if key in self.reviewed_pages:
                return self.response('POST', path, {'detail': 'one replay per page'}, 409)
            self.reviewed_pages.add(key)
            index, page = key
            entry = {'campaign_id': CID, 'job_id': 'review-job-' + str(len(self.reviewed_pages)),
                     'index': index, 'page': page, 'error_class': 'httpx.RemoteProtocolError',
                     'reviewed_at': datetime.now(timezone.utc).isoformat(),
                     'authorization': 'direct_user_requested_continuation',
                     'prior_request_outcome': 'unconfirmed_no_response'}
            self.current['transport_reviews'].append(entry)
            self.current['status'] = 'ready'
            self.current['queries'][index]['status'] = 'in_progress'
            return self.response('POST', path, {'campaign': self.current, 'review': entry})
        if path.endswith('/resume'):
            assert json['risk_acknowledged'] is True
            assert 1 <= json['search_page_budget'] <= 11
            if self.quota:
                return self.response('POST', path, {'detail': 'local rolling-day quota'}, 409)
            assert self.current['status'] in {'ready', 'budget_paused'}
            assert self.events, 'unexpected extra collection launch'
            event = self.events.pop(0)
            jid = 'job-' + str(len(self.jobs) + 1)
            status = event.get('status', 'completed')
            stamp = datetime.now(timezone.utc).isoformat()
            job = {'id': jid, 'status': status, 'created_at': stamp, 'finished_at': stamp,
                   'guard': {'status': status}, 'import_result': None}
            self.jobs[jid] = job, event
            running = deepcopy(self.current)
            running['status'] = 'running'
            return self.response('POST', path, {'job': {'id': jid, 'status': 'starting'}, 'campaign': running})
        pytest.fail('unexpected POST ' + path)

    def posts(self, ending):
        return [call for call in self.calls if call[0] == 'POST' and call[1].endswith(ending)]


@pytest.fixture
def offline(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'TARGET', tmp_path / 'continuation.json')
    waits = []
    monkeypatch.setattr(runner.time, 'sleep', waits.append)

    def run(api, extra=(), max_batches=10):
        def client(**kwargs):
            assert kwargs['base_url'] == runner.BASE
            assert kwargs['follow_redirects'] is False
            assert kwargs['timeout'] == 20
            return api
        monkeypatch.setattr(runner.httpx, 'Client', client)
        args = ['--authorized-month-continuation', '--campaign', CID,
                '--max-batches', str(max_batches), *extra]
        result = runner.main(args)
        return result, json.loads(runner.TARGET.read_text(encoding='utf-8'))
    return run, waits


BULK = ['--authorized-bounded-transport-recovery']
INITIAL = ['--review-initial-transport']


def test_successful_batches_keep_fixed_month_and_first_page_budget(offline):
    run, waits = offline
    initial = report()
    for q in initial['queries'][-4:]:
        q.update(pages_scanned=0, status='pending', next_page=1)
    api = FakeApi(initial, events=[{}, {}])
    result, artifact = run(api, max_batches=2)
    assert result == 2 and len(api.posts('/resume')) == 2
    assert all(call[2]['search_page_budget'] == 4 for call in api.posts('/resume'))
    assert not api.posts('/transport-review')
    assert artifact['campaign']['window_complete'] is False
    assert artifact['campaign']['start_date'] == '2026-09-25'
    assert artifact['campaign']['end_date'] == '2026-10-24'
    assert artifact['stop_reason'] == 'run_batch_budget_reached_month_not_assumed_complete'
    assert not artifact['transport_recovery']['bulk_human_authorization']['authorized']
    assert all('unknown_date_examples' not in q for q in artifact['campaign']['queries'])


def test_finished_new_transport_failure_recovers_under_prior_bulk_authorization(offline):
    run, _ = offline
    api = FakeApi(events=[{'status': 'transport_interrupted', 'failure': (1, 3)}, {}])
    result, artifact = run(api, BULK, max_batches=2)
    assert result == 2 and len(api.posts('/resume')) == 2
    assert len(api.posts('/transport-review')) == 1
    auth = artifact['transport_recovery']['bulk_human_authorization']
    assert auth['authorized'] and datetime.fromisoformat(auth['authorized_at']).utcoffset().total_seconds() == 0
    assert auth['scope']['campaign_id'] == CID and auth['scope']['max_transport_reviews_this_run'] == 3
    attempts = artifact['transport_recovery']['review_attempts']
    assert attempts[0]['authorization_source'] == 'prior_bulk_human_authorization'
    assert attempts[0]['new_human_choice_per_failure'] is False
    # Do not repeat the old backend ledger's per-review authorization wording.
    assert 'authorization' not in attempts[0]['review']


def test_run_caps_reviews_at_three_including_initial(offline):
    run, _ = offline
    api = FakeApi(report('transport_interrupted'), events=[
        {'status': 'transport_interrupted', 'failure': (1, 2)},
        {'status': 'transport_interrupted', 'failure': (2, 2)},
        {'status': 'transport_interrupted', 'failure': (3, 2)},
    ])
    _, artifact = run(api, BULK + INITIAL)
    assert len(api.posts('/transport-review')) == 3
    assert len(api.posts('/resume')) == 3
    assert len(artifact['transport_recovery']['review_attempts']) == 3
    assert artifact['stop_reason'] == 'transport_review_run_limit_reached_no_followup_requests'


def test_same_page_second_failure_stops_without_second_review_or_launch(offline):
    run, _ = offline
    api = FakeApi(report('transport_interrupted'), events=[{'status': 'transport_interrupted', 'failure': (0, 2)}])
    _, artifact = run(api, BULK + INITIAL)
    assert len(api.posts('/transport-review')) == len(api.posts('/resume')) == 1
    assert artifact['stop_reason'] == 'transport_same_page_repeat_no_followup_requests'


def test_backend_review_refusal_never_launches(offline):
    run, _ = offline
    api = FakeApi(report('transport_interrupted'), review_refused=True)
    result, artifact = run(api, BULK)
    assert result == 2 and len(api.posts('/transport-review')) == 1
    assert not api.posts('/resume')
    assert artifact['stop_reason'] == 'transport_review_refused_no_followup_requests'


@pytest.mark.parametrize('status', ['risk_stopped', 'failed', 'review', 'interrupted'])
def test_genuine_risk_or_ambiguous_initial_failure_never_auto_reviews(offline, status):
    run, _ = offline
    api = FakeApi(report(status))
    _, artifact = run(api, BULK)
    assert not api.posts('/transport-review') and not api.posts('/resume')
    assert artifact['stop_reason'] == 'not_resumable_no_automatic_review_or_retry'


@pytest.mark.parametrize('event', [
    {'status': 'risk_stopped', 'campaign_status': 'risk_stopped'},
    {'status': 'failed', 'campaign_status': 'review'},
    {'status': 'transport_interrupted', 'campaign_status': 'risk_stopped'},
])
def test_finished_platform_or_ambiguous_failure_has_no_followup_post(offline, event):
    run, _ = offline
    api = FakeApi(events=[event])
    _, artifact = run(api, BULK)
    assert len(api.posts('/resume')) == 1 and not api.posts('/transport-review')
    assert artifact['stop_reason'] == 'collector_stop_no_followup_requests'


def test_local_quota_refusal_has_no_extra_post(offline):
    run, _ = offline
    api = FakeApi(quota=True)
    _, artifact = run(api, BULK)
    assert len(api.posts('/resume')) == 1 and not api.posts('/transport-review')
    assert artifact['stop_reason'].startswith('local_preflight_409_')


def test_transport_auto_recovery_requires_separate_flag(offline):
    run, _ = offline
    api = FakeApi(events=[{'status': 'transport_interrupted'}])
    _, artifact = run(api)
    assert len(api.posts('/resume')) == 1 and not api.posts('/transport-review')
    assert artifact['stop_reason'] == 'collector_stop_no_followup_requests'


def test_old_explicit_initial_legacy_review_remains_compatible_without_auto_recovery(offline):
    run, _ = offline
    api = FakeApi(report('risk_stopped'), events=[{'status': 'transport_interrupted', 'failure': (1, 2)}])
    _, artifact = run(api, INITIAL)
    assert len(api.posts('/transport-review')) == len(api.posts('/resume')) == 1
    assert artifact['transport_recovery']['review_attempts'][0]['authorization_source'] == 'explicit_initial_review_flag'
    assert artifact['stop_reason'] == 'collector_stop_no_followup_requests'


def test_no_review_is_consumed_after_run_batch_cap(offline):
    run, _ = offline
    api = FakeApi(events=[{'status': 'transport_interrupted'}])
    _, artifact = run(api, BULK, max_batches=1)
    assert len(api.posts('/resume')) == 1 and not api.posts('/transport-review')
    assert artifact['stop_reason'] == 'run_batch_budget_reached_month_not_assumed_complete'


def test_shared_job_gap_wait_remains_in_place(offline):
    run, waits = offline
    api = FakeApi(events=[{}])
    api.history = [{'created_at': datetime.now(timezone.utc).isoformat()}]
    run(api, BULK, max_batches=1)
    assert any(60 <= wait <= 64 for wait in waits)


def test_initial_owned_startup_recovery_keeps_existing_unused_page_grant(offline):
    run, _ = offline
    initial = report('review')
    initial.update(last_job_status='failed', unconfirmed_pages=0)
    initial['transport_reviews'] = [{'index': 25, 'page': 4, 'job_id': 'prior-transport-job'}]
    api = FakeApi(initial, events=[{}])
    _, artifact = run(api, BULK, max_batches=1)
    assert len(api.posts('/startup-review')) == 1 and len(api.posts('/resume')) == 1
    assert not api.posts('/transport-review')
    assert artifact['transport_recovery']['review_attempts'] == []
    assert len(artifact['transport_recovery']['startup_recovery']['review_attempts']) == 1
    assert artifact['campaign']['transport_reviews'] == initial['transport_reviews']


def test_finished_startup_failure_has_one_bounded_recovery(offline):
    run, _ = offline
    api = FakeApi(events=[{'status': 'failed', 'startup': True}, {}])
    _, artifact = run(api, BULK, max_batches=2)
    assert len(api.posts('/resume')) == 2 and len(api.posts('/startup-review')) == 1
    assert not api.posts('/transport-review')
    assert artifact['transport_recovery']['review_attempts'] == []


def test_second_startup_failure_never_issues_second_review_or_third_launch(offline):
    run, _ = offline
    api = FakeApi(events=[{'status': 'failed', 'startup': True}, {'status': 'failed', 'startup': True}])
    _, artifact = run(api, BULK)
    assert len(api.posts('/resume')) == 2 and len(api.posts('/startup-review')) == 1
    assert artifact['stop_reason'] == 'startup_review_run_limit_reached_no_followup_requests'


def test_startup_backend_refusal_never_launches(offline):
    run, _ = offline
    initial = report('review')
    initial.update(last_job_status='failed', unconfirmed_pages=0)
    api = FakeApi(initial, startup_refused=True)
    _, artifact = run(api, BULK)
    assert len(api.posts('/startup-review')) == 1
    assert not api.posts('/resume') and not api.posts('/transport-review')
    assert artifact['stop_reason'] == 'startup_review_refused_no_followup_requests'


def test_startup_recovery_requires_existing_bulk_flag(offline):
    run, _ = offline
    initial = report('review')
    initial.update(last_job_status='failed', unconfirmed_pages=0)
    api = FakeApi(initial)
    run(api)
    assert not api.posts('/startup-review') and not api.posts('/resume')


def test_month_scope_mismatch_never_launches(offline):
    run, _ = offline
    initial = report()
    initial['source_count'] = 15
    api = FakeApi(initial)
    with pytest.raises(ValueError, match='scope'):
        run(api, BULK)
    assert not api.posts('/resume') and not api.posts('/transport-review')
