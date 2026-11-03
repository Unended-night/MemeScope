"""Windows committed-memory guard for a newly launched, pinned Python worker.

Use ``with OwnedWorker(...) as worker: code = worker.wait()`` and inspect
``worker.report`` AFTER leaving the context. This is process/resource ownership,
not a sandbox for arbitrary code, a network policy, or a cap on an existing
browser. TEMP files/directories belong to the caller; this module deletes none.
Importing or constructing a worker does not load kernel32 or create a process.
"""
from __future__ import annotations
import hashlib
import math
import os
import re
import sys
import time
from pathlib import Path

MiB = 1024 * 1024


def _sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _duration(value, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.1 <= value <= maximum:
        raise ValueError('invalid finite worker deadline')
    return float(value)


class _NativeJob:
    """Lazy native backend. Handles never refer to a pre-existing process."""
    def __init__(self):
        import ctypes as c
        from ctypes import wintypes as w
        self.c, self.w = c, w
        class IO(c.Structure):
            _fields_ = [(n, c.c_ulonglong) for n in ('read', 'write', 'other', 'read_bytes', 'write_bytes', 'other_bytes')]
        class Basic(c.Structure):
            _fields_ = [('process_time', c.c_longlong), ('job_time', c.c_longlong), ('flags', w.DWORD), ('min_ws', c.c_size_t), ('max_ws', c.c_size_t), ('active_limit', w.DWORD), ('affinity', c.c_size_t), ('priority', w.DWORD), ('scheduling', w.DWORD)]
        class Limits(c.Structure):
            _fields_ = [('basic', Basic), ('io', IO), ('process_limit', c.c_size_t), ('job_limit', c.c_size_t), ('peak_process', c.c_size_t), ('peak_job', c.c_size_t)]
        class Accounting(c.Structure):
            _fields_ = [(n, c.c_longlong) for n in ('user', 'kernel', 'period_user', 'period_kernel')] + [(n, w.DWORD) for n in ('faults', 'total', 'active', 'terminated')]
        class Startup(c.Structure):
            _fields_ = [('cb', w.DWORD), ('reserved', w.LPWSTR), ('desktop', w.LPWSTR), ('title', w.LPWSTR)] + [(n, w.DWORD) for n in ('x', 'y', 'xsize', 'ysize', 'xchars', 'ychars', 'fill', 'flags')] + [('show', w.WORD), ('reserved_size', w.WORD), ('reserved2', c.c_void_p), ('stdin', w.HANDLE), ('stdout', w.HANDLE), ('stderr', w.HANDLE)]
        class StartupEx(c.Structure):
            _fields_ = [('startup', Startup), ('attributes', c.c_void_p)]
        class Process(c.Structure):
            _fields_ = [('handle', w.HANDLE), ('thread', w.HANDLE), ('pid', w.DWORD), ('tid', w.DWORD)]
        self.Limits, self.Accounting, self.StartupEx = Limits, Accounting, StartupEx
        self.process, self.job = Process(), None
        self.api = c.WinDLL('kernel32', use_last_error=True)
        signatures = {
            'CreateJobObjectW': ([c.c_void_p, w.LPCWSTR], w.HANDLE),
            'SetInformationJobObject': ([w.HANDLE, c.c_int, c.c_void_p, w.DWORD], w.BOOL),
            'QueryInformationJobObject': ([w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p], w.BOOL),
            'AssignProcessToJobObject': ([w.HANDLE, w.HANDLE], w.BOOL),
            'TerminateJobObject': ([w.HANDLE, w.UINT], w.BOOL),
            'TerminateProcess': ([w.HANDLE, w.UINT], w.BOOL),
            'ResumeThread': ([w.HANDLE], w.DWORD),
            'WaitForSingleObject': ([w.HANDLE, w.DWORD], w.DWORD),
            'GetExitCodeProcess': ([w.HANDLE, c.POINTER(w.DWORD)], w.BOOL),
            'CloseHandle': ([w.HANDLE], w.BOOL),
            'GetCurrentProcess': ([], w.HANDLE),
            'DuplicateHandle': ([w.HANDLE, w.HANDLE, w.HANDLE, c.POINTER(w.HANDLE), w.DWORD, w.BOOL, w.DWORD], w.BOOL),
            'InitializeProcThreadAttributeList': ([c.c_void_p, w.DWORD, w.DWORD, c.POINTER(c.c_size_t)], w.BOOL),
            'UpdateProcThreadAttribute': ([c.c_void_p, w.DWORD, c.c_size_t, c.c_void_p, c.c_size_t, c.c_void_p, c.c_void_p], w.BOOL),
            'DeleteProcThreadAttributeList': ([c.c_void_p], None),
            'CreateProcessW': ([w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p, w.BOOL, w.DWORD, c.c_void_p, w.LPCWSTR, c.c_void_p, c.c_void_p], w.BOOL)}
        for name, (args, result) in signatures.items():
            fn = getattr(self.api, name)
            fn.argtypes, fn.restype = args, result
        self.job = self.api.CreateJobObjectW(None, None)
        self._ok(self.job)

    def _ok(self, result):
        if not result:
            raise self.c.WinError(self.c.get_last_error())

    def configure(self, process_limit, job_limit):
        limits = self.Limits()
        limits.basic.flags = 0x2000 | 0x100 | 0x200  # KILL_ON_CLOSE, PROCESS_MEMORY, JOB_MEMORY; NO BREAKAWAY.
        limits.process_limit, limits.job_limit = process_limit, job_limit
        self._ok(self.api.SetInformationJobObject(self.job, 9, self.c.byref(limits), self.c.sizeof(limits)))

    def create(self, executable, args, cwd, env, stdout, stderr):
        import msvcrt
        from subprocess import list2cmdline
        c, w, api = self.c, self.w, self.api
        size, attributes, duplicates, initialized = c.c_size_t(), None, [], False
        with open(os.devnull, 'r+b', buffering=0) as sink:
            try:
                for stream in (sink, stdout if stdout is not None else sink, stderr if stderr is not None else sink):
                    original, duplicate = msvcrt.get_osfhandle(stream.fileno()), w.HANDLE()
                    current = api.GetCurrentProcess()
                    self._ok(api.DuplicateHandle(current, original, current, c.byref(duplicate), 0, True, 2))
                    duplicates.append(duplicate.value)
                api.InitializeProcThreadAttributeList(None, 1, 0, c.byref(size))
                if not size.value: raise OSError('handle allowlist sizing failed')
                attributes = c.create_string_buffer(size.value)
                self._ok(api.InitializeProcThreadAttributeList(attributes, 1, 0, c.byref(size)))
                initialized = True
                handles = (w.HANDLE * len(duplicates))(*duplicates)
                self._ok(api.UpdateProcThreadAttribute(attributes, 0, 0x20002, handles, c.sizeof(handles), None, None))
                startup = self.StartupEx()
                startup.startup.cb, startup.startup.flags = c.sizeof(startup), 0x101
                startup.startup.stdin, startup.startup.stdout, startup.startup.stderr = duplicates
                startup.attributes = c.cast(attributes, c.c_void_p)
                command = c.create_unicode_buffer(list2cmdline([str(executable), *args]))
                environment = c.create_unicode_buffer(''.join(f'{k}={v}\0' for k, v in sorted(env.items(), key=lambda row: row[0].casefold())) + '\0')
                flags = 0x4 | 0x400 | 0x80000 | 0x08000000  # SUSPENDED, UNICODE_ENVIRONMENT, EXTENDED_STARTUPINFO, NO_WINDOW.
                self._ok(api.CreateProcessW(str(executable), command, None, None, True, flags, environment, str(cwd), c.byref(startup), c.byref(self.process)))
            finally:
                if initialized: api.DeleteProcThreadAttributeList(attributes)
                for handle in duplicates: api.CloseHandle(handle)
        return int(self.process.pid)

    def assign(self):
        self._ok(self.api.AssignProcessToJobObject(self.job, self.process.handle))

    def resume(self):
        if self.api.ResumeThread(self.process.thread) == 0xFFFFFFFF:
            raise self.c.WinError(self.c.get_last_error())
        self._ok(self.api.CloseHandle(self.process.thread))
        self.process.thread = None

    def wait(self, milliseconds):
        result = self.api.WaitForSingleObject(self.process.handle, milliseconds)
        if result not in (0, 258): raise OSError('owned process wait failed')
        return result == 0

    def terminate(self, assigned):
        if assigned: self._ok(self.api.TerminateJobObject(self.job, 1))
        elif self.process.handle and not self.wait(0): self._ok(self.api.TerminateProcess(self.process.handle, 1))

    def snapshot(self):
        c, limits, counts = self.c, self.Limits(), self.Accounting()
        self._ok(self.api.QueryInformationJobObject(self.job, 9, c.byref(limits), c.sizeof(limits), None))
        self._ok(self.api.QueryInformationJobObject(self.job, 1, c.byref(counts), c.sizeof(counts), None))
        exited, code = not self.process.handle or self.wait(0), None
        if self.process.handle and exited:
            value = self.w.DWORD()
            self._ok(self.api.GetExitCodeProcess(self.process.handle, c.byref(value)))
            code = int(value.value)
        # Preserve native peaks verbatim; the API does not document a <= hard-limit
        # invariant for peak counters after a rejected commit. Never clamp them.
        # https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information
        return {'peak_process_committed_bytes': int(limits.peak_process), 'peak_job_committed_bytes': int(limits.peak_job), 'effective_process_limit_bytes': int(limits.process_limit), 'effective_job_limit_bytes': int(limits.job_limit), 'effective_limit_flags': int(limits.basic.flags), 'total_job_processes': int(counts.total), 'active_job_processes': int(counts.active), 'root_exited': exited, 'root_exit_code': code}

    def close_handles(self):
        # Closing the non-inheritable job is also an emergency descendant kill.
        for handle in (self.process.thread, self.job, self.process.handle):
            if handle: self.api.CloseHandle(handle)
        self.process.thread = self.job = self.process.handle = None


class OwnedWorker:
    def __init__(self, python_executable, expected_sha256, args, *, cwd, env,
                 process_limit_bytes=128 * MiB, job_limit_bytes=256 * MiB,
                 stdout=None, stderr=None, startup_timeout_s=5, wait_timeout_s=15, cleanup_timeout_s=5):
        for limit, maximum in ((process_limit_bytes, 2048 * MiB), (job_limit_bytes, 4096 * MiB)):
            if type(limit) is not int or not 64 * MiB <= limit <= maximum:
                raise ValueError('invalid committed-memory limit')
        if job_limit_bytes < process_limit_bytes: raise ValueError('job limit must cover process limit')
        if not isinstance(expected_sha256, str) or not re.fullmatch('[0-9a-fA-F]{64}', expected_sha256): raise ValueError('invalid Python SHA256 pin')
        if not isinstance(args, (list, tuple)) or any(not isinstance(v, str) or '\0' in v for v in args): raise ValueError('invalid worker argument vector')
        if not isinstance(env, dict) or any(not isinstance(k, str) or not k or '=' in k or '\0' in k or not isinstance(v, str) or '\0' in v for k, v in env.items()): raise ValueError('invalid worker environment')
        if len({key.casefold() for key in env}) != len(env): raise ValueError('duplicate Windows environment key')
        self.python, self.cwd = Path(python_executable).resolve(), Path(cwd).resolve()
        if not self.python.is_file() or self.python.suffix.lower() != '.exe' or not self.cwd.is_dir(): raise ValueError('invalid worker executable or working directory')
        self.expected_sha256, self.args, self.env = expected_sha256.lower(), tuple(args), dict(env)
        import stat
        for stream in (stdout, stderr):
            if stream is not None and (not getattr(stream, 'writable', lambda: False)() or 'b' not in getattr(stream, 'mode', '') or not stat.S_ISREG(os.fstat(stream.fileno()).st_mode)):
                raise ValueError('worker output must be an existing writable binary regular file')
        self.stdout, self.stderr = stdout, stderr
        self.startup_timeout_s, self.wait_timeout_s, self.cleanup_timeout_s = _duration(startup_timeout_s, 30), _duration(wait_timeout_s, 120), _duration(cleanup_timeout_s, 15)
        self.report = {'process_limit_bytes': process_limit_bytes, 'job_limit_bytes': job_limit_bytes, 'startup_timeout_s': self.startup_timeout_s, 'wait_timeout_s': self.wait_timeout_s, 'cleanup_timeout_s': self.cleanup_timeout_s, 'assigned_before_resume': False, 'resumed': False, 'forced_termination': False, 'timed_out': False, 'cleanup_verified': False, 'python_sha256': self.expected_sha256}
        self._native, self._started, self._closed, self._assigned = None, False, False, False

    def start(self):
        if self._started or self._closed: raise RuntimeError('worker is single-use')
        self._started = True
        if sys.platform != 'win32': raise OSError('Windows worker guard requires Windows')
        started = time.monotonic()
        try:
            if _sha256(self.python) != self.expected_sha256: raise ValueError('Python executable pin mismatch')
            self._native = _NativeJob()
            self._native.configure(self.report['process_limit_bytes'], self.report['job_limit_bytes'])
            self.report['root_pid'] = self._native.create(self.python, self.args, self.cwd, self.env, self.stdout, self.stderr)
            self._native.assign()
            self._assigned = self.report['assigned_before_resume'] = True
            if _sha256(self.python) != self.expected_sha256: raise ValueError('Python executable pin changed before resume')
            if time.monotonic() - started > self.startup_timeout_s: raise TimeoutError('owned worker startup deadline exceeded')
            self._native.resume()
            self.report['resumed'] = True
            self._wait_deadline = time.monotonic() + self.wait_timeout_s
            self.report['startup_seconds'] = time.monotonic() - started
            return self
        except BaseException as exc:
            self.report['startup_error'] = type(exc).__name__
            self.close()
            raise

    def wait(self):
        if not self.report['resumed'] or self._closed: raise RuntimeError('worker is not running')
        remaining = self._wait_deadline - time.monotonic()
        if remaining <= 0 or not self._native.wait(max(1, int(remaining * 1000))):
            self.report['timed_out'] = True
            self.close()
            raise TimeoutError('owned worker wait deadline exceeded')
        self.report.update(self._native.snapshot())
        return self.report['root_exit_code']

    def close(self):
        if self._closed: return
        self._closed = True
        if self._native is None: return
        deadline = time.monotonic() + self.cleanup_timeout_s
        try:
            snapshot = self._native.snapshot()
            # Root signaling may precede launcher/descendant exit accounting.
            # The grace period consumes, rather than extends, the cleanup budget.
            grace = min(deadline, time.monotonic() + min(0.25, self.cleanup_timeout_s / 2))
            while snapshot['root_exited'] and snapshot['active_job_processes'] and time.monotonic() < grace:
                time.sleep(min(0.02, max(0, grace - time.monotonic())))
                snapshot = self._native.snapshot()
            if snapshot['active_job_processes'] or not snapshot['root_exited']:
                self.report['forced_termination'] = True
                self._native.terminate(self._assigned)
            while True:
                snapshot = self._native.snapshot()
                if snapshot['active_job_processes'] == 0 and snapshot['root_exited']: break
                if time.monotonic() >= deadline: raise TimeoutError('owned worker cleanup deadline exceeded')
                time.sleep(min(0.02, max(0, deadline - time.monotonic())))
            self.report.update(snapshot)
            self.report['cleanup_verified'] = True
        except BaseException as exc:
            self.report['cleanup_error'] = type(exc).__name__
            # A failed assignment leaves the root suspended OUTSIDE our job.
            try: self._native.terminate(self._assigned)
            except BaseException: self.report['emergency_termination_error'] = True
            raise
        finally:
            self._native.close_handles()

    def __enter__(self): return self.start()
    def __exit__(self, exc_type, exc, traceback): self.close()
