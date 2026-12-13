"""Read the original community layout and edges without executing either HTML or JS."""
import json
from pathlib import Path

from .read_cache import ProjectionCache, source_signature

_ROOT = Path(__file__).resolve().parents[1]
_GRAPH = _ROOT / 'result/知识图谱.html'
_FEATURES = _ROOT / 'meme-knowledge-graph/assets/meme-data.js'
_CACHE = ProjectionCache(maxsize=1)


def _read_graph():
    html = _GRAPH.read_text(encoding='utf-8-sig')
    graph = json.loads(html.split('<script type="application/json" id="dataset">', 1)[1].split('</script>', 1)[0])
    source = _FEATURES.read_text(encoding='utf-8-sig').strip()
    rows = json.loads(source.removeprefix('window.MEME_DATA = ').rstrip(';'))['records']
    # Only matching catalog entries contribute filter metadata, never edges.
    graph['records'] = [dict(id='m' + row['id'][1:], **{key: row[key] for key in (
        'name', 'source', 'mechanisms', 'years', 'time', 'current', 'cause', 'original', 'forms', 'semantic')}) for row in rows]
    return graph


def community_graph():
    paths = (_GRAPH, _FEATURES)
    return _CACHE.get('community', lambda: source_signature(paths, required=paths), _read_graph)
