"""Ordered, manual Weibo trial plan; never starts a collection task."""
from __future__ import annotations
from . import store

LIMITS = {'max_posts': 3, 'max_comments': 3, 'request_interval_seconds': 15,
          'min_job_gap_seconds': 60, 'max_daily_jobs': 30}
WARNING = '自动化采集可能触发验证码、限流、登录限制或账号处罚。小规模和低频不保证账号安全；请遵守平台条款，重要主账号不建议用于试采。计划不会自动执行。'
# Narrow particularly ambiguous terms, explicitly disclose that query narrowing
# changes the sampled population. This is not a claim to platform-wide frequency.
AMBIGUOUS = {'出生', '飞舞', '公主', '小丑', '抽象', '人机', '逆天', '安卓', '预制', '唐', '米', '给'}


def build_plan(limit=30, platform='wb'):
    if platform != 'wb' or not 1 <= limit <= 30:
        raise ValueError('本轮仅提供微博前1—30条资料的试采计划。')
    source = store.load_catalog()[:limit]  # workbook import order, not heat/name sort
    groups = []
    for item in source:
        aliases = [a.strip() for a in item['aliases'] if a.strip() and not any(c in a for c in '/／,，')]
        alias_keys = {a.casefold() for a in aliases}
        group = next((g for g in groups if g['_aliases'] & alias_keys), None)
        if group is None:
            keyword = next((a for a in aliases if len(a) >= 2), aliases[0] if aliases else item['name'])
            narrowed = keyword in AMBIGUOUS
            group = {'keyword': keyword + (' 梗' if narrowed else ''), 'meme_ids': [], 'source_rows': [],
                     'status': 'review' if narrowed else 'pending',
                     'reason': '常见字面词，暂加“梗”缩小检索范围；需人工抽查，结果不代表该词总体频率。' if narrowed else '按原表顺序单关键词试采；每次手动确认，不自动续采。',
                     '_aliases': alias_keys}
            groups.append(group)
        group['_aliases'].update(alias_keys)
        group['meme_ids'].append(item['id'])
        group['source_rows'].append(item['provenance']['row'])
    # Coverage means actual imported query-tagged samples, not successful logging in.
    records, _ = store.dataset('real')
    queries = {r['query'] for r in records.values() if r['platform'] == platform}
    for group in groups:
        group.pop('_aliases')
        if group['keyword'] in queries:
            group['status'] = 'covered'
            group['reason'] = '已有此检索词的真实导入记录；不代表采集完整或样本中的每次出现都为梗义。'
    return {'platform': platform, 'source_count': len(source), 'unique_keywords': len(groups),
            'items': groups, 'limits': dict(LIMITS), 'warning': WARNING}
