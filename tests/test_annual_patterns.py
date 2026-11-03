"""Equal-width annual matching; independent frozen legacy oracle and fake inputs.

No live database/state, HTTP, collector, or experiment-module imports. The old
pattern/spans pair below is copied verbatim from before the optimization.
"""
from copy import deepcopy
import itertools
import json
import random
import re

import pytest

from backend import annual
from test_annual_cohort import CAMPAIGN, definition, frozen_sources, source


def legacy_pattern(aliases):
    pieces = []
    for alias in sorted(set(aliases), key=lambda value: (-len(value), value)):
        if not alias:
            continue
        piece = re.escape(alias)
        if re.fullmatch(r'[A-Za-z0-9 +]+', alias):
            piece = r'(?<![A-Za-z0-9])' + piece + r'(?![A-Za-z0-9])'
        pieces.append(piece)
    return re.compile('(?=(' + '|'.join(pieces) + '))', re.IGNORECASE) if pieces else None


def legacy_spans(pattern, text):
    candidates = [match.span(1) for match in pattern.finditer(text)] if pattern else []
    selected = []
    for start, end in sorted(candidates, key=lambda span: (-(span[1] - span[0]), span[0])):
        if not any(start < other_end and end > other_start for other_start, other_end in selected):
            selected.append((start, end))
    return selected


def check(aliases, text):
    before = deepcopy((aliases, text))
    old, new = legacy_pattern(aliases), annual._pattern(aliases)
    expected = legacy_spans(old, text)
    actual = annual._spans(new, text)
    assert actual == expected, (aliases, text, expected, actual)
    widths = {len(alias) for alias in aliases if alias}
    if not widths:
        assert new is old is None
    else:
        assert new.equal_width is (len(widths) == 1)
        assert new.regex.flags == old.flags
        assert new.regex.pattern == (old.pattern[3:-1] if new.equal_width else old.pattern)
    assert (aliases, text) == before
    # Results and plans must not retain a mutable cross-call match list.
    actual.clear()
    assert annual._spans(new, text) == expected


GROUPS = [[], [''], ['', ''], ['', 'aa', 'aa'], ['aa', 'ab', 'bc'], ['aba', 'bab'],
          ['甲甲', '甲乙', '乙丙'], ['甲乙', '乙丙', '丙丁'],
          ['i', 'I', 'İ', 'ı'], ['s', 'ſ'], ['k', 'K'], ['ß', 'ẞ'], ['ß', 'ss'],
          ['Σ', 'σ', 'ς'], ['µ', 'μ'], ['ﬀ', 'ff'], ['man', 'MAN'], ['8+1'],
          ['a.b', 'a+b', '[x]', '(x)', 'x|y', 'a\\b'], ['.*', '+?', '[]', '()'],
          ['^', '$', '.', '\\', '|', '\0', '\n', '😀'],
          ['a\0b', 'a\nb'], ['甲乙', '乙丙丁戊己'], ['唐', '唐人', '唐完了'],
          ['退退退', '退！退！退！'], ['甲', '甲甲', '甲甲甲'], ['I\u0307', 'İx'],
          [' a', 'a ', ' b', 'b '], ['+', ' '], ['!a', 'a!']]
TEXTS = ['', 'aabcbc aa ab bc aaaa ababa', ' aab bc aa ab  ',
         '甲甲乙丙甲乙丙丁', '甲乙丙丁戊己', '甲甲甲甲甲甲甲',
         'İ ı I i xİ yı I_i I!i i\u0307', 'ſ S s K K k ß ẞ SS ss',
         'Σ σ ς µ μ Μ ﬀ ff FF', 'woman human manifest man MAN _man man_ 中man中 1man man1',
         '18+12 8+1 8+1x x8+1 8+1_ +  ', 'a.b aXb a+b [x] (x) x|y a\\b .* +? [] ()',
         '^$.\\|\0\n😀', 'a\0ba\nb', '退！退！退！退退退', '唐完了 唐人 唐',
         ' aa ab bc ' * 12, '甲乙丙丁' * 24]


@pytest.mark.parametrize('aliases', GROUPS)
def test_explicit_unicode_boundaries_escapes_empty_and_duplicates(aliases):
    for text in TEXTS:
        check(aliases, text)


@pytest.mark.parametrize('alphabet,aliases', [
    ('abc', ['aa', 'ab', 'bc']),
    ('甲乙丙', ['甲甲', '甲乙', '乙丙']),
    ('甲乙丙', ['甲乙', '乙丙', '丙甲']),
    ('甲乙丙', ['甲', '乙丙丙']),
])
def test_exhaustive_overlaps_and_variable_width_fallback(alphabet, aliases):
    # ASCII aliases have boundaries; Chinese cases exercise real inner overlaps.
    for length in range(8):
        for parts in itertools.product(alphabet, repeat=length):
            check(aliases, ''.join(parts))


def test_seeded_adversarial_oracle():
    rng = random.Random(20261103)
    alphabet = list('abciIsSkKİıſKßẞΣσςµμﬀ甲乙丙丁123 +.*?[](){}^$\\|\n\0\t😀') + ['\u0307']
    for index in range(500):
        width = rng.randrange(1, 5)
        aliases = [''.join(rng.choice(alphabet) for _ in range(width if index % 4 else rng.randrange(1, 6)))
                   for _ in range(rng.randrange(1, 6))]
        if index % 3 == 0:
            aliases += ['', rng.choice(aliases)]
        for _ in range(24):
            chunks = aliases + alphabet
            text = ''.join(rng.choice(chunks) for _ in range(rng.randrange(1, 48)))
            check(aliases, text)


def test_variable_width_counterexample_and_original_selection_order():
    aliases, text = ['甲乙', '乙丙丁戊己'], '甲乙丙丁戊己'
    old = legacy_pattern(aliases)
    unsafe_consuming = re.compile(old.pattern[3:-1], old.flags)
    assert [match.span(1) for match in unsafe_consuming.finditer(text)] == [(0, 2)]
    assert annual._spans(annual._pattern(aliases), text) == [(1, 6)]
    # Variable-width output stays longest-first, NOT globally start-sorted.
    assert annual._spans(annual._pattern(['甲', '乙丙丁']), '甲乙丙丁甲') == [(1, 4), (0, 1), (4, 5)]
    assert annual._spans(annual._pattern(['甲甲', '甲乙', '乙丙']), '甲甲乙丙') == [(0, 2), (2, 4)]


def test_equal_width_path_skips_python_candidate_sort(monkeypatch):
    equal = annual._pattern(['甲甲', '甲乙', '乙丙'])
    variable = annual._pattern(['甲', '甲乙丙'])
    calls = []
    def observed_sorted(*args, **kwargs):
        calls.append(1)
        return sorted(*args, **kwargs)
    monkeypatch.setattr(annual, 'sorted', observed_sorted, raising=False)
    assert annual._spans(equal, '甲甲乙丙') == [(0, 2), (2, 4)]
    assert calls == []
    assert annual._spans(variable, '甲乙丙') == [(0, 3)]
    assert calls == [1]


def test_strategy_is_explicit_immutable_and_owned_by_each_compile():
    aliases = ['', '甲甲', '甲乙', '甲甲']
    equal = annual._pattern(aliases)
    assert equal.equal_width is True
    assert equal is not annual._pattern(aliases)
    with pytest.raises(AttributeError):
        equal.equal_width = False
    aliases.append('甲乙丙')
    variable = annual._pattern(iter(aliases))
    assert variable.equal_width is False and equal.equal_width is True
    assert annual._spans(equal, '甲乙丙') == [(0, 2)]
    assert annual._spans(variable, '甲乙丙') == [(0, 3)]
    assert annual._pattern(iter(['', ''])) is None
    assert annual._spans(None, 'anything') == []


@pytest.fixture
def matching_sources(frozen_sources):
    groups = [('equal', ['甲甲', '甲乙', '乙丙']), ('shared', ['甲甲', '甲乙', '乙丙']),
              ('variable', ['甲乙', '乙丙丁戊己']), ('ascii', ['aa', 'ab', 'bc']),
              ('unicode', ['i', 'I', 'İ', 'ı']), ('long-s', ['s', 'ſ']), ('kelvin', ['k', 'K']),
              ('meta', ['a.b', 'a+b', '[x]']), ('empty', ['', '']),
              ('duplicate', ['甲甲', '', '甲甲']), ('m149', ['退退退']), ('absent', ['未出现'])]
    frozen_sources.catalog = [dict(definition(identity, identity), aliases=aliases)
                              for identity, aliases in groups]
    texts = ['甲甲乙丙', '甲乙丙丁戊己', 'aa ab bc aabcbc', 'İ ı I i xİ', 'ſ S s K K k',
             'a.b aXb a+b [x]', '退！退！退！退退退', 'ordinary', '甲乙丙丁戊己 甲甲']
    frozen_sources.rows = [source(str(index), '2026-01-01', text=text,
                                 batch=CAMPAIGN if index % 2 == 0 else 'legacy')
                          for index, text in enumerate(texts)]
    frozen_sources.rows += [source(f'limit-{index:02}', '2026-01-02', text='甲甲乙丙', batch=CAMPAIGN)
                           for index in range(12)]
    frozen_sources.rows += [source('february', '2026-02-01', text='ordinary')]
    return frozen_sources


def normalized_bytes(body):
    return json.dumps({key: value for key, value in body.items() if key != 'generated_at'},
                      ensure_ascii=False, separators=(',', ':')).encode('utf-8')


@pytest.mark.parametrize('cohort', ['all', 'campaign'])
def test_complete_report_and_monthly_examples_equal_frozen_unfiltered_oracle(matching_sources, monkeypatch, cohort):
    before = deepcopy((matching_sources.rows, matching_sources.catalog, matching_sources.state))
    months = ['2026-01', '2026-02', '2026-03']  # Matches, sample-only zero, unknown denominator.
    actual = annual.report(cohort)
    examples = {(item['id'], month): annual.monthly_examples(item['id'], month, cohort)
                for item in matching_sources.catalog for month in months}
    with monkeypatch.context() as old:
        old.setattr(annual, '_pattern', legacy_pattern)
        old.setattr(annual, '_spans', legacy_spans)
        # An independent all-row oracle also bypasses both candidate guards.
        old.setattr(annual, '_might_match', lambda *args: True)
        old.setattr(annual, '_candidate_rows', lambda catalog, rows: {
            tuple(sorted(set(annual.effective_aliases(item)))): rows for item in catalog})
        expected = annual.report(cohort)
        expected_examples = {(item['id'], month): annual.monthly_examples(item['id'], month, cohort)
                             for item in matching_sources.catalog for month in months}
    assert normalized_bytes(actual) == normalized_bytes(expected)
    for item in actual['items']:
        for month in months:
            key = (item['id'], month)
            assert normalized_bytes(examples[key]) == normalized_bytes(expected_examples[key])
            cell = next(cell for cell in item['monthly'] if cell['month'] == month)
            assert {field: examples[key][field] for field in cell} == cell
    assert len(examples['equal', '2026-01']['examples']) == 10
    assert examples['empty', '2026-01']['matched_posts'] == 0
    assert examples['equal', '2026-03']['matched_posts'] is None
    assert next(item for item in actual['items'] if item['id'] == 'm149')['alias_evidence']
    assert (matching_sources.rows, matching_sources.catalog, matching_sources.state) == before


def test_following_report_and_examples_recompile_changed_aliases(matching_sources):
    first = annual.report()
    matching_sources.catalog[0]['aliases'] = ['甲乙', '乙丙丁戊己']
    matching_sources.rows.append(source('new', '2026-01-03', text='乙丙丁戊己', batch=CAMPAIGN))
    following = annual.report()
    detail = annual.monthly_examples('equal', '2026-01')
    old_item = next(item for item in first['items'] if item['id'] == 'equal')
    new_item = next(item for item in following['items'] if item['id'] == 'equal')
    assert new_item['aliases'] != old_item['aliases']
    assert detail['matched_posts'] == new_item['matched_posts']
    assert detail['occurrences'] == new_item['occurrences']
    assert detail['examples'][0]['source_id'] == 'new'
