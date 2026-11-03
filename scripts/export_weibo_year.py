"""Export a frozen real annual snapshot; never starts collection or changes DB."""
from __future__ import annotations
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend import annual


def safe_cell(value):
    # Spreadsheet programs can execute formula-leading text from CSV. Exact
    # public post text is delivered separately in JSONL, without this escaping.
    if isinstance(value,str) and value[:1] in ('=','+','-','@','\t','\r'):
        return "'"+value
    return value


def csv_file(path,fields,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key:safe_cell(row.get(key)) for key in fields})


def frozen_reports():
    load_rows, load_state = annual._rows, annual._state
    rows, state = load_rows(), load_state()
    try:
        annual._rows = lambda: rows
        annual._state = lambda: state
        return rows, annual.report(), annual.report(cohort='campaign')
    finally:
        annual._rows, annual._state = load_rows, load_state


def main():
    rows, report, campaign_report = frozen_reports()
    stamp=datetime.now(annual.SHANGHAI).strftime('%Y%m%d-%H%M%S')
    output=ROOT/'artifacts'/'weibo-year'/stamp
    output.mkdir(parents=True,exist_ok=False)
    (output/'annual-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'campaign-annual-report.json').write_text(json.dumps(campaign_report,ensure_ascii=False,indent=2),encoding='utf-8')
    seen=set(); kept=[]
    for row in sorted(rows,key=lambda item:str(item.get('collected_at') or ''),reverse=True):
        day=annual.published_day(row)
        if annual._object(row['metadata']).get('annual_excluded_reason')=='no_result_recommendation':
            continue
        if day is None or not annual.START<=day<=annual.END or row['source_id'] in seen:
            continue
        seen.add(row['source_id'])
        metadata=annual._object(row['metadata'])
        kept.append({'source_id':row['source_id'],'platform':'wb','kind':'post','data_mode':'real',
                     'text':row['text'],'url':row['url'],'published_at':row['published_at'],
                     'published_date_shanghai':day.isoformat(),'published_precision':metadata.get('published_precision','unspecified'),
                     'collected_at':row['collected_at'],'query':row['query'],
                     'batch':row['batch'],'sample_source':metadata.get('sample_source'),
                     'current_campaign':annual._belongs(row,report['campaign']['campaign_id']),
                     'body_truncated':metadata.get('body_truncated')})
    kept.sort(key=lambda r:(r['published_date_shanghai'],r['source_id']))
    with (output/'posts.jsonl').open('w',encoding='utf-8') as handle:
        for row in kept:
            handle.write(json.dumps(row,ensure_ascii=False)+'\n')
    csv_file(output/'post-index.csv',['source_id','url','published_date_shanghai','published_precision','query','current_campaign'],kept)
    for name, scoped_report in (('monthly-comparison.csv', report), ('campaign-monthly-comparison.csv', campaign_report)):
        comparison=[]
        for item in scoped_report['items']:
            for month in item['monthly']:
                comparison.append({'meme_id':item['id'],'name':item['name'],'source_row':item['provenance']['row'],
                                   **month,'annual_matched_posts':item['matched_posts'],'annual_occurrences':item['occurrences']})
        assert len(scoped_report['items']) == 150 and len(comparison) == 1950
        csv_file(output/name,['meme_id','name','source_row','month','sample_posts','matched_posts','occurrences','per_1000','annual_matched_posts','annual_occurrences'],comparison)
    coverage=[{'keyword':q['keyword'],'meme_ids':'|'.join(q['meme_ids']),**cell} for q in report['coverage'] for cell in q['months']]
    csv_file(output/'query-month-coverage.csv',['keyword','meme_ids','month','status','pages','tasks','requested','visible_end'],coverage)
    assert len(kept)==report['summary']['sample_posts']
    assert len(report['items'])==150 and len(comparison)==1950
    assert sum(post['current_campaign'] for post in kept) == campaign_report['summary']['sample_posts']
    assert report['coverage'] == campaign_report['coverage'] and report['campaign'] == campaign_report['campaign']
    hashes={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in output.iterdir() if path.is_file()}
    manifest={'generated_at':report['generated_at'],'start_date':report['start_date'],'end_date':report['end_date'],
              'time_zone':'Asia/Shanghai','summary':report['summary'],'campaign':report['campaign'],
              'catalog_count':150,'monthly_comparison_rows':len(comparison),'sha256':hashes,
              'cohort':report['cohort'],'campaign_summary':campaign_report['summary'],'campaign_monthly_comparison_rows':1950,
              'window_complete':False,'global_frequency':None,
              'note':'真实年度搜索样本快照，不含演示数据、账户凭据或作者资料；查询返回不等于目标词命中，统计按实际正文复核。页面采集到的正文保留在posts.jsonl，不保证包含被转发原文、媒体文字或全部长文。CSV公式前导字符加单引号保护；读取source_id列应使用文本类型，精确ID以JSONL为准。任务仍在采集时，后续数据不在本快照内。'}
    manifest['note'] += ' annual-report.json与monthly-comparison.csv为全部年度真实样本；campaign-annual-report.json与campaign-monthly-comparison.csv仅含本任务已观察样本。两套比对使用同一冻结语料及同一单独读取的任务状态；范围筛选和千帖归一化均不能消除搜索采样偏差。'
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    bundle=output.parent/f'{stamp}-weibo-year.zip'
    with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in output.iterdir():
            if path.is_file():archive.write(path,'weibo-year/'+path.name)
    print(json.dumps({'output':str(output),'bundle':str(bundle),'posts':len(kept),'months_with_samples':report['summary']['months_with_samples'],
                      'requested_keyword_months':report['summary']['requested_keyword_months'],'total_keyword_months':report['summary']['keyword_months'],
                      'catalog_count':150,'window_complete':False},ensure_ascii=False))


if __name__=='__main__':
    main()
