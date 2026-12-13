"""Cache only the annotation summary, never individual posts or labels."""
from contextlib import closing
from . import store
from .read_cache import ProjectionCache, database_sources, disk_projection, source_signature

_CACHE = ProjectionCache(maxsize=1)
_FILE = store.ROOT / 'artifacts' / 'read-cache' / 'annotations.json'
_VERSION = 'annotation-counts-v1'


def _signature():
    return source_signature(database_sources(store.DB_PATH), required=(store.DB_PATH,))


def _aggregate():
    # A single pass keeps totals and rankings on the same SQLite snapshot.
    with closing(store.connect()) as db:
        columns = {r['name'] for r in db.execute('pragma table_info(records)')}
        if not {'is_meme', 'is_malicious'} <= columns:
            return {'total': db.execute('select count(*) from records').fetchone()[0],
                    'cells': [0] * 4, 'terms': []}
        groups = db.execute('''
            SELECT trim(query), is_meme, is_malicious, count(*)
            FROM records GROUP BY 1, 2, 3
        ''').fetchall()
    cells = [0] * 4
    total = 0
    terms = {}
    for term, meme, malicious, count in groups:
        total += count
        if meme not in (0, 1) or malicious not in (0, 1):
            continue
        index = 2 * int(meme) + int(malicious)
        cells[index] += count
        if term:
            row = terms.setdefault(term, {'term': term, 'samples': 0, 'cells': [0] * 4})
            row['samples'] += count
            row['cells'][index] += count
    ranked = sorted(terms.values(), key=lambda row: (-row['samples'], row['term']))
    return {'total': total, 'cells': cells, 'terms': ranked[:10]}


def counts():
    return _CACHE.get(_VERSION, _signature, lambda: disk_projection(_FILE, _VERSION, _signature, _aggregate))
