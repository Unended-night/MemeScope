from datetime import datetime
import json

from scripts import run_weibo_year as year
from backend import store


def test_full_year_half_open_months():
    months=list(year.month_ranges())
    assert len(months)==13
    assert months[0][0].isoformat()=='2025-10-26T00:00:00+08:00'
    assert months[-1][1].isoformat()=='2026-10-26T00:00:00+08:00'
    assert sum((b-a).days for a,b in months)==365
    assert all(months[i][1]==months[i+1][0] for i in range(12))


def test_explicit_history_and_date_precision():
    info=year.publication('2025年11月30日 23:58')
    assert info=={'published_date_shanghai':'2025-11-30','published_at_utc':'2025-11-30T15:58:00+00:00','precision':'minute'}
    assert year.publication('2025年11月30日')['published_at_utc'] is None
    assert year.publication('11月30日 23:58',datetime(2026,10,26,tzinfo=year.TZ))['published_date_shanghai']=='2026-11-30'
    assert year.publication('未知') is None
    assert year.publication('2025年02月30日 12:00') is None


def test_keywords_cover_all_entries_without_duplicate_searches():
    catalog=store.load_catalog()
    plan=year.keyword_plan(catalog)
    assert len(catalog)==150
    assert {i['id'] for i in catalog}=={mid for q in plan for mid in q['meme_ids']}
    assert len(plan)==len({q['keyword'].casefold() for q in plan})
    assert any(q['keyword']=='8+1' for q in plan)
    assert all('／' not in q['keyword'] for q in plan)


def test_real_record_year_bounds_metric_missing():
    raw={'id':'123456789','text':'真实人机内容','date_text':'2025年10月26日 00:00','likes':'赞','comments':None,'shares':'转发','truncated':False}
    record,reason=year.to_record(raw,'人机',('人机',),'2026-10-26T01:00:00+08:00')
    assert reason is None
    assert record['published_at']=='2025-10-25T16:00:00+00:00'
    assert record['data_mode']=='real'
    assert 'comments' in json.loads(record['metadata'])['metrics_missing']
    assert 'likes' in json.loads(record['metadata'])['metrics_missing']
    assert year.to_record(dict(raw,date_text='2026年10月26日 00:00'),'人机',('人机',),'now')[1]=='outside_year'
    assert year.to_record(dict(raw,text='普通内容'),'人机',('人机',),'now')[1]=='no_literal'


def make_task():
    begin,end=list(year.month_ranges())[1]
    return year.task('人机',begin,end,0)


def result(next_url=None,page_count=None):
    return {'posts':[{'id':'123'}], 'no_results':False,'next':next_url,'page_count':page_count}


def test_pagination_preserves_scope_and_repeated_page_not_complete():
    t=make_task();state={'tasks':[t]}
    following=year.make_url(dict(t,page=2))
    year.advance_task(t,result(following),state)
    assert t['page']==2 and t['status']=='pending'
    year.advance_task(t,result(year.make_url(dict(t,page=3))),state)
    assert t['status']=='error'
    assert t['error']=='repeated_page_without_progress'
    t=make_task();state={'tasks':[t]}
    year.advance_task(t,result('https://s.weibo.com/weibo?q=人机&page=2'),state)
    assert t['status']=='error' and t['error']=='next_page_lost_date_scope'


def test_saturated_month_splits_without_gaps():
    t=make_task();state={'tasks':[t]}
    year.advance_task(t,result(page_count=50),state)
    assert t['status']=='split'
    a,b=state['tasks'][1:]
    assert a['start_at']==t['start_at']
    assert a['end_at']==b['start_at']
    assert b['end_at']==t['end_at']
    assert a['parent']==t['id']


def test_one_hour_saturation_is_not_complete():
    begin=datetime(2025,11,1,tzinfo=year.TZ)
    t=year.task('人机',begin,begin.replace(hour=1),0);state={'tasks':[t]}
    year.advance_task(t,result(page_count=50),state)
    assert t['status']=='capped'


def test_source_id_dedup_and_annual_observation_tag(tmp_path,monkeypatch):
    monkeypatch.setattr(store,'DATA',tmp_path)
    monkeypatch.setattr(store,'DB_PATH',tmp_path/'test.sqlite3')
    store.init_db()
    raw={'id':'123456789','text':'人机真实测试','date_text':'2025年11月30日 23:58','likes':'2','comments':'评论','shares':'转发'}
    rec,_=year.to_record(raw,'人机',('人机',),'2026-10-26T01:00:00+08:00')
    assert year.import_records([rec])['imported_posts']==1
    assert year.import_records([rec])['existing_posts']==1
    with store.connect() as con:
        assert con.execute('select count(*) from records').fetchone()[0]==1
        row=con.execute('select * from records').fetchone()
        assert json.loads(row['metadata'])['annual_campaign']==year.CAMPAIGN
        assert row['published_at']=='2025-11-30T15:58:00+00:00'


def test_strict_iso_timezone_and_no_embedded_fake_date():
    assert year.publication('2025-10-25T16:00:00Z')['published_date_shanghai']=='2025-10-26'
    assert year.publication('来源于2025年11月30日 12:00') is None
    assert year.publication('2025年11月30日 12:00 评论') is None


def test_wordform_boundaries_and_missing_metrics():
    assert not year.contains_alias('woman human',('man',))
    assert year.contains_alias('这个MAN真是8+1',('man',))
    assert year.contains_alias('8+1',('8+1',))
    assert not year.contains_alias('18+11',('8+1',))
    assert year.metric('赞') is None
    assert year.metric('0')==0


def test_slice_boundary_is_not_ignored_scope():
    from collections import Counter
    t=make_task()
    observed='2026-10-26T01:00:00+08:00'
    assert year.slice_position({'date_text':'2025年12月01日 00:00'},t,observed)=='right_boundary'
    assert year.slice_position({'date_text':'2025年11月30日 23:59'},t,observed)=='inside'
    assert year.slice_position({'date_text':'09月24日 10:13'},t,observed)=='outside'
    assert not year.scope_is_unverified(Counter(right_boundary=10),10,True)
    assert year.scope_is_unverified(Counter(right_boundary=10),10,False)
    assert year.scope_is_unverified(Counter(outside=3),3,True)
    assert year.scope_is_unverified(Counter(unknown=3),3,True)
    assert not year.scope_is_unverified(Counter(),0,False)


def test_malformed_next_does_not_escape_state_machine():
    t=make_task();state={'tasks':[t]}
    year.advance_task(t,result(year.make_url(dict(t,page='oops'))),state)
    assert t['status']=='error' and t['error']=='nonsequential_next_page'
    t=make_task();state={'tasks':[t]}
    year.advance_task(t,result(year.make_url(dict(t,page=2)).replace('https://','http://')),state)
    assert t['status']=='error'


def test_actual_page_threshold_splits_when_dom_count_unknown():
    t=make_task();t['page']=46;state={'tasks':[t]}
    year.advance_task(t,result(),state)
    assert t['status']=='split'
