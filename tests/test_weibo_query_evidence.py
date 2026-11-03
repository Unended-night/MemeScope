"""A query response is not automatically a visible-body hit."""
import copy
from scripts.audit_weibo_query_evidence import analyze


def receipt():
    return {'url':'https://s.weibo.com/weibo?q=man','observed_at':'2026-10-26T02:00:00+08:00',
            'result':{'http_status':200,'challenge':False,'login':False,'no_results':False,
                      'posts':[{'id':'1','text':'a man','date_text':'10月25日 23:59'},
                               {'id':'2','text':'a woman','date_text':'10月25日 23:58'}]}}


def test_query_metadata_does_not_count_and_ascii_boundaries_hold():
    report=analyze([('one',receipt())])
    assert not report['issues']
    row=report['queries'][0]
    assert row['visible_body_observations']==row['in_year_observations']==2
    assert row['queried_literal_observations']==row['unique_queried_literal_sources']==1


def test_recommendations_unknown_dates_and_outside_year_do_not_count():
    normal=receipt();normal['result']['posts'].extend([
        {'id':'3','text':'man','date_text':'2025年10月25日 23:59'},
        {'id':'4','text':'man','date_text':'date unavailable'}])
    recommendation=receipt();recommendation['result']['no_results']=True
    report=analyze([('normal',normal),('recommendation',recommendation)])
    counts=report['counts']
    assert counts['queried_literal_observations']==1
    assert counts['no_result_pages']==1 and counts['ignored_recommendation_cards']==2
    assert counts['unknown_date']==1 and counts['outside_year']==1


def test_duplicate_observations_do_not_duplicate_unique_sources():
    report=analyze([('one',receipt()),('two',receipt())])
    row=report['queries'][0]
    assert row['queried_literal_observations']==2 and row['unique_queried_literal_sources']==1


def test_source_observation_year_not_requested_scope_controls_yearless_date():
    value=receipt();value['url']+='&timescope=custom:2025-10-26-0:2025-11-01-0'
    value['result']['posts']=[{'id':'1','text':'man','date_text':'10月25日 23:59'}]
    report=analyze([('one',value)])
    assert report['counts']['in_year_observations']==1
    # Requested Oct2025 would be outside annual window for day25; observed2026 is inside.


def test_unverified_response_is_reported_as_issue():
    value=receipt();value['result']['http_status']=403
    report=analyze([('one',value)])
    assert not report['queries'] and report['issues'][0]['receipt']=='one'


def test_each_receipt_retains_scope_and_exact_matching_source_ids():
    first=receipt();first['url']+='&timescope=custom:2026-10-01-0:2026-10-26-0'
    report=analyze([('one',first),('two',receipt())])
    evidence=report['queries'][0]['receipt_evidence']
    assert len(evidence)==2
    assert evidence[0]['requested_timescope']=='custom:2026-10-01-0:2026-10-26-0'
    assert evidence[0]['requested_url']==first['url']
    assert evidence[0]['matched_source_ids']==evidence[1]['matched_source_ids']==['1']
    assert report['queries'][0]['unique_queried_literal_sources']==1
    assert evidence[1]['requested_timescope'] is None


def test_recommendation_receipt_has_explicit_zero_literal_evidence():
    value=receipt();value['result']['no_results']=True
    evidence=analyze([('one',value)])['queries'][0]['receipt_evidence'][0]
    assert evidence['queried_literal_observations']==0
    assert evidence['in_year_observations']==0 and evidence['matched_source_ids']==[]
    assert evidence['ignored_recommendation_cards']==2


def test_malformed_later_card_cannot_partially_increment_audit():
    bad=copy.deepcopy(receipt());bad['result']['posts'].append('not a post object')
    report=analyze([('good',receipt()),('bad',bad)])
    assert report['counts']['responses']==1
    assert report['counts']['visible_body_observations']==2
    assert len(report['queries'][0]['receipt_evidence'])==1
    assert report['issues'][0]['receipt']=='bad'


def test_yearless_dates_use_shanghai_observation_year_not_offset_year():
    value=receipt();value['observed_at']='2026-12-31T20:00:00+00:00'
    value['result']['posts']=[{'id':'1','text':'man','date_text':'01月01日 00:01'}]
    report=analyze([('one',value)])
    assert report['counts']['outside_year']==1 and report['counts']['in_year_observations']==0
    assert report['queries'][0]['receipt_evidence'][0]['observed_at']=='2027-01-01T04:00:00+08:00'
