"""Bounded in-process caches of projections, never raw SQLite datasets."""
from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import threading


def source_signature(paths, *, required=()):
    """Cheap source identity including uncheckpointed WAL/rollback journals.

    Empty sidecars contain no committed data. SHM is deliberately excluded:
    readers update it without changing records. Unreadable required sources
    disable caching rather than replacing existing endpoint error handling.
    """
    required = {Path(path).resolve() for path in required}
    signature = []
    try:
        for source in paths:
            path = Path(source).resolve()
            try:
                info = path.stat()
            except FileNotFoundError:
                if path in required:
                    return None
                signature.append((str(path), None))
                continue
            if str(path).endswith(('-wal', '-journal')) and not info.st_size:
                signature.append((str(path), None))
            else:
                signature.append((str(path), info.st_dev, info.st_ino, info.st_size,
                                  info.st_mtime_ns, info.st_ctime_ns))
    except OSError:
        return None
    return tuple(signature)


def database_sources(database):
    return (database, Path(str(database) + '-wal'), Path(str(database) + '-journal'))


def revision(namespace, signature):
    encoded = json.dumps((namespace, signature), ensure_ascii=True, separators=(',', ':')).encode()
    return 'read-v1-' + hashlib.sha256(encoded).hexdigest()


def disk_projection(path, namespace, signature, compute):
    """Reuse a JSON projection across restarts only for the same stable sources."""
    before = signature()
    if before is None:
        return compute()
    key = revision(namespace, before)

    def digest(data):
        return hashlib.sha256(json.dumps([key, data], sort_keys=True).encode()).hexdigest()

    try:
        cached = json.loads(path.read_bytes())
        if cached['digest'] == digest(cached['data']) and before == signature():
            return cached['data']
    except (OSError, ValueError, KeyError, TypeError):
        pass  # Missing or incomplete cache.

    data = compute()
    if before == signature():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            out = NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8', delete=False)
            try:
                with out:
                    json.dump({'digest': digest(data), 'data': data}, out, ensure_ascii=False)
                Path(out.name).replace(path)
            finally:
                Path(out.name).unlink(missing_ok=True)
        except OSError:
            pass  # Read-only installations still have the in-memory projection.
    return data


class ProjectionCache:
    """Coalesce a same-key miss without serializing unrelated computations."""

    def __init__(self, maxsize):
        self.maxsize = maxsize
        self._entries = OrderedDict()
        self._inflight = {}
        self._lock = threading.Lock()

    def peek(self, key, version):
        """Read an already materialized projection for a pinned database snapshot."""
        with self._lock:
            entry = self._entries.get((key, version))
        return deepcopy(entry)

    def get(self, key, signature, compute, *, mark_revision=None):
        while True:
            before = signature()
            if before is None:
                result = compute()
                if mark_revision:
                    mark_revision(result, None)
                return result
            cache_key = (key, before)
            with self._lock:
                if cache_key in self._entries:
                    cached = self._entries[cache_key]
                    self._entries.move_to_end(cache_key)
                    owner = False
                    event = None
                else:
                    cached = None
                    event = self._inflight.get(cache_key)
                    owner = event is None
                    if owner:
                        event = self._inflight[cache_key] = threading.Event()
            if event is None:
                return deepcopy(cached)
            if not owner:
                event.wait()
                continue  # Recheck sources; failures and unstable reads are not retained.
            try:
                result = compute()
                stable = before == signature()
                if mark_revision:
                    mark_revision(result, before if stable else None)
                if stable:
                    private = deepcopy(result)
                    with self._lock:
                        self._entries[cache_key] = private
                        self._entries.move_to_end(cache_key)
                        while len(self._entries) > self.maxsize:
                            self._entries.popitem(last=False)
                return result
            finally:
                with self._lock:
                    self._inflight.pop(cache_key, None)
                    event.set()
