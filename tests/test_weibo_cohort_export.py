"""Synthetic export fixtures only; never read/write the production database."""
import copy
import hashlib
import json
import zipfile

import pytest

from backend import annual, store
from scripts import export_weibo_year as exporter
from scripts.validate_weibo_year_export import validate


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Production DB access is forbidden')
    monkeypatch.setattr(store, 'connect', forbidden)
    monkeypatch.setattr(store, 'init_db', forbidden)
    rows = []
    for source_id, day, text, batch, meta in (
        ('1001', '2026-01-02', '人机', 'test-campaign', {}),
        ('1002', '2026-02-03', '人机', 'legacy', {}),
        ('1003', '2026-03-04', '天龙人', 'legacy', {'annual_campaign': 'test-campaign'}),
    ):
        rows.append({'id': source_id, 'source_id': source_id, 'text': text, 'batch': batch,
                     'metadata': json.dumps(meta), 'published_at': day + 'T12:00:00+08:00',
                     'collected_at': '2026-10-26T00:00:00+08:00', 'query': '=test-fixture',
                     'url': 'https://m.weibo.cn/detail/' + source_id})
    state = {'campaign_id': 'test-campaign', 'start_date': '2025-10-26', 'end_date': '2026-10-25',
             'status': 'paused', 'tasks': [], 'keywords': [{'keyword': f'fixture-{n}', 'meme_ids': ['m001']} for n in range(143)]}
    calls = {'rows': 0, 'state': 0}
    def load_rows():
        calls['rows'] += 1
        return rows
    def load_state():
        calls['state'] += 1
        return state, None
    monkeypatch.setattr(annual, '_rows', load_rows)
    monkeypatch.setattr(annual, '_state', load_state)
    monkeypatch.setattr(exporter, 'ROOT', tmp_path)
    return tmp_path, rows, calls, load_rows, load_state


def test_dual_cohort_export_and_validation_use_one_snapshot(frozen):
    root, rows, calls, load_rows, load_state = frozen
    before = copy.deepcopy(rows)
    exporter.main()
    assert calls == {'rows': 1, 'state': 1}
    assert annual._rows is load_rows and annual._state is load_state
    assert rows == before
    bundle, = (root / 'artifacts' / 'weibo-year').glob('*.zip')
    result = validate(bundle)
    assert result['posts'] == 3 and result['campaign_posts'] == 2
    assert result['cohort_monthly_rows_verified'] == 3900
    assert result['sha256_verified'] == 7
    with zipfile.ZipFile(bundle) as archive:
        index = archive.read('weibo-year/post-index.csv').decode('utf-8-sig')
        assert "'=test-fixture" in index  # spreadsheet formula protection still applies


def test_frozen_loaders_restore_when_second_report_fails(frozen, monkeypatch):
    _, _, calls, load_rows, load_state = frozen
    report = annual.report
    def failure(cohort='all'):
        if cohort == 'campaign':
            raise RuntimeError('fixture failure')
        return report(cohort=cohort)
    monkeypatch.setattr(annual, 'report', failure)
    with pytest.raises(RuntimeError, match='fixture failure'):
        exporter.frozen_reports()
    assert calls == {'rows': 1, 'state': 1}
    assert annual._rows is load_rows and annual._state is load_state


@pytest.mark.parametrize('kind', ['month-denominator', 'foreign-example', 'wrong-scope', 'csv-value'])
def test_validator_rejects_consistent_hashes_but_inconsistent_cohorts(frozen, kind):
    root, _, _, _, _ = frozen
    exporter.main()
    original, = (root / 'artifacts' / 'weibo-year').glob('*.zip')
    with zipfile.ZipFile(original) as archive:
        blobs = {name: archive.read(name) for name in archive.namelist()}
    prefix = 'weibo-year/'
    manifest = json.loads(blobs[prefix + 'manifest.json'])
    filename = 'campaign-annual-report.json'
    value = json.loads(blobs[prefix + filename])
    if kind == 'month-denominator':
        value['months'][3]['sample_posts'] = 999
    elif kind == 'foreign-example':
        value['items'][0]['examples'][0]['source_id'] = '1002'
    elif kind == 'wrong-scope':
        value['cohort']['scope'] = 'all'
    else:
        filename = 'campaign-monthly-comparison.csv'
    if kind == 'csv-value':
        blobs[prefix + filename] = blobs[prefix + filename].replace(b',1,1,1,1000.0,', b',99,1,1,1000.0,', 1)
        assert b',99,' in blobs[prefix + filename]
    else:
        blobs[prefix + filename] = json.dumps(value, ensure_ascii=False).encode('utf-8')
    manifest['sha256'][filename] = hashlib.sha256(blobs[prefix + filename]).hexdigest()
    blobs[prefix + 'manifest.json'] = json.dumps(manifest).encode('utf-8')
    changed = root / ('invalid-' + kind + '.zip')
    with zipfile.ZipFile(changed, 'w') as archive:
        for name, body in blobs.items():
            archive.writestr(name, body)
    with pytest.raises(AssertionError):
        validate(changed)
