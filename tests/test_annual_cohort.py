"""Cohort regressions use synthetic rows/catalog and TEMP-only state, never a DB."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend import annual, store


CAMPAIGN = 'synthetic-annual-campaign'


def definition(identity, name):
    return {
        'id': identity, 'name': name, 'aliases': [name],
        'provenance': f'synthetic definition {identity}',
        'original_meaning': f'original meaning {identity}',
        'current_meaning': f'current meaning {identity}',
    }


def source(identity, day='2025-10-26', text='绿茶', batch='legacy', metadata=None,
           collected_at='2026-10-26T01:00:00+08:00', record_id=None):
    return {
        'id': record_id or identity, 'source_id': identity, 'text': text,
        'published_at': day, 'collected_at': collected_at,
        'url': f'https://weibo.com/detail/{identity}', 'query': 'synthetic-query',
        'batch': batch, 'metadata': json.dumps(metadata or {}, ensure_ascii=False),
    }


def campaign_state():
    return {
        'campaign_id': CAMPAIGN, 'start_date': '2025-10-26', 'end_date': '2026-10-25',
        'status': 'running', 'updated_at': '2026-10-26T01:00:00+08:00',
        'request_count': 3,
        'keywords': [
            {'keyword': '绿茶', 'meme_ids': ['tea-first', 'tea-second']},
            {'keyword': '人机', 'meme_ids': ['human']},
        ],
        'tasks': [
            {'keyword': '绿茶', 'start_date': '2025-10-26', 'end_date': '2025-10-31',
             'status': 'visible_end', 'pages': 1},
            {'keyword': '绿茶', 'start_date': '2025-11-01', 'end_date': '2025-11-30',
             'status': 'capped', 'pages': 2},
        ],
    }


@pytest.fixture()
def frozen_sources(tmp_path, monkeypatch):
    """Patch every report input and fail rather than open any SQLite connection."""
    inputs = SimpleNamespace(
        rows=[], state=campaign_state(), warning=None,
        catalog=[definition('tea-first', '绿茶'), definition('tea-second', '绿茶'),
                 definition('human', '人机'), definition('unmatched', '未出现词形')],
        real_state_reader=annual._state,
    )
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'must-not-exist.sqlite3')
    monkeypatch.setattr(store, 'CATALOG_PATH', tmp_path / 'must-not-exist-catalog.json')
    monkeypatch.setattr(annual, 'STATE_PATH', tmp_path / 'state.json')
    monkeypatch.setattr(annual, '_rows', lambda: inputs.rows)
    monkeypatch.setattr(annual, '_state', lambda: (inputs.state, inputs.warning))
    monkeypatch.setattr(store, 'load_catalog', lambda: inputs.catalog)

    def forbidden_database(*args, **kwargs):
        pytest.fail('cohort tests must not open or initialize any database')

    monkeypatch.setattr(annual.sqlite3, 'connect', forbidden_database)
    monkeypatch.setattr(store, 'connect', forbidden_database)
    monkeypatch.setattr(store, 'init_db', forbidden_database)
    yield inputs
    assert not store.DB_PATH.exists()
    assert not store.CATALOG_PATH.exists()


@pytest.fixture()
def mixed_sources(frozen_sources):
    frozen_sources.rows = [
        source('current-batch', text='绿茶绿茶 人机', batch=CAMPAIGN),
        source('legacy-october', '2025-10-27'),
        source('current-auxiliary', '2025-11-05', batch='auxiliary-collection',
               metadata={'annual_campaign': CAMPAIGN}),
        source('legacy-november', '2025-11-06', text='人机人机'),
        source('current-unmatched', '2025-12-07', text='普通说明', batch=CAMPAIGN),
        source('legacy-january', '2026-01-08', text='绿茶 人机'),
    ]
    return frozen_sources


def by_id(result):
    return {item['id']: item for item in result['items']}


def by_month(result):
    return {month['month']: month for month in result['months']}


def cohort_counts(scope, all_posts, current, available=True):
    return {'scope': scope, 'available': available, 'all_sample_posts': all_posts,
            'current_campaign_posts': current, 'other_real_posts': all_posts - current}


def assert_month_composition(result):
    for month in result['months']:
        assert month['current_campaign_posts'] + month['other_real_posts'] == (month['sample_posts'] or 0)
        assert month['current_campaign_posts'] >= 0 and month['other_real_posts'] >= 0
    assert sum(month['current_campaign_posts'] for month in result['months']) == result['summary']['current_campaign_posts']
    assert sum(month['other_real_posts'] for month in result['months']) == result['summary']['other_real_posts']


def test_default_all_and_campaign_recompute_all_sample_metrics(mixed_sources):
    all_rows = annual.report()
    explicit_all = annual.report(cohort='all')
    selected = annual.report(cohort='campaign')
    assert {key: value for key, value in all_rows.items() if key != 'generated_at'} == {
        key: value for key, value in explicit_all.items() if key != 'generated_at'
    }
    assert all_rows['cohort'] == cohort_counts('all', 6, 3)
    assert selected['cohort'] == cohort_counts('campaign', 6, 3)
    for result, expected in ((all_rows, (6, 5, 9, 3, 3, 6, 4)),
                             (selected, (3, 2, 4, 3, 0, 3, 3))):
        assert tuple(result['summary'][key] for key in (
            'sample_posts', 'matched_posts', 'occurrences', 'current_campaign_posts',
            'other_real_posts', 'days_with_samples', 'months_with_samples',
        )) == expected
        assert_month_composition(result)
    assert all_rows['summary']['excluded'] == {}
    assert selected['summary']['excluded'] == {'out_of_cohort': 3}
    expected_all = {'tea-first': (4, 5, 666.667), 'tea-second': (4, 5, 666.667),
                    'human': (3, 4, 500.0), 'unmatched': (0, 0, 0.0)}
    expected_selected = {'tea-first': (2, 3, 666.667), 'tea-second': (2, 3, 666.667),
                         'human': (1, 1, 333.333), 'unmatched': (0, 0, 0.0)}
    for result, expected in ((all_rows, expected_all), (selected, expected_selected)):
        assert {item['id']: (item['matched_posts'], item['occurrences'], item['per_1000'])
                for item in result['items']} == expected


def test_monthly_and_daily_denominators_preserve_unknown_versus_sample_zero(mixed_sources):
    all_rows, selected = annual.report(), annual.report('campaign')
    all_months, selected_months = by_month(all_rows), by_month(selected)
    for month, all_n, current, other in (
        ('2025-10', 2, 1, 1), ('2025-11', 2, 1, 1),
        ('2025-12', 1, 1, 0), ('2026-01', 1, 0, 1), ('2026-02', None, 0, 0),
    ):
        assert all_months[month]['sample_posts'] == all_n
        assert all_months[month]['current_campaign_posts'] == current
        assert all_months[month]['other_real_posts'] == other
        assert selected_months[month]['sample_posts'] == (current or None)
        assert selected_months[month]['current_campaign_posts'] == current
        assert selected_months[month]['other_real_posts'] == 0
    human = by_id(selected)['human']
    human_months = {month['month']: month for month in human['monthly']}
    assert human_months['2025-10'] == {
        'month': '2025-10', 'sample_posts': 1, 'matched_posts': 1,
        'occurrences': 1, 'per_1000': 1000.0,
    }
    assert human_months['2025-11']['matched_posts'] == 0
    assert human_months['2025-11']['occurrences'] == 0
    assert human_months['2025-11']['per_1000'] == 0
    for day in ('2025-10-27', '2025-11-06', '2026-01-08', '2026-02-01'):
        index = selected['dates'].index(day)
        assert selected['daily_sample_posts'][index] is None
        assert all(item['daily_posts'][index] is None and item['daily_occurrences'][index] is None
                   for item in selected['items'])
    index = selected['dates'].index('2025-12-07')
    assert selected['daily_sample_posts'][index] == 1
    assert all(item['daily_posts'][index] == item['daily_occurrences'][index] == 0
               for item in selected['items'])
    for month in ('2026-01', '2026-02'):
        assert human_months[month]['sample_posts'] == 0  # Existing item-level shape.
        assert human_months[month]['matched_posts'] is None
        assert human_months[month]['occurrences'] is None
        assert human_months[month]['per_1000'] is None
    for result in (all_rows, selected):
        assert sum(n or 0 for n in result['daily_sample_posts']) == result['summary']['sample_posts']
        for item in result['items']:
            assert sum(n or 0 for n in item['daily_posts']) == item['matched_posts']
            assert sum(n or 0 for n in item['daily_occurrences']) == item['occurrences']


def test_examples_are_regenerated_inside_selected_cohort_including_auxiliary_rows(mixed_sources):
    all_rows, selected = annual.report(), annual.report('campaign')
    selected_items = by_id(selected)
    assert {example['source_id'] for example in selected_items['tea-first']['examples']} == {
        'current-batch', 'current-auxiliary',
    }
    assert {example['source_id'] for example in selected_items['human']['examples']} == {'current-batch'}
    for item in selected['items']:
        assert len(item['examples']) <= 3
        assert all(example['current_campaign'] is True for example in item['examples'])
        assert all(example['source_id'].startswith('current-') for example in item['examples'])
    assert any(not example['current_campaign']
               for item in all_rows['items'] for example in item['examples'])


def test_shared_alias_definition_ids_and_provenance_survive_both_scopes(mixed_sources):
    for scope in ('all', 'campaign'):
        result = annual.report(scope)
        assert result['catalog_count'] == 4 and result['unique_names'] == 3
        items = by_id(result)
        assert len(result['items']) == len(items) == 4
        first, second = items['tea-first'], items['tea-second']
        for key in ('matched_posts', 'occurrences', 'per_1000', 'monthly',
                    'daily_posts', 'daily_occurrences', 'examples'):
            assert first[key] == second[key]
        for original in mixed_sources.catalog:
            for key in ('id', 'name', 'provenance', 'original_meaning', 'current_meaning'):
                assert items[original['id']][key] == original[key]
        # Shared lexical evidence is not summed across independent definitions.
        assert result['summary']['occurrences'] == items['tea-first']['occurrences'] + items['human']['occurrences']


def test_coverage_campaign_and_frozen_inputs_are_scope_independent(mixed_sources):
    before = deepcopy((mixed_sources.rows, mixed_sources.state, mixed_sources.catalog))
    all_rows, selected = annual.report(), annual.report('campaign')
    for key in ('coverage', 'campaign', 'query_plan_available', 'dates', 'start_date',
                'end_date', 'days', 'time_zone', 'catalog_count', 'unique_names'):
        assert all_rows[key] == selected[key]
    for key in ('requested_keyword_months', 'visible_end_keyword_months', 'keyword_months'):
        assert all_rows['summary'][key] == selected['summary'][key]
    assert selected['summary']['requested_keyword_months'] == 2
    assert selected['summary']['visible_end_keyword_months'] == 1
    assert selected['campaign']['campaign_id'] == CAMPAIGN
    assert selected['campaign']['request_count'] == 3
    assert selected['campaign']['window_complete'] is False
    assert (mixed_sources.rows, mixed_sources.state, mixed_sources.catalog) == before


@pytest.mark.parametrize('reverse_input', [False, True])
def test_latest_source_id_dedup_precedes_scope_and_never_resurrects_old_campaign_rows(frozen_sources, reverse_input):
    frozen_sources.rows = [
        source('left-campaign', '2025-10-26', batch=CAMPAIGN, record_id='old-current',
               collected_at='2026-10-26T01:00:00+08:00'),
        source('left-campaign', '2025-11-01', batch='legacy', record_id='new-legacy',
               collected_at='2026-10-26T02:00:00+08:00'),
        source('joined-campaign', '2025-10-27', batch='legacy', record_id='old-legacy',
               collected_at='2026-10-26T01:00:00+08:00'),
        source('joined-campaign', '2025-12-01', batch='auxiliary', record_id='new-current',
               metadata={'annual_campaign': CAMPAIGN},
               collected_at='2026-10-26T02:00:00+08:00'),
    ]
    if reverse_input:
        frozen_sources.rows.reverse()
    all_rows, selected = annual.report(), annual.report('campaign')
    assert all_rows['cohort'] == cohort_counts('all', 2, 1)
    assert selected['cohort'] == cohort_counts('campaign', 2, 1)
    assert all_rows['summary']['excluded'] == {'duplicate_source_id': 2}
    assert selected['summary']['excluded'] == {'duplicate_source_id': 2, 'out_of_cohort': 1}
    assert all_rows['summary']['sample_posts'] == 2
    assert selected['summary']['sample_posts'] == 1
    assert by_month(selected)['2025-10']['sample_posts'] is None
    assert by_month(selected)['2025-11']['sample_posts'] is None
    assert by_month(selected)['2025-12']['sample_posts'] == 1
    example, = by_id(selected)['tea-first']['examples']
    assert example['source_id'] == 'joined-campaign'
    assert example['published_date_shanghai'] == '2025-12-01'
    assert example['current_campaign'] is True
    assert_month_composition(selected)


def test_ineligible_rows_do_not_inflate_global_cohort_or_scope_exclusions(frozen_sources):
    frozen_sources.rows = [
        source('current', batch=CAMPAIGN), source('legacy'),
        source('recommendation', batch=CAMPAIGN,
               metadata={'annual_excluded_reason': 'no_result_recommendation'}),
        source('unknown-current', day=None, batch=CAMPAIGN),
        source('unknown-legacy', day=None),
        source('before-current', day='2025-10-25', batch=CAMPAIGN),
        source('after-legacy', day='2026-10-26'),
    ]
    base_excluded = {'source_recommendation': 1, 'unknown_date': 2, 'outside_window': 2}
    all_rows, selected = annual.report(), annual.report('campaign')
    assert all_rows['cohort'] == cohort_counts('all', 2, 1)
    assert selected['cohort'] == cohort_counts('campaign', 2, 1)
    assert all_rows['summary']['excluded'] == base_excluded
    assert selected['summary']['excluded'] == base_excluded | {'out_of_cohort': 1}
    assert {example['source_id'] for example in by_id(selected)['tea-first']['examples']} == {'current'}


@pytest.mark.parametrize('campaign_id', [None, '', '   ', 42, True, [], {}])
def test_unverified_campaign_id_is_unavailable_and_never_falls_back_to_all(frozen_sources, campaign_id):
    if campaign_id is None:
        frozen_sources.state.pop('campaign_id')
    else:
        frozen_sources.state['campaign_id'] = campaign_id
    # Even batch/metadata equal to an invalid raw ID cannot establish membership.
    frozen_sources.rows = [source('apparent-current', batch=campaign_id,
                                  metadata={'annual_campaign': campaign_id}), source('legacy')]
    all_rows, selected = annual.report(), annual.report('campaign')
    assert all_rows['cohort'] == cohort_counts('all', 2, 0, available=False)
    assert selected['cohort'] == cohort_counts('campaign', 2, 0, available=False)
    assert all_rows['summary']['sample_posts'] == 2
    assert all_rows['summary']['excluded'] == {}
    assert selected['summary']['sample_posts'] == selected['summary']['matched_posts'] == selected['summary']['occurrences'] == 0
    assert selected['summary']['excluded'] == {'out_of_cohort': 2}
    assert selected['warning']
    assert selected['campaign']['campaign_id'] is None
    assert selected['campaign'] == all_rows['campaign']
    assert selected['coverage'] == all_rows['coverage']
    assert all(n is None for n in selected['daily_sample_posts'])
    assert all(month['sample_posts'] is None for month in selected['months'])
    for item in selected['items']:
        assert item['matched_posts'] is item['occurrences'] is item['per_1000'] is None
        assert item['examples'] == []
        assert all(n is None for n in item['daily_posts'] + item['daily_occurrences'])
    assert_month_composition(selected)


@pytest.mark.parametrize('state_case', ['missing', 'malformed', 'not-object', 'invalid-tasks', 'wrong-start', 'wrong-end'])
def test_missing_invalid_or_wrong_window_state_cannot_verify_campaign(frozen_sources, monkeypatch, state_case):
    frozen_sources.rows = [source('apparent-current', batch=CAMPAIGN), source('legacy')]
    value = campaign_state()
    if state_case == 'wrong-start':
        value['start_date'] = '2025-10-25'
    elif state_case == 'wrong-end':
        value['end_date'] = '2026-10-24'
    elif state_case == 'invalid-tasks':
        value['tasks'] = {}
    elif state_case == 'not-object':
        value = []
    if state_case != 'missing':
        content = '{incomplete' if state_case == 'malformed' else json.dumps(value)
        annual.STATE_PATH.write_text(content, encoding='utf-8')
        before = annual.STATE_PATH.read_bytes()
    monkeypatch.setattr(annual, '_state', frozen_sources.real_state_reader)
    all_rows, selected = annual.report(), annual.report('campaign')
    assert all_rows['cohort'] == cohort_counts('all', 2, 0, available=False)
    assert selected['cohort'] == cohort_counts('campaign', 2, 0, available=False)
    assert all_rows['summary']['sample_posts'] == 2
    assert selected['summary']['sample_posts'] == 0
    assert selected['summary']['excluded'] == {'out_of_cohort': 2}
    assert selected['campaign']['campaign_id'] is None
    assert all_rows['warning'] and selected['warning']
    assert selected['coverage'] == all_rows['coverage']
    assert selected['campaign'] == all_rows['campaign']
    assert selected['summary']['requested_keyword_months'] == 0
    if state_case == 'missing':
        assert not annual.STATE_PATH.exists()
    else:
        assert annual.STATE_PATH.read_bytes() == before


@pytest.mark.parametrize('has_current_rows', [False, True])
def test_verified_campaign_availability_is_not_inferred_from_sample_count(frozen_sources, has_current_rows):
    if has_current_rows:
        frozen_sources.rows = [source('current-only', batch=CAMPAIGN)]
    selected = annual.report('campaign')
    count = int(has_current_rows)
    assert selected['cohort'] == cohort_counts('campaign', count, count)
    assert selected['summary']['sample_posts'] == count
    assert 'out_of_cohort' not in selected['summary']['excluded']
    assert_month_composition(selected)
    if not has_current_rows:
        assert all(item['matched_posts'] is None for item in selected['items'])
        assert all(month['sample_posts'] is None for month in selected['months'])


@pytest.mark.parametrize('scope', ['', 'ALL', 'Campaign', 'legacy', ' campaign ', None])
def test_report_rejects_invalid_scope_before_loading_inputs(frozen_sources, monkeypatch, scope):
    def unexpected_input():
        pytest.fail('invalid cohort must be rejected before loading report inputs')

    monkeypatch.setattr(annual, '_rows', unexpected_input)
    monkeypatch.setattr(annual, '_state', unexpected_input)
    monkeypatch.setattr(store, 'load_catalog', unexpected_input)
    with pytest.raises(ValueError):
        annual.report(scope)


def test_api_forwards_valid_scope_defaults_all_and_rejects_invalid_without_lifecycle(mixed_sources, monkeypatch):
    from backend import semantics
    from backend.main import app

    def forbidden_credentials(*args, **kwargs):
        pytest.fail('annual API must not read credentials')

    monkeypatch.setattr(semantics, 'configuration', forbidden_credentials)
    report = annual.report
    calls = []

    def observed_report(cohort='all'):
        calls.append(cohort)
        return report(cohort)

    monkeypatch.setattr(annual, 'report', observed_report)
    # No context manager: do not invoke app lifespan, startup, or crawler shutdown.
    client = TestClient(app)
    try:
        for query, scope, count in (('', 'all', 6), ('?cohort=all', 'all', 6),
                                    ('?cohort=campaign', 'campaign', 3)):
            response = client.get('/api/annual' + query)
            assert response.status_code == 200
            assert response.headers['cache-control'] == 'no-store'
            assert response.json()['cohort'] == cohort_counts(scope, 6, 3)
            assert response.json()['summary']['sample_posts'] == count
        assert calls == ['all', 'all', 'campaign']
        for invalid in ('', 'ALL', 'Campaign', 'legacy', ' campaign '):
            response = client.get('/api/annual', params={'cohort': invalid})
            assert response.status_code == 422
            assert any(error['loc'] == ['query', 'cohort'] for error in response.json()['detail'])
        assert calls == ['all', 'all', 'campaign']
    finally:
        client.close()
