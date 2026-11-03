"""Trace a frozen campaign corpus to saved search bodies, without new requests.
This verifies saved receipt provenance, NOT present-day source URL availability.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_weibo_year as year
from scripts.validate_weibo_year_export import jsonl_records, validate


RANK = {'exact_body': 0, 'stored_extends_receipt': 1,
        'receipt_extends_stored': 2, 'different_body': 3}


def observation_time(payload):
    value = datetime.fromisoformat(payload['observed_at'])
    if value.tzinfo is None:
        raise ValueError('Observation time requires an offset')
    return value.astimezone(year.TZ)


def receipt_rows(payload, observed):
    url = urlsplit(payload['url'])
    query = parse_qs(url.query)
    if (url.scheme != 'https' or url.hostname != 's.weibo.com' or url.path != '/weibo'
            or url.username or url.password or url.port not in (None, 443) or url.fragment
            or len(query.get('q', [])) != 1 or len(query.get('timescope', [])) != 1
            or not query['timescope'][0].startswith('custom:')):
        raise ValueError('Receipt request is not a dated Weibo search')
    result = payload['result']
    if result.get('http_status') != 200 or result.get('challenge') or result.get('login'):
        raise ValueError('Receipt response is not verified')
    if not isinstance(result['posts'], list):
        raise ValueError('Receipt cards must be a list')
    if result.get('no_results'):
        return [], len(result['posts'])
    # Stage a complete receipt; a malformed late card must not leave accepted evidence.
    rows = []
    for raw in result['posts']:
        source_id, text = str(raw['id']), raw['text']
        if not source_id.isascii() or not source_id.isdigit() or not isinstance(text, str):
            raise ValueError('Invalid source ID or body')
        info = year.publication(raw.get('date_title'), observed) or year.publication(raw.get('date_text'), observed)
        rows.append((source_id, info['published_date_shanghai'] if info else None, text))
    return rows, 0


def trace(posts, receipts, cutoff):
    if cutoff.tzinfo is None:
        raise ValueError('Snapshot cutoff requires an offset')
    if len({post['source_id'] for post in posts}) != len(posts):
        raise ValueError('Snapshot source IDs are not unique')
    targets = {post['source_id']: post for post in posts if post['current_campaign']}
    evidence, date_disagreements, issues = {}, [], []
    counters = Counter()
    for name, blob in receipts:
        try:
            payload = json.loads(blob)
            observed = observation_time(payload)
            if observed > cutoff:
                counters['receipts_after_snapshot_skipped'] += 1
                continue
            rows, ignored = receipt_rows(payload, observed)
            counters['eligible_receipts'] += 1
            counters['ignored_recommendation_cards'] += ignored
            digest = hashlib.sha256(blob).hexdigest()
            for source_id, day, text in rows:
                if source_id not in targets:
                    continue
                stored = targets[source_id]
                if day != stored['published_date_shanghai']:
                    date_disagreements.append({'source_id': source_id, 'receipt': name,
                                               'observed_date': day, 'snapshot_date': stored['published_date_shanghai']})
                    continue
                saved_text = stored['text']
                status = ('exact_body' if text == saved_text else
                          'stored_extends_receipt' if text and saved_text.startswith(text) else
                          'receipt_extends_stored' if saved_text and text.startswith(saved_text) else
                          'different_body')
                previous = evidence.get(source_id)
                if previous is None or RANK[status] < RANK[previous['status']]:
                    evidence[source_id] = {'source_id': source_id, 'published_date_shanghai': day,
                        'status': status, 'receipt': name, 'receipt_sha256': digest,
                        'observed_at': observed.isoformat(),
                        'snapshot_body_sha256': hashlib.sha256(saved_text.encode('utf-8')).hexdigest(),
                        'receipt_body_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
                        'snapshot_body_characters': len(saved_text), 'receipt_body_characters': len(text)}
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            issues.append({'receipt': name, 'reason': str(error)})
    statuses = Counter(item['status'] for item in evidence.values())
    missing = sorted(set(targets) - set(evidence))
    return {'snapshot_cutoff': cutoff.isoformat(), 'snapshot_posts': len(posts),
            'campaign_posts': len(targets), 'other_real_posts_not_audited': len(posts) - len(targets),
            **dict(counters), 'traced_source_and_day': len(evidence), 'body_status_counts': dict(statuses),
            'untraced_source_ids': missing, 'date_disagreements': date_disagreements,
            'issues': issues, 'evidence': [evidence[key] for key in sorted(evidence)],
            'methodology': '仅追溯本任务样本到下载快照时刻前记录的已保存搜索回执，按源ID和上海发表日期核对，正文逐字符比较、不做清洗。前缀关系不证明多出的正文来自该回执；正文差异保留待核查。其他来源样本不在本轮审计范围；记录观察时刻不是独立公证时间。该审计不证明请求日期片完整、不核验梗义，也没有重新访问源帖链接。'}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    validated = validate(args.bundle)
    with zipfile.ZipFile(args.bundle) as archive:
        manifest = json.loads(archive.read('weibo-year/manifest.json'))
        posts = jsonl_records(archive.read('weibo-year/posts.jsonl'))
    paths = sorted((year.FOLDER / 'responses').glob('*.json'))
    paths += sorted((year.FOLDER / 'phrase_probes').glob('*-response.json'))
    report = trace(posts, ((str(path.relative_to(ROOT)), path.read_bytes()) for path in paths),
                   datetime.fromisoformat(manifest['generated_at']))
    report['source_bundle'] = str(args.bundle)
    report['source_bundle_sha256'] = hashlib.sha256(args.bundle.read_bytes()).hexdigest()
    report['bundle_validation'] = validated
    output = ROOT / 'artifacts' / f'{args.bundle.stem}-traceability.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'evidence'}, ensure_ascii=False, indent=2))
    print(str(output))


if __name__ == '__main__':
    main()
