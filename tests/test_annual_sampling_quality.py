"""Sampling quality uses synthetic report inputs only; never read DB/state files."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from backend import annual
from test_annual_cohort import CAMPAIGN, frozen_sources, source


def test_quality_recomputes_each_scope_after_dedup_and_eligibility(frozen_sources):
    # Include both 1/5 boundaries and 6/7 exclusions; unrelated posts still count.
    for day, count, batch, text in [
        ('2025-10-26', 1, 'legacy', '绿茶'),
        ('2025-10-31', 5, CAMPAIGN, '绿茶'),
        ('2025-11-01', 6, 'legacy', '人机'),
        ('2025-11-30', 1, CAMPAIGN, '绿茶'),
        ('2025-12-07', 2, CAMPAIGN, '普通正文'),
        ('2026-10-24', 1, CAMPAIGN, '普通正文'),
        ('2026-10-25', 6, CAMPAIGN, '绿茶'),
        ('2026-10-25', 1, 'legacy', '人机'),
    ]:
        frozen_sources.rows.extend(source(f'{day}-{batch}-{i}', day, text, batch)
                                   for i in range(count))
    frozen_sources.rows.extend([
        source('2026-10-25-synthetic-annual-campaign-0', '2025-10-27',
               collected_at='2026-10-25T00:00:00+08:00'),
        source('before', '2025-10-25', batch=CAMPAIGN),
        source('after', '2026-10-31', batch=CAMPAIGN),
        source('unknown', None, batch=CAMPAIGN),
        source('recommendation', '2025-12-31', batch=CAMPAIGN,
               metadata={'annual_excluded_reason': 'no_result_recommendation'}),
    ])
    before = deepcopy((frozen_sources.rows, frozen_sources.catalog, frozen_sources.state))
    for scope, n, days, low_days, end_posts, evidence in [
        ('all', 23, 7, 5, 13, 3), ('campaign', 15, 5, 4, 12, 2),
    ]:
        result = annual.report(scope)
        quality = result['summary']['sampling_quality']
        assert result['summary']['sample_posts'] == n
        assert quality['days_without_samples'] == 365 - days
        assert quality['days_without_samples'] == sum(value is None for value in result['daily_sample_posts'])
        assert quality['days_with_1_to_5_posts'] == low_days
        assert quality['month_slice_end_sample_posts'] == end_posts
        assert quality['month_slice_end_sample_share'] == pytest.approx(end_posts / n)
        assert quality['items_with_literal_evidence'] == evidence
        assert quality['items_with_literal_evidence'] == sum(item['matched_posts'] > 0 for item in result['items'])
        ends = quality['month_slice_ends']
        assert len(ends) == 13
        assert ends[0] == {'month': '2025-10', 'end_date': '2025-10-31', 'sample_posts': 5,
                           'share_of_month': 5 / (6 if scope == 'all' else 5)}
        assert ends[-1] == {'month': '2026-10', 'end_date': '2026-10-25',
                            'sample_posts': 7 if scope == 'all' else 6,
                            'share_of_month': 7 / 8 if scope == 'all' else 6 / 7}
        # A month with samples but no sampled end day retains an unknown end day.
        assert ends[2] == {'month': '2025-12', 'end_date': '2025-12-31',
                           'sample_posts': None, 'share_of_month': None}
        assert result['daily_sample_posts'][result['dates'].index('2025-12-31')] is None
        assert '按缺口定向补样' in result['methodology']
        assert '每千样本帖含词帖数' in result['methodology']
    assert (frozen_sources.rows, frozen_sources.catalog, frozen_sources.state) == before


@pytest.mark.parametrize('scope', ['all', 'campaign'])
def test_every_month_slice_end_includes_partial_final_month(frozen_sources, scope):
    for index, month in enumerate(annual.months(), start=1):
        frozen_sources.rows.extend(source(f'{index}-{i}', month['end_date'], batch=CAMPAIGN)
                                   for i in range(index))
    result = annual.report(scope)
    quality = result['summary']['sampling_quality']
    assert quality['days_without_samples'] == 352
    assert quality['days_with_1_to_5_posts'] == 5
    assert quality['month_slice_end_sample_posts'] == 91
    assert quality['month_slice_end_sample_share'] == 1
    assert [end['sample_posts'] for end in quality['month_slice_ends']] == list(range(1, 14))
    assert all(end['share_of_month'] == 1 for end in quality['month_slice_ends'])
    assert [end['end_date'] for end in quality['month_slice_ends']] == [month['end_date'] for month in result['months']]


@pytest.mark.parametrize('unavailable_campaign', [False, True])
def test_empty_scope_has_no_sparse_days_and_unknown_shares(frozen_sources, unavailable_campaign):
    if unavailable_campaign:
        frozen_sources.state['campaign_id'] = None
        frozen_sources.rows = [source('legacy', '2025-10-31')]
    result = annual.report('campaign')
    quality = result['summary']['sampling_quality']
    assert result['summary']['sample_posts'] == 0
    assert quality['days_without_samples'] == 365
    assert quality['days_with_1_to_5_posts'] == 0
    assert quality['month_slice_end_sample_posts'] == 0
    assert quality['month_slice_end_sample_share'] is None
    assert quality['items_with_literal_evidence'] == 0
    assert all(end['sample_posts'] is end['share_of_month'] is None for end in quality['month_slice_ends'])
    assert all(value is None for value in result['daily_sample_posts'])
    assert all(item['matched_posts'] is None for item in result['items'])


def test_no_sampled_ends_is_zero_concentration_not_zero_day_or_platform_count(frozen_sources):
    frozen_sources.rows = [source('ordinary', '2025-10-26', text='普通正文')]
    frozen_sources.rows[0]['query'] = '绿茶 人机'  # Queries alone are not literal evidence.
    result = annual.report()
    quality = result['summary']['sampling_quality']
    assert quality['days_without_samples'] == 364
    assert quality['days_with_1_to_5_posts'] == 1
    assert quality['month_slice_end_sample_posts'] == quality['month_slice_end_sample_share'] == 0
    assert quality['items_with_literal_evidence'] == 0
    assert quality['month_slice_ends'][0]['sample_posts'] is None
    assert quality['month_slice_ends'][0]['share_of_month'] is None
    assert all(item['matched_posts'] == 0 for item in result['items'])


@pytest.mark.parametrize('scope', ['all', 'campaign'])
def test_api_quality_uses_one_rows_and_state_snapshot_per_request(frozen_sources, monkeypatch, scope):
    from backend.main import app

    reads = {'rows': 0, 'state': 0}
    frozen_sources.rows = [source('current', '2025-10-31', batch=CAMPAIGN),
                          source('legacy', '2025-10-26', text='人机')]

    def rows():
        reads['rows'] += 1
        assert reads['rows'] == 1, 'quality must not reread rows'
        return frozen_sources.rows

    def state():
        reads['state'] += 1
        assert reads['state'] == 1, 'quality must not reread state'
        return frozen_sources.state, None

    monkeypatch.setattr(annual, '_rows', rows)
    monkeypatch.setattr(annual, '_state', state)
    # No TestClient context: never run application lifecycle.
    response = TestClient(app).get(f'/api/annual?cohort={scope}')
    assert response.status_code == 200
    result = response.json()
    assert reads == {'rows': 1, 'state': 1}
    assert result['cohort']['scope'] == scope
    assert result['summary']['sampling_quality']['month_slice_end_sample_posts'] == 1
    assert result['summary']['sampling_quality']['month_slice_end_sample_share'] == (0.5 if scope == 'all' else 1)
    assert result['summary']['sampling_quality']['items_with_literal_evidence'] == (3 if scope == 'all' else 2)
