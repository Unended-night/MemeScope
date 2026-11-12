"""Pure Tieba PC request parameters and receipt-v1 projections; no I/O or SDK.

Only protocol facts are encoded here: the three existing read-only routes, PC
form fields, and the normal sorted-field MD5 convention. No upstream models,
extractors, time conversion, browser, HTTP client, or implementation is loaded.
The caller owns HTTP/API refusal, login and verification handling, keeps tbs in
memory, and MUST NOT persist request dictionaries containing session material.

Search cards are navigation, not publication evidence. Their summaries and times
are never returned. Missing pagination remains missing; card count proves nothing.
Detail output is the ``records`` array of memescope.tieba.receipt.v1, not an
entire envelope. Only this thread's title/first_floor and individual comments are
projected. API timestamps remain unchanged for the offline importer.
"""
from __future__ import annotations

import hashlib
import re

ORIGIN = 'https://tieba.baidu.com'
SEARCH_ROUTE = '/mo/q/search/multsearch'
SYNC_ROUTE = '/c/s/pc/sync'
DETAIL_ROUTE = '/c/f/pb/page_pc'
ALLOWED_ROUTES = frozenset({(SEARCH_ROUTE, 'GET'), (SYNC_ROUTE, 'GET'), (DETAIL_ROUTE, 'POST')})

# Fixed PC protocol suffix, not a user credential. It is not an authentication
# bypass: requests still require the caller's normally verified browser session.
_PC_SUFFIX = b'36770b1f34c9bbf2e7d1a99d2b82fa9e'


def _id(value):
    # Match the importer's ID contract, including its 32-digit maximum.
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError('invalid_source_id')
    result = str(value)
    if not re.fullmatch(r'[1-9][0-9]{0,31}', result):
        raise ValueError('invalid_source_id')
    return result


def _positive(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError('expected_positive_integer')
    return value


def _object(value):
    if not isinstance(value, dict):
        raise ValueError('expected_json_object')
    return value


def sign_pc_params(params: dict) -> str:
    """Sign scalar PC form fields, excluding sign/sig/None; never mutate params.

    The digest input is sorted ``key=value`` fields with no separators followed
    by the fixed PC suffix, UTF-8 encoded BEFORE form/URL encoding. Booleans and
    compound values are not supported wire values. This is not cookie handling.
    """
    _object(params)
    if any(not isinstance(key, str) for key in params):
        raise ValueError('invalid_parameter_name')
    digest = hashlib.md5()
    for name in sorted(params.keys() - {'sign', 'sig'}):
        value = params[name]
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            raise ValueError('invalid_parameter_value')
        digest.update(name.encode('utf-8'))
        digest.update(b'=')
        digest.update(str(value).encode('utf-8'))
    digest.update(_PC_SUFFIX)
    return digest.hexdigest()


def _signed(fields):
    params = {'subapp_type': 'pc', '_client_type': '20', **fields}
    return {**params, 'sign': sign_pc_params(params)}


def build_sync_params() -> dict:
    """Signed GET query for SYNC_ROUTE; caller reads data.anti.tbs in memory."""
    return _signed({})


def build_search_params(query: str, page: int, size: int = 20) -> dict:
    """Signed GET query for SEARCH_ROUTE (time-descending, one-based page).

    Preserve the requested size and query verbatim; do not add speculative date
    filters, silently clamp results, or impose a small campaign quota.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError('query_requires_nonempty_string')
    return _signed({'word': query, 'pn': _positive(page), 'rn': _positive(size),
                    'st': '1', 'needbrand': 1, 'sug_type': 2, 'come_from': 'search'})


def build_detail_params(thread_id: str | int, page: int, tbs: str) -> dict:
    """Signed POST form for DETAIL_ROUTE; sensitive ephemeral tbs is NOT saved."""
    if not isinstance(tbs, str) or not tbs.strip():
        raise ValueError('verified_session_tbs_required')
    return _signed({'kz': _id(thread_id), 'pn': _positive(page), 'tbs': tbs,
                    'lz': 0, 'r': 2, 'mark_type': 0, 'back': 0, 'fr': '',
                    'session_request_times': 1})


def parse_search(payload: dict) -> dict:
    """Return thread_ids, navigation, pagination and two card counts.

    thread_card_count is counted before deduplication. unknown_card_count counts
    unrecognized/missing/conflicting non-thread markers, and must be zero before
    an empty parsed page can be accepted as evidence of no visible thread cards.
    Either marker being 'thread' requires validating that card, even in conflict.
    Pagination contains ONLY explicitly present data.has_more/current_page.
    Values retain their JSON types (including '0'); callers must compare flags
    explicitly, not use string truthiness. Missing flags are unknown, even for
    empty pages. Every thread card is processed, without a page-size slice.
    """
    data = _object(_object(payload).get('data'))
    cards = data.get('card_list')
    if not isinstance(cards, list):
        raise ValueError('search_card_list_required')
    navigation, thread_ids = [], []
    thread_card_count = unknown_card_count = 0
    # These non-thread styles occur in the existing real search shape receipt.
    known_other = ('hot_topic', 'forum', 'related_user', 'guesslikecard')
    for card in cards:
        if not isinstance(card, dict):
            raise ValueError('invalid_search_card')
        markers = (card.get('cardStyle'), card.get('cardInfo'))
        if 'thread' not in markers:
            if (not any(marker in known_other for marker in markers)
                    or any(marker is not None and marker not in known_other for marker in markers)):
                unknown_card_count += 1
            continue
        thread_card_count += 1
        row = _object(card.get('data'))
        tid = _id(row.get('tid'))
        item = {'tid': tid}
        for key in ('pid', 'floor'):
            if row.get(key) not in (None, ''):
                item[key] = _id(row[key])
        if tid not in thread_ids:
            thread_ids.append(tid)
        if item not in navigation:
            navigation.append(item)
    pagination = {}
    if 'has_more' in data:
        value = data['has_more']
        if type(value) not in (bool, int, str) or value not in (False, True, '0', '1'):
            raise ValueError('invalid_has_more')
        pagination['has_more'] = value
    if 'current_page' in data:
        value = data['current_page']
        if (isinstance(value, bool) or not isinstance(value, (int, str))
                or not re.fullmatch(r'0|[1-9][0-9]*', str(value))):
            raise ValueError('invalid_current_page')
        pagination['current_page'] = value
    return {'thread_ids': thread_ids, 'navigation': navigation, 'pagination': pagination,
            'thread_card_count': thread_card_count, 'unknown_card_count': unknown_card_count}


def _text(content):
    # Only explicit type 0 is confirmed plain visible text. Type 1 link anchors
    # are not yet verified from raw payloads; omit them along with emoticons,
    # images, audio, missing types and all other metadata. Never recurse.
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ''
    pieces = []
    for part in content:
        if (isinstance(part, dict) and type(part.get('type')) in (int, str)
                and part['type'] in (0, '0') and isinstance(part.get('text'), str)):
            pieces.append(part['text'])
        else:
            # Dropping media must not join separate text into an invented hit.
            pieces.append('\n')
    return ''.join(pieces).strip()


def _time(value):
    # Keep valid JSON scalar time values raw, but never leak nested metadata.
    return value if isinstance(value, (str, int)) and not isinstance(value, bool) else None


def _count(record, target, value):
    if (isinstance(value, (str, int)) and not isinstance(value, bool)
            and re.fullmatch(r'0|[1-9][0-9]*', str(value))):
        record[target] = value


def records_from_detail(payload: dict) -> list[dict]:
    """Project this thread and its first-level floors to receipt-v1 records.

    All supplied thread identities must agree. A post's source_id/thread_id is
    the TID; its optional post_id is the native first-floor PID. Comment source_id
    is its own PID, parent_id is empty (these are first-level replies). No nested
    replies or arbitrary account/context fields are copied. Validate response TID
    against the requested TID in the caller as well.
    """
    data = _object(payload)
    thread = _object(data.get('thread'))
    first = {} if data.get('first_floor') is None else _object(data['first_floor'])
    identities = [_id(value) for value in (thread.get('id'), thread.get('tid'), first.get('tid'))
                  if value is not None and value != '']
    if not identities or len(set(identities)) != 1:
        raise ValueError('thread_identity_not_verified')
    tid = identities[0]
    first_pid = _id(first['id']) if first.get('id') not in (None, '') else ''
    title = thread.get('title', '')
    if not isinstance(title, str):
        raise ValueError('invalid_thread_title')
    body = _text(first.get('content'))
    title = title.strip()
    stamp, source = first.get('time'), 'first_floor.time'
    if stamp is None or stamp == '':
        # Observed later-page create_time follows that page's first reply,
        # not the original post. Only an explicitly identified first page may
        # use it when first_floor.time is missing; comments keep their own time.
        pagination = data.get('page')
        page = pagination.get('current_page') if isinstance(pagination, dict) else None
        stamp = thread.get('create_time') if type(page) in (str, int) and str(page) == '1' else None
        source = 'thread.create_time'
    root = {'kind': 'post', 'source_id': tid, 'thread_id': tid, 'parent_id': '',
            'post_id': first_pid, 'title': title, 'text': body,
            'publication': {'value': _time(stamp), 'source': source},
            'source_url': f'{ORIGIN}/p/{tid}',
            'body_source': 'first_floor' if body else 'thread_title_only',
            'body_truncated': not bool(body)}
    _count(root, 'total_replay_num', thread.get('reply_num'))
    result = [root]
    context = '\n'.join(part for part in (title, body) if part)
    posts = data.get('post_list', [])
    if not isinstance(posts, list):
        raise ValueError('invalid_post_list')
    for raw in posts:
        row = _object(raw)
        pid = _id(row.get('id'))
        if row.get('tid') not in (None, '') and _id(row['tid']) != tid:
            raise ValueError('comment_thread_id_mismatch')
        if pid == first_pid or (type(row.get('floor')) in (str, int) and str(row['floor']) == '1'):
            continue
        comment = {'kind': 'comment', 'source_id': pid, 'thread_id': tid,
                   'parent_id': '', 'text': _text(row.get('content')), 'context': context,
                   'publication': {'value': _time(row.get('time')), 'source': 'comment.time'},
                   'source_url': f'{ORIGIN}/p/{tid}?pid={pid}'}
        _count(comment, 'sub_comment_count', row.get('sub_post_number'))
        result.append(comment)
    return result


def preview_records_from_detail(payload: dict) -> list[dict]:
    """Project only embedded post_list previews, never all nested replies.

    Validate the enclosing detail with the unchanged first-level parser. Accept
    nonempty previews only as {pid: parent PID, sub_post_list: [child objects]},
    the shape observed from ordinary PC20 page_pc responses. Do not inspect an
    independent first_floor preview or guess a direct-list/other wrapper shape.
    Parent, wrapper and child identities must agree with their own roles.

    Keep each child's own raw time (missing stays unknown) and filtered content;
    never copy parent text, title, date, accounts or nested descendants. The URL
    conservatively locates the verified enclosing floor, not an invented child
    permalink. body_source marks the partial observation scope, not completeness.
    This function does not change request builders, routes or page fingerprints.
    """
    primary = records_from_detail(payload)
    tid = primary[0]['thread_id']
    posts = payload.get('post_list', [])
    floor_ids = {_id(parent['id']) for parent in posts}
    if primary[0]['post_id']:
        floor_ids.add(primary[0]['post_id'])
    result, child_parents = [], {}
    for parent in posts:
        wrapper = parent.get('sub_post_list')
        if wrapper is None or wrapper == {} or wrapper == []:
            continue
        if not isinstance(wrapper, dict) or 'sub_post_list' not in wrapper:
            raise ValueError('invalid_preview_wrapper')
        pid = _id(parent['id'])
        if pid == tid:
            raise ValueError('preview_parent_is_thread_id')
        if 'pid' in wrapper and _id(wrapper['pid']) != pid:
            raise ValueError('preview_wrapper_pid_mismatch')
        if wrapper.get('tid') not in (None, '') and _id(wrapper['tid']) != tid:
            raise ValueError('preview_wrapper_tid_mismatch')
        children = wrapper['sub_post_list']
        if children is None:
            continue
        if not isinstance(children, list):
            raise ValueError('invalid_preview_child_list')
        if not children:
            continue
        if 'pid' not in wrapper:
            raise ValueError('preview_wrapper_pid_required')
        for child in children:
            if not isinstance(child, dict):
                raise ValueError('invalid_preview_child')
            child_id = _id(child.get('id'))
            if child_id == tid or child_id in floor_ids:
                raise ValueError('preview_child_id_conflict')
            if child.get('tid') not in (None, '') and _id(child['tid']) != tid:
                raise ValueError('preview_child_tid_mismatch')
            if child_id in child_parents and child_parents[child_id] != pid:
                raise ValueError('preview_child_parent_mismatch')
            child_parents[child_id] = pid
            result.append({
                'kind': 'comment', 'source_id': child_id, 'thread_id': tid,
                'parent_id': pid, 'text': _text(child.get('content')),
                'publication': {'value': _time(child.get('time')), 'source': 'comment.time'},
                'source_url': f'{ORIGIN}/p/{tid}?pid={pid}',
                'body_source': 'embedded_preview',
            })
    return result
