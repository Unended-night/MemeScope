"""Freeze existing inputs and prepare literal-context packets; no semantic labelling.

This script does not collect, import or open SQLite. The optional graph capture
only GETs the existing loopback service. Every output is exclusively created.
"""
from __future__ import annotations
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from urllib.request import ProxyHandler, build_opener
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8')


def pattern(aliases):
    # Same literal and Latin-boundary rule as the frozen annual report.
    pieces = []
    for alias in sorted(set(aliases), key=lambda value: (-len(value), value)):
        if not alias:
            continue
        piece = re.escape(alias)
        if re.fullmatch(r'[A-Za-z0-9 +]+', alias):
            piece = r'(?<![A-Za-z0-9])' + piece + r'(?![A-Za-z0-9])'
        pieces.append(piece)
    return re.compile('(?=('+'|'.join(pieces)+'))', re.IGNORECASE) if pieces else None


def context(row, match):
    text = row['text']
    start, end = match.span(1)
    # Show up to 600 Unicode code points, with explicit source offsets.
    lo = max(0, start - 220)
    hi = min(len(text), max(end + 220, lo + 600))
    if hi - lo > 600:
        hi = max(end, lo + 600)
    return {'source_id': row['source_id'], 'url': row['url'],
            'published_at': row['published_at'],
            'published_date_shanghai': row['published_date_shanghai'],
            'published_precision': row['published_precision'],
            'sample_source': row['sample_source'],
            'frozen_body_sha256': digest(text.encode('utf-8')),
            'frozen_body_chars': len(text), 'excerpt_start': lo, 'excerpt_end': hi,
            'excerpt_is_full_frozen_body': lo == 0 and hi == len(text),
            'excerpt': text[lo:hi], 'matched_literal': match.group(1),
            'matched_start': start, 'matched_end': end,
            'selection_is_semantic_judgement': False}


def choose_contexts(matches, limit=6):
    # Deterministic temporal spread, then fill avoiding repeated identical bodies.
    ordered = sorted(matches, key=lambda value: (value[0]['published_date_shanghai'], value[0]['source_id']))
    if not ordered:
        return []
    positions = [round(i*(len(ordered)-1)/max(limit-1, 1)) for i in range(limit)]
    selected, seen = [], set()
    for index in positions + list(range(len(ordered))):
        row, match = ordered[index]
        ident = digest(row['text'].encode('utf-8'))
        if ident in seen:
            continue
        seen.add(ident)
        selected.append(context(row, match))
        if len(selected) == limit:
            break
    return selected


def prepare(output, bundle, capture_graph=False):
    catalog_blob = (ROOT/'data/catalog.json').read_bytes()
    catalog = json.loads(catalog_blob)
    assert len(catalog) == 150 and len({x['id'] for x in catalog}) == 150
    bundle_blob = bundle.read_bytes()
    with zipfile.ZipFile(bundle) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read('weibo-year/manifest.json'))
        report = json.loads(archive.read('weibo-year/annual-report.json'))
        post_blob = archive.read('weibo-year/posts.jsonl')
        # LF physical records only; a Unicode line separator inside text is not a record boundary.
        posts = [json.loads(line) for line in post_blob.split(b'\n') if line.strip()]
    items = {x['id']: x for x in report['items']}
    assert len(posts) == report['summary']['sample_posts'] == 68964
    assert len({p['source_id'] for p in posts}) == len(posts)
    assert set(items) == {x['id'] for x in catalog}
    for item in catalog:
        assert all(item[k] == items[item['id']][k] for k in ('name','original_meaning','current_meaning','provenance'))
    output.mkdir(parents=True, exist_ok=True)
    if (output/'manifest.json').exists():
        raise FileExistsError('A completed input snapshot already exists')
    outputs = {}
    def save(name, blob):
        target = output/name
        with target.open('xb') as handle:
            handle.write(blob)
        outputs[name] = {'sha256': digest(blob), 'bytes': len(blob)}
    save('catalog-frozen.json', catalog_blob)
    for name in ('backend/store.py','frontend/src/Atlas.tsx','scripts/build_catalog.py'):
        save('baseline-'+name.replace('/','-'), (ROOT/name).read_bytes())
    if capture_graph:
        url = 'http://127.0.0.1:8765/api/graph?data_mode=real'
        with build_opener(ProxyHandler({})).open(url, timeout=45) as response:
            assert response.status == 200 and response.geturl() == url
            graph = json.load(response)
        save('legacy-graph.json', encoded(graph))
    packet, totals = [], []
    for item in catalog:
        annual_item = items[item['id']]
        regex = pattern(annual_item['aliases'])
        found = [(row, match) for row in posts if (match := regex.search(row['text'])) is not None]
        assert len(found) == annual_item['matched_posts'], (item['id'], len(found), annual_item['matched_posts'])
        examples = choose_contexts(found)
        packet.append({'definition': item, 'annual_literal_aliases': annual_item['aliases'],
                       'annual_alias_evidence': annual_item.get('alias_evidence', []),
                       'frozen_literal_matched_posts': len(found), 'candidate_contexts': examples,
                       'warning': 'Mechanical literal-context selection, not a semantic label or representative sample. Read full frozen body where needed; the frozen body itself may be a truncated platform extraction.'})
        totals.append({'id': item['id'], 'name': item['name'], 'literal_posts': len(found),
                       'candidate_contexts': len(examples),
                       'complete_frozen_bodies_shown': sum(x['excerpt_is_full_frozen_body'] for x in examples)})
        if len(packet) == 15:
            save(f'packet-{packet[0]["definition"]["id"]}-{packet[-1]["definition"]["id"]}.json', encoded(packet))
            packet = []
        print(item['id'], len(found), len(examples), flush=True)
    assert not packet
    index = ['# 原150条定义研读索引（来源尚待核查）', '此索引不是新语义结论。原表定义、补充别名及成因陈述都可被质疑；不覆盖原资料。']
    for item in catalog:
        index.extend([f'## {item["id"]} {item["name"]}',
                      '本义：'+item['original_meaning'], '网络义：'+item['current_meaning'],
                      '原成因陈述：'+item['mechanism'], '原时间陈述：'+item['period'],
                      '原词形：'+' / '.join(item['aliases']), ''])
    save('definitions-index.md', '\n\n'.join(index).encode('utf-8'))
    save('packet-summary.json', encoded(totals))
    result = {'format': 'semantic-reading-inputs-v1', 'prepared_at': datetime.now().astimezone().isoformat(),
              'reviewer_kind': 'ai_semantic_reading_not_independent_human_expert_review',
              'source_bundle': str(bundle.relative_to(ROOT)), 'source_bundle_sha256': digest(bundle_blob),
              'source_cutoff': manifest['generated_at'], 'catalog_sha256': digest(catalog_blob),
              'post_jsonl_sha256': digest(post_blob), 'posts': len(posts), 'definitions': len(catalog),
              'candidate_contexts': sum(x['candidate_contexts'] for x in totals),
              'empty_context_ids': [x['id'] for x in totals if x['candidate_contexts'] == 0],
              'selection_method': 'Six deterministic quantile positions over (Shanghai date, source ID); skip identical bodies and fill from ascending order. No semantic relevance scoring. Some excerpts shortened with exact offsets.',
              'no_database_access': True, 'no_new_collection': True,
              'loopback_graph_capture': capture_graph, 'output_files': outputs}
    with (output/'manifest.json').open('xb') as handle:
        handle.write(encoded(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--bundle', type=Path, default=ROOT/'artifacts/weibo-year/20261027-164323-weibo-year.zip')
    parser.add_argument('--capture-current-graph', action='store_true')
    args = parser.parse_args()
    print(json.dumps(prepare(args.output.resolve(),args.bundle.resolve(),args.capture_current_graph),ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
