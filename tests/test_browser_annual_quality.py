"""Focused offline checks for annual quality acceptance, never access live data."""
from copy import deepcopy
from types import SimpleNamespace
import socket
import subprocess

import pytest

from scripts import browser_weibo_year as subject


@pytest.fixture(autouse=True)
def no_network_or_process(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail('Quality unit tests must not access network or launch browsers')
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)


def snapshot(scope='all', last_posts=1000):
    # Partial first/last months; thin counts include 1 and 5, but not 6/null.
    total = 12 + last_posts
    return {
        'dates': ['2026-01-29', '2026-01-30', '2026-01-31', '2026-02-01', '2026-02-02', '2026-02-03'],
        'daily_sample_posts': [None, 1, 5, 6, None, last_posts],
        'months': [
            {'month': '2026-01', 'start_date': '2026-01-29', 'end_date': '2026-01-31',
             'days': 3, 'sample_posts': 6, 'current_campaign_posts': 6, 'other_real_posts': 0},
            {'month': '2026-02', 'start_date': '2026-02-01', 'end_date': '2026-02-03',
             'days': 3, 'sample_posts': 6 + last_posts, 'current_campaign_posts': 6 + last_posts, 'other_real_posts': 0}],
        'items': [{'matched_posts': count, 'occurrences': 99, 'examples': []} for count in [None, 0, 1, 5]],
        'summary': {'sample_posts': total, 'days_with_samples': 4,
                    'current_campaign_posts': total, 'other_real_posts': 0,
                    'sampling_quality': {
                        'days_without_samples': 2, 'days_with_1_to_5_posts': 2,
                        'month_slice_end_sample_posts': 5 + last_posts,
                        'month_slice_end_sample_share': (5 + last_posts) / total,
                        'month_slice_ends': [
                            {'month': '2026-01', 'end_date': '2026-01-31', 'sample_posts': 5, 'share_of_month': 5 / 6},
                            {'month': '2026-02', 'end_date': '2026-02-03', 'sample_posts': last_posts,
                             'share_of_month': last_posts / (6 + last_posts)}],
                        'items_with_literal_evidence': 2}},
        'cohort': {'scope': scope, 'all_sample_posts': total, 'current_campaign_posts': total, 'other_real_posts': 0},
        'campaign': {'id': 'offline'}, 'generated_at': f'offline-{scope}-{last_posts}',
    }


def response(body):
    return SimpleNamespace(url=f"{subject.URL}/api/annual?cohort={body['cohort']['scope']}",
                           status=200, json=lambda: body)


def test_raw_series_recompute_does_not_consume_claimed_quality():
    body = snapshot()
    expected = body['summary'].pop('sampling_quality')
    assert subject.recompute_sampling_quality(body) == expected


@pytest.mark.parametrize('field', [
    'days_without_samples', 'days_with_1_to_5_posts', 'month_slice_end_sample_posts',
    'month_slice_end_sample_share', 'items_with_literal_evidence',
])
def test_capture_response_rejects_corrupt_quality_fields(field):
    body = snapshot()
    body['summary']['sampling_quality'][field] += 1
    diagnostic = subject.Diagnostics()
    with pytest.raises(AssertionError, match=f'sampling_quality.{field}'):
        subject.capture_response(response(body), diagnostic)
    assert diagnostic.api_reads == diagnostic.payloads == []


@pytest.mark.parametrize('field,value', [
    ('month', '2026-03'), ('end_date', '2026-02-28'),
    ('sample_posts', 999), ('share_of_month', 1.0),
])
def test_capture_response_checks_each_month_end_field(field, value):
    body = snapshot()
    body['summary']['sampling_quality']['month_slice_ends'][-1][field] = value
    with pytest.raises(AssertionError, match='sampling_quality.month_slice_ends'):
        subject.capture_response(response(body), subject.Diagnostics())


def test_missing_end_is_null_not_last_sampled_day_or_zero():
    body = snapshot()
    body['daily_sample_posts'][-1] = None
    body['summary'].update(sample_posts=12, days_with_samples=3)
    body['months'][-1]['sample_posts'] = 6
    expected = subject.recompute_sampling_quality(body)
    assert expected['days_without_samples'] == 3
    assert expected['month_slice_end_sample_posts'] == 5
    assert expected['month_slice_end_sample_share'] == 5 / 12
    assert expected['month_slice_ends'][-1] == {
        'month': '2026-02', 'end_date': '2026-02-03', 'sample_posts': None, 'share_of_month': None}
    body['summary']['sampling_quality'] = expected
    assert subject.quality_dom_text(body)['rows'][-1] == '2026-02 · 2026-02-03：无已入库样本（未知，不是零微博）'
    body['summary']['sampling_quality']['month_slice_ends'][-1]['sample_posts'] = 0
    with pytest.raises(AssertionError, match='sampling_quality.month_slice_ends'):
        subject.assert_sampling_quality(body)


def test_empty_scope_preserves_unknown_shares_and_excludes_thin_days():
    body = snapshot()
    body['daily_sample_posts'] = [None] * 6
    body['summary'].update(sample_posts=0, days_with_samples=0)
    for month in body['months']:
        month['sample_posts'] = None
    body['items'] = [{'matched_posts': None}, {'matched_posts': 0}]
    expected = subject.recompute_sampling_quality(body)
    assert expected['days_without_samples'] == 6
    assert expected['days_with_1_to_5_posts'] == expected['items_with_literal_evidence'] == 0
    assert expected['month_slice_end_sample_posts'] == 0
    assert expected['month_slice_end_sample_share'] is None
    assert all(row['sample_posts'] is None and row['share_of_month'] is None for row in expected['month_slice_ends'])
    body['summary']['sampling_quality'] = expected
    assert '占所选范围样本 未知' in subject.quality_dom_text(body)['lines'][1]


@pytest.mark.parametrize('mutation', ['daily_length', 'duplicate_date', 'monthly_total', 'monthly_end', 'summary_total'])
def test_inconsistent_raw_series_cannot_pass_quality_checks(mutation):
    body = snapshot()
    if mutation == 'daily_length':
        body['daily_sample_posts'].pop()
    elif mutation == 'duplicate_date':
        body['dates'][0] = body['dates'][1]
    elif mutation == 'monthly_total':
        body['months'][0]['sample_posts'] += 1
    elif mutation == 'monthly_end':
        body['months'][-1]['end_date'] = '2026-02-28'
    else:
        body['summary']['sample_posts'] += 1
    with pytest.raises(AssertionError):
        subject.assert_sampling_quality(body)


def test_capture_response_accepts_independent_growing_scope_snapshots():
    diagnostic = subject.Diagnostics()
    bodies = [snapshot('all', 1000), snapshot('campaign', 1200), snapshot('campaign', 1500), snapshot('all', 2000)]
    originals = deepcopy(bodies)
    for body in bodies:
        subject.capture_response(response(body), diagnostic)
    assert bodies == originals
    assert [row['summary']['sample_posts'] for row in diagnostic.api_reads] == [1012, 1212, 1512, 2012]
    assert all(row['sampling_quality_recomputed'] == row['summary']['sampling_quality'] for row in diagnostic.api_reads)


def test_dom_format_uses_payload_scope_commas_and_two_decimal_percentages():
    expected = subject.quality_dom_text(snapshot('campaign'))
    assert expected['heading'] == '当前范围采样质量 · 仅本任务已观察样本（同一报告快照）'
    assert expected['lines'] == [
        '缺样日期 2 / 6 天（无已入库样本，不是零微博）；仅有1–5帖日期 2 天（不含缺样日）。',
        '2个月片段末日合计样本 1,005 条，占所选范围样本 99.31%（首尾按部分月片段末日）。',
        '有字面证据条目 2 / 4（词形命中，不等于梗义或检索覆盖）。',
    ]
    assert expected['rows'] == [
        '2026-01 · 2026-01-31：5 条样本 · 占该月片段 83.33%',
        '2026-02 · 2026-02-03：1,000 条样本 · 占该月片段 99.40%',
    ]
