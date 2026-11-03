"""Candidate batching is a conservative optimization, never a matching rule."""
from copy import deepcopy
import random

from backend import annual


def definition(i, aliases):
    return {'id': f'test-{i}', 'name': f'test-{i}', 'aliases': aliases}


def prepared(texts):
    return [{'text': text, '_folded_text': text.casefold(), '_unsafe_casefold': 'İ' in text or 'ı' in text}
            for text in texts]


def check(catalog, rows):
    before = deepcopy((catalog, rows))
    selected = annual._candidate_rows(catalog, rows)
    for item in catalog:
        key = tuple(sorted(set(annual.effective_aliases(item))))
        aliases = tuple(alias.casefold() for alias in key if alias)
        unsafe = any('İ' in alias or 'ı' in alias for alias in key)
        indices = [next(i for i, row in enumerate(rows) if row is chosen) for chosen in selected[key]]
        assert indices == sorted(set(indices))
        baseline = [i for i, row in enumerate(rows)
                    if annual._might_match(aliases, row['_folded_text'], unsafe or row['_unsafe_casefold'])]
        assert set(baseline) <= set(indices)
        pattern = annual._pattern(key)
        wanted = [(i, spans) for i in baseline if (spans := annual._spans(pattern, rows[i]['text']))]
        actual = [(i, spans) for i in indices
                  if annual._might_match(aliases, rows[i]['_folded_text'], unsafe or rows[i]['_unsafe_casefold'])
                  and (spans := annual._spans(pattern, rows[i]['text']))]
        assert wanted == actual
    assert (catalog, rows) == before


def test_overlapping_and_shared_aliases_keep_all_owners_and_row_order():
    groups = [['甲乙'], ['乙丙丁戊己'], ['甲', '甲乙丙'], ['甲乙丙丁'], ['乙丙'], ['唐'], ['唐'], ['aba'], ['bab']]
    check([definition(i, aliases) for i, aliases in enumerate(groups)],
          prepared(['甲乙丙丁戊己', '唐', 'abababa', '完全不相关', '甲乙', '唐']))


def test_combined_literals_keep_prefix_owners_and_overlaps_beyond_match_end():
    groups = [['a'], ['ab'], ['abcde'], ['cdef'], ['abcde', 'ab'],
              ['a.b'], ['.b'], ['b+'], ['[x]'], ['SS'], ['ß']]
    check([definition(i, aliases) for i, aliases in enumerate(groups)],
          prepared(['abcdef', 'a.b+', '[x]', 'aXb', 'ß SS', 'unrelated']))


def test_unicode_boundaries_folded_offsets_and_separator_false_positives():
    groups = [['i'], ['I'], ['İ'], ['ı'], ['s'], ['ſ'], ['k'], ['K'], ['ß'], ['ss'], ['Σ'], ['ς'],
              ['µ'], ['μ'], ['ﬀ'], ['ff'], ['man'], ['8+1'], ['a\0b'], ['a'], [''], []]
    check([definition(i, aliases) for i, aliases in enumerate(groups)],
          prepared(['İ', 'ß', 'ﬀ', 'a', 'b', '', 'ıİ', 'woman human man MAN', '18+12 8+1',
                    'Σ σ ς µ μ Μ K K k ſ S s', 'a\0b', '\0', '芭比q']))


def test_empty_rows_and_catalog():
    check([definition(0, ['x']), definition(1, ['İ']), definition(2, [])], [])
    assert annual._candidate_rows([], prepared(['正文'])) == {}


def test_seeded_adversarial_candidate_superset():
    groups = [['人机'], ['机人'], ['人机人'], ['8+1'], ['man'], ['i'], ['İ'], ['ı'], ['ſ'], ['K'],
              ['ß'], ['ss'], ['Σ'], ['σ'], ['ς'], ['µ'], ['μ'], ['ﬀ'], ['ff'], ['a\0b'], ['aba'], ['bab']]
    rng = random.Random(267126)
    chunks = [alias for group in groups for alias in group] + [' ', 'X', '!', '中', '\0', '']
    texts = [''.join(rng.choice(chunks) for _ in range(rng.randrange(1, 18))) for _ in range(300)]
    check([definition(i, aliases) for i, aliases in enumerate(groups)], prepared(texts))
