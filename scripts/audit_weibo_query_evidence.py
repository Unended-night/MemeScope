"""Audit what queried literals actually occur in saved visible bodies, offline.
A search response is not evidence that every returned body contains its query.
"""
from collections import Counter,defaultdict
from datetime import datetime
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs,urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import run_weibo_year as year


def analyze(receipts):
    rows={};issues=[];latest=None
    for name,payload in receipts:
        try:
            params=parse_qs(urlsplit(payload['url']).query)
            keyword=payload.get('keyword') or params['q'][0]
            observed=datetime.fromisoformat(payload['observed_at'])
            if observed.tzinfo is None:raise ValueError('Observation time needs offset')
            observed=observed.astimezone(year.TZ)
            result=payload['result']
            if result.get('http_status')!=200 or result.get('challenge') or result.get('login'):
                raise ValueError('Unverified response')
            # Stage a whole receipt before contributing to the audit. A malformed
            # later card must not leave partially accepted counts behind.
            counts=Counter(responses=1,visible_body_observations=0,
                           in_year_observations=0,queried_literal_observations=0)
            unique=set();literal_unique=set()
            if result.get('no_results'):
                counts['no_result_pages']+=1
                counts['ignored_recommendation_cards']+=len(result['posts'])
            else:
                for raw in result['posts']:
                    counts['visible_body_observations']+=1
                    info=year.publication(raw.get('date_title'),observed) or year.publication(raw.get('date_text'),observed)
                    if info is None:counts['unknown_date']+=1;continue
                    if not year.START.isoformat()<=info['published_date_shanghai']<=year.END.isoformat():
                        counts['outside_year']+=1;continue
                    counts['in_year_observations']+=1
                    unique.add(str(raw['id']))
                    if year.contains_alias(raw.get('text',''),(keyword.casefold(),)):
                        counts['queried_literal_observations']+=1;literal_unique.add(str(raw['id']))
                    if raw.get('truncated'):counts['recognized_truncated_observations']+=1
            entry=rows.setdefault(keyword,{'keyword':keyword,'counts':Counter(),'unique':set(),
                                          'literal_unique':set(),'receipt_evidence':[]})
            entry['counts'].update(counts)
            entry['unique'].update(unique);entry['literal_unique'].update(literal_unique)
            entry['receipt_evidence'].append({'receipt':name,'requested_url':payload['url'],
                'requested_timescope':params.get('timescope',[None])[0],
                'observed_at':observed.isoformat(),**dict(counts),
                'unique_in_year_sources':len(unique),'matched_source_ids':sorted(literal_unique)})
            latest=max(latest or observed,observed)
        except (KeyError,ValueError,TypeError,AttributeError) as exc:
            issues.append({'receipt':name,'reason':str(exc)})
    total=Counter();output=[]
    for keyword,entry in sorted(rows.items()):
        total.update(entry['counts'])
        output.append({'keyword':keyword,**dict(entry['counts']),
                       'unique_in_year_sources':len(entry['unique']),'unique_queried_literal_sources':len(entry['literal_unique']),
                       'receipt_evidence':entry['receipt_evidence']})
    return {'checked_at':year.now(),'latest_observed_at':latest.isoformat() if latest else None,'counts':dict(total),'queries':output,'issues':issues,
            'methodology':'仅离线检查回执中的可见正文是否包含实际查询词原字面（ASCII词使用边界），不把搜索返回数当作词频。标点补充别名在年度统计中另有证据，本文不扩展查询词。重复观察与唯一源ID分别计数；无结果推荐卡、窗外和日期未知记录不计入年度分母。逐回执列出请求范围和命中源ID，窗内指年度窗口而非请求日期片，不据此宣布月份完整。独立被转发原文、图片/音视频内容未被核查，不能从正文未命中断言平台搜索失效或该词不存在。补充短语诊断单独报告，不改变主队列月份覆盖。'}


def main():
    paths=list((year.FOLDER/'responses').glob('*.json'))
    main_report=analyze((str(path.relative_to(year.ROOT)),json.loads(path.read_text(encoding='utf-8'))) for path in paths)
    probes=list((year.FOLDER/'phrase_probes').glob('*-response.json'))
    probe_report=analyze((str(path.relative_to(year.ROOT)),json.loads(path.read_text(encoding='utf-8'))) for path in probes)
    output={'main_queue':main_report,'supplemental_probes':probe_report,'main_receipts':len(paths),'supplemental_receipts':len(probes)}
    path=year.ROOT/'artifacts/weibo-year-query-evidence.json'
    path.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'output':str(path),'main_receipts':len(paths),'supplemental_receipts':len(probes),
                      'main_counts':main_report['counts'],'queries_with_exact_visible_body_evidence':sum(row['unique_queried_literal_sources']>0 for row in main_report['queries']),
                      'queries_without_exact_visible_body_evidence':[row['keyword'] for row in main_report['queries'] if not row['unique_queried_literal_sources']],
                      'issues':main_report['issues']+probe_report['issues']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
