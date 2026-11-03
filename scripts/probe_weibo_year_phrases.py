"""Small exact-phrase diagnostic for unresolved terms, using the same owned browser.
Never runs alongside the main collector. Does not claim monthly coverage.
"""
from __future__ import annotations
import asyncio
from datetime import datetime,timedelta
import json
from pathlib import Path
import sys
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import run_weibo_year as year
from scripts.weibo_year_browser import owned_browser,fetch_page
from playwright.async_api import async_playwright

KEYWORDS=('8+1','换我我也宫斗','我是马牛逼')


async def collect(state,contextual=False):
    probes=(('8+1','"8+1" 酒'),('换我我也宫斗','"换我" "宫斗"')) if contextual else tuple((keyword,'"'+keyword+'"') for keyword in KEYWORDS)
    folder=year.FOLDER/'phrase_probes';folder.mkdir(exist_ok=True)
    report={'started_at':year.now(),'strategy':'quoted_phrase_probe','monthly_coverage_claimed':False,'queries':[]}
    async with async_playwright() as pw:
        browser=await owned_browser(pw)
        context=browser.contexts[0]
        page=next((page for page in context.pages if page.url.startswith('https://s.weibo.com/')),None)
        page=page or await context.new_page()
        for keyword,query in probes:
            start=datetime.combine(year.START,datetime.min.time(),year.TZ)
            end=datetime.combine(year.END+timedelta(days=1),datetime.min.time(),year.TZ)
            task=year.task(query,start,end,0)
            local={'tasks':[task]};summary={'keyword':keyword,'pages':[],'matched_observations':0,'new_posts':0}
            for _ in range(3):
                url=year.make_url(task);attempt_id=uuid.uuid4().hex
                attempt={'attempt_id':attempt_id,'keyword':keyword,'url':url,'started_at':year.now()}
                year.atomic_json(folder/(attempt_id+'-request.json'),attempt)
                state['phrase_probe_request_count']=state.get('phrase_probe_request_count',0)+1
                year.checkpoint(state)
                try:
                    result=await fetch_page(page,url)
                except Exception as exc:
                    message=str(exc)
                    state['status']='needs_verification' if message.startswith('platform_') else 'interrupted'
                    state['last_error']=message if message.startswith(('platform_','unrecognized_')) else type(exc).__name__
                    year.checkpoint(state)
                    raise
                observed=year.now()
                year.atomic_json(folder/(attempt_id+'-response.json'),{**attempt,'observed_at':observed,'result':result})
                records=[];rejected={}
                for raw in ([] if result['no_results'] else result['posts']):
                    record,reason=year.to_record(raw,keyword,(keyword.casefold(),),observed)
                    if record:
                        metadata=json.loads(record['metadata'])
                        metadata.update({'sample_source':'weibo-year/quoted-phrase-probe','query_strategy':'quoted_phrase_probe','query_url':url})
                        record['metadata']=json.dumps(metadata,ensure_ascii=False)
                        records.append(record)
                    else:rejected[reason]=rejected.get(reason,0)+1
                counts=year.import_records(records)
                summary['matched_observations']+=len(records)
                summary['new_posts']+=counts['imported_posts']
                summary['pages'].append({'attempt_id':attempt_id,'url':url,'observed_at':observed,'returned':len(result['posts']),'no_results':result['no_results'],'accepted':len(records),'new_posts':counts['imported_posts'],'rejected':rejected})
                print(json.dumps({'keyword':keyword,'page':task['page'],'accepted':len(records),'new':counts['imported_posts'],'no_results':result['no_results']},ensure_ascii=False),flush=True)
                if result['no_results']:result={**result,'posts':[],'next':None}
                year.advance_task(task,result,local)
                await asyncio.sleep(2)
                if task['status']!='pending':break
            summary['search_status']=task['status']
            report['queries'].append(summary)
            year.atomic_json(folder/'latest-report.json',report)
    report['finished_at']=year.now()
    year.atomic_json(folder/'latest-report.json',report)
    year.atomic_json(folder/('report-'+uuid.uuid4().hex+'.json'),report)
    state['last_phrase_probe']={'finished_at':report['finished_at'],'keywords':[keyword for keyword,query in probes],'new_posts':sum(q['new_posts'] for q in report['queries'])}
    year.checkpoint(state)
    print(json.dumps(report,ensure_ascii=False,indent=2))


def main():
    import msvcrt
    with (year.FOLDER/'runner.lock').open('r+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            state=json.loads(year.STATE.read_text(encoding='utf-8'))
            assert state['status']=='paused' and not state.get('in_flight'),'Pause and settle main collector first'
            assert not (state.get('last_error') or '').startswith('platform_'),'Do not run through a platform stop'
            asyncio.run(collect(state,contextual='--contextual' in sys.argv))
        finally:
            lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)


if __name__=='__main__':main()
