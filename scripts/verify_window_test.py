"""Read-only local audit after bounded live test; writes only sanitized reports.
No platform, profile, credentials, login or collection access.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import crawler, store, window_sampling as windows


def main():
    run = json.loads((ROOT / 'artifacts' / 'wb-window-first30-test.json').read_text(encoding='utf-8'))
    state = windows.load(run['campaign']['id'])
    report = windows.report(state)
    lower, upper = windows.bounds(report['start_date'], report['end_date'])
    assert report['source_count'] == 30
    assert sorted(row for q in report['queries'] for row in q['source_rows']) == list(range(3, 33))
    assert report['window_complete'] is False and report['statistics']['global_frequency'] is None
    observed = set().union(*(set(q['observations']) for q in state['queries']))
    candidates = set().union(*(set(q['seen_ids']) for q in state['queries']))
    candidate_query_total = sum(len(q['seen_ids']) for q in state['queries'])
    outside_candidate_examples = [{'keyword': q['keyword'], 'source_id': ident, 'url': 'https://m.weibo.cn/detail/'+ident,
                                   'date_status': 'outside_window; exact timestamp not persisted; source page not visited'}
                                  for q in state['queries'][:2] if q['unknown_dates'] == 0 and not q['observations']
                                  for ident in q['seen_ids'][:2]]
    with store.connect() as db:
        records = [dict(r) for r in db.execute("SELECT * FROM records WHERE data_mode='real' AND platform='wb' AND kind='post'")]
        mode_counts = [dict(r) for r in db.execute('SELECT data_mode,kind,COUNT(*) AS count FROM records GROUP BY data_mode,kind')]
        old = dict(db.execute("SELECT * FROM records WHERE source_id='5234586180912769' AND platform='wb' AND kind='post' AND data_mode='real'").fetchone())
        comments = [dict(r) for r in db.execute("SELECT * FROM records WHERE data_mode='real' AND platform='wb' AND kind='comment'")]
    included = []
    for record in records:
        if record['source_id'] not in observed or not record['published_at']:
            continue
        stamp = datetime.fromisoformat(record['published_at']).astimezone(timezone.utc)
        if lower <= stamp < upper:
            assert record['url'] == 'https://m.weibo.cn/detail/' + record['source_id']
            metadata = json.loads(record['metadata'])
            assert not ({'user_id', 'nickname', 'screen_name', 'avatar', 'cookie', 'cookies', 'password', 'api_key'} & set(metadata))
            included.append(record)
    denominator = report['statistics']['sample_denominator_posts']
    assert len(included) == denominator == report['imported_observed_posts']
    assert report['observed_posts']-denominator == report['unimported_observed_posts']
    assert old['published_at'].startswith('2025-11-18') and old['source_id'] not in observed
    assert len(comments) == 3 and all(r['parent_id'] == '' for r in comments)
    assert sum(r['count'] for r in mode_counts if r['data_mode']=='demo') == 2090
    for term in report['statistics']['per_term']:
        count, freq = term['records_with_wordform'], term['sample_per_1000']
        assert count is None or 0 <= count <= denominator
        if freq is not None:
            assert denominator > 0 and freq == round(1000*count/denominator, 3)
    batches = []
    for jid in report['jobs']:
        job = crawler.get_job(jid)
        assert job.get('finished_at'), 'Audit only after the owned collector monitor finishes'
        guard = job.get('guard', {})
        assert guard.get('requests', 0) <= 12 and guard.get('comments', 0) == 0
        batches.append({'id': jid, 'status': job['status'], 'requests': guard.get('requests', 0),
                        'search_pages_attempted': guard.get('search_pages', 0), 'retained_posts_batch_unique': guard.get('posts', 0),
                        'transport_error_class': next((line.split(':')[0] for line in job.get('log', []) if line.startswith('httpx.')), None),
                        'import_result': job.get('import_result')})
    source_examples = [{'source_id': r['source_id'], 'url': r['url'], 'published_at': r['published_at'],
                        'query_memberships': [q['keyword'] for q in state['queries'] if r['source_id'] in q['observations']]}
                       for r in included[:5]]
    audit = {'campaign_id': report['id'], 'source_rows_verified': True, 'window_bounds_verified': True,
             'cross_query_dedup_and_import_denominator_verified': True, 'old_pilot_excluded_and_preserved': True,
             'real_demo_isolation_verified': True, 'metadata_privacy_keys_verified': True, 'frequency_formula_verified': True,
             'report': {k: v for k, v in report.items() if k != 'queries'},
             'queries': [{k: v for k, v in q.items() if k != 'unknown_date_examples'} for q in report['queries']],
             'batches': batches, 'mode_counts': mode_counts, 'source_examples': source_examples,
             'candidate_query_total': candidate_query_total, 'candidate_distinct_posts': len(candidates),
             'outside_window_query_total': sum(q['outside_window'] for q in state['queries']),
             'unknown_dates_query_total': sum(q['unknown_dates'] for q in state['queries']),
             'outside_candidate_examples': outside_candidate_examples,
             'all_frequency_unknown_if_zero_denominator': denominator != 0 or all(t['sample_per_1000'] is None for t in report['statistics']['per_term']),
             'note': 'Only local read-only DB/state/job audit. No credentials, profiles, usernames, raw exports or platform requests.'}
    target = ROOT / 'artifacts' / 'window-frequency-audit.json'
    if target.exists():
        json.loads(target.read_text(encoding='utf-8'))
    target.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    inflight = state.get('inflight')
    remaining = sum(q['status'] == 'pending' and not q['pages_scanned'] for q in state['queries'])
    stop_description = (f"未确认请求：第{inflight['index']+1}词“{state['queries'][inflight['index']]['keyword']}”第{inflight['page']}页；另有{remaining}词未请求。" if inflight else '')
    errors = '、'.join(b['transport_error_class'] for b in batches if b['transport_error_class'])
    stop_description += f" 状态{report['status']}；原因：{report.get('last_job_message') or '无'}；传输错误类：{errors or '未记录'}。网络中断不等于已确认封号或限流；未确认页不重试、不清除风险暂停。"
    value = lambda v: '未知' if v is None else str(v)
    lines = ['# MemeScope · 前30条微博时间窗首轮测试', '',
             f"- 窗口：{report['start_date']}—{report['end_date']}（Asia/Shanghai，含首尾整日）",
             f"- 实际返回候选按查询累计{candidate_query_total}帖，跨查询去重{len(candidates)}帖；窗外累计{sum(q['outside_window'] for q in state['queries'])}，日期未知累计{sum(q['unknown_dates'] for q in state['queries'])}。不是只返回历史那1帖；也不能把窗外候选塞进本窗口。",
             f"- 有效搜索页覆盖：{report['queried_count']}/{report['query_count']}主词；处理{report['search_pages']}页。仅首轮，不是时间窗完整覆盖。",
             f"- 窗内去重观察{report['observed_posts']}帖；已导入{denominator}帖；未导入{report['unimported_observed_posts']}帖。",
             f"- 采集API尝试{sum(b['requests'] for b in batches)}次，{len(batches)}批；新增评论0。浏览器页面/资源不计入API数。",
             f"- 状态：{report['status']}；全微博频率未知，window_complete=false。",
             stop_description, '',
             report['statistics']['methodology'], '',
             '旧2025人机1帖/3评论仍在历史真实库，不进入本窗口分母；演示2090条保持分区不变。尚未调用真实LLM，词形频次不是梗义或低俗/贬损/攻击性用义比例。', '',
             '| 主词 | 有效页 | 查询关联窗内帖 | 未知日期 | 窗外候选 | 含词帖数（合集） | 词形出现次数 | 每千样本帖含词帖数 | 查询状态 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for q, term in zip(report['queries'], report['statistics']['per_term']):
        keyword = q['keyword'].replace('|', '\\|')
        lines.append(f"| {keyword} | {q['pages_scanned']} | {q['observed_posts']} | {q['unknown_dates']} | {q['outside_window']} | {value(term['records_with_wordform'])} | {value(term['wordform_occurrences'])} | {value(term['sample_per_1000'])} | {q['status']} |")
    lines.extend(['', '## 实际来源（未访问来源页）', ''])
    lines += [f"- [微博帖子 {r['source_id']}]({r['url']}) · {r['published_at']} · 观察查询：{'、'.join(r['query_memberships'])}" for r in source_examples]
    if not source_examples:
        lines.append('尚无已导入、可信日期在此窗口内的来源示例；不伪造来源或补日期。')
    lines.extend(['', '## 实际窗外返回候选（未导入窗口、未访问来源页）', '',
                  '以下ID来自实际搜索返回且被可信日期判定为窗口外；具体发表日期没有随排除项持久化，因此不猜测是今天还是更早日期。可在普通微博客户端人工核对。'])
    lines += [f"- 查询{r['keyword']}：[微博候选 {r['source_id']}]({r['url']}) · 窗外" for r in outside_candidate_examples]
    lines.extend(['', '## 覆盖限制', '', '未检索别名、未知日期、短文本截断、登录可见性、排序/召回、删帖和首轮分页截尾均有偏差。没有平台原生日期过滤保证。正常预算暂停可手动继续；风险或未确认页不重试。每词不按20/50条截齐，不等于允许无限请求。', ''])
    markdown = ROOT / 'artifacts' / 'window-first30-report.md'
    if markdown.exists():
        markdown.read_text(encoding='utf-8')
    markdown.write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'denominator': denominator, 'observed_posts': report['observed_posts'],
                      'queried_count': report['queried_count'], 'status': report['status'], 'batches': batches,
                      'source_examples': source_examples, 'audit': str(target), 'report': str(markdown)}, ensure_ascii=True))


if __name__ == '__main__':
    main()
