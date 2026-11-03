"""Synthetic INLINE/TEMP fixtures only; not evidence of real Weibo server shape.

Run in the main project environment with already-installed pinned lxml 6.0.0,
-B and -p no:cacheprovider. No browser/network/DB or production operations.
"""
import ast
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import urllib.request
import webbrowser

import pytest

pytest.importorskip('lxml.etree', reason='offline candidate requires already-installed lxml')
from lxml import etree
from scripts import weibo_static_html as subject

CTYPE = 'text/html; charset=utf-8'


def card(text='人机真实正文', *, ident='123', full=None, links=None, extra=''):
    links = links if links is not None else '<a href="//weibo.com/123/ABC" title="2026-08-02 12:34">08月02日 12:34</a>'
    full = '' if full is None else '<p node-type="feed_list_content_full" style="display:none">' + full + '</p>'
    return (f'<div class="card-wrap" mid="{ident}"><div class="card-feed"><div class="content">'
            f'<p class="txt">{text}</p>{full}<div class="from">{links}</div>{extra}</div></div>'
            '<div class="card-act"><a action-type="feed_list_like">赞 12</a>'
            '<a action-type="feed_list_comment">评论 3</a><a action-type="feed_list_forward">转发 2</a></div></div>')


def html(fragment, head='<title>微博搜索</title>'):
    return ('<!doctype html><html><head>' + head + '</head><body>' + fragment + '</body></html>').encode('utf-8')


def parse(fragment, **kwargs):
    return subject.parse_html(html(fragment), content_type=CTYPE, **kwargs)


def halted(result, reason=None):
    assert result['should_halt'] is True and result['status'] in {'unknown', 'blocked'}
    assert result['posts'] == [] and result['no_results'] is None
    assert result['live_enabled'] is False
    if reason:
        assert result['reason'] == reason


@pytest.fixture(autouse=True)
def forbid_io(monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError('offline parser attempted external operation')
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    monkeypatch.setattr(urllib.request, 'urlopen', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(webbrowser, 'open', forbidden)


def test_public_projection_hash_labels_and_no_transport_binding():
    body = html(card())
    result = subject.parse_html(body, content_type=CTYPE)
    assert result['status'] == 'posts' and not result['should_halt']
    assert result['response_body_sha256'] == hashlib.sha256(body).hexdigest()
    assert result['response_body_bytes'] == len(body)
    assert result['source'] == 'browser_context_http_html_snapshot/static_parse_v1'
    assert result['acquisition'] == 'browser_context_http_html_snapshot'
    assert result['parser_version'] == 'static_parse_v1'
    assert result['cards'] == 1 and result['no_results'] is False and result['page_count'] is None
    assert result['posts'] == [dict(id='123', text='人机真实正文', date_title='2026-08-02 12:34',
        date_text='08月02日 12:34', likes='赞 12', comments='评论 3', shares='转发 2', truncated=False)]
    assert not {'html', 'body', 'headers', 'cookies', 'title', 'next', 'final_url', 'http_status'} & result.keys()
    assert not {'date_href', 'href'} & result['posts'][0].keys()
    assert subject.LIVE_ENABLED is False


def test_scripts_resources_and_window_open_never_run_or_leak(tmp_path, monkeypatch):
    canary = tmp_path / 'must-not-exist.txt'
    secret = 'SYNTHETIC_AUTH_CANARY_1729'
    calls = []
    original = etree.HTMLParser
    class Deny(etree.Resolver):
        def resolve(self, *args):
            calls.append(args)
            raise AssertionError('resource load attempted')
    def parser(**kwargs):
        assert kwargs['no_network'] is True and kwargs['huge_tree'] is False and kwargs['recover'] is False
        instance = original(**kwargs)
        instance.resolvers.add(Deny())
        return instance
    monkeypatch.setattr(etree, 'HTMLParser', parser)
    fragment = card('public<img src="https://invalid.example/image">'
                    '<script>document.cookie="' + secret + '"; window.open("' + canary.as_uri() + '")</script>'
                    '<span data-token="' + secret + '">text</span>')
    head = ('<title>微博搜索</title><base href="https://invalid.example/">'
            '<script src="https://invalid.example/run.js">window.open("https://invalid.example/")</script>'
            '<link rel="stylesheet" href="file:///must-not-read.css">')
    result = subject.parse_html(html(fragment, head), content_type=CTYPE)
    assert result['posts'][0]['text'] == 'publictext'
    assert not calls and not canary.exists() and secret not in json.dumps(result)
    assert 'invalid.example' not in json.dumps(result)


@pytest.mark.parametrize('term', ['访问频次过高', '访问过于频繁', '访问异常', '请输入验证码',
                                  '完成验证后继续', '安全验证', '解除账号异常', '微博登录', 'Visitor System'])
def test_ordinary_post_phrases_are_not_platform_challenge(term):
    result = parse(card(term))
    assert result['status'] == 'posts'
    assert result['challenge'] is False and result['login'] is False
    assert result['posts'][0]['text'] == term


@pytest.mark.parametrize('markup', [
    '<script>"安全验证";window.open("https://invalid.example")</script>',
    '<script type="application/json">{"message":"微博登录"}</script>',
    '<!-- 请输入验证码 SYNTHETIC_COOKIE_CANARY -->',
    '<style>.captcha {content:"访问异常"}</style>',
    '<noscript>微博登录</noscript>',
])
def test_inert_scripts_comments_templates_not_platform_ui(markup):
    result = parse(card() + markup)
    assert result['status'] == 'posts' and not result['challenge'] and not result['login']
    assert 'SYNTHETIC_COOKIE_CANARY' not in json.dumps(result)


@pytest.mark.parametrize('markup', [
    '<div>访问过于频繁</div>', '<div hidden>请输入验证码</div>',
    '<div style="display:none">安全验证</div>', '<div style="opacity:0">访问异常</div>',
    '<iframe id="captcha" style="display:none" src="https://invalid.example/verify"></iframe>',
    '<form action="/security/verify" hidden><input name="code"></form>',
    '<input name="verifycode">', '<div id="geetest_panel"></div>',
])
def test_auth_markup_outside_posts_halts_without_visibility_claim(markup):
    result = parse(card() + markup)
    halted(result, 'static_auth_or_challenge_markup')
    assert result['challenge'] is True


@pytest.mark.parametrize('markup', ['<div hidden>请先登录</div>', '<input type="password">', '<div>登录后查看</div>'])
def test_login_markup_fails_closed(markup):
    result = parse(card() + markup)
    halted(result, 'static_auth_or_challenge_markup')
    assert result['login'] is True


@pytest.mark.parametrize('title', ['Visitor System', '微博登录', '登录 - 微博'])
def test_login_title_halts_without_echoing_title(title):
    result = subject.parse_html(html(card(), '<title>' + title + '</title>'), content_type=CTYPE)
    halted(result)
    assert result['login'] is True and 'title' not in result


def test_quoted_original_body_date_counts_and_ui_are_excluded():
    quote = ('<div class="card-comment"><p class="txt">安全验证 QUOTED</p>'
             '<p node-type="feed_list_content_full">QUOTED FULL</p>'
             '<div class="from"><a href="//weibo.com/1/Q" title="2025-01-01">转引</a></div>'
             '<div class="card-act"><a action-type="feed_list_like">999</a></div></div>')
    result = parse(card(extra=quote))
    assert result['status'] == 'posts' and result['posts'][0]['text'] == '人机真实正文'
    assert result['posts'][0]['date_title'] == '2026-08-02 12:34'
    assert result['posts'][0]['likes'] == '赞 12' and not result['challenge']


@pytest.mark.parametrize('control', ['action-type="fl_unfold"', 'action-type="feed_list_unfold"',
                                    'node-type="feed_list_content_more"'])
def test_short_body_truncation_only_actual_expand_controls(control):
    post = parse(card('真实展开全文<a ' + control + '>展开全文<i>c</i></a>尾'))['posts'][0]
    assert post['text'] == '真实展开全文尾' and post['truncated'] is True


@pytest.mark.parametrize('control', ['action-type="fl_fold"', 'action-type="feed_list_fold"',
                                    'node-type="feed_list_content_less"'])
def test_hidden_full_body_wins_and_fold_removed(control):
    post = parse(card('short<a action-type="fl_unfold">展开全文</a>',
                      full='完整收起全文<a ' + control + '>收起全文<i>d</i></a>尾'))['posts'][0]
    assert post['text'] == '完整收起全文尾' and post['truncated'] is False


def test_body_public_words_entities_and_script_quote_exclusion():
    text = ('首&nbsp; &amp; <a href="https://invalid.example">展开全文</a>'
            '<span class="card-comment">NOT PUBLIC</span><script>SECRET</script>尾')
    post = parse(card(text))['posts'][0]
    assert post['text'] == '首\xa0 & 展开全文尾' and post['truncated'] is False


def test_identical_duplicate_cards_and_body_nodes_collapse():
    result = parse(card() + card())
    assert result['cards'] == 2 and len(result['posts']) == 1
    result = parse(card(extra='<p class="txt">人机真实正文</p>'))
    assert result['status'] == 'posts'


def test_conflicting_duplicate_id_and_body_nodes_halt():
    halted(parse(card() + card('different')), 'conflicting_duplicate_post')
    halted(parse(card(extra='<p class="txt">different</p>')), 'ambiguous_post_body')
    halted(parse(card(full='full', extra='<p node-type="feed_list_content_full">different</p>')), 'ambiguous_post_body')


@pytest.mark.parametrize('ident', ['', 'x123', '-123', '12 3', '１２３', '١٢٣', '1' * 33])
def test_non_ascii_or_unbounded_id_halts(ident):
    halted(parse(card(ident=ident)), 'invalid_post_id')


def test_date_selection_ignores_client_javascript_external_and_quote_links():
    links = ('<a href="//weibo.com/">微博网页版</a>'
             '<a href="javascript:window.open(1)" title="2026-08-02">fake</a>'
             '<a href="https://invalid.example/" title="2026-08-02">fake</a>'
             '<a href="//weibo.com/1/X" title="2026-02-30">invalid</a>'
             '<span class="card-comment"><a href="//weibo.com/1/Q" title="2025-01-01">quote</a></span>'
             '<a href="https://weibo.com/1/R?token=SYNTHETIC_TOKEN">08月02日 12:34</a>')
    result = parse(card(links=links))
    assert result['posts'][0]['date_text'] == '08月02日 12:34'
    assert result['posts'][0]['date_title'] == '' and 'SYNTHETIC_TOKEN' not in json.dumps(result)


@pytest.mark.parametrize('raw', ['2026-08-02', '2026年08月02日 12:34', '08月02日 12:34',
                                 '02月29日', '今天 09:12', '昨天 23:59', '昨日 00:00'])
def test_dates_remain_raw_without_clock_or_year_inference(raw):
    post = parse(card(links='<a href="https://weibo.com/1/R">' + raw + '</a>'))['posts'][0]
    assert post['date_text'] == raw and post['date_title'] == ''
    assert not {'published_at', 'publication_year', 'published_date'} & post.keys()


@pytest.mark.parametrize('raw', ['2026-02-30', '2026-13-01', '2026-01-01 24:00', '今天 12:60',
                                 '来源于2026-08-02', '未知', '02月30日'])
def test_invalid_or_missing_date_halts(raw):
    halted(parse(card(links='<a href="//weibo.com/1/R">' + raw + '</a>')), 'missing_post_date')


@pytest.mark.parametrize('marker', [
    '<div class="card-no-result">没有找到相关结果</div>',
    '<div class="card-no-result" hidden>没有找到相关结果</div>',
    '<div style="display:none"><div class="card-no-result">没有找到相关结果</div></div>',
    '<div class="card-no-result"></div>',
])
@pytest.mark.parametrize('recommendations', [False, True])
def test_no_results_always_unknown_even_with_recommendations(marker, recommendations):
    result = parse(marker + (card('推荐内容') if recommendations else ''))
    halted(result, 'no_results_visibility_unverified')
    assert result['cards'] == int(recommendations)


@pytest.mark.parametrize('fragment', ['', '<div id="app"></div>', '<div>没有找到相关结果</div>',
    '<script>document.write("cards")</script>', '<!-- <div class="card-wrap" mid="1">fake</div> -->'])
def test_shells_and_unrecognized_empty_pages_never_zero_eligible(fragment):
    halted(parse(fragment))


def test_pagination_uses_only_outer_numeric_markup_never_links():
    result = parse(card() + '<ul class="s-scroll"><li>第1页</li><li>第 2 页</li><li>10</li>'
                   '<li>0</li><li>99条搜索结果</li></ul><a class="next" href="https://invalid.example">next</a>')
    assert result['page_count'] == 10 and 'next' not in result
    result = parse(card(extra='<ul class="s-scroll"><li>999</li></ul>'))
    assert result['page_count'] is None


@pytest.mark.parametrize('ctype', ['text/html', 'text/plain; charset=utf-8', 'application/xhtml+xml; charset=utf-8',
    'text/html; charset=gbk', 'text/html; charset=utf-8; charset=utf-8', 'text/html; charset=utf-8\r\nX: y', '', None])
def test_content_type_is_explicit_and_fail_closed(ctype):
    halted(subject.parse_html(html(card()), content_type=ctype), 'content_type_requires_html_utf8')


@pytest.mark.parametrize('ctype', [CTYPE, 'Text/HTML; Charset="UTF-8"', 'text/html ;charset = utf-8'])
def test_explicit_utf8_and_bom_accepted(ctype):
    assert subject.parse_html(b'\xef\xbb\xbf' + html(card()), content_type=ctype)['status'] == 'posts'


@pytest.mark.parametrize('body,reason', [(b'\xff', 'invalid_utf8'), (b'\xff\xfeh\x00', 'invalid_utf8'),
    (b'<html>\x00</html>', 'invalid_html_control'), (b'', 'body_size_limit'),
    (b'<html><body><div><p>bad</div></p></body></html>', 'malformed_html'),
    (b'<!DOCTYPE html SYSTEM "file:///must-not-read"><html></html>', 'unsupported_declaration'),
    (b'<!DOCTYPE html [<!ENTITY xx SYSTEM "https://invalid.example">]><html>&xx;</html>', 'unsupported_declaration'),
    (b'<?xml version="1.0"?><html></html>', 'unsupported_declaration')])
def test_invalid_bytes_malformed_html_and_declarations_halt(body, reason):
    result = subject.parse_html(body, content_type=CTYPE)
    halted(result, reason)
    assert result['response_body_sha256'] == hashlib.sha256(body).hexdigest()


def test_oversized_body_rejected_before_parser(monkeypatch):
    monkeypatch.setattr(etree, 'HTMLParser', lambda **_k: pytest.fail('oversized input parsed'))
    body = b'x' * (subject.MAX_BODY_BYTES + 1)
    result = subject.parse_html(body, content_type=CTYPE)
    halted(result, 'body_size_limit')
    assert result['response_body_bytes'] == len(body)


@pytest.mark.parametrize('fragment,reason', [('<div>' * 130 + '</div>' * 130, 'tree_limit'),
    ('<span></span>' * 20001, 'tree_limit'),
    (card() * 101, 'card_limit'), (card('x' * 20001), 'public_field_limit')],
    ids=['depth-limit', 'node-limit', 'card-limit', 'field-limit'])
def test_depth_nodes_cards_and_field_bounds(fragment, reason):
    halted(parse(fragment), reason)


def test_libxml_default_huge_tree_protection():
    result = parse('<div>' * 300 + '</div>' * 300)
    halted(result)
    assert result['reason'] in {'malformed_html', 'tree_limit'}


@pytest.mark.parametrize('head,reason', [('<meta charset="gbk">', 'conflicting_html_encoding'),
    ('<meta http-equiv="content-type" content="text/html; charset=gbk">', 'conflicting_html_encoding'),
    ('<meta http-equiv="refresh" content="0;url=https://invalid.example/?token=CANARY">', 'meta_refresh_not_followed')])
def test_meta_encoding_and_redirect_never_honored(head, reason):
    result = subject.parse_html(html(card(), head), content_type=CTYPE)
    halted(result, reason)
    assert 'CANARY' not in json.dumps(result)


def test_byte_only_api_and_bounded_nontransport_imports():
    with pytest.raises(TypeError, match='body_must_be_bytes'):
        subject.parse_html('<html></html>', content_type=CTYPE)
    source = Path(subject.__file__).read_text(encoding='utf-8')
    tree = ast.parse(source)
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add(node.module)
    assert imports <= {'__future__', 'datetime', 'html.parser', 'hashlib', 're', 'urllib.parse', 'lxml'}
    assert len(source.splitlines()) <= 350


def test_template_markup_is_either_inert_or_strictly_rejected():
    result = parse(card() + '<template><form class="captcha">请输入验证码</form></template>')
    assert not result['challenge'] and not result['login']
    if result['status'] != 'posts':
        halted(result, 'malformed_html')  # libxml HTML4 does not recognize template.


@pytest.mark.parametrize('fragment', ['<div>没有找到相关结果</div>', '<div>以下是推荐内容</div>', '<div>热门推荐</div>'])
def test_ambiguous_text_cannot_turn_recommendations_into_search_results(fragment):
    halted(parse(card('推荐') + fragment), 'ambiguous_no_results_or_recommendations')


def test_split_ui_phrase_stops_but_split_post_phrase_does_not():
    halted(parse(card() + '<div>安全<span>验证</span></div>'), 'static_auth_or_challenge_markup')
    result = parse(card('安全<span>验证</span>'))
    assert result['status'] == 'posts' and not result['challenge']


def test_truncated_document_and_duplicate_attributes_halt():
    halted(subject.parse_html(html(card())[:-14], content_type=CTYPE), 'malformed_html')
    halted(parse(card().replace('mid="123"', 'mid="123" mid="456"')), 'duplicate_html_attribute')
    halted(parse(card().replace('<p class="txt">人机真实正文</p>', '<p class="txt"/>')), 'ambiguous_self_closing_html')


def test_nondates_and_private_markup_are_not_echoed():
    result = parse(card(links='<a href="//weibo.com/1/R" title="SYNTHETIC_TOKEN">08月02日 12:34</a>',
                        extra='<form><p node-type="feed_list_content_full">PRIVATE_TOKEN</p></form>'))
    assert result['status'] == 'posts' and result['posts'][0]['date_title'] == ''
    assert 'TOKEN' not in json.dumps(result)


def test_missing_optional_dependency_fails_closed_without_install(monkeypatch):
    import builtins
    original = builtins.__import__
    def missing(name, *args, **kwargs):
        if name == 'lxml':
            raise ImportError('synthetic missing optional dependency')
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', missing)
    result = parse(card())
    halted(result, 'lxml_not_installed')
    assert result['integrated'] is False


@pytest.mark.parametrize('ctype', ['text/html;\ncharset=utf-8', 'text/html; charset=utf-8\r\n',
                                   'text/html;\vcharset=utf-8'])
def test_mime_control_whitespace_is_rejected(ctype):
    halted(subject.parse_html(html(card()), content_type=ctype), 'content_type_requires_html_utf8')


@pytest.mark.parametrize('markup', ['<![BOGUS[abc]]>', '<div', '<!DOCTYPE html SYSTEM "x">'])
def test_malformed_syntax_never_leaks_parser_exception(markup):
    halted(parse(markup))


@pytest.mark.parametrize('raw', ['2026-08-01T16:00:00Z', '2026-08-02T00:00:00+08:00',
                                 '2026-08-03 00:00+08:00'])
def test_timezone_dates_preserved_for_pure_interpreter(raw):
    post = parse(card(links='<a href="//weibo.com/1/R" title="' + raw + '">08月02日 12:34</a>'))['posts'][0]
    assert post['date_title'] == raw


def test_exact_byte_and_field_limits_are_accepted():
    base = html(card('x' * subject.MAX_TEXT_CHARS, ident='1' * subject.MAX_ID_CHARS))
    padding = b'<!--' + b'x' * (subject.MAX_BODY_BYTES - len(base) - 7) + b'-->'
    body = base.replace(b'</body>', padding + b'</body>')
    assert len(body) == subject.MAX_BODY_BYTES
    result = subject.parse_html(body, content_type=CTYPE)
    assert result['status'] == 'posts' and result['response_body_bytes'] == subject.MAX_BODY_BYTES
    assert len(result['posts'][0]['text']) == subject.MAX_TEXT_CHARS
    assert len(result['posts'][0]['id']) == subject.MAX_ID_CHARS


def test_exact_card_limit_is_accepted():
    result = parse(card() * subject.MAX_CARDS)
    assert result['status'] == 'posts' and result['cards'] == subject.MAX_CARDS
