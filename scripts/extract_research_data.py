"""Offline conversion of member submissions. No HTML or JavaScript is executed."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_ARCHIVE = _ROOT / 'research_originals'
_ZUO = _ARCHIVE / 'zuoyihan'
_GRAPH = _ZUO / 'result/知识图谱.html'
_FEATURES = _ARCHIVE / 'liyingbao/meme-knowledge-graph/assets/meme-data.js'
_ANALYSIS = _ZUO / 'lifecycle_analysis'
_NETWORK = _ANALYSIS / 'cooccurrence_analysis'
_PATHS = {
    'monthly': _NETWORK / '月度网络统计.csv',
    'nodes': _NETWORK / '节点中心性.csv',
    'edges': _NETWORK / '所有共现边.csv',
    'trends': _NETWORK / '关键边时间演化.csv',
    'models': _ANALYSIS / 'cause_showcase/消融结果.csv',
    'curves': _ZUO / 'result/烂梗分析逐梗明细.csv',
}


def _graph():
    html = _GRAPH.read_text(encoding='utf-8-sig')
    marker = '<script type="application/json" id="dataset">'
    if html.count(marker) != 1:
        raise ValueError('Expected one community dataset')
    graph = json.loads(html.split(marker)[1].split('</script>', 1)[0])
    source = _FEATURES.read_text(encoding='utf-8-sig').strip()
    rows = json.loads(source.removeprefix('window.MEME_DATA = ').rstrip(';'))['records']
    fields = ('name', 'source', 'mechanisms', 'years', 'time', 'current', 'cause', 'original', 'forms', 'semantic')
    features = [dict(id='m' + row['id'][1:], **{k: row[k] for k in fields}) for row in rows]
    catalog = {r['id']: r['name'] for r in json.loads((_ROOT / 'data/catalog.json').read_bytes())}
    ids = {n['id'] for n in graph['nodes']}
    if (len(features) != len(catalog) or {r['id']: r['name'] for r in features} != catalog
            or (len(ids), len(graph['edges']), len(graph['panels'])) != (183, 471, 11)
            or any(a not in ids or b not in ids for a, b, *_ in graph['edges'])):
        raise ValueError('Graph and catalog do not match the frozen release')
    return graph, features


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
    if (months != [f'2025-{m}' for m in (11, 12)] + [f'2026-{m:02}' for m in range(1, 10)]
            or sum(r['posts'] for r in monthly) != 66730 or len({n['id'] for n in nodes}) != 35
            or len(edges) != 415 or sum('trend' in e for e in edges) != 21
            or any(sum(e['trend']) != e['weight'] for e in edges if 'trend' in e)
            or len(curves) != 5 or len(models) != 4):
        raise ValueError('Incomplete research snapshot')
    return {'monthly': monthly, 'nodes': nodes, 'edges': edges, 'models': models, 'curves': curves}


def build():
    graph, features = _graph()
    report = _read()
    assets = {
        'community-graph.json': graph,
        'meme-features.json': features,
        'cooccurrence.json': {'nodes': report['nodes'], 'edges': report['edges']},
        'monthly-network.json': report['monthly'],
        'representative-curves.json': report['curves'],
        'classification.json': report['models'],
    }
    encoded = {name: (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode()
               for name, data in assets.items()}
    manifest = {'schema': 1, 'sha256': {name: hashlib.sha256(data).hexdigest() for name, data in encoded.items()}}
    encoded['manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    return encoded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify the checked-in snapshot without writing')
    args = parser.parse_args()
    assets = build()
    output = _ROOT / 'data/research'
    if not args.check:
        output.mkdir(exist_ok=True)
    for name, content in assets.items():
        path = output / name
        if args.check:
            if not path.exists() or path.read_bytes() != content:
                raise SystemExit(f'Snapshot out of date: {name}')
        else:
            path.write_bytes(content)
    print('Verified' if args.check else 'Generated', len(assets) - 1, 'research datasets and manifest')


if __name__ == '__main__':
    main()
