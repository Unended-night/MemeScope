"""Bounded in-process caches of projections, never raw SQLite datasets."""
from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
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


class ProjectionCache:
    """Coalesce a same-key miss without serializing unrelated computations."""

    def __init__(self, maxsize):
        self.maxsize = maxsize
        self._entries = OrderedDict()
        self._inflight = {}
        self._lock = threading.Lock()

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
