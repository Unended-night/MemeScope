"""Read-only, hypothesis-directed context retrieval from the frozen corpus.

Output is reading material, not a semantic judgement or a representative sample.
No API, collection, database or model calls are made.
"""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import zipfile

from scripts.prepare_semantic_review import choose_contexts, pattern

ROOT = Path(__file__).resolve().parents[1]


def run(request_path, output, inputs):
    manifest = json.loads((inputs/'manifest.json').read_text(encoding='utf-8'))
    bundle = ROOT/manifest['source_bundle']
    if hashlib.sha256(bundle.read_bytes()).hexdigest() != manifest['source_bundle_sha256']:
        raise ValueError('Frozen corpus hash mismatch')
    with zipfile.ZipFile(bundle) as archive:
        posts = [json.loads(line) for line in archive.read('weibo-year/posts.jsonl').split(b'\n') if line.strip()]
        report = json.loads(archive.read('weibo-year/annual-report.json'))
    items = {r['id']: r for r in report['items']}
    request_blob = request_path.read_bytes()
    requests = json.loads(request_blob)
    results = []
    for request in requests:
        item = items[request['definition_id']]
        regex = pattern(item['aliases'])
        any_literals = request.get('contains_any', [])
        required = [pattern(items[mid]['aliases']) for mid in request.get('also_matches_definition_ids', [])]
        found = []
        literal_hits = Counter()
        for row in posts:
            text = row['text']
            match = regex.search(text)
            if match is None:
                continue
            if any_literals and not any(literal.casefold() in text.casefold() for literal in any_literals):
                continue
            if not all(p.search(text) for p in required):
                continue
            found.append((row, match))
            literal_hits[match.group(1)] += 1
        results.append({'request': request, 'name': item['name'], 'aliases': item['aliases'],
                        'mechanical_candidate_posts': len(found),
                        'first_matched_literal_counts': dict(literal_hits),
                        'candidate_contexts': choose_contexts(found, request.get('max_contexts', 4))})
    result = {'format': 'hypothesis-directed-contexts-v1',
              'prepared_at': datetime.now().astimezone().isoformat(),
              'source_bundle_sha256': manifest['source_bundle_sha256'],
              'request_sha256': hashlib.sha256(request_blob).hexdigest(),
              'warning': 'Contains filters are deliberate hypothesis-oriented retrieval, not evidence of meaning or a representative sample. Interpret every context separately. Counts describe literal filters only.',
              'results': results}
    with output.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print(json.dumps([{'id':r['request']['definition_id'], 'literal_filtered_posts':r['mechanical_candidate_posts'],
                       'returned_contexts':len(r['candidate_contexts'])} for r in results],ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--requests', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, default=ROOT/'artifacts/semantic-review-20261029')
    args = parser.parse_args()
    run(args.requests.resolve(),args.output.resolve(),args.inputs.resolve())
