"""Offline atomic-replace tests: TEMP files only, no collector, browser or DB."""
from __future__ import annotations

import errno
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from scripts import run_weibo_year as year


DELAYS = (0.05, 0.1, 0.2, 0.4, 0.8)


def windows_error(code):
    # Assign explicitly so the Windows error gate is testable on any host OS.
    error = PermissionError(errno.EACCES, 'synthetic replace failure')
    error.winerror = code
    return error


@pytest.fixture
def checkpoint_file(tmp_path, monkeypatch):
    target = tmp_path / 'state.json'
    temp = target.with_suffix('.json.tmp')
    original = b'{ "durable": "original", "request_count": 7 }\n'
    target.write_bytes(original)
    value = {'durable': 'new 人机', 'request_count': 8, 'rows': [1, 2, 3]}
    text = json.dumps(value, ensure_ascii=False, indent=2)
    expected = text.replace('\n', os.linesep).encode('utf-8')
    real_replace, real_write = os.replace, Path.write_text
    writes = []

    def write_once(path, *args, **kwargs):
        writes.append((path, args, kwargs))
        return real_write(path, *args, **kwargs)

    def forbidden(*_args, **_kwargs):
        pytest.fail('atomic_json must not call collector, browser, checkpoint or DB')

    # Block high-level operations rather than calling any initialization routine.
    for module, names in (
        (year, ('main', 'collect', 'checkpoint', 'initial_state', 'import_records',
                'fetch_page', 'owned_browser', 'async_playwright')),
        (year.store, ('init_db', 'connect', 'load_catalog')),
    ):
        for name in names:
            monkeypatch.setattr(module, name, forbidden)

    replace = Mock(wraps=real_replace)
    sleep = Mock()
    dumps = Mock(wraps=json.dumps)
    # Patch module bindings, not process-wide os.name/time.sleep/json.dumps.
    # Changing the global os.name would break pathlib/pytest on another host OS.
    monkeypatch.setattr(year, 'os', SimpleNamespace(name='nt', replace=replace))
    monkeypatch.setattr(year, 'time', SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(year, 'json', SimpleNamespace(dumps=dumps))
    monkeypatch.setattr(Path, 'write_text', write_once)
    return SimpleNamespace(target=target, temp=temp, original=original,
                           value=value, expected=expected, text=text, writes=writes,
                           replace=replace, real_replace=real_replace,
                           sleep=sleep, dumps=dumps)


def assert_prepared_once(case, source, destination):
    assert source == case.temp and destination == case.target
    assert source.parent == destination.parent
    assert source.read_bytes() == case.expected
    assert destination.read_bytes() == case.original
    assert case.writes == [(case.temp, (case.text,), {'encoding': 'utf-8'})]
    assert case.dumps.call_count == 1


def assert_failed_intact(case, attempts, delays):
    assert case.target.read_bytes() == case.original
    assert case.temp.read_bytes() == case.expected
    assert case.replace.call_args_list == [call(case.temp, case.target)] * attempts
    assert case.sleep.call_args_list == [call(delay) for delay in delays]
    assert case.writes == [(case.temp, (case.text,), {'encoding': 'utf-8'})]
    assert case.dumps.call_count == 1


def test_first_replace_succeeds_without_sleep(checkpoint_file):
    case = checkpoint_file

    def replace(source, destination):
        assert_prepared_once(case, source, destination)
        return case.real_replace(source, destination)

    case.replace.side_effect = replace
    assert year.atomic_json(case.target, case.value) is None
    assert case.target.read_bytes() == case.expected
    assert not case.temp.exists()
    case.replace.assert_called_once_with(case.temp, case.target)
    case.sleep.assert_not_called()
    case.dumps.assert_called_once_with(case.value, ensure_ascii=False, indent=2)


@pytest.mark.parametrize('winerror', [5, 32, 33])
@pytest.mark.parametrize('failures', [1, 5])
def test_transient_windows_failure_reuses_completed_temp(
        checkpoint_file, winerror, failures):
    case = checkpoint_file
    attempts = []

    def replace(source, destination):
        assert_prepared_once(case, source, destination)
        attempts.append((source, destination))
        if len(attempts) <= failures:
            # Reserializing/re-writing during retry would now change the bytes.
            case.value['durable'] = 'mutated after the first write'
            raise windows_error(winerror)
        return case.real_replace(source, destination)

    case.replace.side_effect = replace
    year.atomic_json(case.target, case.value)
    assert len(attempts) == failures + 1
    assert all(source is attempts[0][0] for source, _ in attempts)
    assert case.sleep.call_args_list == [call(delay) for delay in DELAYS[:failures]]
    assert case.target.read_bytes() == case.expected
    assert not case.temp.exists()
    assert len(case.writes) == case.dumps.call_count == 1


@pytest.mark.parametrize('winerror', [5, 32, 33])
def test_persistent_windows_failure_is_bounded_and_preserves_both_files(
        checkpoint_file, winerror):
    case = checkpoint_file
    failures = []

    def replace(source, destination):
        assert_prepared_once(case, source, destination)
        failure = windows_error(winerror)
        failures.append(failure)
        raise failure

    case.replace.side_effect = replace
    with pytest.raises(PermissionError) as caught:
        year.atomic_json(case.target, case.value)
    assert len(failures) == 6
    assert caught.value is failures[-1]
    assert_failed_intact(case, 6, DELAYS)
    assert sum(args.args[0] for args in case.sleep.call_args_list) == pytest.approx(1.55)


@pytest.mark.parametrize('platform,error_factory', [
    ('nt', lambda: PermissionError(errno.EACCES, 'no Windows error code')),
    ('nt', lambda: windows_error(2)),
    ('nt', lambda: windows_error(17)),
    ('nt', lambda: windows_error(19)),
    ('nt', lambda: windows_error(112)),
    ('nt', lambda: OSError(errno.ENOSPC, 'disk full')),
    ('nt', lambda: FileNotFoundError(errno.ENOENT, 'missing temp')),
    ('nt', lambda: OSError(errno.EXDEV, 'cross-device replace')),
    ('nt', lambda: RuntimeError('not an OS error')),
    ('nt', lambda: KeyboardInterrupt()),
    ('posix', lambda: PermissionError(errno.EACCES, 'POSIX permission denied')),
    ('posix', lambda: windows_error(5)),
    ('posix', lambda: windows_error(32)),
    ('posix', lambda: windows_error(33)),
])
def test_nonretryable_errors_propagate_immediately(
        checkpoint_file, platform, error_factory):
    case = checkpoint_file
    year.os.name = platform
    failure = error_factory()
    case.replace.side_effect = failure
    with pytest.raises(type(failure)) as caught:
        year.atomic_json(case.target, case.value)
    assert caught.value is failure
    assert_failed_intact(case, 1, ())


def test_nonretryable_error_after_transient_failure_stops_immediately(checkpoint_file):
    case = checkpoint_file
    failure = OSError(errno.ENOSPC, 'not transient')
    case.replace.side_effect = [windows_error(5), failure]
    with pytest.raises(OSError) as caught:
        year.atomic_json(case.target, case.value)
    assert caught.value is failure
    assert_failed_intact(case, 2, DELAYS[:1])


def test_temp_write_permission_error_is_not_retried(checkpoint_file, monkeypatch):
    case = checkpoint_file
    failure = windows_error(5)
    write = Mock(side_effect=failure)
    monkeypatch.setattr(Path, 'write_text', write)
    with pytest.raises(PermissionError) as caught:
        year.atomic_json(case.target, case.value)
    assert caught.value is failure
    write.assert_called_once_with(case.text, encoding='utf-8')
    case.replace.assert_not_called()
    case.sleep.assert_not_called()
    assert case.dumps.call_count == 1
    assert case.target.read_bytes() == case.original
    assert not case.temp.exists()


def test_serialization_error_does_not_touch_either_file(checkpoint_file):
    case = checkpoint_file
    prior_temp = b'previous completed temp'
    case.temp.write_bytes(prior_temp)
    with pytest.raises(TypeError):
        year.atomic_json(case.target, {'unserializable': object()})
    assert case.target.read_bytes() == case.original
    assert case.temp.read_bytes() == prior_temp
    assert not case.writes
    case.replace.assert_not_called()
    case.sleep.assert_not_called()
    assert case.dumps.call_count == 1


def test_interrupted_retry_preserves_original_and_completed_temp(checkpoint_file):
    case = checkpoint_file
    interruption = KeyboardInterrupt()
    case.replace.side_effect = windows_error(32)
    case.sleep.side_effect = interruption
    with pytest.raises(KeyboardInterrupt) as caught:
        year.atomic_json(case.target, case.value)
    assert caught.value is interruption
    assert_failed_intact(case, 1, DELAYS[:1])
