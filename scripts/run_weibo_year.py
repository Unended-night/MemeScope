"""Durable, single-browser, real Weibo annual corpus campaign.

Continuous normal public date-search, no short batches, no fake data, no proxy
rotation. Reuse the user's dedicated login. Request journals contain public post
fields only. Stop on verification/refusal; resume transport failures explicitly.
"""
from __future__ import annotations
import argparse
import asyncio
from collections import Counter
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlencode, urljoin, urlsplit, parse_qs

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import store
from backend.weibo_aliases import effective_aliases
from scripts.import_weibo_search_month import save_matched, stored_record
from scripts.weibo_year_browser import owned_browser, fetch_page
from playwright.async_api import async_playwright

TZ = timezone(timedelta(hours=8), 'Asia/Shanghai')
START = date(2025,10,26)
END = date(2026,10,25)
FOLDER = ROOT / 'data/weibo_year'
STATE = FOLDER / 'state.json'
SOURCE = 'weibo-year/date-search'
CAMPAIGN = 'weibo-year-20251026-20261025'
PLATFORM_STOP_NAME = 'PLATFORM_STOP'


class PlatformStopRequired(RuntimeError):
    """A separate marker cannot be bypassed by either resume flag."""


def require_no_platform_stop():
    if os.path.lexists(FOLDER / PLATFORM_STOP_NAME):
        raise PlatformStopRequired(
            'platform_stop_requires_explicit_reviewed_marker_removal; '
            '--resume-after-login does not override PLATFORM_STOP')


def now():
    return datetime.now(TZ).isoformat()


def _replace_checkpoint(temp, path):
    """Retry only Windows access/sharing/lock failures on the completed temp."""
    delays = (0.05, 0.1, 0.2, 0.4, 0.8)
    for attempt in range(len(delays) + 1):
        try:
            os.replace(temp, path)
            return
        except OSError as exc:
            # WinError 5/32/33 can be transient (e.g. another reader holding the
            # destination). Never unlink the old checkpoint or rewrite the temp.
            # Permanent denial still raises after six attempts / 1.55s of waits.
            if (os.name != 'nt' or getattr(exc, 'winerror', None) not in (5, 32, 33)
                    or attempt == len(delays)):
                raise
            time.sleep(delays[attempt])


def atomic_json(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    # Explicit same-directory checkpoint replacement, never user files.
    _replace_checkpoint(temp, path)


def keyword_plan(catalog):
    queries = {}
    for item in catalog:
        aliases = list(dict.fromkeys(a.strip() for a in item['aliases'] if a.strip()
                           and not any(c in a for c in '/／（）()')))
        if not aliases:
            aliases = [item['name']]
        # A search for the shorter form already covers literal extensions within
        # this entry; unrelated variants still have their own search tasks.
        minimal = [a for a in aliases if not any(b.casefold() != a.casefold() and
                     b.casefold() in a.casefold() for b in aliases)]
        for alias in minimal:
            key = alias.casefold()
            row = queries.setdefault(key,{'keyword':alias,'meme_ids':[]})
            if item['id'] not in row['meme_ids']:
                row['meme_ids'].append(item['id'])
    return list(queries.values())


def month_ranges():
    cursor = START
    while cursor <= END:
        following = date(cursor.year+1,1,1) if cursor.month == 12 else date(cursor.year,cursor.month+1,1)
        stop = min(following, END+timedelta(days=1))
        yield datetime.combine(cursor,datetime.min.time(),TZ), datetime.combine(stop,datetime.min.time(),TZ)
        cursor = stop


def task(keyword, begin, end, order, parent=None):
    ident = hashlib.sha256(f'{keyword}|{begin.isoformat()}|{end.isoformat()}'.encode()).hexdigest()[:20]
    return {'id':ident, 'keyword':keyword, 'start_at':begin.isoformat(),'end_at':end.isoformat(),
            'start_date':begin.date().isoformat(), 'end_date':(end-timedelta(seconds=1)).date().isoformat(),
            'order':order, 'parent':parent, 'page':1,'pages':0,'posts':0,'status':'pending',
            'last_fingerprint':None,'error':None}


def initial_state():
    catalog = store.load_catalog()
    queries = keyword_plan(catalog)
    months = list(month_ranges())
    tasks = []
    # First cycle touches every term and distributes months evenly, rather than
    # finishing thousands of pages for the first popular word before word #2.
    for cycle in range(len(months)):
        for i, query in enumerate(queries):
            begin,end = months[(i+cycle)%len(months)]
            tasks.append(task(query['keyword'],begin,end,len(tasks)))
    return {'version':1, 'campaign_id':CAMPAIGN,'start_date':START.isoformat(),'end_date':END.isoformat(),
            'timezone':'Asia/Shanghai','catalog_count':len(catalog),'keywords':queries,'tasks':tasks,
            'created_at':now(),'updated_at':now(),'status':'ready','request_count':0,
            'saved_observations':0,'imported_posts':0,'existing_posts':0,
            'excluded_outside_year':0,'excluded_unknown_date':0,'excluded_no_literal':0,
            'window_complete':False,'global_frequency':None,'last_error':None,
            'methodology':'公开日期关键词搜索样本；按源ID去重；词形不等同梗义；不是全微博全量或官方指数。'}


def publication(raw, observed=None):
    observed = observed or datetime.now(TZ)
    text = re.sub(r'\s+',' ',str(raw or '').strip())
    # Explicit ISO instants retain their source offset; do not reinterpret UTC.
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})',text):
        try:
            dt=datetime.fromisoformat(text.replace('Z','+00:00'))
            return {'published_date_shanghai':dt.astimezone(TZ).date().isoformat(),
                    'published_at_utc':dt.astimezone(timezone.utc).isoformat(),
                    'precision':'second' if re.search(r':\d{2}:\d{2}',text) else 'minute'}
        except ValueError:
            return None
    match = re.fullmatch(r'(\d{4})[年/-](\d{1,2})[月/-](\d{1,2})日?(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?',text)
    if match:
        y,m,d,hh,mm,ss = match.groups()
    else:
        match = re.fullmatch(r'(\d{1,2})月(\d{1,2})日(?:\s+(\d{1,2}):(\d{2}))?',text)
        if match:
            # Weibo omits the year for current-year posts. The caller additionally
            # validates against the requested slice; never infer a past year.
            m,d,hh,mm=match.groups(); y=str(observed.year); ss=None
        else:
            match=re.fullmatch(r'(今天|昨日|昨天)\s*(\d{1,2}):(\d{2})',text)
            if not match:
                return None
            label,hh,mm=match.groups()
            day=observed.date()-timedelta(days=0 if label=='今天' else 1)
            y,m,d=str(day.year),str(day.month),str(day.day); ss=None
    try:
        day=date(int(y),int(m),int(d))
        dt=datetime(int(y),int(m),int(d),int(hh),int(mm),int(ss or 0),tzinfo=TZ) if hh else None
    except (ValueError,TypeError):
        return None
    return {'published_date_shanghai':day.isoformat(),'published_at_utc':dt.astimezone(timezone.utc).isoformat() if dt else None,
            'precision':('second' if ss else 'minute') if dt else 'day'}


def metric(value):
    if value is None:
        return None
    if re.search(r'\d',str(value)):
        return store.integer(value)
    return None


def contains_alias(text, aliases):
    folded=text.casefold()
    for alias in aliases:
        pattern=re.escape(alias)
        if re.fullmatch(r'[a-z0-9 +]+',alias):
            pattern=r'(?<![a-z0-9])'+pattern+r'(?![a-z0-9])'
        if re.search(pattern,folded):
            return True
    return False


def literal_aliases(catalog):
    return tuple(dict.fromkeys(a.casefold() for c in catalog for a in effective_aliases(c)
                     if not any(ch in a for ch in '/／（）()')))


def to_record(raw, keyword, aliases, collected_at):
    if not re.fullmatch(r'\d+',str(raw.get('id',''))) or not raw.get('text','').strip():
        return None,'invalid'
    observed=datetime.fromisoformat(collected_at) if collected_at != 'now' else datetime.now(TZ)
    info = publication(raw.get('date_title'),observed) or publication(raw.get('date_text'),observed)
    if info is None:
        return None,'unknown_date'
    if not START.isoformat() <= info['published_date_shanghai'] <= END.isoformat():
        return None,'outside_year'
    body = raw['text']
    if not contains_alias(body,aliases):
        return None,'no_literal'
    safe = {'id':raw['id'],'text':body,**{k:metric(raw.get(k)) for k in ('likes','comments','shares')}}
    rec=store.normalize(safe,'wb',mode='real',batch=CAMPAIGN,kind_hint='post')
    rec['published_at']=info['published_at_utc']
    rec['publication']=info
    rec['collected_at']=collected_at
    rec['query']=keyword
    rec['url']=f"https://m.weibo.cn/detail/{raw['id']}"
    meta=json.loads(rec['metadata'])
    meta.update({'sample_source':SOURCE,'annual_campaign':CAMPAIGN,'published_date_shanghai':info['published_date_shanghai'],
                 'published_precision':info['precision'],'time_original':raw.get('date_title') or raw.get('date_text'),
                 'time_missing':False,'body_truncated':bool(raw.get('truncated')),'annual_last_observed_at':collected_at})
    rec['metadata']=json.dumps(meta,ensure_ascii=False)
    return rec,None


def import_records(records, attempt_id=None):
    if not records:
        return {'imported_posts':0,'existing_posts':0}
    counts=save_matched(records,annual_attempt_id=attempt_id)
    if attempt_id is not None:
        # Annual receipt metadata and replay counts commit with the rows; a
        # cached attempt must not overwrite a newer observation's metadata.
        return counts
    # Existing historical rows keep their original batch/provenance; annotate the
    # annual observation too, without duplicate identities or fabricated dates.
    with store.connect() as con:
        for rec in records:
            row=con.execute('SELECT metadata FROM records WHERE id=?',(rec['id'],)).fetchone()
            meta=json.loads(row['metadata'])
            meta.update({'annual_campaign':CAMPAIGN,'annual_last_observed_at':rec['collected_at']})
            con.execute('UPDATE records SET metadata=? WHERE id=?',(json.dumps(meta,ensure_ascii=False),rec['id']))
    return counts


def make_url(t):
    start=datetime.fromisoformat(t['start_at']); end=datetime.fromisoformat(t['end_at'])
    fmt=lambda d:d.strftime('%Y-%m-%d-')+str(d.hour)
    return 'https://s.weibo.com/weibo?' + urlencode({'q':t['keyword'],'typeall':'1','suball':'1',
           'timescope':f'custom:{fmt(start)}:{fmt(end)}','page':str(t['page'])})


def split_task(t, state):
    begin,end=datetime.fromisoformat(t['start_at']),datetime.fromisoformat(t['end_at'])
    hours=int((end-begin).total_seconds()/3600)
    if hours <= 1:
        t['status']='capped'; t['error']='visible_search_page_cap_at_one_hour'
        return
    days=(end-begin).days
    mid=begin+timedelta(days=days//2) if days >= 2 else begin+timedelta(hours=hours//2)
    t['status']='split'
    for a,b in ((begin,mid),(mid,end)):
        state['tasks'].append(task(t['keyword'],a,b,len(state['tasks']),parent=t['id']))


def slice_position(raw,t,observed_at):
    observed=datetime.fromisoformat(observed_at)
    info=publication(raw.get('date_title'),observed) or publication(raw.get('date_text'),observed)
    if not info:
        return 'unknown'
    begin,end=datetime.fromisoformat(t['start_at']),datetime.fromisoformat(t['end_at'])
    if info['published_at_utc']:
        point=datetime.fromisoformat(info['published_at_utc'])
        if point==end:
            return 'right_boundary'
        return 'inside' if begin<=point<end else 'outside'
    day=date.fromisoformat(info['published_date_shanghai'])
    if begin.hour or end.hour:
        return 'unknown'
    return 'inside' if begin.date()<=day<end.date() else 'outside'


def scope_is_unverified(positions,total,has_next):
    boundary_only=bool(total) and positions['right_boundary']==total
    return bool(positions['outside'] or positions['unknown'] or (boundary_only and not has_next))


def advance_task(t,result,state):
    ids=[str(p['id']) for p in result['posts']]
    fingerprint=hashlib.sha256('|'.join(ids).encode()).hexdigest() if ids else None
    repeated=fingerprint is not None and t.get('last_fingerprint')==fingerprint
    t['last_fingerprint']=fingerprint
    t['pages']+=1
    t['posts']+=len(ids)
    page_count=result.get('page_count')
    if repeated:
        t['status']='error';t['error']='repeated_page_without_progress'
    elif (page_count is not None and page_count >= 46) or t['page']>=46:
        split_task(t,state)
    elif result['no_results'] or not result.get('next'):
        t['status']='visible_end'
    else:
        following=urlsplit(urljoin('https://s.weibo.com',result['next']))
        params=parse_qs(following.query)
        if (following.scheme!='https' or following.hostname!='s.weibo.com' or following.path!='/weibo'
                or following.username or following.password or params.get('q')!=[t['keyword']]):
            t['status']='error';t['error']='unrecognized_next_page'
        elif params.get('timescope')!=parse_qs(urlsplit(make_url(t)).query).get('timescope'):
            t['status']='error';t['error']='next_page_lost_date_scope'
        else:
            values=params.get('page',[])
            next_page=int(values[0]) if len(values)==1 and re.fullmatch(r'\d{1,4}',values[0]) else 0
            if next_page!=t['page']+1:
                t['status']='error';t['error']='nonsequential_next_page'
            else:
                t['page']=next_page


def checkpoint(state):
    state['updated_at']=now()
    state['task_status_counts']=dict(Counter(t['status'] for t in state['tasks']))
    atomic_json(STATE,state)


def seed_probe(state,aliases):
    probe=ROOT / 'artifacts/weibo-year-probe.json'
    if not probe.exists() or state.get('probe_imported'):
        return
    try:
        payload=json.loads(probe.read_text(encoding='utf-8'))
        expected=task('人机',datetime(2025,11,1,tzinfo=TZ),datetime(2025,12,1,tzinfo=TZ),0)
        parsed=urlsplit(payload.get('requested_url',''))
        expected_params=parse_qs(urlsplit(make_url(expected)).query)
        valid_url=(parsed.scheme=='https' and parsed.netloc=='s.weibo.com' and parsed.path=='/weibo'
                   and not parsed.fragment and parse_qs(parsed.query,keep_blank_values=True)==expected_params)
        if not valid_url or payload.get('http_status')!=200 or any(payload.get(key) is not False for key in ('challenge','login','no_results')):
            state['probe_skipped']='unverified_source_or_response'
            return
        raw_posts=payload.get('posts')
        if not isinstance(raw_posts,list) or any(not isinstance(raw,dict) for raw in raw_posts):
            state['probe_skipped']='invalid_post_list'
            return
        # This early artifact has no recorded observation timestamp. Only explicit
        # publication years can establish its dates; never infer the current year.
        dated=[]
        for raw in raw_posts:
            field=next((key for key in ('date_title','date_text')
                        if re.match(r'^\d{4}[年/-]',str(raw.get(key,'')).strip()) and publication(raw.get(key))),None)
            if field is None:
                state['probe_skipped']='unknown_original_publication_year'
                return
            info=publication(raw[field])
            if not expected['start_date']<=info['published_date_shanghai']<=expected['end_date']:
                state['probe_skipped']='requested_slice_not_verified'
                return
            dated.append({**raw,'date_title':'','date_text':raw[field]})
    except (OSError,ValueError,TypeError,AttributeError):
        state['probe_skipped']='invalid_probe_artifact'
        return
    records=[]
    for raw in dated:
        record,_=to_record(raw,'人机',aliases,now())
        if record:
            records.append(record)
    counts=import_records(records)
    for key,value in counts.items(): state[key]+=value
    state['probe_imported']=len(records)


async def collect(args):
    require_no_platform_stop()
    max_pages = getattr(args, 'max_pages', None)
    if max_pages is not None and (type(max_pages) is not int or max_pages < 1):
        raise ValueError('max_pages_must_be_positive_integer')
    processed_pages = 0
    FOLDER.mkdir(parents=True,exist_ok=True)
    store.init_db()
    state=json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else initial_state()
    if state['campaign_id']!=CAMPAIGN:
        raise RuntimeError('Unexpected campaign checkpoint')
    requested_ids = getattr(args, 'task_id', None)
    selected_ids = None
    if requested_ids is not None:
        if not isinstance(requested_ids, list) or not requested_ids or not all(isinstance(value, str) for value in requested_ids):
            raise ValueError('task_ids_must_be_nonempty_string_list')
        selected_ids = set(requested_ids)
        known_ids = {item['id'] for item in state['tasks']}
        if len(selected_ids) != len(requested_ids) or not selected_ids <= known_ids:
            raise ValueError('unknown_or_duplicate_task_id')
        if state.get('in_flight') and state['in_flight']['task_id'] not in selected_ids:
            raise RuntimeError('in_flight_outside_selected_tasks')
    aliases=literal_aliases(store.load_catalog())
    if state['status']=='needs_verification' and not args.resume_after_login:
        raise RuntimeError('Manual login/verification must be completed before explicit --resume-after-login')
    seed_probe(state,aliases)
    if args.initialize_only:
        checkpoint(state)
        print(json.dumps({'campaign_id':CAMPAIGN,'tasks':len(state['tasks']),'queries':len(state['keywords']),
                          'probe_imported':state.get('probe_imported',0)},ensure_ascii=False),flush=True)
        return
    state['status']='running';state['last_error']=None;state['pid']=os.getpid()
    state.pop('pause_reason', None)
    checkpoint(state)
    journal=FOLDER / 'observations.jsonl'
    pages=FOLDER / 'pages.jsonl'
    async with async_playwright() as pw:
        browser=await owned_browser(pw)
        page=await browser.contexts[0].new_page()
        try:
            while True:
                require_no_platform_stop()
                if (FOLDER/'STOP').exists():
                    state['status']='paused';break
                pending=[t for t in state['tasks'] if t['status']=='pending' and (selected_ids is None or t['id'] in selected_ids)]
                in_flight=state.get('in_flight')
                if max_pages is not None and processed_pages >= max_pages and not in_flight:
                    state['status']='paused'
                    state['pause_reason']='max_pages_reached'
                    break
                if not pending and not in_flight:
                    if selected_ids is not None:
                        state['status']='paused'
                        state['pause_reason']='selected_tasks_exhausted'
                    else:
                        state['status']='visible_search_exhausted' if all(t['status'] in {'split','visible_end'} for t in state['tasks']) else 'finished_with_gaps'
                    break
                if in_flight:
                    t=next(row for row in state['tasks'] if row['id']==in_flight['task_id'])
                    receipt=FOLDER/'responses'/f"{in_flight['id']}.json"
                    if receipt.exists():
                        saved=json.loads(receipt.read_text(encoding='utf-8'))
                        result,observed,url=saved['result'],saved['observed_at'],saved['url']
                    elif args.retry_interrupted and state.get('status')!='needs_verification':
                        state['unconfirmed_requests']=state.get('unconfirmed_requests',0)+1
                        state['in_flight']=None
                        checkpoint(state)
                        continue
                    else:
                        state['status']='interrupted'
                        state['last_error']='unconfirmed_request_requires_explicit_retry'
                        break
                else:
                    t=min(pending,key=lambda row:(row['pages'],row['order']))
                    state['current_task']={k:t[k] for k in ('id','keyword','start_date','end_date','page')}
                    url=make_url(t)
                    import uuid
                    in_flight={'id':uuid.uuid4().hex,'task_id':t['id'],'page':t['page'],'url':url,'started_at':now()}
                    state['in_flight']=in_flight
                    state['request_count']+=1
                    checkpoint(state)
                    try:
                        result=await fetch_page(page,url)
                    except Exception as exc:
                        message=str(exc)
                        network=re.search(r'net::(ERR_[A-Z0-9_]+)',message)
                        state['last_error']=(message if re.fullmatch(r'(?:platform|unrecognized)_[a-z0-9_]+',message)
                                             else 'network_'+network.group(1) if network else type(exc).__name__)
                        state['status']='needs_verification' if message.startswith('platform_') else 'interrupted'
                        t['error']=state['last_error']
                        with pages.open('a',encoding='utf-8') as handle:
                            handle.write(json.dumps({'attempt_id':in_flight['id'],'task_id':t['id'],'url':url,'at':now(),'error':state['last_error']},ensure_ascii=False)+'\n')
                        break
                    observed=now()
                    receipt=FOLDER/'responses'/f"{in_flight['id']}.json"
                    receipt.parent.mkdir(exist_ok=True)
                    safe_result=dict(result)
                    safe_result['posts']=[{k:v for k,v in row.items() if k!='date_href'} for row in result['posts']]
                    atomic_json(receipt,{'attempt_id':in_flight['id'],'task_id':t['id'],'url':url,'observed_at':observed,'result':safe_result})
                # The last committed state remains untouched until the whole page
                # checkpoint succeeds. Exceptions must not let finally persist a
                # task that advanced while its receipt is still in flight.
                page_state=deepcopy(state)
                t=next(row for row in page_state['tasks'] if row['id']==in_flight['task_id'])
                # No-result pages may contain unrelated recommendation cards.
                # The raw safe receipt remains intact, but these are not search results.
                if result['no_results'] and result['posts']:
                    page_state['excluded_recommendations']=page_state.get('excluded_recommendations',0)+len(result['posts'])
                    result={**result,'posts':[],'next':None}
                records=[]
                rejected=Counter()
                with journal.open('a',encoding='utf-8') as handle:
                    for raw in result['posts']:
                        record,reason=to_record(raw,t['keyword'],aliases,observed)
                        safe_raw={k:v for k,v in raw.items() if k!='date_href'}
                        handle.write(json.dumps({'attempt_id':in_flight['id'],'task_id':t['id'],'keyword':t['keyword'],'requested_url':url,
                                                 'collected_at':observed,'post':safe_raw,'excluded':reason},ensure_ascii=False)+'\n')
                        if record:records.append(record)
                        else:rejected[reason]+=1
                counts=import_records(records,attempt_id=in_flight['id'])
                for key,value in counts.items():page_state[key]+=value
                for reason in ('outside_year','unknown_date','no_literal'):
                    page_state['excluded_'+reason]+=rejected[reason]
                page_state['saved_observations']+=len(result['posts'])
                with pages.open('a',encoding='utf-8') as handle:
                    handle.write(json.dumps({'attempt_id':in_flight['id'],'task_id':t['id'],'url':url,'at':observed,'cards':result['cards'],
                                             'kept':len(records),'excluded':dict(rejected),'http_status':result['http_status'],
                                             'no_results':result['no_results'],'next':result['next'],'page_count':result['page_count'],
                                             'source_ids':[p['id'] for p in result['posts']]},ensure_ascii=False)+'\n')
                t['error']=None
                positions=Counter(slice_position(raw,t,observed) for raw in result['posts'])
                t['in_slice_posts']=t.get('in_slice_posts',0)+positions['inside']
                t['outside_slice_posts']=t.get('outside_slice_posts',0)+positions['outside']
                advance_task(t,result,page_state)
                if scope_is_unverified(positions,len(result['posts']),bool(result.get('next'))):
                    # Archive valid annual posts but never use an ignored/unknown
                    # timescope response to claim this month/hour was covered.
                    t['status']='error';t['error']='requested_slice_not_verified'
                page_state['last_committed_attempt']=in_flight['id']
                page_state['in_flight']=None
                checkpoint(page_state)
                state=page_state
                processed_pages += 1
                if state['request_count']%10==0 or t['status']!='pending':
                    print(json.dumps({'requests':state['request_count'],'keyword':t['keyword'],'month':t['start_date'][:7],
                                  'page':t['pages'],'kept':len(records),'new':counts['imported_posts'],
                                  'new_total':state['imported_posts'],'status':t['status']},ensure_ascii=False),flush=True)
                await asyncio.sleep(args.interval)
        finally:
            try:
                await page.close()
            finally:
                # Browser cleanup failure must not erase verification/pause gates.
                if not os.path.lexists(FOLDER / PLATFORM_STOP_NAME):
                    checkpoint(state)
    print(json.dumps({'status':state['status'],'requests':state['request_count'],'new_posts':state['imported_posts'],
                      'error':state['last_error']},ensure_ascii=False),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--initialize-only',action='store_true')
    parser.add_argument('--resume-after-login',action='store_true')
    parser.add_argument('--retry-interrupted',action='store_true',help='Explicitly retry one unconfirmed page after examining its cause')
    parser.add_argument('--interval',type=float,default=2.0,help='Spacing after completed page; single in-flight search')
    parser.add_argument('--max-pages',type=int,default=None,help='Optional committed-page limit for this run; default unlimited')
    parser.add_argument('--task-id',action='append',default=None,help='Restrict this run to selected existing task IDs; repeat for multiple tasks')
    args=parser.parse_args()
    if args.max_pages is not None and args.max_pages < 1:
        parser.error('max-pages must be a positive integer')
    if args.interval < 2:
        parser.error('interval must be at least the original MediaCrawler 2 second default')
    # This marker is deliberately independent of state/status and both resume
    # flags. Only explicit reviewed removal outside this runner can clear it.
    require_no_platform_stop()
    # Windows byte-range lock is automatically released if the process dies.
    # It protects the one campaign checkpoint without touching other sessions.
    FOLDER.mkdir(parents=True,exist_ok=True)
    import msvcrt
    with (FOLDER / 'runner.lock').open('a+b') as lock:
        lock.seek(0)
        if not lock.read(1):
            lock.write(b'0'); lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as exc:
            raise RuntimeError('Annual campaign is already running') from exc
        try:
            asyncio.run(collect(args))
        except BaseException as exc:
            if isinstance(exc, PlatformStopRequired) or os.path.lexists(FOLDER / PLATFORM_STOP_NAME):
                raise
            if STATE.exists():
                state=json.loads(STATE.read_text(encoding='utf-8'))
                if state.get('status')=='running':
                    state['status']='interrupted'
                    state['last_error']=type(exc).__name__
                    checkpoint(state)
            raise
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)


if __name__=='__main__':
    main()
