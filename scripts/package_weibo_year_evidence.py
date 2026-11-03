"""Pack/verify portable saved-receipt proof for an immutable annual corpus.
No collection, database access, credential files, source URL requests, or data repair.
"""
from __future__ import annotations
from datetime import datetime
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit_weibo_year_traceability import observation_time, receipt_rows
from scripts.validate_weibo_year_export import jsonl_records, validate


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def receipt_name(value):
    name = value.replace('\\', '/')
    if not re.fullmatch(r'data/weibo_year/(responses/[a-f0-9]{32}|phrase_probes/[a-f0-9]{32}-response)\.json', name):
        raise ValueError('Not an allowed saved-receipt path')
    return str(PurePosixPath(name))


def safe_receipt(payload):
    top = {'attempt_id', 'task_id', 'keyword', 'url', 'started_at', 'observed_at', 'result'}
    result = {'posts', 'cards', 'no_results', 'next', 'page_count', 'title', 'challenge', 'login', 'result_text', 'http_status', 'final_url', 'final_scope_verified'}
    card = {'id', 'text', 'date_text', 'date_title', 'date_href', 'likes', 'comments', 'shares', 'truncated'}
    if set(payload) - top or set(payload['result']) - result:
        raise ValueError('Receipt has fields outside the safe export schema')
    if {'final_url', 'final_scope_verified'} & payload['result'].keys():
        from scripts.weibo_year_browser import search_scope
        final_url = payload['result'].get('final_url')
        requested_scope = search_scope(payload['url'])
        if (payload['result'].get('final_scope_verified') is not True
                or not isinstance(final_url, str) or requested_scope is None
                or search_scope(final_url) != requested_scope):
            raise ValueError('Final search scope is not safely verified')
    if any(set(raw) - card for raw in payload['result']['posts']):
        raise ValueError('Card has fields outside the safe export schema')


def check_proof(posts, proof, load):
    targets = {p['source_id']: p for p in posts if p['current_campaign']}
    entries = proof['evidence']
    if len(entries) != len(targets) or {e['source_id'] for e in entries} != set(targets):
        raise ValueError('Proof source IDs do not exactly cover the campaign cohort')
    if (proof['snapshot_posts'] != len(posts) or proof['campaign_posts'] != len(targets)
            or proof['other_real_posts_not_audited'] != len(posts) - len(targets)
            or proof['body_status_counts'] != ({'exact_body': len(targets)} if targets else {})
            or proof['traced_source_and_day'] != len(targets) or proof['untraced_source_ids']
            or proof['date_disagreements'] or proof['issues']):
        raise ValueError('Proof summary is incomplete or inconsistent')
    cutoff = datetime.fromisoformat(proof['snapshot_cutoff'])
    if cutoff.tzinfo is None:
        raise ValueError('Proof cutoff needs an offset')
    blobs, rows_by_name, observed_by_name = {}, {}, {}
    for entry in entries:
        name = receipt_name(entry['receipt'])
        if name not in blobs:
            blob = load(name)
            payload = json.loads(blob)
            safe_receipt(payload)
            observed = observation_time(payload)
            if observed > cutoff:
                raise ValueError('Evidence was observed after the frozen snapshot')
            rows, _ = receipt_rows(payload, observed)
            blobs[name], rows_by_name[name] = blob, set(rows)
            observed_by_name[name] = observed.isoformat()
        row = targets[entry['source_id']]
        expected = (row['source_id'], row['published_date_shanghai'], row['text'])
        if (entry['status'] != 'exact_body' or sha(blobs[name]) != entry['receipt_sha256']
                or expected not in rows_by_name[name]
                or entry['published_date_shanghai'] != row['published_date_shanghai']
                or entry['observed_at'] != observed_by_name[name]
                or entry['snapshot_body_characters'] != len(row['text'])
                or entry['receipt_body_characters'] != len(row['text'])
                or entry['snapshot_body_sha256'] != sha(row['text'].encode('utf-8'))
                or entry['receipt_body_sha256'] != entry['snapshot_body_sha256']):
            raise ValueError('Saved receipt does not prove the exact frozen body/date')
    return blobs


def corpus(path):
    validate(path)
    with zipfile.ZipFile(path) as archive:
        posts = jsonl_records(archive.read('weibo-year/posts.jsonl'))
        manifest = json.loads(archive.read('weibo-year/manifest.json'))
    return posts, manifest, sha(path.read_bytes())


def verify(corpus_path, proof_path):
    posts, original, corpus_sha = corpus(corpus_path)
    with zipfile.ZipFile(proof_path) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError('Invalid or duplicate ZIP entries')
        manifest = json.loads(archive.read('evidence/manifest.json'))
        expected = {'evidence/manifest.json'} | {'evidence/' + n for n in manifest['sha256']}
        if set(archive.namelist()) != expected:
            raise ValueError('Unhashed or missing evidence ZIP entries')
        for name, digest in manifest['sha256'].items():
            if sha(archive.read('evidence/' + name)) != digest:
                raise ValueError('Evidence ZIP checksum mismatch')
        proof = json.loads(archive.read('evidence/traceability.json'))
        if (manifest['source_bundle_sha256'] != corpus_sha or proof['source_bundle_sha256'] != corpus_sha
                or proof['snapshot_cutoff'] != original['generated_at']):
            raise ValueError('Evidence belongs to a different corpus snapshot')
        receipts = check_proof(posts, proof, lambda name: archive.read('evidence/' + name))
        if set(manifest['sha256']) != set(receipts) | {'traceability.json', 'README.md'}:
            raise ValueError('Unexpected files in the evidence package')
        if manifest['campaign_posts'] != len(proof['evidence']) or manifest['receipt_files'] != len(receipts):
            raise ValueError('Evidence manifest counts differ')
    return {'proof_bundle': str(proof_path), 'source_bundle_sha256': corpus_sha,
            'campaign_posts_verified': len(proof['evidence']), 'receipt_files_verified': len(receipts),
            'all_bodies_exact': True, 'all_publication_days_match': True,
            'no_network_requests': True, 'source_url_availability_checked': False}


def pack(corpus_path, trace_path):
    posts, original, corpus_sha = corpus(corpus_path)
    trace_blob = trace_path.read_bytes()
    proof = json.loads(trace_blob)
    if proof['source_bundle_sha256'] != corpus_sha or proof['snapshot_cutoff'] != original['generated_at']:
        raise ValueError('Traceability file belongs to a different corpus snapshot')
    def load(name):
        path = (ROOT / name).resolve()
        if not path.is_relative_to((ROOT / 'data/weibo_year').resolve()):
            raise ValueError('Receipt resolves outside campaign data')
        return path.read_bytes()
    files = check_proof(posts, proof, load)
    files['traceability.json'] = trace_blob
    files['README.md'] = ('# 微博年度样本回执证明包\n\n'
        f'对应数据包：{corpus_path.name}\n原包 SHA256：{corpus_sha}\n'
        f'快照时刻：{original["generated_at"]}\n本任务样本：{proof["campaign_posts"]}条。\n\n'
        '逐帖以源ID、上海发表日期、逐字符正文核对所附原始搜索回执；原始回执不改写。'
        '只收录实际被证明索引引用的安全字段回执，不是全部搜索回执，不能据此计算完整检索覆盖。'
        '额外真实来源样本不在本证明范围。没有重新访问源帖，不证明链接当前可打开，也不自动证明梗义。\n\n'
        '在原项目执行：\n```\npython scripts/package_weibo_year_evidence.py verify <原数据ZIP> <本证明ZIP>\n```\n'
        '验证器从两个ZIP重新检查校验和、样本集合、逐字正文、发表日期及观察时刻，不读取原回执目录、数据库或网络。\n').encode('utf-8')
    manifest = {'source_bundle': corpus_path.name, 'source_bundle_sha256': corpus_sha,
                'campaign_posts': proof['campaign_posts'], 'receipt_files': len(files) - 2,
                'sha256': {name: sha(blob) for name, blob in files.items()}}
    output = corpus_path.with_name(corpus_path.stem + '-evidence.zip')
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, blob in files.items():
            archive.writestr('evidence/' + name, blob)
        archive.writestr('evidence/manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    return output


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['pack', 'verify'])
    parser.add_argument('corpus', type=Path)
    parser.add_argument('evidence', type=Path, help='traceability JSON for pack; evidence ZIP for verify')
    args = parser.parse_args()
    path = pack(args.corpus, args.evidence) if args.action == 'pack' else args.evidence
    print(json.dumps(verify(args.corpus, path), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
