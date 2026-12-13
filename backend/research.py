"""Read the published research snapshot, independent of the offline source archive."""
import hashlib
import json
from pathlib import Path

from .read_cache import ProjectionCache, source_signature

DATA = Path(__file__).resolve().parents[1] / 'data/research'
MANIFEST = DATA / 'manifest.json'
_PATHS = {
    'network': DATA / 'cooccurrence.json',
    'monthly': DATA / 'monthly-network.json',
    'models': DATA / 'classification.json',
    'curves': DATA / 'representative-curves.json',
}
_CACHE = ProjectionCache(maxsize=1)


def read_assets(paths):
    manifest = json.loads(MANIFEST.read_bytes())
    if not isinstance(manifest, dict) or manifest.get('schema') != 1 or not isinstance(manifest.get('sha256'), dict):
        raise ValueError('Invalid research manifest')
    data = {}
    for key, path in paths.items():
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['sha256'].get(path.name):
            raise ValueError(f'Incomplete research snapshot: {path.name}')
        data[key] = json.loads(raw)
    return data


def _read():
    data = read_assets(_PATHS)
    network = data.pop('network')
    return {**data, **network}


def report():
    paths = (MANIFEST, *_PATHS.values())
    return _CACHE.get('research', lambda: source_signature(paths, required=paths), _read)
