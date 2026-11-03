"""Read-only local audit of one real Weibo pilot. No social-platform calls."""
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765'


def main(jid):
    assert re.fullmatch(r'[a-f0-9]{32}', jid)
    with httpx.Client(base_url=URL, timeout=10) as client:
        job_response = client.get('/api/crawler/jobs/' + jid)
        job_response.raise_for_status()
        job = job_response.json()
        status_response = client.get('/api/status')
        status_response.raise_for_status()
        status = status_response.json()
        plan_response = client.get('/api/crawler/plan?limit=30&platform=wb')
        plan_response.raise_for_status()
        plan = plan_response.json()
    assert job['status'] == 'completed' and job['purpose'] == 'crawl'
    assert job['platform'] == 'wb' and job['max_notes'] == 1
    assert job['guard']['search_pages'] == 1
    assert job['guard']['posts'] == 1 and 0 <= job['guard']['comments'] <= 3
    db = ROOT / 'data' / 'memescope.sqlite3'
    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as con:
        con.row_factory = sqlite3.Row
        columns = {r['name'] for r in con.execute('PRAGMA table_info(records)')}
        assert not columns & {'username', 'user_id', 'avatar', 'cookie', 'token', 'api_key'}
        rows = [dict(r) for r in con.execute('SELECT * FROM records WHERE data_mode=? AND platform=? AND batch=? ORDER BY kind DESC,source_id', ('real', 'wb', jid))]
        matched = con.execute('SELECT COUNT(DISTINCT h.record_id) FROM hits h JOIN records r ON r.id=h.record_id WHERE r.batch=? AND r.data_mode=?', (jid, 'real')).fetchone()[0]
    posts = [r for r in rows if r['kind'] == 'post']
    comments = [r for r in rows if r['kind'] == 'comment']
    assert len(posts) == 1 and len(comments) == job['guard']['comments']
    assert len(rows) == len({r['id'] for r in rows})
    assert all(r['query'] == job['keywords'] and r['batch'] == jid for r in rows)
    assert posts[0]['url'].startswith('https://m.weibo.cn/detail/')
    assert all(r['post_id'] == posts[0]['source_id'] and r['parent_id'] != r['source_id'] for r in comments)
    assert all(not r['parent_id'] for r in comments)  # This pilot retained first-level roots only.
    safe_rows = []
    for record in rows:
        metadata = json.loads(record['metadata'])
        assert set(metadata) <= {'time_original', 'time_missing', 'metrics_missing', 'sample_source', 'content_type'}
        assert bool(metadata['time_missing']) == (record['published_at'] is None)
        if record['published_at']:
            datetime.fromisoformat(record['published_at'])
        safe_rows.append({k: record[k] for k in ['kind', 'source_id', 'post_id', 'parent_id', 'published_at', 'collected_at', 'likes', 'comments', 'shares', 'views', 'url', 'query']})
        safe_rows[-1].update(text_character_count=len(record['text']), metrics_missing=metadata['metrics_missing'])
        if record['kind'] == 'comment':
            safe_rows[-1]['parent_post_url'] = posts[0]['url']  # Actual stored post URL, not a comment permalink.
    report = {
        'verified_at': datetime.now(timezone.utc).isoformat(), 'job_id': jid,
        'platform': 'wb', 'keyword': job['keywords'], 'job_status': job['status'],
        'guard': job['guard'], 'import_result': job['import_result'],
        'actual_global_real_posts': status['real_posts'], 'actual_global_real_comments': status['real_comments'],
        'actual_batch_posts': len(posts), 'actual_batch_comments': len(comments), 'matched_records': matched,
        'source_post_url': posts[0]['url'], 'post_excerpt': posts[0]['text'].split('#')[0].strip(),
        'source_count': plan['source_count'], 'unique_plan_keywords': plan['unique_keywords'],
        'covered_plan_keywords': sum(item['status'] == 'covered' for item in plan['items']),
        'records': safe_rows,
        'checks': {'no_duplicate_records': True, 'correct_task_query_and_batch': True,
                   'correct_post_links_and_no_self_parent': True, 'missing_metrics_explicit': True,
                   'time_missing_flags_consistent': True, 'no_dedicated_user_or_credential_columns': True},
        'limitations': ['One keyword-search response, not representative or latest-only sampling.',
                        'Wordform hits are not confirmed meme senses or harmful usages; no real LLM evaluation.',
                        'Missing views stay marked missing, not measured zero.',
                        'Comment URL field is absent in upstream export; parent_post_url refers to its stored source post.',
                        'Only dedicated creator/login fields are excluded; original text may still contain names or mentions.',
                        'Small scale and configured spacing do not guarantee account safety.'],
    }
    target = ROOT / 'artifacts' / ('wb-pilot-' + jid + '.json')
    if target.exists():
        json.loads(target.read_text(encoding='utf-8'))
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['job_id','job_status','actual_batch_posts','actual_batch_comments','matched_records','source_post_url','post_excerpt','covered_plan_keywords','checks']}, ensure_ascii=True))
    print(str(target))


if __name__ == '__main__':
    main(sys.argv[1])
