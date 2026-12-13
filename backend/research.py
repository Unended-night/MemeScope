"""Read frozen research tables separately from the community map and live corpus."""
import csv
from collections import defaultdict

from . import store
from .read_cache import ProjectionCache, source_signature

_ANALYSIS = store.ROOT / 'lifecycle_analysis'
_NETWORK = _ANALYSIS / 'cooccurrence_analysis'
_PATHS = {
    'monthly': _NETWORK / '月度网络统计.csv',
    'nodes': _NETWORK / '节点中心性.csv',
    'edges': _NETWORK / '所有共现边.csv',
    'trends': _NETWORK / '关键边时间演化.csv',
    'models': _ANALYSIS / 'cause_showcase/消融结果.csv',
    'curves': store.ROOT / 'result/烂梗分析逐梗明细.csv',
}
_CACHE = ProjectionCache(maxsize=1)


def _rows(key):
    with _PATHS[key].open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source):
            if None in row or None in row.values():
                raise ValueError('Incomplete research row')
            yield row


def _network(months):
    # The published centrality table already orders the core nodes. Keep homonyms
    # separate by ID, excluding edges between duplicate entries themselves.
    nodes = [{'id': r['meme_id'], 'name': r['词条'], 'posts': int(r['支持帖子数']),
              'group': int(r['社区'])} for r in list(_rows('nodes'))[:35]]
    ids = {n['id'] for n in nodes}
    trends = defaultdict(dict)
    for row in _rows('trends'):
        trends[row['meme_a'], row['meme_b']][row['月份']] = int(row['共现次数'])
    edges = []
    for row in _rows('edges'):
        a, b = row['meme_a'], row['meme_b']
        weight = int(float(row['共现次数']))
        if a not in ids or b not in ids or weight < 10 or row['同名资料重复对'].lower() == 'true':
            continue
        edge = {'source': a, 'target': b, 'weight': weight}
        if (a, b) in trends:
            edge['trend'] = [trends[a, b][month] for month in months]
        edges.append(edge)
    return nodes, edges


def _read():
    monthly = [{'month': r['月份'], 'posts': int(r['主帖数']), 'nodes': int(r['节点数']),
                'edges': int(r['边数_阈值10']), 'low_support': r['低支持月份'].lower() == 'true',
                'jaccard': float(r['相邻月强边Jaccard_5']) if r['相邻月强边Jaccard_5'] else None,
                'normalized': int(r['标准化强边数'])} for r in _rows('monthly')]
    months = [r['month'] for r in monthly]
    nodes, edges = _network(months)
    curves = [{'id': r['meme_id'], 'name': r['名称'], 'values': [float(r[m + '每千帖']) for m in months]}
              for r in _rows('curves') if r['meme_id'] in {'m042', 'm065', 'm116', 'm132', 'm133'}]
    models = [{'name': r['特征组'], 'auc': float(r['均值']), 'low': float(r['重复P10']),
               'high': float(r['重复P90'])} for r in _rows('models')]
    # The UI labels refer to these frozen samples. Do not silently mix releases.
    if (len(set(months)) != 11 or sum(r['posts'] for r in monthly) != 66730
            or len(nodes) != 35 or not edges or len(curves) != 5 or len(models) != 4):
        raise ValueError('Incomplete research snapshot')
    return {'monthly': monthly, 'nodes': nodes, 'edges': edges, 'models': models, 'curves': curves}


def report():
    paths = tuple(_PATHS.values())
    return _CACHE.get('research', lambda: source_signature(paths, required=paths), _read)
