"""Supervise one owned Tieba runner; never edit its checkpoint or clear gates.

Deploy beside run_tieba_campaign.py. A new explicit invocation starts a session;
--resume-operator-pause acknowledges ONLY a prior operator pause on first launch.
--pause binds to this supervisor session. External runner --pause also stays stopped.
DSH/user goal controllers must call --pause: this process cannot inspect DSH goals.
Only a newly owned, finished TargetClosedError run may be automatically restarted.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = 'campaign-20251026-20261025'
LAUNCH_ENV = 'MEMESCOPE_TIEBA_SUPERVISOR_LAUNCH_ID'
MAX_NO_PROGRESS_RESTARTS = 3
POLL_SECONDS = 2.0
HEARTBEAT_SECONDS = 30.0
SHUTDOWN_GRACE_SECONDS = 60.0


def now():
    return datetime.now(timezone.utc).isoformat()


def local_error_evidence(exc, root=ROOT):
    """Retain OS codes and stack locations, never exception text or locals."""
    def location(value):
        if not isinstance(value, str):
            return None
        path = Path(value)
        try:
            relative = path.relative_to(root)
        except ValueError:
            return '<redacted>'
        return str(relative) if path.is_absolute() and '..' not in relative.parts else '<redacted>'
    chain, seen = [], set()
    while exc is not None and id(exc) not in seen and len(chain) < 4:
        seen.add(id(exc))
        frames, tb = [], exc.__traceback__
        while tb is not None:
            frames.append({'file': location(tb.tb_frame.f_code.co_filename),
                           'function': tb.tb_frame.f_code.co_name, 'line': tb.tb_lineno})
            tb = tb.tb_next
        chain.append({'error_type': type(exc).__name__,
                      **{key: value if type(value) is int else None for key in ('errno', 'winerror')
                         for value in (getattr(exc, key, None),)},
                      'filename': location(getattr(exc, 'filename', None)),
                      'filename2': location(getattr(exc, 'filename2', None)), 'frames': frames[-8:]})
        exc = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    return chain


@dataclass(frozen=True)
class Paths:
    root: Path

    @property
    def folder(self):
        return self.root / 'data/tieba_year' / CAMPAIGN

    @property
    def metadata(self):
        return self.folder / 'supervisor'

    @property
    def checkpoint(self):
        return self.folder / 'state.json'


def atomic_json(path, value):
    """Only supervisor metadata and an explicitly owned pause control use this."""
    path = path.resolve()
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    with temp.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        handle.flush()
        os.fsync(handle.fileno())
    # Both absolute paths are fixed siblings of the intended target.
    assert temp.parent == path.parent and temp.name.startswith(path.name + '.')
    for attempt in range(5):
        try:
            os.replace(temp, path)
            return
        except PermissionError as exc:
            winerror = getattr(exc, 'winerror', None)
            if os.name != 'nt' or type(winerror) is not int or winerror not in {5, 32, 33} or attempt == 4:
                raise
            time.sleep(0.1 * 2 ** attempt)


@contextmanager
def singleton(paths):
    paths.metadata.mkdir(parents=True, exist_ok=True)
    with (paths.metadata / 'supervisor.lock').open('a+b') as handle:
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield  # Close releases the lock; never unlink the lock inode.


def read_optional(path):
    return json.loads(path.read_bytes()) if path.exists() else None


def observe(paths):
    raw = paths.checkpoint.read_bytes()
    data = json.loads(raw)
    runtime, plan = data['runtime'], data['plan']
    runs, receipts = runtime['runs'], plan['receipts']
    if not isinstance(runs, list) or not isinstance(receipts, dict):
        raise ValueError('invalid_checkpoint')
    if any(not isinstance(r, dict) or not isinstance(r.get('id'), str) for r in runs):
        raise ValueError('invalid_run_history')
    if len({r['id'] for r in runs}) != len(runs):
        raise ValueError('duplicate_run_identity')
    acknowledged = frozenset(k for k, v in receipts.items() if v['status'] == 'imported')
    legacy = paths.root / 'data/tieba_year/PLATFORM_STOP.json'
    legacy_sha = hashlib.sha256(legacy.read_bytes()).hexdigest() if legacy.exists() else None
    reviewed = (runtime.get('manual_review') or {}).get('legacy_stop_sha256')
    pause = read_optional(paths.folder / 'pause-request.json')
    return {'sha256': hashlib.sha256(raw).hexdigest(), 'runs': runs,
            'runtime': runtime, 'acks': acknowledged,
            'gate': runtime['platform_stop'] is not None or (legacy_sha is not None and reviewed != legacy_sha),
            'pause_target': pause.get('target_run_id') if pause else None}


def owned_run(before, after, child, token, *, finished=False):
    previous, current = before['runs'], after['runs']
    if len(current) != len(previous) + 1 or [r['id'] for r in current[:-1]] != [r['id'] for r in previous]:
        return None
    run = current[-1]
    if (run.get('pid') != child.pid or run.get('supervisor_launch_id') != token
            or run['id'] in {r['id'] for r in previous}
            or (finished and not run.get('finished_at'))):
        return None
    return run


def operator_paused(observation):
    runtime, runs = observation['runtime'], observation['runs']
    return (runtime.get('reason') == 'operator_checkpoint_pause'
            or (bool(runs) and (runs[-1].get('reason') == 'operator_checkpoint_pause'
                                or observation['pause_target'] == runs[-1]['id'])))


def restart_reason(before, after, child, token):
    """Return None only for a narrowly proven recoverable browser close."""
    if after['gate']:
        return 'platform_gate'
    run = owned_run(before, after, child, token, finished=True)
    if run is None:
        return 'unowned_or_unfinished_run'
    if not before['acks'].issubset(after['acks']):
        return 'ack_history_regressed'
    if operator_paused(after):
        return 'operator_pause'
    rt = after['runtime']
    if (child.returncode != 2 or rt.get('status') != 'paused_local_error'
            or rt.get('error_type') != 'TargetClosedError'
            or run.get('status') != 'paused_local_error'
            or run.get('error_type') != 'TargetClosedError'):
        return 'runner_stopped_without_recoverable_browser_close'
    return None


def stop_requested(paths, session_id):
    request = read_optional(paths.metadata / 'stop-request.json')
    return bool(request and request.get('target_supervisor_id') == session_id)


def request_stop(paths):
    status = read_optional(paths.metadata / 'status.json')
    if not status or status.get('status') == 'stopped':
        return {'requested': False}
    atomic_json(paths.metadata / 'stop-request.json',
                {'target_supervisor_id': status['supervisor_id'], 'requested_at': now()})
    return {'requested': True, 'target_supervisor_id': status['supervisor_id']}


def stop_child(paths, before, child, token):
    """Reap this Popen child only; prefer an exact owned-run cooperative pause."""
    deadline = time.monotonic() + SHUTDOWN_GRACE_SECONDS
    requested = False
    while child.poll() is None and time.monotonic() < deadline:
        if not requested:
            try:
                observation = observe(paths)
                run = owned_run(before, observation, child, token)
                if run and not run.get('finished_at'):
                    atomic_json(paths.folder / 'pause-request.json',
                                {'target_run_id': run['id'], 'requested_at': now()})
                    requested = True
            except (OSError, ValueError, KeyError, TypeError):
                # Cleanup failure is NOT a relaunch condition. Still reap our child.
                requested = True
        time.sleep(POLL_SECONDS)
    if child.poll() is None:
        child.terminate()
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait(timeout=10)


def supervise(paths, *, resume_operator_pause=False, interrupted=lambda: False):
    session_id = uuid.uuid4().hex
    child = None
    before = None
    token = None
    no_progress = 0
    launches = 0
    owned_run_ids = set()
    status = {'schema': 'memescope.tieba.supervisor.v1', 'supervisor_id': session_id,
              'supervisor_pid': os.getpid(), 'started_at': now()}

    def control_reason():
        if interrupted():
            return 'interrupted'
        if stop_requested(paths, session_id):
            return 'supervisor_stop_requested'
        pause = read_optional(paths.folder / 'pause-request.json')
        if pause and pause.get('target_run_id') in owned_run_ids:
            return 'operator_pause'
        return None

    def record(state, reason=None, **extra):
        status.update(status=state, reason=reason, updated_at=now(),
                      launches=launches, consecutive_no_progress_closes=no_progress, **extra)
        atomic_json(paths.metadata / 'status.json', status)
        print(json.dumps({k: status[k] for k in ('status', 'reason', 'launches', 'consecutive_no_progress_closes')}, ensure_ascii=False), flush=True)

    with singleton(paths):
        try:
            before = observe(paths)
            if before['gate']:
                record('stopped', 'platform_gate')
                return 2
            if operator_paused(before) and not resume_operator_pause:
                record('stopped', 'operator_pause')
                return 0
            initial = before['runtime']
            if initial.get('status') in {'starting', 'running'} or (before['runs'] and not before['runs'][-1].get('finished_at')):
                record('stopped', 'existing_or_stale_unfinished_runner')
                return 2
            allowed_initial = (
                initial.get('status') == 'ready' and not before['runs']
                or initial.get('status') == 'paused' and initial.get('reason') in {
                    'operator_checkpoint_pause', 'batch_request_budget', 'manual_source_deferral_approved'}
                or initial.get('status') == 'paused_local_error'
                and initial.get('error_type') == 'TargetClosedError'
                and bool(before['runs'])
                and before['runs'][-1].get('status') == 'paused_local_error'
                and before['runs'][-1].get('error_type') == 'TargetClosedError')
            if not allowed_initial:
                record('stopped', 'existing_stop_requires_explicit_review')
                return 2
            record('starting', ack_count=len(before['acks']))
            while True:
                requested = control_reason()
                if requested:
                    record('stopped', requested)
                    return 130 if requested == 'interrupted' else 0
                token = uuid.uuid4().hex
                env = dict(os.environ)
                env[LAUNCH_ENV] = token
                executable = sys.executable
                if sys.platform == 'win32' and sys.prefix != sys.base_prefix:
                    # The Windows venv executable is a redirector: its Popen PID
                    # is NOT the runner PID. Launch the actual interpreter with
                    # the same launcher hint the redirector uses to retain venv.
                    executable = getattr(sys, '_base_executable', None)
                    if not isinstance(executable, str) or not executable or executable == sys.executable:
                        raise ValueError('windows_venv_requires_direct_base_executable')
                    env['__PYVENV_LAUNCHER__'] = sys.executable
                command = [executable, '-B', str(paths.root / 'scripts/run_tieba_campaign.py'),
                           '--skip-failed-pages', '--max-api-requests', '0', '--interval', '3']
                # All three streams inherit. No captured pipes, shell, new server,
                # profile override, stealth switch, or manual-gate resume flag.
                child = subprocess.Popen(command, cwd=str(paths.root), env=env,
                                         stdin=None, stdout=None, stderr=None)
                launches += 1
                record('running', child_pid=child.pid, launch_id=token, owned_run_id=None)
                heartbeat = time.monotonic() + HEARTBEAT_SECONDS
                while child.poll() is None:
                    requested = control_reason()
                    if requested:
                        stop_child(paths, before, child, token)
                        record('stopped', requested)
                        return 130 if requested == 'interrupted' else 0
                    if time.monotonic() >= heartbeat:
                        live = observe(paths)
                        run = owned_run(before, live, child, token)
                        if run:
                            owned_run_ids.add(run['id'])
                        if live['gate']:
                            stop_child(paths, before, child, token)
                            record('stopped', 'platform_gate')
                            return 2
                        record('running', owned_run_id=run['id'] if run else None,
                               ack_count=len(live['acks']))
                        heartbeat = time.monotonic() + HEARTBEAT_SECONDS
                    time.sleep(POLL_SECONDS)
                child.wait()
                after = observe(paths)
                run = owned_run(before, after, child, token, finished=True)
                if run:
                    owned_run_ids.add(run['id'])
                    status['owned_run_id'] = run['id']
                reason = restart_reason(before, after, child, token)
                if reason:
                    record('stopped', reason, child_exit_code=child.returncode, ack_count=len(after['acks']))
                    rt = after['runtime']
                    normal_status = rt.get('status') in {'visible_scope_finished', 'requires_coverage_review'} or (
                        rt.get('status') == 'paused' and rt.get('reason') == 'batch_request_budget')
                    safe_zero = reason == 'operator_pause' or (
                        reason == 'runner_stopped_without_recoverable_browser_close'
                        and child.returncode == 0 and normal_status
                        and run.get('status') == rt.get('status'))
                    return 0 if safe_zero else 2
                requested = control_reason()
                if requested:
                    record('stopped', requested)
                    return 130 if requested == 'interrupted' else 0
                no_progress = 0 if len(after['acks']) > len(before['acks']) else no_progress + 1
                if no_progress > MAX_NO_PROGRESS_RESTARTS:
                    record('stopped', 'browser_close_no_progress_limit', ack_count=len(after['acks']))
                    return 2
                delay = min(60.0, 10.0 * 2 ** max(0, no_progress - 1))
                record('recovery_wait', 'owned_target_closed', ack_count=len(after['acks']),
                       child_exit_code=child.returncode, restart_delay_seconds=delay)
                deadline = time.monotonic() + delay
                while time.monotonic() < deadline:
                    requested = control_reason()
                    if requested:
                        record('stopped', requested)
                        return 130 if requested == 'interrupted' else 0
                    current = observe(paths)
                    if current['gate'] or operator_paused(current) or current['sha256'] != after['sha256']:
                        record('stopped', 'gate_pause_or_checkpoint_changed_during_backoff')
                        return 2
                    time.sleep(min(POLL_SECONDS, max(0.0, deadline - time.monotonic())))
                # Final check closes the last sleep interval; do not reuse stale
                # evidence when another actor changed a reservation or a gate.
                current = observe(paths)
                if current['gate'] or operator_paused(current) or current['sha256'] != after['sha256']:
                    record('stopped', 'gate_pause_or_checkpoint_changed_during_backoff')
                    return 2
                before = current
        except KeyboardInterrupt:
            if child is not None and child.poll() is None:
                stop_child(paths, before, child, token)
            record('stopped', 'interrupted')
            return 130
        except (OSError, ValueError, KeyError, TypeError) as exc:
            record('stopped', 'local_supervisor_error', error_evidence=local_error_evidence(exc, paths.root))
            raise
        finally:
            # Unexpected exceptions never retry and cannot leave our worker live.
            if child is not None and child.poll() is None:
                stop_child(paths, before, child, token)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    control = parser.add_mutually_exclusive_group()
    control.add_argument('--status', action='store_true')
    control.add_argument('--pause', action='store_true')
    parser.add_argument('--resume-operator-pause', action='store_true',
                        help='Explicitly allow the FIRST launch after an operator pause; never clears a platform gate.')
    args = parser.parse_args(argv)
    paths = Paths(ROOT)
    if args.status:
        print(json.dumps(read_optional(paths.metadata / 'status.json'), ensure_ascii=False))
        return 0
    if args.pause:
        print(json.dumps(request_stop(paths), ensure_ascii=False))
        return 0
    interrupted_flag = [False]
    previous = signal.getsignal(signal.SIGINT)
    # Defer Ctrl-C even during Popen construction, so its returned child handle
    # remains available for owned cleanup; never restart after interruption.
    signal.signal(signal.SIGINT, lambda signum, frame: interrupted_flag.__setitem__(0, True))
    try:
        return supervise(paths, resume_operator_pause=args.resume_operator_pause,
                         interrupted=lambda: interrupted_flag[0])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'stopped', 'reason': 'supervisor_start_or_local_error',
                          'error_type': type(exc).__name__, 'error_evidence': local_error_evidence(exc)}), flush=True)
        return 2
    finally:
        signal.signal(signal.SIGINT, previous)


if __name__ == '__main__':
    raise SystemExit(main())
