"""Collector compact JSON checkpoint encoding and durability; temporary files only."""
import io
import json
from pathlib import Path

import pytest
from scripts import run_tieba_campaign as runner


@pytest.mark.parametrize('payload', [None, {}, {'中文': '人机😀\n\r', 'values': [True, False, None, 1, -2, 1.25]},
                                     {'nested': [{'id': 'm001', 'text': 'A' * 100000}] * 4}])
def test_atomic_json_matches_previous_compact_utf8_bytes(tmp_path, payload):
    expected = io.StringIO()
    json.dump(payload, expected, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    path = tmp_path / 'state.json'
    runner.atomic_json(path, payload)
    assert path.read_bytes() == expected.getvalue().encode('utf-8')


def test_checkpoint_uses_one_write_and_keeps_flush_fsync_replace_order(tmp_path, monkeypatch):
    path = tmp_path / 'state.json'
    payload = {'rows': [{'id': i, 'text': '人机'} for i in range(100)]}
    events = []
    real_open = Path.open
    real_fsync = runner.os.fsync
    real_replace = runner.os.replace
    class ObservedHandle:
        def __init__(self, handle):
            self.handle = handle
        def __enter__(self):
            self.handle.__enter__()
            return self
        def __exit__(self, *args):
            result = self.handle.__exit__(*args)
            events.append('close')
            return result
        def write(self, value):
            events.append('write')
            return self.handle.write(value)
        def flush(self):
            events.append('flush')
            return self.handle.flush()
        def fileno(self):
            return self.handle.fileno()
    def observed_open(target, *args, **kwargs):
        handle = real_open(target, *args, **kwargs)
        return ObservedHandle(handle) if target.name == 'state.json.tmp' else handle
    def fsync(fd):
        events.append('fsync')
        return real_fsync(fd)
    def replace(source, target):
        events.append('replace')
        assert Path(source) == path.with_name('state.json.tmp').resolve()
        assert Path(target) == path.resolve()
        return real_replace(source, target)
    monkeypatch.setattr(Path, 'open', observed_open)
    monkeypatch.setattr(runner.os, 'fsync', fsync)
    monkeypatch.setattr(runner.os, 'replace', replace)
    runner.atomic_json(path, payload)
    assert events == ['write', 'flush', 'fsync', 'close', 'replace']
    assert json.loads(path.read_bytes()) == payload


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), float('-inf')])
def test_invalid_json_never_replaces_existing_checkpoint(tmp_path, bad):
    path = tmp_path / 'state.json'
    path.write_bytes(b'{"old":"preserved"}')
    with pytest.raises(ValueError):
        runner.atomic_json(path, {'bad': bad})
    assert path.read_bytes() == b'{"old":"preserved"}'


def test_fsync_failure_never_replaces_existing_checkpoint(tmp_path, monkeypatch):
    path = tmp_path / 'state.json'
    path.write_bytes(b'{"old":"preserved"}')
    def fail(_):
        raise OSError('synthetic durability failure')
    monkeypatch.setattr(runner.os, 'fsync', fail)
    with pytest.raises(OSError, match='synthetic durability failure'):
        runner.atomic_json(path, {'new': 'not acknowledged'})
    assert path.read_bytes() == b'{"old":"preserved"}'
