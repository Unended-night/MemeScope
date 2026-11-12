"""Supervisor metadata retries, against production module and temporary files."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from scripts import supervise_tieba_campaign as sup


@pytest.mark.parametrize('winerror', [5, 32, 33])
@pytest.mark.parametrize('blocked_attempts', [1, 4, 5])
def test_windows_replace_is_bounded_and_reuses_fsynced_temp(tmp_path, monkeypatch, winerror, blocked_attempts):
    target = tmp_path / 'status.json'
    target.write_text('{"status":"old"}', encoding='utf-8')
    attempts, sleeps = [], []
    real_replace = os.replace

    def replace(source, destination):
        attempts.append((source, destination, source.read_bytes()))
        assert destination == target.resolve()
        if len(attempts) <= blocked_attempts:
            error = PermissionError('synthetic sharing failure')
            error.winerror = winerror
            raise error
        real_replace(source, destination)

    monkeypatch.setattr(sup, 'os', SimpleNamespace(name='nt', replace=replace, fsync=os.fsync))
    monkeypatch.setattr(sup.time, 'sleep', sleeps.append)
    if blocked_attempts == 5:
        with pytest.raises(PermissionError):
            sup.atomic_json(target, {'status': 'running'})
        assert json.loads(target.read_bytes()) == {'status': 'old'}
    else:
        sup.atomic_json(target, {'status': 'running'})
        assert json.loads(target.read_bytes()) == {'status': 'running'}
    assert len(attempts) == min(blocked_attempts + 1, 5)
    assert sleeps == [0.1 * 2 ** i for i in range(min(blocked_attempts, 4))]
    assert len(set(attempts)) == 1


@pytest.mark.parametrize('platform,winerror', [('posix', 5), ('nt', None), ('nt', 87), ('nt', True)])
def test_unrelated_errors_are_not_retried(tmp_path, monkeypatch, platform, winerror):
    attempts, sleeps = [], []
    def replace(source, destination):
        attempts.append((source, destination))
        error = PermissionError('not an allowed sharing error')
        error.winerror = winerror
        raise error
    monkeypatch.setattr(sup, 'os', SimpleNamespace(name=platform, replace=replace, fsync=os.fsync))
    monkeypatch.setattr(sup.time, 'sleep', sleeps.append)
    with pytest.raises(PermissionError):
        sup.atomic_json(tmp_path / 'status.json', {})
    assert len(attempts) == 1 and not sleeps


@pytest.mark.skipif(os.name != 'nt', reason='Windows file sharing contract')
def test_real_windows_read_handle_closes_during_backoff(tmp_path, monkeypatch):
    import ctypes
    from ctypes import wintypes
    target = tmp_path / 'status.json'
    target.write_text('{"status":"old"}', encoding='utf-8')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateFileW(str(target), 0x80000000, 0x1, None, 3, 0x80, None)
    assert handle not in (None, ctypes.c_void_p(-1).value)
    sleeps = []
    def release(seconds):
        nonlocal handle
        sleeps.append(seconds)
        assert kernel.CloseHandle(handle)
        handle = None
    monkeypatch.setattr(sup.time, 'sleep', release)
    try:
        sup.atomic_json(target, {'status': 'running'})
    finally:
        if handle is not None:
            kernel.CloseHandle(handle)
    assert sleeps == [0.1]
    assert json.loads(target.read_bytes()) == {'status': 'running'}
