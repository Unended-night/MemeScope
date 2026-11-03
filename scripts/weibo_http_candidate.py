"""OFFLINE HTTP candidate; production acquisition is unconditionally disabled.

Only explicitly supplied synthetic APIRequestContext doubles are supported. There
is no Playwright import, environment/CLI override, browser, or production-state
integration. This is not authentication or collection approval.

The static parser's 2 MiB input cap does NOT bound APIRequestContext's buffered
response memory. A future live factory requires separate owned-worker containment
and review; this module deliberately supplies no browser-lifetime implementation.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import date, timedelta
from urllib.parse import urlencode

from scripts.weibo_candidate_receipt import static_metadata
from scripts.weibo_static_html import parse_html

LIVE_ENABLED = False
INTEGRATED = False
_DISABLED = 'live_http_candidate_disabled_pending_containment'

# Frozen pilot scope from probe_weibo_missing_days.make_url/task. Do not import
# the runner or its state machinery. Exact canonical strings deliberately reject
# even equivalent reordered/alternate-encoded URLs (a stricter scope guard).
_ALLOWED_URLS = frozenset(
    'https://s.weibo.com/weibo?' + urlencode(dict(
        q=keyword, typeall='1', suball='1',
        timescope=f'custom:{day}-0:{date.fromisoformat(day) + timedelta(days=1)}-0',
        page='1'))
    for day in ('2026-08-02', '2026-03-03', '2026-06-02')
    for keyword in ('人机', '牛马')
)


class CandidateError(RuntimeError):
    """Fixed reason only; never transport diagnostics, call logs, or secrets."""


@asynccontextmanager
async def fresh_driver_factory(*, intended_url: str):
    """Reserved production interface: cannot be enabled, including under -O."""
    # Unconditional, not assert/flag/config dependent; no import or I/O precedes it.
    raise CandidateError(_DISABLED)
    yield  # pragma: no cover -- preserve the async-contextmanager interface


def candidate_for_test(*, fake_request_context, intended_url: str):
    """Bind ONE intent to an explicit offline double; return an async callable.

    Call with ``await candidate()``: no URL, headers, kwargs, retry, navigation,
    fallback, or second request is available. This seam is not a live factory and
    must never be supplied a real or wrapped live client. Known Playwright types
    are rejected defensively, without importing Playwright. Caller owns the fake
    context; the candidate owns/disposes every response handle it receives.
    """
    if type(intended_url) is not str or intended_url not in _ALLOWED_URLS:
        raise CandidateError('intent_url_outside_pilot')
    if any(cls.__module__.startswith('playwright')
           for cls in type(fake_request_context).__mro__):
        raise CandidateError('test_seam_requires_fake_context')
    return _SingleIntent(fake_request_context, intended_url)


class _SingleIntent:
    __slots__ = ('__request', '__url', '__spent')

    def __init__(self, request, url):
        self.__request, self.__url, self.__spent = request, url, False

    async def __call__(self):
        if self.__spent:
            raise CandidateError('request_intent_already_consumed')
        # Consume and detach the capability BEFORE property access or any await:
        # transport failure, cancellation, reentry, and later reuse cannot retry.
        self.__spent = True
        request, intended_url = self.__request, self.__url
        self.__request = self.__url = None
        response = None
        platform_reason = None  # Evidence from this response only, never exception text.
        try:
            response = await request.get(
                intended_url, max_redirects=0, max_retries=0,
                fail_on_status_code=False, timeout=15000)
            request = None
            http_status = response.status
            if type(http_status) is not int or not 100 <= http_status <= 599:
                raise CandidateError('invalid_http_status')
            if 300 <= http_status < 400:
                platform_reason = f'platform_http_redirect_{http_status}'
            elif http_status >= 400:
                platform_reason = f'platform_http_{http_status}'
            final_url = response.url
            if type(final_url) is not str or final_url != intended_url:
                # Do not echo an unexpected URL: it may contain login tokens.
                platform_reason = 'platform_scope_redirect_required'
                raise CandidateError('unexpected_final_url')
            headers = response.headers
            if type(headers) is not dict:
                raise CandidateError('invalid_response_headers')
            content_types = [value for key, value in headers.items()
                             if type(key) is str and key.lower() == 'content-type']
            content_type = content_types[0] if len(content_types) == 1 else ''
            headers = None
            body = await response.body()
            if type(body) is not bytes:
                raise CandidateError('response_body_must_be_bytes')
            result = parse_html(body, content_type=content_type)
            body = None
            result.update(http_status=http_status, final_url=final_url)
            if http_status != 200:
                blocked = http_status in (401, 403, 418, 429)
                result.update(
                    posts=[], no_results=None, should_halt=True,
                    status='blocked' if blocked else 'unknown',
                    reason=('http_access_blocked' if blocked else
                            'http_redirect_not_followed' if 300 <= http_status < 400
                            else 'http_status_not_ok'))
            static_metadata(result)  # Pure shape/invariant validation, no receipt I/O.
            return result
        except CandidateError as exc:
            # A test double could itself raise this public exception type. Only
            # locally defined diagnostic codes may cross the boundary.
            reason = str(exc)
            if reason not in {'invalid_http_status', 'unexpected_final_url',
                              'invalid_response_headers', 'response_body_must_be_bytes'}:
                reason = 'candidate_request_failed'
            raise CandidateError(reason) from None
        except asyncio.CancelledError:
            raise asyncio.CancelledError('candidate_cancelled') from None
        except Exception:
            raise CandidateError('candidate_request_failed') from None
        finally:
            request = None
            if response is not None:
                try:
                    await response.dispose()
                except asyncio.CancelledError:
                    raise asyncio.CancelledError('candidate_dispose_cancelled') from None
                except Exception:
                    raise CandidateError('response_dispose_failed') from None
                finally:
                    response = None
