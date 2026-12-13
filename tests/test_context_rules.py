"""Local rule regression cases, not annotated corpus or provider results."""
import pytest

from backend.semantics import rule_analysis


@pytest.mark.parametrize('text,terms', [
    ('我今天给孩子买了一支笔。', ['给']),
    ('我今天给妈妈买了两袋米。', ['给', '米']),
    ('我这局排名老六。', ['老六']),
    ('我又给同事送了三斤米。', ['给', '米']),
    ('哈哈，我在家里排行老六。', ['老六']),
])
def test_ordinary_constructions_are_literal_per_occurrence(text, terms):
    result = rule_analysis(text)
    assert result['overall_label'] == 'normal'
    assert [m['term'] for m in result['matches']] == terms
    assert all(m['label'] == 'normal' for m in result['matches'])


@pytest.mark.parametrize('text', ['我今天遇到老六。', '我又看见人机。', '给', '米', '老六'])
def test_weak_cues_do_not_establish_meme_usage(text):
    result = rule_analysis(text)
    assert result['matches'] and result['overall_label'] == 'uncertain'


CONTRAST = '对面是人机吗？'
TRAINING = '这是游戏训练局，对手由电脑控制。'


@pytest.mark.parametrize('text,context,term,expected', [
    ('我出生于2001年，出生地在安徽。', '', '出生', 'normal'),
    ('我今天又当牛马了，下班只想休息。', '', '牛马', 'benign_meme'),
    ('你就是个伞兵，没脑子还乱喷。', '', '伞兵', 'harmful'),
    (CONTRAST, TRAINING, '人机', 'normal'),
    ('不要用“神金”来骂别人。', '', '神金', 'normal'),
])
def test_analysis_page_examples_have_real_matches(text, context, term, expected):
    result = rule_analysis(text, context)
    assert result['engine'] == 'rules' and result['model'] is None
    assert result['overall_label'] == expected
    assert result['matches'] and all(m['term'] == term and m['label'] == expected for m in result['matches'])


@pytest.mark.parametrize('context,expected,cue', [
    (TRAINING, 'normal', '电脑控制'),
    ('对方是真人玩家，说话者在嘲讽对手操作很差。', 'harmful', '嘲讽'),
    ('两位朋友在开玩笑，互相打趣。', 'benign_meme', '开玩笑'),
])
def test_same_sentence_context_changes_reading_with_evidence(context, expected, cue):
    plain = rule_analysis(CONTRAST)
    enriched = rule_analysis(CONTRAST, context)
    assert plain['overall_label'] == 'uncertain'
    assert enriched['overall_label'] == expected
    assert '信息不足' in enriched['summary']
    original, = plain['matches']
    match, = enriched['matches']
    for key in ('meme_id', 'term', 'start', 'end'):
        assert match[key] == original[key]
    assert match['label'] == expected and cue in match['reason']
    assert any(cue in fragment and fragment in context for fragment in match['evidence'])
    assert all(fragment in CONTRAST or fragment in context for fragment in match['evidence'])


@pytest.mark.parametrize('text,context,expected', [
    (CONTRAST, '我今天和朋友玩游戏。', 'uncertain'),
    (CONTRAST, '只是在询问，不是在嘲讽对手。', 'uncertain'),
    (CONTRAST, '对手并非由电脑控制。', 'uncertain'),
    ('我今天给妈妈买了两袋米。', '朋友在开玩笑。', 'normal'),
    ('我今天又当牛马了。', '同事说起牧场的工作。', 'benign_meme'),
    ('你这老六，又偷袭我，哈哈。', '', 'benign_meme'),
    ('他是个伞兵。', '他是空降部队的军人。', 'normal'),
    ('你就是个伞兵，没脑子。', '他是空降部队的军人。', 'harmful'),
    ('你就是个人机，没脑子。', TRAINING, 'harmful'),
    ('不要用“人机”来骂别人。', '此前有人嘲讽对手操作差。', 'normal'),
    ('我在研究人机交互。', '朋友在开玩笑。', 'normal'),
])
def test_explicit_readings_and_irrelevant_context(text, context, expected):
    assert rule_analysis(text, context)['overall_label'] == expected
