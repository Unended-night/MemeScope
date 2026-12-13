"""Community layout and catalog links from the published JSON snapshot."""
from . import research
from .read_cache import ProjectionCache, source_signature

_GRAPH = research.DATA / 'community-graph.json'
_FEATURES = research.DATA / 'meme-features.json'
_CACHE = ProjectionCache(maxsize=2)


def _signature():
    paths = (research.MANIFEST, _GRAPH, _FEATURES)
    return source_signature(paths, required=paths)


def _read_graph():
    data = research.read_assets({'graph': _GRAPH, 'records': _FEATURES})
    return {**data['graph'], 'records': data['records']}


def community_graph():
    return _CACHE.get('community', _signature, _read_graph)


def _links():
    links = {}
    for node in community_graph()['nodes']:
        if not node['external']:
            links[node['id']] = node['id']
            for entry in node.get('grouped', []):
                links[entry['id']] = node['id']
    return links


def catalog_links():
    # Keep only the small ID map on the dictionary hot path.
    try:
        return _CACHE.get('links', _signature, _links)
    except (OSError, ValueError, KeyError):
        return {}  # Graph availability must not block ordinary dictionary reads.
