"""Local atomic-checkpoint retries only; all paths/DBs/browser events are synthetic."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
import sys

SPEC = importlib.util.spec_from_file_location('atomic_checkpoint_support', Path(__file__).with_name('test_tieba_campaign_runner.py'))
support = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(support)
runner = support.runner
isolated = support.isolated


def state():
    return json.loads((runner.FOLDER / 'state.json').read_text(encoding='utf-8'))


def browser(monkeypatch, payloads):
    class Page(support.FakePage):
        async def evaluate(self, script, args):
            self.requests += 1
            assert self.payloads, 'unexpected_extra_request'
            value = self.payloads.pop(0)
            if isinstance(value, BaseException):
                raise value
            return {'status': 200, 'text': json.dumps(value)}
    page = Page(payloads)
    context = support.FakeBrowser(page)
    monkeypatch.setitem(sys.modules, 'playwright.async_api', SimpleNamespace(async_playwright=lambda: context))
    return page, context


def permission(winerror=5, errno=13):
    exc = PermissionError(errno, 'PRIVATE_EXCEPTION_MESSAGE', 'PRIVATE_FILE_PATH')
    exc.winerror = winerror
    return exc


def os_proxy(monkeypatch, *, replace, fsync=None, name='nt'):
    values = dict(vars(os))
    values.update(name=name, replace=replace, fsync=os.fsync if fsync is None else fsync)
    monkeypatch.setattr(runner, 'os', SimpleNamespace(**values))


@pytest.mark.parametrize('winerror', [5, 32, 33])
@pytest.mark.parametrize('failures', [0, 1, 2, 3, 4])
def test_only_replace_retries_same_fsynced_bytes(tmp_path, monkeypatch, winerror, failures):
    target = tmp_path / 'state.json'; target.write_bytes(b'old-state')
    temporary = tmp_path / 'state.json.tmp'
    value = {'内容': '合成测试', 'nested': [1, False, None]}
    expected = json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    replacement, syncs, dumps, sleeps = [], [], [], []
    original_replace, original_fsync, original_dump = os.replace, os.fsync, runner.json.dumps
    def replace(source, destination):
        replacement.append((source, destination))
        assert source == temporary.resolve() and destination == target.resolve()
        assert source.read_bytes() == expected and target.read_bytes() == b'old-state'
        assert len(syncs) == len(dumps) == 1
        if len(replacement) <= failures:
            raise permission(winerror)
        original_replace(source, destination)
    def fsync(fd):
        syncs.append(fd); original_fsync(fd)
    def dump(*args, **kwargs):
        dumps.append(True); return original_dump(*args, **kwargs)
    def sleep(delay):
        sleeps.append(delay)
        value['changed_after_serialization'] = True
    os_proxy(monkeypatch, replace=replace, fsync=fsync)
    monkeypatch.setattr(runner.json, 'dumps', dump)
    monkeypatch.setattr(runner.time, 'sleep', sleep)
    runner.atomic_json(target, value)
    assert len(replacement) == failures + 1
    assert sleeps == [0.1, 0.2, 0.4, 0.8][:failures]
    assert target.read_bytes() == expected and not temporary.exists()


@pytest.mark.parametrize('winerror', [5, 32, 33])
def test_exhausted_replace_raises_original_and_preserves_both_files(tmp_path, monkeypatch, winerror):
    target = tmp_path / 'state.json'; target.write_bytes(b'old-state')
    temporary = tmp_path / 'state.json.tmp'
    calls, sleeps, syncs = [], [], []
    failure = permission(winerror)
    original_fsync = os.fsync
    def replace(source, destination):
        calls.append((source, destination, source.read_bytes()))
        raise failure
    def fsync(fd):
        syncs.append(fd); original_fsync(fd)
    os_proxy(monkeypatch, replace=replace, fsync=fsync)
    monkeypatch.setattr(runner.time, 'sleep', sleeps.append)
    with pytest.raises(PermissionError) as caught:
        runner.atomic_json(target, {'new': '合成'})
    assert caught.value is failure
    assert len(calls) == 5 and all(call == calls[0] for call in calls)
    assert sleeps == [0.1, 0.2, 0.4, 0.8] and sum(sleeps) == 1.5
    assert len(syncs) == 1 and target.read_bytes() == b'old-state'
    assert temporary.read_bytes() == calls[0][2]


@pytest.mark.parametrize('os_name, winerror', [('posix', 5), ('posix', 32), ('java', 33),
    ('nt', None), ('nt', 0), ('nt', 6), ('nt', 123), ('nt', '5'), ('nt', 5.0), ('nt', True)])
def test_other_os_or_non_target_error_never_retries(tmp_path, monkeypatch, os_name, winerror):
    calls, sleeps = [], []
    failure = permission(winerror)
    def replace(*args):
        calls.append(args); raise failure
    os_proxy(monkeypatch, replace=replace, name=os_name)
    monkeypatch.setattr(runner.time, 'sleep', sleeps.append)
    with pytest.raises(PermissionError) as caught:
        runner.atomic_json(tmp_path / 'state.json', {'new': 1})
    assert caught.value is failure and len(calls) == 1 and not sleeps


@pytest.mark.parametrize('kind', [OSError, FileNotFoundError, ValueError])
def test_other_exception_type_never_retries_even_with_target_winerror(tmp_path, monkeypatch, kind):
    calls, sleeps = [], []
    failure = kind('PRIVATE_EXCEPTION_MESSAGE'); failure.winerror = 5
    def replace(*args):
        calls.append(args); raise failure
    os_proxy(monkeypatch, replace=replace)
    monkeypatch.setattr(runner.time, 'sleep', sleeps.append)
    with pytest.raises(kind) as caught:
        runner.atomic_json(tmp_path / 'state.json', {'new': 1})
    assert caught.value is failure and len(calls) == 1 and not sleeps


@pytest.mark.parametrize('phase', ['serialize', 'fsync'])
def test_matching_permission_error_outside_replace_never_retries(tmp_path, monkeypatch, phase):
    target = tmp_path / 'state.json'; target.write_bytes(b'old-state')
    calls, sleeps = [], []
    failure = permission(5)
    def denied(*args, **kwargs): raise failure
    os_proxy(monkeypatch, replace=lambda *args: calls.append(args), fsync=denied if phase == 'fsync' else None)
    if phase == 'serialize': monkeypatch.setattr(runner.json, 'dumps', denied)
    monkeypatch.setattr(runner.time, 'sleep', sleeps.append)
    with pytest.raises(PermissionError) as caught:
        runner.atomic_json(target, {'new': 1})
    assert caught.value is failure and not calls and not sleeps
    assert target.read_bytes() == b'old-state'
    assert (tmp_path / 'state.json.tmp').exists()


@pytest.mark.skipif(os.name != 'nt', reason='actual Windows read sharing experiment')
def test_actual_windows_reader_releases_between_same_file_replacements(tmp_path, monkeypatch):
    target = tmp_path / 'state.json'; target.write_bytes(b'old-state')
    failures, sleeps = [], []
    original_replace = os.replace
    def replace(source, destination):
        try:
            original_replace(source, destination)
        except PermissionError as exc:
            failures.append((exc.errno, exc.winerror))
            raise
    with target.open('rb') as reader:
        def sleep(delay):
            sleeps.append(delay)
            assert reader.read() == b'old-state'
            reader.close()
        os_proxy(monkeypatch, replace=replace)
        monkeypatch.setattr(runner.time, 'sleep', sleep)
        runner.atomic_json(target, {'new': 1})
    assert len(failures) == 1 and failures[0][1] in {5, 32, 33}
    assert all(type(code) is int for code in failures[0])
    assert sleeps == [0.1] and json.loads(target.read_text(encoding='utf-8')) == {'new': 1}


@pytest.mark.parametrize('errno, winerror', [(13, 5), (1, 32), (0, -1), (None, None), (True, False), ('13', '5'), (13.0, 5.0)])
def test_outer_diagnostics_store_only_integer_codes_and_no_error_text(isolated, monkeypatch, errno, winerror):
    failure = permission(winerror); failure.errno = errno
    browser(monkeypatch, [failure])
    assert asyncio.run(runner.run(isolated)) == 2
    runtime = state()['runtime']; finished = runtime['runs'][-1]
    for key, value in [('error_errno', errno), ('error_winerror', winerror)]:
        if type(value) is int:
            assert runtime[key] == finished[key] == value
        else:
            assert key not in runtime and key not in finished
    encoded = json.dumps(state())
    assert 'PRIVATE_EXCEPTION_MESSAGE' not in encoded and 'PRIVATE_FILE_PATH' not in encoded
    assert runtime['status'] == 'paused_local_error' and runtime['platform_stop'] is None


def test_new_run_clears_old_codes_but_retains_old_finished_snapshot(isolated, monkeypatch):
    browser(monkeypatch, [permission(32)])
    assert asyncio.run(runner.run(isolated)) == 2
    prior = state()['runtime']['runs'][-1]
    browser(monkeypatch, [ValueError('PRIVATE_EXCEPTION_MESSAGE')])
    assert asyncio.run(runner.run(isolated)) == 2
    runtime = state()['runtime']
    assert runtime['runs'][-2] == prior
    assert prior['error_errno'] == 13 and prior['error_winerror'] == 32
    assert runtime['error_type'] == 'ValueError'
    for key in ('error_errno', 'error_winerror'):
        assert key not in runtime and key not in runtime['runs'][-1]


# The old serialization failure hook is retained above; separately test real write failure.
def test_actual_write_failure_is_not_retried_and_old_target_survives(tmp_path, monkeypatch):
    target = tmp_path / 'state.json'
    target.write_bytes(b'old-state')
    original_open = Path.open
    failure = permission(5)
    calls, sleeps = [], []
    class DeniedWriter:
        def __init__(self, handle): self.handle = handle
        def __enter__(self): return self
        def __exit__(self, *args): self.handle.close()
        def write(self, value): raise failure
    def open_file(path, *args, **kwargs):
        handle = original_open(path, *args, **kwargs)
        return DeniedWriter(handle) if path.name == 'state.json.tmp' else handle
    monkeypatch.setattr(Path, 'open', open_file)
    os_proxy(monkeypatch, replace=lambda *args: calls.append(args))
    monkeypatch.setattr(runner.time, 'sleep', sleeps.append)
    with pytest.raises(PermissionError) as caught:
        runner.atomic_json(target, {'new': 1})
    assert caught.value is failure and not calls and not sleeps
    assert target.read_bytes() == b'old-state'
