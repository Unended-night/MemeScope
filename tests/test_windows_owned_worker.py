"""Local Windows resource tests; never browser, production state, DB, or network."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import pytest
from scripts import windows_owned_worker as guard

pytestmark = pytest.mark.skipif(sys.platform != 'win32', reason='Windows Job Object contract')
PYTHON = Path(sys.executable).resolve()
PIN = hashlib.sha256(PYTHON.read_bytes()).hexdigest()


def make(tmp_path, args=None, **kwargs):
    options = dict(cwd=tmp_path, env=dict(os.environ), wait_timeout_s=10, cleanup_timeout_s=5)
    options.update(kwargs)
    return guard.OwnedWorker(PYTHON, PIN, args if args is not None else ['-B', '-c', 'raise SystemExit(0)'], **options)


def clean(worker):
    report = worker.report
    assert report['cleanup_verified'] is True
    assert report['root_exited'] is True
    assert report['active_job_processes'] == 0
    assert report['effective_process_limit_bytes'] == report['process_limit_bytes']
    assert report['effective_job_limit_bytes'] == report['job_limit_bytes']
    assert report['effective_limit_flags'] == 0x2300
    assert 'cleanup_error' not in report


def test_import_is_inert(monkeypatch):
    import ctypes
    monkeypatch.setattr(ctypes, 'WinDLL', lambda *a, **k: pytest.fail('import loaded Windows API'))
    spec = importlib.util.spec_from_file_location('inert_owned_worker', guard.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert hasattr(module, 'OwnedWorker')


@pytest.mark.parametrize('name,value', [
    ('process_limit_bytes', True), ('process_limit_bytes', 0), ('process_limit_bytes', -1),
    ('process_limit_bytes', 63 * guard.MiB), ('process_limit_bytes', 2049 * guard.MiB),
    ('process_limit_bytes', 128.0 * guard.MiB), ('job_limit_bytes', 4097 * guard.MiB),
    ('job_limit_bytes', 64 * guard.MiB), ('wait_timeout_s', 0), ('wait_timeout_s', float('nan')),
    ('wait_timeout_s', float('inf')), ('wait_timeout_s', 121), ('startup_timeout_s', 31),
    ('cleanup_timeout_s', 16), ('cleanup_timeout_s', True)])
def test_invalid_limits_never_load_native(tmp_path, monkeypatch, name, value):
    monkeypatch.setattr(guard, '_NativeJob', lambda: pytest.fail('native loaded for invalid limits'))
    with pytest.raises(ValueError): make(tmp_path, **{name: value})


@pytest.mark.parametrize('args', ['-B', [None], [1], ['bad\0arg']])
def test_bad_argv(tmp_path, args):
    with pytest.raises(ValueError): make(tmp_path, args=args)


@pytest.mark.parametrize('env', [{'Bad=Key': 'x'}, {'X': 'a\0b'}, {'PATH': 'a', 'Path': 'b'}, {'': 'x'}, {'x': 1}, []])
def test_bad_env(tmp_path, env):
    with pytest.raises(ValueError): make(tmp_path, env=env)


def test_nonbinary_capture_rejected(tmp_path):
    with (tmp_path / 'text.txt').open('w', encoding='utf-8') as output:
        with pytest.raises(ValueError): make(tmp_path, stdout=output)


def test_hash_mismatch_never_launches(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, '_NativeJob', lambda: pytest.fail('pin mismatch launched backend'))
    worker = guard.OwnedWorker(PYTHON, '0' * 64, ['-B', '-c', 'pass'], cwd=tmp_path, env=dict(os.environ))
    with pytest.raises(ValueError, match='pin mismatch'): worker.start()
    assert worker.report['resumed'] is False
    assert 'root_pid' not in worker.report


class FakeJob:
    events = None
    failure = None
    def __init__(self):
        self.alive, self.assigned = False, False
        self.events.append('new')
    def configure(self, process, job): self.events.append('configure')
    def create(self, *args):
        self.events.append('create_suspended')
        if self.failure == 'create': raise OSError('synthetic create failure')
        self.alive = True
        return 42
    def assign(self):
        self.events.append('assign')
        if self.failure == 'assign': raise OSError('synthetic assignment failure')
        self.assigned = True
    def resume(self):
        self.events.append('resume')
        if self.failure == 'resume': raise OSError('synthetic resume failure')
    def snapshot(self):
        return {'active_job_processes': int(self.alive and self.assigned), 'root_exited': not self.alive, 'root_exit_code': None if self.alive else 1}
    def terminate(self, assigned):
        self.events.append('terminate_job' if assigned else 'terminate_owned_root')
        self.alive = False
    def close_handles(self): self.events.append('close_handles')


@pytest.mark.parametrize('failure', ['create', 'assign', 'resume'])
def test_failure_cleanup_no_uncontained_fallback(tmp_path, monkeypatch, failure):
    events = []
    monkeypatch.setattr(FakeJob, 'events', events)
    monkeypatch.setattr(FakeJob, 'failure', failure)
    monkeypatch.setattr(guard, '_NativeJob', FakeJob)
    worker = make(tmp_path)
    with pytest.raises(OSError): worker.start()
    assert events[-1] == 'close_handles'
    assert worker.report['cleanup_verified'] is True
    if failure == 'assign':
        assert 'terminate_owned_root' in events
        assert 'resume' not in events
    elif failure == 'resume': assert 'terminate_job' in events
    assert events.count('create_suspended') == 1


def test_pin_changed_while_suspended_never_resumes(tmp_path, monkeypatch):
    events, hashes = [], iter([PIN, '0' * 64])
    monkeypatch.setattr(FakeJob, 'events', events)
    monkeypatch.setattr(FakeJob, 'failure', None)
    monkeypatch.setattr(guard, '_NativeJob', FakeJob)
    monkeypatch.setattr(guard, '_sha256', lambda p: next(hashes))
    worker = make(tmp_path)
    with pytest.raises(ValueError, match='changed before resume'): worker.start()
    assert 'resume' not in events and 'terminate_job' in events
    assert worker.report['cleanup_verified'] is True


def test_real_normal_arguments_environment_cwd_and_capture(tmp_path):
    output_path, error_path = tmp_path / 'stdout.bin', tmp_path / 'stderr.bin'
    code = "import os,sys; assert sys.argv[1:] == ['space arg', 'quote\\\"x', '\u4e2d\u6587', '']; assert os.getcwd() == os.environ['EXPECTED_CWD']; assert os.environ['OWNED_TEST'] == 'present'; sys.stdout.buffer.write(b'private-test-output'); sys.stderr.buffer.write(b'private-test-error')"
    env = dict(os.environ, OWNED_TEST='present', EXPECTED_CWD=str(tmp_path))
    with output_path.open('w+b') as output, error_path.open('w+b') as error:
        worker = make(tmp_path, ['-B', '-c', code, 'space arg', 'quote"x', '\u4e2d\u6587', ''], env=env, stdout=output, stderr=error)
        with worker: assert worker.wait() == 0
        assert not output.closed and not error.closed
    clean(worker)
    assert output_path.read_bytes() == b'private-test-output'
    assert error_path.read_bytes() == b'private-test-error'
    assert worker.report['forced_termination'] is False
    assert worker.report['assigned_before_resume'] is True
    assert worker.report['peak_process_committed_bytes'] > 0
    assert 'private-test-output' not in json.dumps(worker.report)
    worker.close()
    with pytest.raises(RuntimeError): worker.start()
    print('WORKER_REAL_NORMAL ' + json.dumps(worker.report, sort_keys=True))


def test_real_memory_cap_causes_caught_memoryerror(tmp_path):
    # At most 256MiB is ATTEMPTED; the OS process cap stays 128MiB throughout.
    # No unbounded loop, fork bomb, browser, external process, or network.
    code = 'import sys\nchunks=[]\ntry:\n for _ in range(32): chunks.append(bytearray(8*1024*1024))\nexcept MemoryError:\n sys.exit(42)\nsys.exit(99)\n'
    worker = make(tmp_path, ['-B', '-c', code], process_limit_bytes=128 * guard.MiB, job_limit_bytes=192 * guard.MiB, wait_timeout_s=15)
    started = time.monotonic()
    with worker: assert worker.wait() == 42
    elapsed = time.monotonic() - started
    clean(worker)
    assert elapsed < 15
    assert worker.report['forced_termination'] is False
    assert 0 < worker.report['peak_process_committed_bytes'] <= 128 * guard.MiB
    assert 0 < worker.report['peak_job_committed_bytes'] <= 192 * guard.MiB
    print('WORKER_REAL_MEMORY ' + json.dumps(dict(worker.report, elapsed_seconds=round(elapsed, 3)), sort_keys=True))


def test_real_wait_timeout_kills_only_owned_job(tmp_path):
    worker = make(tmp_path, ['-B', '-c', 'import time; time.sleep(8)'], wait_timeout_s=0.2)
    with pytest.raises(TimeoutError, match='wait deadline'):
        with worker: worker.wait()
    clean(worker)
    assert worker.report['timed_out'] is True
    assert worker.report['forced_termination'] is True
    print('WORKER_REAL_TIMEOUT ' + json.dumps(worker.report, sort_keys=True))


def test_real_surviving_descendant_is_terminated_on_context_exit(tmp_path):
    code = "import subprocess,sys; subprocess.Popen([sys.executable,'-B','-c','import time; time.sleep(8)'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)"
    worker = make(tmp_path, ['-B', '-c', code])
    with worker: assert worker.wait() == 0
    clean(worker)
    assert worker.report['total_job_processes'] >= 2
    assert worker.report['forced_termination'] is True
    assert worker.report['root_exit_code'] == 0
    print('WORKER_REAL_DESCENDANT ' + json.dumps(worker.report, sort_keys=True))


def _job_private_commit(native):
    """Sample the owned job while its allocation worker is at a checkpoint.

    PrivateUsage is commit charge, not RSS; this is a quiescent point-in-time
    sum, not an atomic snapshot or a substitute name for the native peak.
    https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex
    """
    c, w, api = native.c, native.w, native.api
    class ProcessIds(c.Structure):
        _fields_ = [('assigned', w.DWORD), ('count', w.DWORD), ('ids', c.c_size_t * 16)]
    class Memory(c.Structure):
        _fields_ = [('cb', w.DWORD), ('faults', w.DWORD)] + [(name, c.c_size_t) for name in (
            'peak_ws', 'ws', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged',
            'pagefile', 'peak_pagefile', 'private')]
    api.OpenProcess.argtypes, api.OpenProcess.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
    api.K32GetProcessMemoryInfo.argtypes, api.K32GetProcessMemoryInfo.restype = [w.HANDLE, c.c_void_p, w.DWORD], w.BOOL
    ids = ProcessIds()
    native._ok(api.QueryInformationJobObject(native.job, 3, c.byref(ids), c.sizeof(ids), None))
    assert 0 < ids.count == ids.assigned <= 16
    committed = {}
    for pid in ids.ids[:ids.count]:
        handle = api.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION, owned PIDs only.
        native._ok(handle)
        try:
            memory = Memory()
            memory.cb = c.sizeof(memory)
            native._ok(api.K32GetProcessMemoryInfo(handle, c.byref(memory), c.sizeof(memory)))
            committed[int(pid)] = int(memory.private)
        finally:
            native._ok(api.CloseHandle(handle))
    return committed


def _wait_checkpoint(path):
    deadline = time.monotonic() + 8
    while not path.exists():
        if time.monotonic() >= deadline:
            pytest.fail('owned allocation checkpoint deadline exceeded')
        time.sleep(0.01)
    return json.loads(path.read_text(encoding='utf-8'))


@pytest.mark.parametrize('allocation', ['bytearray', 'virtualalloc'])
@pytest.mark.parametrize('job_mib,expected_exit', [(128, 43), (256, 99)])
def test_real_aggregate_job_cap_and_roomy_control(tmp_path, job_mib, expected_exit, allocation):
    # A retained root 64MiB + a child 64MiB fits each process cap, but not the
    # strict JOB cap. The roomy control rules out incidental allocation failure.
    # The child remains alive before/after allocation so all job members can be
    # measured instead of incorrectly comparing a raw historical peak to a cap.
    child = '''
import ctypes as c
from ctypes import wintypes as w
import json
from pathlib import Path
import sys
import time
folder, allocation = Path(sys.argv[1]), sys.argv[2]
api = c.WinDLL('kernel32', use_last_error=True)
api.VirtualAlloc.argtypes, api.VirtualAlloc.restype = [c.c_void_p, c.c_size_t, w.DWORD, w.DWORD], c.c_void_p
api.VirtualFree.argtypes, api.VirtualFree.restype = [c.c_void_p, c.c_size_t, w.DWORD], w.BOOL
def checkpoint(stage, payload):
    pending = folder / (stage + '.tmp')
    pending.write_text(json.dumps(payload), encoding='utf-8')
    pending.replace(folder / (stage + '.json'))
    deadline = time.monotonic() + 8
    while not (folder / (stage + '.release')).exists():
        if time.monotonic() >= deadline:
            raise TimeoutError('allocation checkpoint deadline exceeded')
        time.sleep(0.01)
checkpoint('before', {'ready': True})
status, error, address = 99, 0, None
if allocation == 'bytearray':
    try:
        block = bytearray(64 * 1024 * 1024)
    except MemoryError:
        status = 43
else:
    address = api.VirtualAlloc(None, 64 * 1024 * 1024, 0x3000, 0x04)
    if not address:
        error = c.get_last_error()
        status = 43
checkpoint('after', {'exit_code': status, 'allocated': status == 99, 'winerror': error})
if address and not api.VirtualFree(address, 0, 0x8000):
    raise c.WinError(c.get_last_error())
sys.exit(status)
'''
    root = 'import subprocess,sys\nblock=bytearray(64*1024*1024)\nresult=subprocess.run([sys.executable,"-B","-c",sys.argv[1],sys.argv[2],sys.argv[3]],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12)\nsys.exit(result.returncode)\n'
    worker = make(tmp_path, ['-B', '-c', root, child, str(tmp_path), allocation], process_limit_bytes=128 * guard.MiB, job_limit_bytes=job_mib * guard.MiB, wait_timeout_s=15)
    with worker:
        assert _wait_checkpoint(tmp_path / 'before.json') == {'ready': True}
        before = _job_private_commit(worker._native)
        (tmp_path / 'before.release').touch()
        result = _wait_checkpoint(tmp_path / 'after.json')
        after = _job_private_commit(worker._native)
        assert before.keys() == after.keys()  # Same members at both measured checkpoints.
        for sample in (before, after):
            assert all(0 < value <= 128 * guard.MiB for value in sample.values()), sample
            assert 0 < sum(sample.values()) <= job_mib * guard.MiB, sample
        assert result['exit_code'] == expected_exit
        assert result['allocated'] is (expected_exit == 99)
        if allocation == 'virtualalloc':
            assert result['winerror'] == (1455 if expected_exit == 43 else 0)
        if expected_exit == 43:
            assert sum(before.values()) + 64 * guard.MiB > job_mib * guard.MiB
        else:
            assert sum(after.values()) > 128 * guard.MiB  # Both 64MiB blocks coexist.
        (tmp_path / 'after.release').touch()
        assert worker.wait() == expected_exit
    clean(worker)
    assert worker.report['forced_termination'] is False
    assert worker.report['peak_process_committed_bytes'] < 128 * guard.MiB
    # The API promises failed over-limit commits, not peak-counter <= limit.
    # Keep the unmodified native diagnostic, including any observed overshoot.
    # https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information
    assert worker.report['peak_job_committed_bytes'] > 0
    print('WORKER_REAL_JOB_CAP ' + json.dumps(dict(worker.report, allocation=allocation, private_commit_before=before, private_commit_after=after, allocation_result=result), sort_keys=True))


def test_real_assignment_failure_keeps_root_suspended(tmp_path, monkeypatch):
    sentinel = tmp_path / 'must-not-be-created.txt'
    def reject_assignment(self): raise OSError('synthetic assignment rejection before native assignment')
    monkeypatch.setattr(guard._NativeJob, 'assign', reject_assignment)
    worker = make(tmp_path, ['-B', '-c', 'from pathlib import Path; Path("must-not-be-created.txt").write_text("uncontained")'])
    with pytest.raises(OSError, match='assignment rejection'): worker.start()
    clean(worker)
    assert not sentinel.exists()
    assert worker.report['assigned_before_resume'] is False
    assert worker.report['resumed'] is False
    assert worker.report['root_exit_code'] == 1
    assert worker.report['total_job_processes'] == 0
    print('WORKER_REAL_SUSPENDED_FAILURE ' + json.dumps(worker.report, sort_keys=True))
