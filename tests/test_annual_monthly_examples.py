"""Monthly drill-down uses synthetic frozen inputs; no database or lifecycle."""
from copy import deepcopy
import json

import pytest
from fastapi.testclient import TestClient

from backend import annual, store
from test_annual_cohort import CAMPAIGN, frozen_sources, mixed_sources, source


@pytest.mark.parametrize('scope', ['all', 'campaign'])
@pytest.mark.parametrize('month', [entry['month'] for entry in annual.months()])
def test_all_months_match_main_report_metrics(mixed_sources, scope, month):
    before = deepcopy((mixed_sources.rows, mixed_sources.catalog, mixed_sources.state))
    report = annual.report(scope)
    for definition in report['items']:
        detail = annual.monthly_examples(definition['id'], month, scope)
        cell = next(item for item in definition['monthly'] if item['month'] == month)
        assert {key: detail[key] for key in cell} == cell
        assert detail['cohort'] == report['cohort']
        assert detail['current_campaign_posts'] + detail['other_real_posts'] == detail['sample_posts']
        assert all(example['published_date_shanghai'].startswith(month) for example in detail['examples'])
        assert len(detail['examples']) == (detail['matched_posts'] or 0)
        if scope == 'campaign':
            assert detail['other_real_posts'] == 0
            assert all(example['current_campaign'] for example in detail['examples'])
    assert (mixed_sources.rows, mixed_sources.catalog, mixed_sources.state) == before


def test_unknown_denominator_is_not_zero_literal_hits(frozen_sources):
    empty = annual.monthly_examples('human', '2026-01')
    assert empty['sample_posts'] == 0
    assert all(empty[key] is None for key in ['matched_posts', 'occurrences', 'per_1000'])
    frozen_sources.rows = [source('ordinary', '2026-01-01', text='普通正文')]
    zero = annual.monthly_examples('human', '2026-01')
    assert zero['sample_posts'] == 1
    assert all(zero[key] == 0 for key in ['matched_posts', 'occurrences', 'per_1000'])
    assert empty['examples'] == zero['examples'] == []


def test_dedup_before_month_and_cohort_filter(frozen_sources):
    frozen_sources.rows = [
        source('same', '2026-01-01', batch=CAMPAIGN, collected_at='2026-10-25T00:00:00+08:00'),
        source('same', '2026-02-01', batch='legacy', collected_at='2026-10-26T00:00:00+08:00'),
    ]
    assert annual.monthly_examples('tea-first', '2026-01')['sample_posts'] == 0
    assert annual.monthly_examples('tea-first', '2026-01', 'campaign')['sample_posts'] == 0
    assert annual.monthly_examples('tea-first', '2026-02', 'campaign')['sample_posts'] == 0
    assert annual.monthly_examples('tea-first', '2026-02')['matched_posts'] == 1


def test_latest_eligible_duplicate_not_latest_ineligible(frozen_sources):
    frozen_sources.rows = [
        source('same', '2026-01-01', batch=CAMPAIGN, collected_at='2026-10-23T00:00:00+08:00'),
        source('same', '2027-01-01', collected_at='2026-10-24T00:00:00+08:00'),
        source('same', 'unknown', collected_at='2026-10-25T00:00:00+08:00'),
        source('same', '2026-02-01', metadata={'annual_excluded_reason': 'no_result_recommendation'}),
    ]
    result = annual.monthly_examples('tea-first', '2026-01', 'campaign')
    assert result['sample_posts'] == result['matched_posts'] == 1


@pytest.mark.parametrize('campaign_id', [None, '', ' ', 123, {}])
def test_unverifiable_campaign_never_falls_back_to_all(frozen_sources, campaign_id):
    frozen_sources.state['campaign_id'] = campaign_id
    frozen_sources.rows = [source('current', '2026-01-01', batch=CAMPAIGN)]
    selected = annual.monthly_examples('tea-first', '2026-01', 'campaign')
    assert selected['sample_posts'] == 0 and selected['matched_posts'] is None
    assert selected['cohort']['available'] is False
    assert '缺少年度任务标识' in selected['warning']
    assert annual.monthly_examples('tea-first', '2026-01')['sample_posts'] == 1


def test_order_limit_query_not_evidence_and_truncation(frozen_sources):
    frozen_sources.rows = [source(f'{n:03}', '2026-01-01', text='人机', batch=CAMPAIGN) for n in range(12)]
    frozen_sources.rows += [source('ordinary', '2026-01-01', text='普通正文')]
    frozen_sources.rows[-1]['query'] = '人机'
    frozen_sources.rows[-2]['text'] = 'x' * 705 + '人机'
    frozen_sources.rows[-2]['url'] = 'javascript:alert(1)'
    frozen_sources.rows[-2]['metadata'] = json.dumps({'body_truncated': True, 'published_precision': 'day'})
    frozen_sources.rows[-3]['metadata'] = json.dumps({'body_truncated': False})
    frozen_sources.rows[-4]['metadata'] = json.dumps({'body_truncated': 1})
    detail = annual.monthly_examples('human', '2026-01')
    assert detail['sample_posts'] == 13 and detail['matched_posts'] == detail['occurrences'] == 12
    assert detail['limit'] == len(detail['examples']) == 10
    assert [row['source_id'] for row in detail['examples']] == [f'{n:03}' for n in range(11, 1, -1)]
    first, second, third = detail['examples'][:3]
    assert first['text_truncated'] is True and len(first['text']) == 700 and first['url'] == ''
    assert first['body_truncated'] is True and first['published_precision'] == 'day'
    assert second['body_truncated'] is False and second['text_truncated'] is False
    assert third['body_truncated'] is None
    assert detail['current_campaign_posts'] == 12 and detail['other_real_posts'] == 1


@pytest.mark.parametrize('aliases,text,count', [
    (['甲乙', '乙丙丁戊己'], '甲乙丙丁戊己', 1),
    (['man'], 'woman human man MAN', 2),
    (['8+1'], '18+12 8+1', 1),
    (['i'], 'İ ı I i', 4),
    (['s'], 'ſ S s', 3),
    (['k'], 'K K k', 3),
    (['ß'], 'ss ß', 1),
])
def test_same_literal_rules_not_legacy_store_indices(frozen_sources, aliases, text, count):
    frozen_sources.catalog[0]['aliases'] = aliases
    frozen_sources.catalog[1]['aliases'] = aliases
    frozen_sources.rows = [source('literal', '2026-01-01', text=text)]
    for identity in ['tea-first', 'tea-second']:
        detail = annual.monthly_examples(identity, '2026-01')
        assert detail['matched_posts'] == 1 and detail['occurrences'] == count


def test_shanghai_boundary_days_and_clipped_months(frozen_sources):
    frozen_sources.rows = [source('left', '2025-10-25T16:00:00Z'),
                           source('right', '2026-10-25T15:59:59Z'),
                           source('outside', '2026-10-25T16:00:00Z'),
                           source('naive', '2026-10-25T14:00:00')]
    first = annual.monthly_examples('tea-first', '2025-10')
    last = annual.monthly_examples('tea-first', '2026-10')
    assert (first['start_date'], first['end_date'], first['sample_posts']) == ('2025-10-26', '2025-10-31', 1)
    assert (last['start_date'], last['end_date'], last['sample_posts']) == ('2026-10-01', '2026-10-25', 1)
    assert first['examples'][0]['published_date_shanghai'] == '2025-10-26'


@pytest.mark.parametrize('meme_id,month,scope,error', [
    ('human', '2025-09', 'all', ValueError), ('human', '2026-11', 'all', ValueError),
    ('human', '2026-1', 'all', ValueError), ('human', '2026-13', 'all', ValueError),
    ('human', '', 'all', ValueError), ('human', None, 'all', ValueError),
    ('human', '2026-01', 'ALL', ValueError), ('human', '2026-01', None, ValueError),
    ('missing', '2026-01', 'all', annual.UnknownAnnualDefinition),
])
def test_invalid_selector_does_not_read_state_or_rows(frozen_sources, monkeypatch, meme_id, month, scope, error):
    def forbidden():
        pytest.fail('invalid selector must not read state/rows')
    monkeypatch.setattr(annual, '_rows', forbidden)
    monkeypatch.setattr(annual, '_state', forbidden)
    with pytest.raises(error):
        annual.monthly_examples(meme_id, month, scope)


def test_one_read_each_and_no_cached_snapshot(mixed_sources, monkeypatch):
    calls = []
    monkeypatch.setattr(annual, '_rows', lambda: (calls.append('rows'), mixed_sources.rows)[1])
    monkeypatch.setattr(annual, '_state', lambda: (calls.append('state'), (mixed_sources.state, None))[1])
    first = annual.monthly_examples('human', '2026-01')
    assert calls == ['state', 'rows']
    mixed_sources.rows.append(source('new', '2026-01-10', text='人机'))
    calls.clear()
    second = annual.monthly_examples('human', '2026-01')
    assert calls == ['state', 'rows'] and second['matched_posts'] == first['matched_posts'] + 1
    assert '独立读取' in second['methodology'] and '按上海发表日期及源ID降序' in second['methodology']


def test_read_only_http_contract_without_lifecycle(mixed_sources, monkeypatch):
    from backend import semantics
    from backend.main import app
    monkeypatch.setattr(semantics, 'configuration', lambda: pytest.fail('must not read credentials'))
    client = TestClient(app)
    try:
        for scope in ['all', 'campaign']:
            response = client.get('/api/annual/examples', params={'meme_id': 'tea-first', 'month': '2025-11', 'cohort': scope})
            assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
            assert response.json()['cohort']['scope'] == scope
        base = {'meme_id': 'tea-first', 'month': '2025-11'}
        assert client.get('/api/annual/examples', params=base).json()['cohort']['scope'] == 'all'
        for values, status in [({}, 422), ({**base, 'month': '2026-13'}, 422),
                               ({**base, 'meme_id': 'missing'}, 404), ({**base, 'cohort': 'bad'}, 422)]:
            assert client.get('/api/annual/examples', params=values).status_code == status
        assert client.post('/api/annual/examples', json=base).status_code == 405
    finally:
        client.close()
