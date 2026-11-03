"""Annual eligibility decodes metadata once per row, never caches across requests."""
from copy import deepcopy
import json

import pytest

from backend import annual


@pytest.mark.parametrize('cohort', ['all', 'campaign'])
@pytest.mark.parametrize('operation', ['report', 'examples'])
def test_metadata_reused_without_mutating_rows_or_changing_complete_output(monkeypatch, cohort, operation):
    raw = [
        {'id': 'one', 'source_id': 'one', 'text': '人机', 'url': 'https://example.org/one',
         'published_at': None, 'collected_at': '2026-10-27', 'batch': 'other', 'query': '人机',
         'metadata': json.dumps({'published_date_shanghai': '2026-10-01', 'annual_campaign': 'test',
                                 'published_precision': 'day', 'body_truncated': True})},
        {'id': 'two', 'source_id': 'two', 'text': '普通正文', 'url': '',
         'published_at': '2026-10-02', 'collected_at': '2026-10-26', 'batch': 'other', 'query': '',
         'metadata': json.dumps({'time_original': '2026-10-02'})},
    ]
    pristine = deepcopy(raw)
    monkeypatch.setattr(annual, '_rows', lambda: raw)
    monkeypatch.setattr(annual, '_state', lambda: ({'campaign_id': 'test'}, None))
    original_loads = json.loads
    counts = []

    def loads(value, *args, **kwargs):
        if value in {row['metadata'] for row in raw}:
            counts.append(value)
        return original_loads(value, *args, **kwargs)

    monkeypatch.setattr(annual.json, 'loads', loads)
    selected, *_ = annual._sample_rows(cohort)
    assert len(counts) == len(raw) == 2
    assert all(isinstance(row['metadata'], str) for row in selected)
    assert raw == pristine
    counts.clear()
    call = (lambda: annual.report(cohort)) if operation == 'report' else (
        lambda: annual.monthly_examples('m001', '2026-10', cohort))
    actual = call()
    # The one displayed example is decoded for rendering (and body_truncated
    # in monthly drill-down); the other 68k-style input rows are not retained
    # as expanded metadata dicts or decoded repeatedly during qualification.
    assert len(counts) == len(raw) + (1 if operation == 'report' else 2)
    assert raw == pristine
    # Independent representation oracle: readers historically accept dict metadata.
    monkeypatch.setattr(annual, '_rows', lambda: [dict(row, metadata=original_loads(row['metadata'])) for row in raw])
    expected = call()
    actual.pop('generated_at')
    expected.pop('generated_at')
    assert json.dumps(actual) == json.dumps(expected)
    assert actual['items'][0]['examples'][0]['published_precision'] == 'day' if operation == 'report' else actual['examples'][0]['body_truncated'] is True
    # No cross-request row cache: changing source metadata changes cohort/date.
    raw[0]['metadata'] = json.dumps({'published_date_shanghai': '2026-09-01', 'annual_campaign': 'other'})
    monkeypatch.setattr(annual, '_rows', lambda: raw)
    following = call()
    if cohort == 'campaign':
        assert following['summary']['sample_posts'] == 0 if operation == 'report' else following['sample_posts'] == 0
    else:
        assert following['items'][0]['examples'][0]['published_date_shanghai'] == '2026-09-01' if operation == 'report' else following['matched_posts'] == 0


@pytest.mark.parametrize('metadata', ['{invalid', '[]', 'null', '42', None, {'published_precision': 'day'}])
def test_invalid_and_object_metadata_keep_existing_eligibility(monkeypatch, metadata):
    row = {'id': 'one', 'source_id': 'one', 'text': '人机', 'url': '',
           'published_at': '2026-10-01', 'collected_at': '2026-10-27',
           'batch': 'other', 'query': '', 'metadata': metadata}
    pristine = deepcopy(row)
    monkeypatch.setattr(annual, '_rows', lambda: [row])
    monkeypatch.setattr(annual, '_state', lambda: ({}, None))
    result = annual.monthly_examples('m001', '2026-10')
    assert result['sample_posts'] == result['matched_posts'] == result['occurrences'] == 1
    assert result['examples'][0]['published_date_shanghai'] == '2026-10-01'
    assert row == pristine
