import hashlib
from scripts.prepare_semantic_review import choose_contexts, context, pattern


def row(source_id, text, day='2026-03-01'):
    return {'source_id': source_id, 'text': text, 'url': 'https://weibo.com/example/'+source_id,
            'published_at': day, 'published_date_shanghai': day,
            'published_precision': 'day', 'sample_source': 'test_fixture'}


def test_latin_boundaries_do_not_match_inside_ordinary_word():
    regex = pattern(['APT'])
    assert regex.search('APT 攻击') and regex.search('唱 apt.')
    assert not regex.search('CAPTURE')
    assert not regex.search('APT123')


def test_case_insensitive_literal_and_punctuation_are_exact():
    assert pattern(['City不City']).search('city不CITY')
    assert pattern(['8+1']).search('喝8+1')
    assert not pattern(['8+1']).search('喝8 1')
    assert not pattern(['退退退']).search('退！退！退！')
    assert pattern(['退！退！退！']).search('退！退！退！')


def test_excerpt_offsets_are_exact_and_cover_the_match():
    text = '甲'*500+'牛马'+'乙'*700
    item = row('1', text)
    match = pattern(['牛马']).search(text)
    result = context(item, match)
    assert result['excerpt'] == text[result['excerpt_start']:result['excerpt_end']]
    assert len(result['excerpt']) <= 600
    assert result['excerpt_start'] <= result['matched_start'] < result['matched_end'] <= result['excerpt_end']
    assert result['frozen_body_sha256'] == hashlib.sha256(text.encode()).hexdigest()
    assert not result['excerpt_is_full_frozen_body']
    assert result['selection_is_semantic_judgement'] is False


def test_short_body_preserved_in_full_without_normalization():
    text = '  牛马\n\u2028原样保留  '
    result = context(row('1', text), pattern(['牛马']).search(text))
    assert result['excerpt'] == text
    assert result['excerpt_is_full_frozen_body']
    assert result['matched_start'] == 2


def test_zero_literal_evidence_is_empty_not_synthetic():
    assert choose_contexts([]) == []


def test_rare_evidence_keeps_only_actual_distinct_bodies():
    rows = [row(str(i), f'牛马例句{i}') for i in range(3)]
    selected = choose_contexts([(r,pattern(['牛马']).search(r['text'])) for r in rows])
    assert len(selected) == 3
    assert {r['source_id'] for r in selected} == {'0','1','2'}


def test_identical_bodies_not_repeated_as_independent_contexts():
    rows = [row(str(i), '同一句牛马') for i in range(12)]
    selected = choose_contexts([(r,pattern(['牛马']).search(r['text'])) for r in rows])
    assert len(selected) == 1


def test_selection_deterministic_and_bounded():
    rows = [row(f'{i:03}', f'牛马例句{i}', f'2026-03-{i+1:02}') for i in range(20)]
    matches = [(r,pattern(['牛马']).search(r['text'])) for r in rows]
    first = choose_contexts(matches)
    assert first == choose_contexts(list(reversed(matches)))
    assert len(first) == 6
    assert first[0]['source_id'] == '000'
    assert first[-1]['source_id'] == '019'
