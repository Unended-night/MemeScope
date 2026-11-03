"""Read-only checks of annual task, receipts and real application database."""
from __future__ import annotations
from collections import Counter
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend import annual,store
from scripts.run_weibo_year import STATE,CAMPAIGN,literal_aliases,contains_alias


def main():
    state_snapshot=annual._state()
    state,warning=state_snapshot
    if warning:
        raise ValueError(warning)
    with store.connect() as con:
        con.execute('BEGIN')
        rows=[dict(row) for row in con.execute("SELECT * FROM records WHERE data_mode='real' AND platform='wb' AND kind='post'")]
        demo=con.execute("SELECT COUNT(*) FROM records WHERE data_mode='demo'").fetchone()[0]
    # A running collector can commit between SELECT/report calls. Freeze report
    # inputs from the same WAL read snapshot used by the provenance checks.
    original_rows,original_state=annual._rows,annual._state
    annual._rows=lambda:rows
    annual._state=lambda:state_snapshot
    try:
        report=annual.report()
    finally:
        annual._rows,annual._state=original_rows,original_state
    campaign=[row for row in rows if annual._belongs(row,CAMPAIGN)]
    aliases=literal_aliases(store.load_catalog())
    issues=[]
    for row in campaign:
        day=annual.published_day(row)
        if not day or not annual.START<=day<=annual.END:issues.append({'source_id':row['source_id'],'issue':'date_outside_year_or_unknown'})
        if not contains_alias(row['text'],aliases):issues.append({'source_id':row['source_id'],'issue':'no_literal_alias'})
        if not row['source_id'].isdigit():issues.append({'source_id':row['source_id'],'issue':'nonnumeric_weibo_id'})
        if row['url']!=f"https://m.weibo.cn/detail/{row['source_id']}":
            # Historical observations retain a normal alternative source URL.
            if row['batch']==CAMPAIGN:issues.append({'source_id':row['source_id'],'issue':'new_source_url_mismatch'})
    ids=[row['source_id'] for row in rows]
    result={'checked_at':report['generated_at'],'catalog_count':report['catalog_count'],
            'query_count':len(state['keywords']),'planned_initial_query_months':len(state['keywords'])*13,
            'queried_keywords':len({t['keyword'] for t in state['tasks'] if t.get('pages',0)>0}),
            'definitions_with_samples':sum(item['matched_posts']>0 for item in report['items']),
            'definitions_without_samples':[{'id':item['id'],'name':item['name']} for item in report['items'] if not item['matched_posts']],
            'request_count':state['request_count'],'campaign_status':state['status'],
            'annual_sample_posts':report['summary']['sample_posts'],'campaign_observed_posts':report['summary']['current_campaign_posts'],
            'other_annual_posts':report['summary']['other_real_posts'],'demo_rows_excluded':demo,
            'months_with_samples':report['summary']['months_with_samples'],'days_with_samples':report['summary']['days_with_samples'],
            'source_id_unique':len(ids)==len(set(ids)),'task_status_counts':dict(Counter(t['status'] for t in state['tasks'])),
            'in_flight':bool(state.get('in_flight')),'issues':issues,'window_complete':False,
            'state_updated_at':state.get('updated_at'),
            'snapshot_note':'语料检查、总量与来源分项使用同一数据库读取快照；采集状态另行读取，不是与数据库同一事务的原子快照。'}
    target=ROOT/'artifacts/weibo-year-audit.json'
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    assert result['catalog_count']==150
    assert result['source_id_unique']
    assert result['annual_sample_posts']==result['campaign_observed_posts']+result['other_annual_posts']
    assert not issues,issues


if __name__=='__main__':
    main()
