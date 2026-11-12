"""Read-only Tieba sampling with the installed MediaCrawler client.

Run with external/MediaCrawler/.venv/Scripts/python.exe. No SDK edits, stealth
injection, proxy rotation, credential export, or automatic challenge handling.
Search cards are discovery only; publication evidence comes from thread pages.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timezone
import hashlib
import inspect
import json
from pathlib import Path
import re
import sys
import traceback
import uuid
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / 'external/MediaCrawler'
FOLDER = ROOT / 'data/tieba_year'
PROFILE = SDK / 'browser_data/memescope_tieba_year_user_data_dir'
WINDOW = ['2025-10-26', '2026-10-25']
ORIGIN = 'https://tieba.baidu.com'
ALLOWED = {('/mo/q/search/multsearch', 'GET'), ('/c/s/pc/sync', 'GET'),
           ('/c/f/pb/page_pc', 'POST')}


class SamplingStop(RuntimeError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def challenge_reason(status, title, text):
    if status in {401, 403, 429}:
        return f'platform_http_{status}'
    if '百度安全验证' in title or '访问验证' in title:
        return 'manual_verification_required'
    if any(phrase in text for phrase in ('访问过于频繁', '请完成安全验证', '请输入验证码后继续', '请通过验证后继续')):
        return 'manual_verification_required'
    return None


def response_shape(data):
    inner = data.get('data') if isinstance(data.get('data'), dict) else {}
    cards = inner.get('card_list') if isinstance(inner.get('card_list'), list) else []
    return {'keys': sorted(str(k) for k in data), 'data_keys': sorted(str(k) for k in inner),
            'cards': len(cards), 'card_styles': dict(Counter(str(c.get('cardStyle')) for c in cards if isinstance(c, dict))),
            'thread_field_types': [{k: type(card['data'].get(k)).__name__
                                    for k in ('tid', 'title', 'content', 'time', 'create_time')}
                                   for card in cards if isinstance(card, dict)
                                   and card.get('cardStyle') == 'thread' and isinstance(card.get('data'), dict)][:3],
            'pagination': {k: v for k, v in inner.items() if k in {'has_more', 'hasmore', 'has_next', 'total', 'pn'} and isinstance(v, (bool, int))}}


def coerce_native_epochs(data):
    """The live API mixes numeric and string Unix epochs; SDK localtime needs numbers."""
    targets = [(data.get('first_floor'), ('time',)), (data.get('thread'), ('create_time',))]
    posts = data.get('post_list')
    if isinstance(posts, list):
        targets.extend((row, ('time',)) for row in posts)
    inner = data.get('data')
    cards = inner.get('card_list') if isinstance(inner, dict) else None
    if isinstance(cards, list):
        targets.extend((card.get('data'), ('time', 'create_time')) for card in cards
                       if isinstance(card, dict) and (card.get('cardStyle') == 'thread' or card.get('cardInfo') == 'thread'))
    converted = 0
    for row, fields in targets:
        if not isinstance(row, dict):
            continue
        for key in fields:
            value = row.get(key)
            if isinstance(value, str) and re.fullmatch(r'[0-9]{10}|[0-9]{13}', value):
                row[key] = int(value)
                converted += 1
    return converted


def native_binding():
    sys.path.insert(0, str(SDK))
    from media_platform.tieba.client import BaiduTieBaClient
    from media_platform.tieba.field import SearchNoteType, SearchSortType
    from tools import utils
    # Do not let upstream error logging dump response objects or account fields.
    utils.logger.disabled = True
    expected = SDK / 'media_platform/tieba/client.py'
    if Path(inspect.getsourcefile(BaiduTieBaClient.get_notes_by_keyword)).resolve() != expected.resolve():
        raise RuntimeError('unexpected_native_search_binding')
    return BaiduTieBaClient, SearchNoteType, SearchSortType


def valid_source_id(value):
    return isinstance(value, (str, int)) and re.fullmatch(r'[1-9][0-9]*', str(value)) is not None


def tieba_origin(url):
    parts = urlsplit(url)
    return (parts.scheme == 'https' and parts.hostname == 'tieba.baidu.com'
            and parts.netloc in {'tieba.baidu.com', 'tieba.baidu.com:443'})


def records_from_page(data, client):
    """Only explicit first-floor/individual comment dates become evidence."""
    note = client._page_extractor.extract_note_detail_from_api(data)
    thread = data.get('thread') or {}
    first = data.get('first_floor') or {}
    identities = [value for value in (thread.get('id'), thread.get('tid'), first.get('tid'))
                  if value is not None and value != '']
    if (not identities or any(not valid_source_id(value) or str(value) != note.note_id for value in identities)):
        raise ValueError('thread_identity_not_verified')
    thread_id = note.note_id
    first_id = first.get('id')
    if first_id is not None and first_id != '' and not valid_source_id(first_id):
        raise ValueError('invalid_first_floor_id')
    result = []
    source = 'first_floor.time' if first.get('time') else 'thread.create_time'
    stamp = first.get('time') or thread.get('create_time')
    # Upstream note.desc may fall back to origin_thread_info.abstract: that is
    # not evidence of this thread's first-floor body or comment context.
    body = client._page_extractor._extract_api_content_text(first.get('content'))
    context = '\n'.join(v for v in [note.title, body] if v)
    result.append({'kind': 'post', 'source_id': thread_id, 'thread_id': thread_id,
                   'parent_id': '', 'post_id': str(first_id or ''),
                   'title': note.title, 'text': body,
                   'publication': {'value': stamp, 'source': source},
                   'source_url': f'{ORIGIN}/p/{thread_id}',
                   'body_source': 'first_floor' if body else 'thread_title_only',
                   'body_truncated': not bool(body),
                   'total_replay_num': note.total_replay_num})
    raw_comments = [row for row in data.get('post_list', []) if isinstance(row, dict)]
    if any(row.get('id') is not None and row.get('id') != '' and not valid_source_id(row['id']) for row in raw_comments):
        raise ValueError('invalid_comment_id')
    by_id = {str(row.get('id')): row for row in raw_comments}
    comments = client._page_extractor.extract_tieba_note_parent_comments_from_api(data, note)
    for comment in comments:
        if not valid_source_id(comment.comment_id):
            raise ValueError('invalid_comment_id')
        raw = by_id.get(comment.comment_id, {})
        # The first floor is the root post, not a second independent comment.
        if (first_id is not None and str(raw.get('id')) == str(first_id)) or str(raw.get('floor')) == '1':
            continue
        result.append({'kind': 'comment', 'source_id': comment.comment_id,
                       'thread_id': thread_id, 'parent_id': comment.parent_comment_id,
                       'text': comment.content, 'context': context,
                       'publication': {'value': raw.get('time'), 'source': 'comment.time'},
                       'source_url': f'{ORIGIN}/p/{thread_id}?pid={comment.comment_id}',
                       'sub_comment_count': comment.sub_comment_count})
    return result


async def collect(args):
    stop_path = FOLDER / 'PLATFORM_STOP.json'
    previous_stop = stop_path.read_bytes() if stop_path.exists() else None
    manual_review = bool(getattr(args, 'resume_after_manual', False))
    if previous_stop is not None and not manual_review:
        raise SamplingStop('platform_stop_requires_review_and_manual_resolution')
    Base, NoteType, SortType = native_binding()
    from playwright.async_api import async_playwright
    batch = 'tieba-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid.uuid4().hex[:8]
    target = FOLDER / 'runs' / batch
    target.mkdir(parents=True)
    state = {'schema': 'memescope.tieba.run.v1', 'batch': batch, 'window': WINDOW,
             'queries': args.query, 'started_at': now(), 'status': 'starting',
             'api_requests': 0, 'responses': [], 'receipts': [], 'searches': [],
             'window_complete': False, 'max_api_requests': args.max_api_requests,
             'manual_review_requested': manual_review,
             'previous_stop_sha256': hashlib.sha256(previous_stop).hexdigest() if previous_stop is not None else None,
             'limits': {'search_pages': args.search_pages, 'thread_pages': args.thread_pages},
             'native_client_sha256': hashlib.sha256((SDK/'media_platform/tieba/client.py').read_bytes()).hexdigest(),
             'methodology': '关键词发现后筛发表时间；无已验证年度搜索参数；不是全站或全年完整样本。'}
    state_path = target / 'state.json'
    save_json(state_path, state)

    class Client(Base):
        async def _fetch_json_by_browser(self, uri, method='GET', params=None, data=None, use_sign=False):
            if (uri, method.upper()) not in ALLOWED:
                raise SamplingStop('unexpected_api_route')
            if state['api_requests'] >= args.max_api_requests:
                raise SamplingStop('request_budget_reached')
            if not tieba_origin(self.playwright_page.url):
                raise SamplingStop('browser_left_tieba_origin')
            params = {k: v for k, v in (params or {}).items() if v is not None}
            data = {k: v for k, v in (data or {}).items() if v is not None}
            if use_sign:
                fields = data if method.upper() == 'POST' else params
                fields.setdefault('subapp_type', 'pc')
                fields.setdefault('_client_type', '20')
                fields['sign'] = self._sign_pc_params(fields)
            url = ORIGIN + uri + ('?' + urlencode(params) if params else '')
            state['api_requests'] += 1
            event = {'attempt': state['api_requests'], 'route': uri, 'method': method, 'started_at': now()}
            state['responses'].append(event)
            save_json(state_path, state)
            if state['api_requests'] > 1:
                await asyncio.sleep(args.interval)
            response = await self.playwright_page.evaluate('''async ({url, method, body}) => {
              const options = {method, credentials:'include', redirect:'error', signal:AbortSignal.timeout(30000),
                headers:{Accept:'application/json, text/plain, */*'}};
              if (method === 'POST') {options.headers['Content-Type']='application/x-www-form-urlencoded;charset=UTF-8'; options.body=body;}
              const res=await fetch(url,options); return {status:res.status,text:await res.text()};
            }''', {'url': url, 'method': method.upper(), 'body': urlencode(data)})
            event['http_status'] = response['status']
            event['body_sha256'] = hashlib.sha256(response['text'].encode()).hexdigest()
            event['received_at'] = now()
            reason = challenge_reason(response['status'], '', '')
            if reason:
                raise SamplingStop(reason)
            if response['status'] != 200:
                raise SamplingStop('unexpected_http_status_' + str(response['status']))
            try:
                parsed = json.loads(response['text'])
            except ValueError:
                raise SamplingStop(challenge_reason(response['status'], '', response['text']) or 'non_json_api_response') from None
            if not isinstance(parsed, dict):
                raise SamplingStop('unexpected_api_shape')
            error_text = ' '.join(parsed[key] for key in ('error_msg', 'error') if isinstance(parsed.get(key), str))
            reason = challenge_reason(200, '', error_text)
            if reason:
                raise SamplingStop(reason)
            code = parsed.get('error_code', parsed.get('no', 0))
            if str(code) not in {'0', 'None'}:
                event['api_error_code'] = str(code)[:32] if re.fullmatch(r'-?\d+', str(code)) else 'non_numeric'
                message = str(parsed.get('error_msg') or parsed.get('error') or parsed.get('error_msg') or '')
                reason = 'manual_login_required' if '登录' in message else 'platform_api_error'
                raise SamplingStop(reason)
            event['shape'] = response_shape(parsed)
            event['numeric_epoch_conversions'] = coerce_native_epochs(parsed)
            save_json(state_path, state)
            self.last_api_data = parsed
            return parsed

    context = None
    try:
        async with async_playwright() as pw:
            context = await pw.chromium.launch_persistent_context(str(PROFILE), channel='chrome', headless=False)
            try:
                page = context.pages[0] if context.pages else await context.new_page()
                home = await page.goto(ORIGIN, wait_until='domcontentloaded', timeout=45000)
                title = await page.title()
                visible = await page.locator('body').inner_text(timeout=10000)
                state['homepage'] = {'http_status': home.status if home else None,
                                     'same_origin': tieba_origin(page.url),
                                     'title_class': 'verification' if any(v in title for v in ('百度安全验证', '访问验证'))
                                                    else 'login' if '登录' in title else 'other'}
                reason = challenge_reason(home.status if home else None, title, visible)
                if reason:
                    raise SamplingStop(reason)
                if not state['homepage']['same_origin']:
                    raise SamplingStop('homepage_redirect_requires_review')
                if home is None or home.status != 200:
                    raise SamplingStop('homepage_http_status_' + str(home.status if home else None))
                client = Client(playwright_page=page)
                state['status'] = 'running'
                seen = set()
                for search_page in range(1, args.search_pages + 1):
                    for query in args.query:
                        notes = await client.get_notes_by_keyword(query, page=search_page, page_size=20,
                                                                 sort=SortType.TIME_DESC, note_type=NoteType.FIXED_THREAD)
                        if any(not valid_source_id(note.note_id) for note in notes):
                            raise SamplingStop('invalid_native_candidate_id')
                        search = {'query': query, 'page': search_page, 'candidate_count': len(notes),
                                  'thread_ids': [n.note_id for n in notes], 'visible_end': False}
                        state['searches'].append(search)
                        save_json(state_path, state)
                        # Empty parsed lists never prove that visible search is exhausted.
                        if not notes:
                            search['status'] = 'no_parsed_candidates_coverage_unknown'
                            continue
                        for candidate in notes:
                            if candidate.note_id in seen:
                                continue
                            seen.add(candidate.note_id)
                            for thread_page in range(1, args.thread_pages + 1):
                                data = await client._get_pc_page_data(candidate.note_id, page=thread_page)
                                records = records_from_page(data, client)
                                if any(row['thread_id'] != candidate.note_id for row in records):
                                    raise SamplingStop('response_thread_id_mismatch')
                                receipt = {'schema': 'memescope.tieba.receipt.v1', 'platform': 'tieba',
                                           'batch': batch, 'query': query, 'collected_at': now(), 'records': records,
                                           'provenance': {'collector': 'MediaCrawler/native Tieba client + MemeScope',
                                                          'thread_id': candidate.note_id, 'thread_page': thread_page,
                                                          'page': thread_page, 'request_kind': 'api_detail',
                                                          'route': '/c/f/pb/page_pc',
                                                          'response_sha256': state['responses'][-1]['body_sha256'],
                                                          'second_level_replies_collected': False}}
                                name = f'{candidate.note_id}-page-{thread_page}.json'
                                save_json(target / 'receipts' / name, receipt)
                                state['receipts'].append({'file': name, 'records': len(records)})
                                save_json(state_path, state)
                                print(json.dumps({'receipt': name, 'records': len(records), 'api_requests': state['api_requests']}, ensure_ascii=False), flush=True)
                                page_info = data.get('page') or {}
                                total_pages = page_info.get('total_page')
                                if isinstance(total_pages, int) and total_pages <= thread_page:
                                    break
                state['status'] = 'bounded_sample_finished'
            finally:
                # Close the persistent browser before Playwright stops its driver.
                # A close failure must not replace a refusal/verification exception.
                handling_error = sys.exc_info()[0] is not None
                try:
                    await context.close()
                except Exception as exc:
                    state['cleanup_error_type'] = type(exc).__name__
                    if not handling_error:
                        raise
                finally:
                    context = None
    except SamplingStop as exc:
        reason = str(exc)
        state['status'] = 'paused' if reason == 'request_budget_reached' else 'stopped_requires_review'
        state['stop_reason'] = reason
        if reason != 'request_budget_reached':
            stop_event = {'at': now(), 'reason': reason, 'batch': batch}
            save_json(target / 'platform-stop.json', stop_event)
            if not stop_path.exists():
                save_json(stop_path, stop_event)
    except Exception as exc:
        state['status'] = 'error'
        state['error_type'] = type(exc).__name__
        state['error_trace'] = [{'file': Path(frame.f_code.co_filename).name,
                                 'function': frame.f_code.co_name, 'line': line}
                                for frame, line in traceback.walk_tb(exc.__traceback__)]
        # Error objects may contain response payloads or session tokens: never log them.
    finally:
        state['finished_at'] = now()
        save_json(state_path, state)
        print(json.dumps({'state': str(state_path.relative_to(ROOT)), 'status': state['status'],
                          'reason': state.get('stop_reason'), 'error_type': state.get('error_type'),
                          'api_requests': state['api_requests'], 'receipts': len(state['receipts'])}, ensure_ascii=False), flush=True)
    return 0 if state['status'] in {'bounded_sample_finished', 'paused'} else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query', action='append', required=True)
    parser.add_argument('--search-pages', type=int, default=1)
    parser.add_argument('--thread-pages', type=int, default=1)
    parser.add_argument('--max-api-requests', type=int, default=40)
    parser.add_argument('--interval', type=float, default=2.0)
    parser.add_argument('--resume-after-manual', action='store_true',
                        help='Only after user-confirmed manual verification; recheck normally and retain existing STOP audit.')
    args = parser.parse_args()
    if min(args.search_pages, args.thread_pages, args.max_api_requests) < 1 or args.interval < 2:
        parser.error('positive page/request limits and interval >= 2 seconds required')
    sys.path.insert(0, str(ROOT))
    from scripts.run_weibo_year import keyword_plan
    from backend import store
    approved = {row['keyword'] for row in keyword_plan(store.load_catalog())}
    if not all(query in approved for query in args.query):
        parser.error('queries must come from the unchanged 150-entry catalog plan')
    try:
        return asyncio.run(collect(args))
    except SamplingStop as exc:
        print(str(exc))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
