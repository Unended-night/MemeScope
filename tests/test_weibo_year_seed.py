"""Offline provenance gate for the one legacy annual search probe."""
import copy
import json
from datetime import datetime

import pytest
from scripts import run_weibo_year as year


@pytest.fixture
def probe(tmp_path,monkeypatch):
    monkeypatch.setattr(year,'ROOT',tmp_path)
    (tmp_path/'artifacts').mkdir()
    path=tmp_path/'artifacts/weibo-year-probe.json'
    task=year.task('人机',datetime(2025,11,1,tzinfo=year.TZ),datetime(2025,12,1,tzinfo=year.TZ),0)
    payload={'requested_url':year.make_url(task),'http_status':200,'challenge':False,'login':False,'no_results':False,
             'posts':[{'id':'5238831956625175','text':'这些人机怎么突然跟我互关了','date_text':'2025年11月30日 23:58',
                       'date_title':'','likes':'1','comments':'评论','shares':'转发','truncated':False}]}
    imported=[]
    def save(records):
        imported.extend(copy.deepcopy(records))
        return {'imported_posts':len(records),'existing_posts':0}
    monkeypatch.setattr(year,'import_records',save)
    state={'imported_posts':0,'existing_posts':0}
    def run(modify=lambda value:None):
        modify(payload)
        path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
        year.seed_probe(state,('人机',))
        return state,imported
    return run,payload,path,state,imported


def test_seed_requires_explicit_original_year_and_retains_missing_metrics(probe):
    run,_,_,state,records=probe
    run()
    assert len(records)==state['probe_imported']==state['imported_posts']==1
    assert records[0]['publication']['published_date_shanghai']=='2025-11-30'
    assert records[0]['data_mode']=='real'
    meta=json.loads(records[0]['metadata'])
    assert 'comments' in meta['metrics_missing'] and 'shares' in meta['metrics_missing']
    run()
    assert len(records)==1


@pytest.mark.parametrize('field,value',[
    ('http_status',403),('http_status',429),('challenge',True),('login',True),('no_results',True),
    ('challenge',None),('login',0),('no_results','false')])
def test_seed_rejects_unsafe_or_unverified_response(probe,field,value):
    state,records=probe[0](lambda payload:payload.update({field:value}))
    assert not records and state['probe_skipped']=='unverified_source_or_response'


@pytest.mark.parametrize('change',[
    lambda url:url.replace('s.weibo.com','s.weibo.com.evil.test'),
    lambda url:url.replace('https:','http:'),
    lambda url:url+'&q=',
    lambda url:url+'#fragment',
    lambda url:url.replace('2025-11-01','2026-11-01'),
    lambda url:url.replace('page=1','page=2'),
])
def test_seed_rejects_wrong_or_ambiguous_request(probe,change):
    state,records=probe[0](lambda payload:payload.update(requested_url=change(payload['requested_url'])))
    assert not records and state['probe_skipped']=='unverified_source_or_response'


@pytest.mark.parametrize('date,reason',[
    ('11月30日 23:58','unknown_original_publication_year'),
    ('昨天 23:58','unknown_original_publication_year'),
    ('2025年12月01日 00:00','requested_slice_not_verified'),
    ('2025年10月31日 23:59','requested_slice_not_verified'),
    ('2026年11月30日 23:58','requested_slice_not_verified'),
])
def test_seed_does_not_guess_year_or_claim_wrong_requested_slice(probe,date,reason):
    state,records=probe[0](lambda payload:payload['posts'][0].update(date_text=date))
    assert not records and state['probe_skipped']==reason


def test_seed_rejects_entire_unverified_page(probe):
    def mixed(payload):
        payload['posts'].append({**payload['posts'][0],'id':'123','date_text':'2026年10月25日 12:00'})
    state,records=probe[0](mixed)
    assert not records and state['probe_skipped']=='requested_slice_not_verified'


def test_seed_rejects_malformed_json_without_import(probe):
    _,_,path,state,records=probe
    path.write_text('{',encoding='utf-8')
    year.seed_probe(state,('人机',))
    assert not records and state['probe_skipped']=='invalid_probe_artifact'


def test_seed_rejects_nonobject_posts(probe):
    state,records=probe[0](lambda payload:payload.update(posts=['not a post']))
    assert not records and state['probe_skipped']=='invalid_post_list'


def test_seed_still_requires_literal_body_match(probe):
    state,records=probe[0](lambda payload:payload['posts'][0].update(text='普通帖子，无检索词原文'))
    assert not records and state['probe_imported']==0
