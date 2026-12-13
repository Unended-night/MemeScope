"""One incident-only, offline resolution of a proven missing-topic false positive.

No network/database access, no --resume-after-manual, no generic gate override.
Dry-run prepares an auditable before/after journal. --apply checks those exact
bytes, writes a genuine new-diagnostic failure proof, then atomically checkpoints.
The historical response, platform-stop artifact and ended run remain untouched.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts import run_tieba_campaign as runner

OUT = Path(__file__).parent
BEFORE_SHA = 'adc17bbf3770a56b0be8391ed60a39b98d0e3db0909ec006c8069ff5dbef8e66'
DIAGNOSTIC_SHA = '62aa0df3986d98fe980905d61e84a6187f2a4385798bf9a3b02f53636df5c1dd'
NEW_RESPONSE_SHA = '7d2a8e6bfbf6e924c35c2be45cf1b6014f8aae58c33b0c117980772ae959eb0d'
OLD_RESPONSE_SHA = 'dbfd66e481cfb3ceaacfe884ac50a120fab3735451ffd3d6554704f8cdef87c6'
TASK = 'be50aac1ac63acac-0000009373'
RUN = '20261105T224715-01775350'
MESSAGE = '您浏览的主题已不存在，去看看其他贴子吧'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def prepare(at):
    before_raw = (OUT / 'state.before.json').read_bytes()
    assert digest(before_raw) == BEFORE_SHA, 'wrong_original_checkpoint'
    before = json.loads(before_raw)
    diag_raw = (OUT / 'diagnostic.json').read_bytes()
    assert digest(diag_raw) == DIAGNOSTIC_SHA, 'diagnostic_changed'
    diag = json.loads(diag_raw)
    assert diag['checkpoint_unchanged'] and diag['before_checkpoint_sha256'] == diag['after_checkpoint_sha256'] == BEFORE_SHA
    assert diag['task_id'] == TASK and diag['thread_id'] == '3553901119' and diag['automatic_retries'] == 0
    assert diag['homepage'] == {'status': 200, 'same_origin': True, 'challenge': None}
    assert len(diag['requests']) == 2
    sync, observed = diag['requests']
    assert (sync['route'], sync['method'], sync['http_status'], sync['api_error_code']) == ('/c/s/pc/sync', 'GET', 200, '0')
    assert (observed['route'], observed['method'], observed['http_status'], observed['api_error_code']) == ('/c/f/pb/page_pc', 'POST', 200, '28')
    assert observed['messages'] == {'error_msg': MESSAGE} and observed['response_sha256'] == NEW_RESPONSE_SHA
    assert observed['stop_reason'] == 'platform_api_error' and observed['api_error_markers'] == ['not_found']
    assert diag['result'] == 'stopped_on_observed_response' and diag['reason'] == 'platform_api_error'

    plan, runtime = before['plan'], before['runtime']
    task = plan['in_flight']
    assert runner.failure_task(task) == {'task_id': TASK, 'kind': 'detail', 'query_id': 'q0078', 'page': 1, 'thread_id': '3553901119'}
    assert task['keyword'] == '上岸' and task['meme_ids'] == ['m080']
    assert runtime['status'] == 'stopped_requires_manual' and runtime['reason'] == 'platform_api_error'
    run = runtime['runs'][-1]
    assert run['id'] == RUN and run['finished_at'] == '2026-11-06T05:35:31.096679+00:00'
    assert run['status'] == 'stopped_requires_manual' and run['reason'] == 'platform_api_error'
    assert runtime['api_requests'] == 9389 and not runtime.get('unknown_page_failure_streak')
    assert runtime['platform_stop']['run'] == RUN and runtime['platform_stop']['reason'] == 'platform_api_error'
    old_stop = runner.FOLDER / ('platform-stop-' + RUN + '.json')
    assert json.loads(old_stop.read_bytes()) == runtime['platform_stop']
    with (runner.FOLDER / 'responses.jsonl').open(encoding='utf-8') as stream:
        events = [json.loads(line) for line in stream]
    old = events[-1]
    assert len(events) == 9389 and old['attempt'] == 9389
    assert old['body_sha256'] == OLD_RESPONSE_SHA and old['api_error_code'] == '28'
    assert old['stop_reason'] == 'platform_api_error' and old['http_status'] == 200
    assert old['route'] == observed['route'] and old['method'] == observed['method']
    catalog_raw = (ROOT / 'data/catalog.json').read_bytes()
    catalog = json.loads(catalog_raw)
    runner.progress.validate_frozen(plan, catalog, runner.progress._original_plan(catalog), catalog_sha256=digest(catalog_raw))
    runner.ensure_source_allowed(plan, runtime, task)
    for directory in ('receipts', 'events'):
        assert not (runner.FOLDER / directory / (TASK + '.json')).exists(), 'saved_task_must_replay'
    assert TASK not in plan['receipts']

    # Reclassify only the independently captured new response fields, NOT the old
    # response whose complete message was never persisted. No fabricated event.
    try:
        runner.checked_json(200, json.dumps({'error_code': '28', 'error_msg': MESSAGE}),
                            protect_failure_skips=True, detail_response=True)
    except runner.Stop as exc:
        assert exc.reason == 'source_deleted' and not exc.platform
    else:
        raise AssertionError('missing_topic_must_not_be_success')
    proof = {'task': runner.failure_task(task), 'route': observed['route'], 'http_status': 200,
             'api_error_code': '28', 'reason': 'source_deleted', 'response_sha256': NEW_RESPONSE_SHA}
    runner.validate_failure_proof(proof, task)
    after = deepcopy(before)
    after['plan'] = runner.progress.state_transition(plan, {'type': 'task_failed', 'task_id': TASK, 'reason': 'source_deleted'})
    new_runtime = after['runtime']
    runner.record_unknown_failure(new_runtime, task, 'source_deleted')
    resolution = {'at': at, 'kind': 'reviewed_missing_topic_false_positive', 'task_id': TASK,
                  'thread_id': task['thread_id'], 'diagnostic': str((OUT / 'diagnostic.json').relative_to(ROOT)),
                  'diagnostic_sha256': DIAGNOSTIC_SHA, 'original_response_sha256': OLD_RESPONSE_SHA,
                  'reviewed_response_sha256': NEW_RESPONSE_SHA, 'prior_platform_stop': deepcopy(runtime['platform_stop']),
                  'user_authorized_repair': True, 'page_read_or_imported': False}
    new_runtime.setdefault('source_stop_resolutions', []).append(resolution)
    new_runtime.update(status='paused', reason='reviewed_missing_topic_source', platform_stop=None, updated_at=at)
    assert new_runtime['runs'] == runtime['runs'] and new_runtime['api_requests'] == runtime['api_requests']
    assert new_runtime.get('manual_source_deferrals') == runtime.get('manual_source_deferrals')
    assert new_runtime.get('unknown_page_failure_streak') == runtime.get('unknown_page_failure_streak')
    assert after['plan']['receipts'] == plan['receipts'] and after['plan']['task_sequence'] == plan['task_sequence']
    assert after['plan']['threads'][task['thread_id']]['read_pages'] == plan['threads'][task['thread_id']]['read_pages']
    assert not after['plan']['threads'][task['thread_id']]['visible_end'] and not after['plan']['window_complete']
    assert all(after['plan']['source_blocks'][key] == value for key, value in plan['source_blocks'].items())
    journal = {'schema': 'memescope.tieba.source-stop-resolution.v1', 'prepared_at': at,
               'before_checkpoint_sha256': BEFORE_SHA, 'after_checkpoint_sha256': digest(encode(after)),
               'diagnostic_sha256': DIAGNOSTIC_SHA, 'old_stop_sha256': digest(old_stop.read_bytes()),
               'resolution': resolution, 'failure_proof': proof, 'network_requests': 0, 'database_connections': 0,
               'note': 'New diagnostic proves missing topic; old response message is not reconstructed.'}
    return before, after, journal


def main(apply=False):
    with runner.single_writer(runner.FOLDER):
        journal_path = OUT / 'resolution.prepared.json'
        prior = json.loads(journal_path.read_bytes()) if journal_path.exists() else None
        before, after, journal = prepare(prior['prepared_at'] if prior else runner.now())
        if prior is not None:
            assert prior == journal, 'prepared_resolution_changed'
            assert (OUT / 'state.proposed.json').read_bytes() == encode(after)
        else:
            assert digest((runner.FOLDER / 'state.json').read_bytes()) == BEFORE_SHA
            runner.exclusive_json(OUT / 'state.proposed.json', after)
            runner.exclusive_json(journal_path, journal)
        current = digest((runner.FOLDER / 'state.json').read_bytes())
        assert current in {BEFORE_SHA, journal['after_checkpoint_sha256']}, 'checkpoint_changed_do_not_apply'
        if apply:
            proof = journal['failure_proof']
            proof_path = runner.failure_path(runner.FOLDER, before['plan']['in_flight'])
            if current == BEFORE_SHA:
                runner.persist_failure_proof(runner.FOLDER, before['plan'], before['plan']['in_flight'], proof)
                assert digest((runner.FOLDER / 'state.json').read_bytes()) == BEFORE_SHA
                runner.atomic_json(runner.FOLDER / 'state.json', after)
            assert json.loads(proof_path.read_bytes()) == proof
            assert digest((runner.FOLDER / 'state.json').read_bytes()) == journal['after_checkpoint_sha256']
            applied = OUT / 'resolution.applied.json'
            if not applied.exists():
                runner.exclusive_json(applied, {'at': runner.now(), 'after_checkpoint_sha256': journal['after_checkpoint_sha256'],
                    'journal_sha256': digest(journal_path.read_bytes()), 'network_requests': 0, 'database_connections': 0})
        print(json.dumps({'applied': apply, 'journal': str(journal_path.relative_to(ROOT)),
                          'before_checkpoint_sha256': BEFORE_SHA, 'after_checkpoint_sha256': journal['after_checkpoint_sha256'],
                          'source': '3553901119', 'classification': 'source_deleted', 'new_import_acknowledgements': 0}, indent=2))


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['--apply']):
        raise SystemExit('Only --apply is supported')
    main(sys.argv[1:] == ['--apply'])
