"""OFFLINE candidate: bytes in, bounded PUBLIC fields out; no execution or I/O.

Uses already-installed, pinned lxml 6.0.0 (no fallback/install); it is now available
in the main project env. Integration and live execution are NOT approved.
Not a browser receipt or proof of server-authenticated access: browser-context
cookies alone do not establish authentication. No scope/status proof or live gate
is supplied; the caller must bind HTTP status/final URL separately. Content-Type
must be exactly text/html with one explicit UTF-8 charset; decoding is strict,
with an optional UTF-8 BOM.
A static no-result marker CANNOT establish computed visibility: it ALWAYS halts,
including when recommendation cards coexist. No result ever authorizes zero
eligible posts. Hidden auth markup is conservative stop evidence, not visibility.
Yearless dates remain raw for the existing pure date interpreter's observed year.
"""
from __future__ import annotations

from datetime import date, datetime
from html.parser import HTMLParser
import hashlib
import re
from urllib.parse import urlsplit

ACQUISITION = 'browser_context_http_html_snapshot'
PARSER_VERSION = 'static_parse_v1'
SOURCE = ACQUISITION + '/' + PARSER_VERSION
LIVE_ENABLED = False
MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_NODES, MAX_DEPTH, MAX_CARDS = 20000, 128, 100
MAX_TEXT_CHARS, MAX_FIELD_CHARS, MAX_ID_CHARS = 20000, 256, 32
IGNORED = {'script', 'style', 'template', 'noscript', 'iframe', 'object', 'embed',
           'form', 'input', 'textarea', 'select', 'button', 'meta', 'link'}
INERT = {'script', 'style', 'template', 'noscript'}
EXPAND = {'fl_unfold', 'feed_list_unfold'}
FOLD = {'fl_fold', 'feed_list_fold'}
CHALLENGE = re.compile(r'访问频次过高|访问过于频繁|访问频繁|请求过于频繁|访问异常|请输入验证码|完成验证后|安全验证|解除账号异常')
IDENTITY = re.compile(r'captcha|geetest|verifycode|verify_code|verification|seccode', re.I)
LOGIN = re.compile(r'Visitor System|微博登录|登录 - 微博|请先登录|登录后查看', re.I)
NO_RESULT = re.compile(r'没有找到|未找到|暂无|搜索结果为空|以下是推荐|热门推荐')
CONTENT_TYPE = re.compile(r'text/html\s*;\s*charset\s*=\s*(?:utf-8|"utf-8")\s*', re.I | re.ASCII)


class _Reject(ValueError):
    pass


class _SyntaxCheck(HTMLParser):
    """Conservative balanced subset; optional end tags/fragments are unsupported."""
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.stack, self.count, self.roots = [], 0, 0

    def handle_starttag(self, tag, attrs):
        if not self.stack:
            self.roots += 1
            if tag != 'html' or self.roots != 1:
                raise _Reject('incomplete_html_document')
        self.count += 1
        if len({name for name, _ in attrs}) != len(attrs):
            raise _Reject('duplicate_html_attribute')
        if self.count > MAX_NODES or len(self.stack) > MAX_DEPTH:
            raise _Reject('tree_limit')
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        if tag not in self.VOID:
            raise _Reject('ambiguous_self_closing_html')
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise _Reject('malformed_html')

    def handle_data(self, data):
        if not self.stack and data.strip():
            raise _Reject('malformed_html')

    def handle_decl(self, decl):
        if not re.fullmatch(r'doctype\s+html\s*', decl, re.I):
            raise _Reject('unsupported_declaration')

    def unknown_decl(self, data):
        raise _Reject('unsupported_declaration')


def _has(node, cls):
    return cls in node.get('class', '').split()


def _card(node):
    return _has(node, 'card-wrap') and node.get('mid') is not None


def _inside(node, predicate):
    return any(predicate(parent) for parent in node.iterancestors())


def _control(node, expand_only=False):
    return node.tag == 'a' and (node.get('action-type') in (EXPAND if expand_only else EXPAND | FOLD)
           or node.get('node-type') in ({'feed_list_content_more'} if expand_only
                                      else {'feed_list_content_more', 'feed_list_content_less'}))


def _text(node, limit=MAX_FIELD_CHARS):
    def pieces(el):
        if not isinstance(el.tag, str) or el.tag in IGNORED or _card(el) or _has(el, 'card-comment') or _control(el):
            return
        if el.text:
            yield el.text
        for child in el:
            yield from pieces(child)
            if child.tail:
                yield child.tail
    text = ''.join(pieces(node)).strip()
    if len(text) > limit:
        raise _Reject('public_field_limit')
    return text


def _date_like(raw):
    text = re.sub(r'\s+', ' ', raw.strip())
    if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}(?::[0-9]{2})?(?:Z|[+-][0-9]{2}:[0-9]{2})', text):
        try:
            return datetime.fromisoformat(text.replace('Z', '+00:00')).utcoffset() is not None
        except ValueError:
            return False
    m = re.fullmatch(r'([0-9]{4})[年/-]([0-9]{1,2})[月/-]([0-9]{1,2})日?(?:[ T]+([0-9]{1,2}):([0-9]{2})(?::([0-9]{2}))?)?', text)
    if m:
        y, month, day, hh, mm, ss = m.groups()
    else:
        m = re.fullmatch(r'([0-9]{1,2})月([0-9]{1,2})日(?: ([0-9]{1,2}):([0-9]{2}))?', text)
        if m:
            month, day, hh, mm = m.groups()
            y, ss = '2000', None  # Validate possible month/day, NEVER assign this year.
        else:
            m = re.fullmatch(r'(?:今天|昨日|昨天)\s*([0-9]{1,2}):([0-9]{2})', text)
            return bool(m and int(m[1]) < 24 and int(m[2]) < 60)
    try:
        date(int(y), int(month), int(day))
        return int(hh or 0) < 24 and int(mm or 0) < 60 and int(ss or 0) < 60
    except ValueError:
        return False


def _date_link(node):
    href = node.get('href', '')
    if not href or len(href) > 2048 or re.search(r'[\x00-\x20\\]', href):
        return False
    try:
        url = urlsplit('https:' + href if href.startswith('//') else href)
        valid = (url.scheme in {'http', 'https'} and not url.username and not url.password
                 and url.port in {None, 80, 443} and re.fullmatch(r'(?:(?:www|m)\.)?weibo\.(?:com|cn)', url.hostname or ''))
    except ValueError:
        return False
    return bool(valid and (_date_like(node.get('title', '')) or _date_like(_text(node))))


def _post(card):
    own = lambda el: not _inside(el, lambda p: _has(p, 'card-comment') or p.tag in IGNORED) and next(
        (p for p in el.iterancestors() if _card(p)), None) is card
    feeds = [el for el in card.iterdescendants() if _has(el, 'content') and own(el)
             and el.getparent() is not None and _has(el.getparent(), 'card-feed')]
    if len(feeds) != 1:
        raise _Reject('ambiguous_card_feed')
    nodes = [el for el in feeds[0].iterdescendants() if own(el)]
    full = [el for el in nodes if el.tag == 'p' and el.get('node-type') == 'feed_list_content_full']
    short = [el for el in nodes if el.tag == 'p' and _has(el, 'txt') and el not in full]
    bodies = full or short
    if not bodies:
        raise _Reject('missing_post_body')
    texts = [_text(el, MAX_TEXT_CHARS) for el in bodies]
    if not texts[0] or len(set(texts)) != 1:
        raise _Reject('ambiguous_post_body')
    dates = [el for el in nodes if el.tag == 'a' and _inside(el, lambda p: p.tag == 'div' and _has(p, 'from'))
             and _date_link(el)]
    if not dates:
        raise _Reject('missing_post_date')
    date_fields = [tuple(raw if _date_like(raw) else '' for raw in (_text(el), el.get('title', ''))) for el in dates]
    if len(set(date_fields)) != 1 or any(len(value) > MAX_FIELD_CHARS for value in date_fields[0]):
        raise _Reject('ambiguous_post_date')
    ident = card.get('mid', '')
    if not re.fullmatch(r'[0-9]{1,' + str(MAX_ID_CHARS) + '}', ident):
        raise _Reject('invalid_post_id')
    counts = {}
    for name, action in [('likes', 'like'), ('comments', 'comment'), ('shares', 'forward')]:
        values = [_text(el) for el in card.iterdescendants() if own(el) and el.tag == 'a'
                  and el.get('action-type') == 'feed_list_' + action
                  and _inside(el, lambda p: _has(p, 'card-act'))]
        if len(set(values)) > 1:
            raise _Reject('ambiguous_post_count')
        counts[name] = values[0] if values else None
    return dict(id=ident, text=texts[0], date_text=date_fields[0][0], date_title=date_fields[0][1],
                **counts, truncated=not full and any(_control(el, True) for b in bodies for el in b.iterdescendants()))


def parse_html(body: bytes, *, content_type: str) -> dict:
    """No files, clients, URL following, rendering, or authentication are performed.

    Rejections have fixed reason codes and no partial posts or untrusted diagnostics.
    Identical duplicate IDs collapse; any conflicting duplicate fails closed.
    Unknowns use no_results=None, so safe_result/interpret cannot authorize query 2.
    Body hash/count describe the supplied bytes, NOT independently verified receipt.
    """
    if type(body) is not bytes:
        raise TypeError('body_must_be_bytes')
    result = dict(source=SOURCE, acquisition=ACQUISITION, parser_version=PARSER_VERSION,
                  response_body_sha256=hashlib.sha256(body).hexdigest(), response_body_bytes=len(body),
                  posts=[], cards=0, no_results=None, page_count=None, challenge=False, login=False,
                  status='unknown', reason='unrecognized_static_html', should_halt=True,
                  live_enabled=False, integrated=False)
    try:
        if not body or len(body) > MAX_BODY_BYTES:
            raise _Reject('body_size_limit')
        if (not isinstance(content_type, str) or len(content_type) > 128
                or re.search(r'[^\x20-\x7e\t]', content_type) or not CONTENT_TYPE.fullmatch(content_type)):
            raise _Reject('content_type_requires_html_utf8')
        try:
            text = body.decode('utf-8-sig', errors='strict')
        except UnicodeDecodeError:
            raise _Reject('invalid_utf8') from None
        if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', text):
            raise _Reject('invalid_html_control')
        if re.search(r'<\?xml|<!ENTITY|<!\[CDATA\[', text, re.I) or any(
                not re.fullmatch(r'<!doctype\s+html\s*>', decl, re.I)
                for decl in re.findall(r'<!doctype[^>]*>', text, re.I)):
            raise _Reject('unsupported_declaration')
        syntax = _SyntaxCheck()
        try:
            syntax.feed(text)
            syntax.close()
        except _Reject:
            raise
        except (ValueError, AssertionError):
            raise _Reject('malformed_html') from None
        if syntax.stack or syntax.roots != 1:
            raise _Reject('malformed_html')
        try:
            from lxml import etree
        except ImportError:
            raise _Reject('lxml_not_installed') from None
        parser = etree.HTMLParser(encoding='utf-8', no_network=True, huge_tree=False,
                                  recover=False, remove_comments=True)
        try:
            root = etree.fromstring(text.encode('utf-8'), parser)
        except (etree.LxmlError, ValueError):
            raise _Reject('malformed_html') from None
        if root is None or parser.error_log:
            raise _Reject('malformed_html')
        nodes = list(root.iter())
        if len(nodes) > MAX_NODES or any(sum(1 for _ in el.iterancestors()) > MAX_DEPTH for el in nodes):
            raise _Reject('tree_limit')
        # Meta encoding conflicts and refresh are not honored; refresh always halts.
        for el in nodes:
            if el.tag == 'meta':
                kind = el.get('http-equiv', '').strip().lower()
                charset = el.get('charset')
                if kind == 'refresh':
                    raise _Reject('meta_refresh_not_followed')
                if charset is not None and charset.lower() != 'utf-8':
                    raise _Reject('conflicting_html_encoding')
                if kind == 'content-type' and not CONTENT_TYPE.fullmatch(el.get('content', '')):
                    raise _Reject('conflicting_html_encoding')
        cards = [el for el in nodes if _card(el) and not _inside(el, _card)
                 and not _inside(el, lambda p: p.tag in INERT or _has(p, 'card-comment'))]
        result['cards'] = len(cards)
        if len(cards) > MAX_CARDS:
            raise _Reject('card_limit')
        outside = [el for el in nodes if not _card(el) and not _inside(el, _card)
                   and el.tag not in INERT and not _inside(el, lambda p: p.tag in INERT)]
        # Scan text fragments, not attributes or raw HTML; never echo platform UI.
        def ui_pieces(el):
            if _card(el) or el.tag in INERT:
                return
            if el.text:
                yield el.text
            for child in el:
                yield from ui_pieces(child)
                if child.tail:
                    yield child.tail
        ui_text = ''.join(ui_pieces(root))
        result['challenge'] = bool(CHALLENGE.search(ui_text) or any(
            IDENTITY.search(' '.join(el.get(k, '') for k in ('id', 'class', 'name')))
            or (el.tag in {'iframe', 'form'} and re.search(r'captcha|geetest|verify|security|seccheck',
                el.get('src', '') + el.get('action', ''), re.I)) for el in outside))
        result['login'] = bool(LOGIN.search(ui_text) or any(
            el.tag == 'input' and el.get('type', '').lower() == 'password' for el in outside))
        if result['challenge'] or result['login']:
            result['status'] = 'blocked'
            raise _Reject('static_auth_or_challenge_markup')
        if any(_has(el, 'card-no-result') for el in outside):
            raise _Reject('no_results_visibility_unverified')
        if NO_RESULT.search(ui_text):
            raise _Reject('ambiguous_no_results_or_recommendations')
        if not cards:
            raise _Reject('unrecognized_static_html')
        if any(_has(el, 'card-wrap') and el.get('mid') is None for el in outside):
            raise _Reject('card_identity_missing')
        posts = {}
        for card in cards:
            post = _post(card)
            if post['id'] in posts and posts[post['id']] != post:
                raise _Reject('conflicting_duplicate_post')
            posts[post['id']] = post
        # Pagination is public markup evidence only, never permission to follow it.
        pages = []
        for el in outside:
            if el.tag == 'li' and _inside(el, lambda p: _has(p, 's-scroll')):
                m = re.fullmatch(r'(?:第\s*)?([0-9]{1,6})\s*页?', _text(el))
                if m and int(m[1]) > 0:
                    pages.append(int(m[1]))
        result.update(posts=list(posts.values()), no_results=False, page_count=max(pages) if pages else None,
                      status='posts', reason='static_public_fields_only', should_halt=False)
    except _Reject as exc:
        result['reason'] = str(exc)
    return result
