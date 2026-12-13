"""Annual tests use only isolated SQLite/JSON fixtures; no collection or credentials."""
import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from backend import annual, store
from backend.weibo_aliases import alias_evidence, effective_aliases


@pytest.fixture()
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'annual.sqlite3')
    monkeypatch.setattr(annual, 'STATE_PATH', tmp_path / 'state.json')
    store.init_db()
    return tmp_path


def insert(identity, text='人机', when='2026-10-01T12:00:00+08:00', platform='wb', mode='real', kind='post', **metadata):
    raw = {'source_id': identity, 'id': identity, 'text': text, 'published_at': when,
           'url': f'https://weibo.com/detail/{identity}', 'kind': kind, 'query': '人机'}
    if kind == 'comment':
        raw['comment_id'] = identity
    store.import_records([(raw, '')], platform, mode=mode, batch='legacy-batch')
    if metadata:
        with store.connect() as con:
            row = con.execute('SELECT id,metadata FROM records WHERE source_id=?', (identity,)).fetchone()
            previous = json.loads(row['metadata'])
            con.execute('UPDATE records SET metadata=? WHERE id=?', (json.dumps(previous | metadata), row['id']))


def state(tasks=(), **extra):
    value = {'campaign_id': 'annual-test', 'start_date': '2025-10-26', 'end_date': '2026-10-25',
             'status': 'running', 'keywords': [{'keyword': '人机', 'meme_ids': ['m001']}], 'tasks': list(tasks), **extra}
    annual.STATE_PATH.write_text(json.dumps(value), encoding='utf-8')
    return value


def task(start='2025-10-26', end='2025-10-31', status='visible_end', pages=1, **extra):
    return {'keyword': '人机', 'start_date': start, 'end_date': end, 'status': status, 'pages': pages, **extra}


def test_full_calendar_and_missing_state_preserve_150_definitions(isolated):
    result = annual.report()
    assert result['days'] == 365 and len(result['dates']) == 365
    assert len(result['months']) == 13 and sum(month['days'] for month in result['months']) == 365
    assert result['months'][0]['days'] == 6 and result['months'][-1]['days'] == 25
    assert result['dates'][0] == '2025-10-26' and result['dates'][-1] == '2026-10-25'
    assert result['catalog_count'] == 150 and result['unique_names'] == 139
    assert len(result['items']) == 150 and len({item['id'] for item in result['items']}) == 150
    assert all(item['matched_posts'] is None for item in result['items'])
    assert all(value is None for value in result['daily_sample_posts'])
    assert all(month['sample_posts'] is None for month in result['months'])
    assert result['warning'] and not result['query_plan_available']
    assert not result['campaign']['window_complete']


def test_shanghai_boundaries_platform_kind_and_mode(isolated):
    insert('first', when='2025-10-25T16:00:00Z')
    insert('last', when='2026-10-25T15:59:59Z')
    insert('before', when='2025-10-25T15:59:59Z')
    insert('after', when='2026-10-25T16:00:00Z')
    insert('unknown', when=None)
    insert('naive-clock', when='2026-10-01T13:00:00')
    insert('demo', mode='demo')
    insert('bili', platform='bili')
    insert('comment', kind='comment')
    result = annual.report()
    assert result['summary']['sample_posts'] == 2
    assert result['summary']['excluded'] == {'unknown_date': 2, 'outside_window': 2}
    item = result['items'][0]
    assert item['daily_posts'][0] == 1 and item['daily_posts'][-1] == 1
    assert item['monthly'][1]['matched_posts'] is None


def test_calendar_precision_and_metadata_date(isolated):
    insert('calendar', when='2026-01-01')
    insert('explicit', when=None, published_date_shanghai='2025-11-30', published_precision='day')
    insert('invalid', when=None, published_date_shanghai='2026-02-30')
    result = annual.report()
    assert result['summary']['sample_posts'] == 2
    assert annual.published_day({'published_at': '2026-10-25T20:00:00-04:00'}) == date(2026, 10, 26)
    assert annual.published_day({'published_at': '2026-10-01T00:00:00', 'metadata': '{}'}) is None


def test_same_source_dedup_and_shared_definitions_not_totalled(isolated):
    insert('tea', text='绿茶绿茶')
    insert('tea', text='绿茶绿茶')
    insert('other', text='正常说明')
    result = annual.report()
    entries = [item for item in result['items'] if item['name'] == '绿茶']
    assert len(entries) == 2
    assert all(item['matched_posts'] == 1 and item['occurrences'] == 2 for item in entries)
    assert all(item['per_1000'] == 500 for item in entries)
    assert result['summary']['sample_posts'] == 2
    assert result['summary']['matched_posts'] == 1 and result['summary']['occurrences'] == 2
    assert result['items'][0]['monthly'][-1]['matched_posts'] == 0  # sample-only zero, not global zero
    assert result['items'][0]['monthly'][0]['matched_posts'] is None


def test_independent_alias_matching_longest_nonoverlap_and_ascii_boundaries():
    assert annual._spans(annual._pattern(['man']), 'woman human manifest') == []
    assert len(annual._spans(annual._pattern(['man', 'MAN']), 'man MAN')) == 2
    assert len(annual._spans(annual._pattern(['唐', '唐人', '唐完了']), '唐完了 唐人 唐')) == 3
    assert len(annual._spans(annual._pattern(['8+1']), '18+12 8+1')) == 1
    assert annual._spans(annual._pattern(['甲乙', '乙丙丁戊己']), '甲乙丙丁戊己') == [(1, 6)]


def test_prefilter_preserves_unicode_ignorecase_and_ascii_boundaries():
    for alias in ['i', 'I', 'İ', 'ı', 's', 'ſ', 'k', 'K', 'ß', '人机']:
        for text in ['İ ı I i', 'ſ S s', 'K K k', 'ß ẞ', '人机', '完全不相关']:
            expected = annual._spans(annual._pattern([alias]), text)
            unsafe = any(char in alias or char in text for char in 'İı')
            candidate = annual._might_match((alias.casefold(),), text.casefold(), unsafe)
            actual = annual._spans(annual._pattern([alias]), text) if candidate else []
            assert actual == expected, (alias, text)


def test_prefilter_cuts_regex_scans_without_changing_report(isolated, monkeypatch):
    insert('unrelated-long', text='zzzz' * 1024)
    insert('matching', text='人机人机')
    insert('unicode-conservative', text='İ ı ſ K 唐')
    original_spans = annual._spans
    calls = []
    def counted_spans(pattern, text):
        calls.append(1)
        return original_spans(pattern, text)
    monkeypatch.setattr(annual, '_spans', counted_spans)
    optimized = annual.report()
    optimized_calls = len(calls)
    calls.clear()
    monkeypatch.setattr(annual, '_might_match', lambda *args: True)
    # The oracle must bypass BOTH candidate layers and scan every definition-row
    # pair; leaving the batch layer active would no longer be an unfiltered oracle.
    monkeypatch.setattr(annual, '_candidate_rows', lambda catalog, rows: {
        tuple(sorted(set(annual.effective_aliases(item)))): rows for item in catalog})
    baseline = annual.report()
    assert len(calls) == 150 * 3
    assert optimized_calls < len(calls) / 2
    assert optimized['summary'] == baseline['summary']
    assert optimized['items'] == baseline['items']
    optimized.pop('generated_at')
    baseline.pop('generated_at')
    # File-state revisions can be unavailable during a WAL checkpoint. They
    # describe read stability, not the candidate-prefilter calculation.
    optimized.pop('data_revision')
    baseline.pop('data_revision')
    assert optimized == baseline


def test_legacy_sample_does_not_prove_campaign_coverage(isolated):
    insert('old')
    insert('new-observation', annual_campaign='annual-test')
    state()
    result = annual.report()
    assert result['summary']['sample_posts'] == 2
    assert result['summary']['current_campaign_posts'] == 1 and result['summary']['other_real_posts'] == 1
    assert result['summary']['requested_keyword_months'] == 0
    assert result['coverage'][0]['months'][-1]['status'] == 'pending'
    assert any(example['current_campaign'] for example in result['items'][0]['examples'])


def test_source_recommendations_are_excluded_without_deleting_records(isolated):
    insert('real-search', when='2025-11-01T12:00:00+08:00', annual_campaign='annual-test')
    insert('recommendation', when='2026-01-01T12:00:00+08:00',
           annual_campaign='annual-test', annual_excluded_reason='no_result_recommendation')
    state()
    result = annual.report()
    assert result['summary']['sample_posts'] == 1
    assert result['summary']['current_campaign_posts'] == 1
    assert result['summary']['excluded']['source_recommendation'] == 1
    assert result['summary']['days_with_samples'] == 1
    item = result['items'][0]
    assert item['matched_posts'] == 1 and item['occurrences'] == 1
    assert item['monthly'][3]['matched_posts'] is None  # excluded January has no denominator
    assert {example['source_id'] for example in item['examples']} == {'real-search'}
    assert {row['source_id'] for row in annual._rows()} == {'real-search', 'recommendation'}
    with store.connect() as con:
        assert con.execute('SELECT count(*) FROM records').fetchone()[0] == 2


def test_coverage_requires_complete_leaf_interval_union(isolated):
    state([task(status='split', pages=20), task(end='2025-10-28'), task(start='2025-10-29', status='pending', pages=0)])
    assert annual.report()['coverage'][0]['months'][0]['status'] == 'partial'
    state([task(status='split', pages=20), task(end='2025-10-28'), task(start='2025-10-29')])
    result = annual.report()
    assert result['coverage'][0]['months'][0]['status'] == 'visible_end'
    assert result['summary']['visible_end_keyword_months'] == 1
    assert result['campaign']['window_complete'] is False


def test_hourly_hole_and_failed_leaf_do_not_report_complete(isolated):
    state([task(start_at='2025-10-26T00:00:00+08:00', end_at='2025-10-26T01:00:00+08:00'),
           task(start_at='2025-10-26T02:00:00+08:00', end_at='2025-11-01T00:00:00+08:00')])
    assert annual.report()['coverage'][0]['months'][0]['status'] == 'partial'
    state([task(status='capped', pages=20)])
    assert annual.report()['coverage'][0]['months'][0]['status'] == 'blocked'
    state([task(status='visible_end', pages=0)])
    assert annual.report()['coverage'][0]['months'][0]['status'] == 'pending'
    state([task(status='pending', pages=1, error='network interruption')])
    assert annual.report()['coverage'][0]['months'][0]['status'] == 'blocked'


def test_corrupt_state_and_mismatched_window_never_invent_coverage(isolated):
    insert('real')
    annual.STATE_PATH.write_text('{partial', encoding='utf-8')
    assert annual.report()['summary']['sample_posts'] == 1
    assert annual.report()['warning']
    state([task()], end_date='2026-10-24')
    result = annual.report()
    assert result['warning'] and result['summary']['requested_keyword_months'] == 0


def test_api_is_get_only_and_never_calls_lifecycle_or_credentials(isolated, monkeypatch):
    from backend import semantics
    from backend.main import app
    monkeypatch.setattr(semantics, 'configuration', lambda: pytest.fail('must not read credentials'))
    monkeypatch.setattr(store, 'init_db', lambda: pytest.fail('must not run application startup'))
    # Deliberately no TestClient context: no startup/shutdown of application/crawler.
    client = TestClient(app)
    response = client.get('/api/annual')
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert response.json()['catalog_count'] == 150
    assert client.post('/api/annual', json={}).status_code == 405


def test_database_query_is_readonly_even_when_no_database(tmp_path, monkeypatch):
    absent = tmp_path / 'not-created.sqlite3'
    monkeypatch.setattr(store, 'DB_PATH', absent)
    monkeypatch.setattr(annual, 'STATE_PATH', tmp_path / 'not-created.json')
    assert annual.report()['summary']['sample_posts'] == 0
    assert not absent.exists()


def test_evidenced_alias_preserves_all_original_definitions_and_exposes_evidence(isolated, monkeypatch):
    before = store.CATALOG_PATH.read_bytes()
    catalog = store.load_catalog()
    original = json.loads(before)
    assert len(catalog) == 150
    monkeypatch.setattr(store, 'load_catalog', lambda: catalog)
    for definition in catalog:
        expected = definition['aliases'] + (['退！退！退！'] if definition['id'] == 'm149' else [])
        assert effective_aliases(definition) == expected
    definition = next(item for item in catalog if item['id'] == 'm149')
    assert definition['aliases'] == ['退退退']
    result = annual.report()
    item = next(item for item in result['items'] if item['id'] == 'm149')
    assert item['aliases'] == ['退退退', '退！退！退！']
    evidence, = item['alias_evidence']
    assert evidence == {
        'alias': '退！退！退！', 'original_alias': '退退退', 'match_type': 'exact_literal',
        'source_id': '5348998107894771', 'source_url': 'https://m.weibo.cn/detail/5348998107894771',
        'receipt_path': 'data/weibo_year/responses/47999fbec168444cad9fe902b171a58a.json',
        'receipt_lines': '69-76', 'published_at': '2026-09-30T23:59:00+08:00',
        'observed_at': '2026-10-26T01:00:53.633934+08:00',
        'reason': '已保存真实回执正文含完整“退！退！退！”，仅补充“退退退”的这一标点词形；不匹配单字“退”或推测其他变体。',
    }
    assert all('alias_evidence' not in row for row in result['items'] if row['id'] != 'm149')
    assert '精确词形“退！退！退！”' in result['methodology'] and 'alias_evidence' in result['methodology']
    assert json.loads(json.dumps(item, ensure_ascii=False))['alias_evidence'] == [evidence]
    # Returned lists/metadata must not mutate either the original catalog or the registry.
    item['aliases'].append('退')
    evidence['alias'] = '退'
    assert effective_aliases(definition) == ['退退退', '退！退！退！']
    assert alias_evidence(definition)[0]['alias'] == '退！退！退！'
    assert catalog == original and store.CATALOG_PATH.read_bytes() == before


def test_evidenced_exact_variant_counts_once_without_single_char_dates_or_guessed_punctuation(isolated):
    # The positive text is the exact saved receipt text; records remain isolated test fixtures.
    text = '#一条plog告别九月# 那些阿谀奉承 两面三刀的人都给我退！退！退！谁在我背后使坏就让这些人给我挡灾 ​'
    for _ in range(2):
        insert('5348998107894771', text=text, when='2026-09-30T23:59:00+08:00')
    insert('isolated-char', text='退 退款 退群 退散')
    insert('date-only', text='2026-09-30 23:59 日期', when='2026-09-30T23:59:00+08:00')
    insert('unconfirmed-punctuation', text='退!退!退! 退，退，退 退 退 退 退！退！退')
    insert('metadata-only', text='日期说明', query='退！退！退！')
    result = annual.report()
    item = next(item for item in result['items'] if item['id'] == 'm149')
    assert item['matched_posts'] == 1 and item['occurrences'] == 1
    assert item['daily_posts'][result['dates'].index('2026-09-30')] == 1
    assert item['daily_occurrences'][result['dates'].index('2026-09-30')] == 1
    assert {example['source_id'] for example in item['examples']} == {'5348998107894771'}
    assert annual._spans(annual._pattern(['退退退']), text) == []
    assert len(annual._spans(annual._pattern(item['aliases']), text)) == 1


def test_supplement_preserves_original_alias_counts_and_all_other_items(isolated, monkeypatch):
    insert('original', text='退退退')
    insert('evidenced', text='退！退！退！')
    insert('shared', text='绿茶绿茶 人机')
    insert('unrelated', text='退 日期 2026-09-30')
    supplemented = annual.report()
    monkeypatch.setattr(annual, 'effective_aliases', lambda item: list(item['aliases']))
    baseline = annual.report()
    original_items = {item['id']: item for item in baseline['items']}
    for item in supplemented['items']:
        previous = original_items[item['id']]
        if item['id'] == 'm149':
            assert previous['matched_posts'] == previous['occurrences'] == 1
            assert item['matched_posts'] == item['occurrences'] == 2
        else:
            assert item == previous
    assert supplemented['summary'] == baseline['summary'] | {
        'matched_posts': baseline['summary']['matched_posts'] + 1,
        'occurrences': baseline['summary']['occurrences'] + 1,
    }
    for key in ('dates', 'daily_sample_posts', 'months', 'coverage', 'campaign'):
        assert supplemented[key] == baseline[key]
