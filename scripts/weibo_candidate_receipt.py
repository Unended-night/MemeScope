"""Pure validation of optional static acquisition metadata; no clients or I/O.

This validates receipt shape and consistency, not the truth of a body digest,
server authentication, live-link accessibility, or permission to collect.
"""
from __future__ import annotations
import re

SOURCE = 'browser_context_http_html_snapshot/static_parse_v1'
FIELDS = ('source', 'acquisition', 'parser_version', 'response_body_sha256',
          'response_body_bytes', 'status', 'reason', 'should_halt',
          'live_enabled', 'integrated')
MARKERS = set(FIELDS) - {'status', 'reason'}


class MetadataError(ValueError):
    pass


def _require(value, code):
    if not value:
        raise MetadataError(code)


def static_metadata(result):
    """Return validated metadata or {} for unlabelled historical DOM results."""
    _require(isinstance(result, dict), 'invalid_static_result')
    if not MARKERS.intersection(result):
        return {}
    _require(all(key in result for key in FIELDS), 'incomplete_static_metadata')
    _require(result['source'] == SOURCE and
             result['acquisition'] == 'browser_context_http_html_snapshot' and
             result['parser_version'] == 'static_parse_v1', 'unsupported_static_source')
    value = result['response_body_sha256']
    _require(type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value),
             'invalid_static_body_digest')
    size = result['response_body_bytes']
    _require(type(size) is int and 0 <= size <= 2**53 - 1, 'invalid_static_body_size')
    _require(result['live_enabled'] is False and result['integrated'] is False,
             'unsupported_static_approval_claim')
    reason = result['reason']
    _require(type(reason) is str and re.fullmatch(r'[a-z][a-z0-9_]{0,100}', reason),
             'invalid_static_reason')
    _require(type(result['should_halt']) is bool and
             type(result.get('challenge')) is bool and type(result.get('login')) is bool,
             'invalid_static_flags')
    _require(type(result.get('http_status')) is int and
             100 <= result['http_status'] <= 599, 'invalid_static_http_status')
    _require(type(result.get('final_url')) is str, 'invalid_static_final_url')
    _require(type(result.get('posts')) is list, 'invalid_static_posts')
    if result['should_halt']:
        _require(result['status'] in ('unknown', 'blocked') and
                 result['no_results'] is None and not result['posts'],
                 'contradictory_static_halt')
    else:
        _require(result['status'] == 'posts' and result['no_results'] is False and
                 bool(result['posts']) and 0 < size <= 2 * 1024 * 1024 and
                 result['http_status'] == 200 and result['challenge'] is False and
                 result['login'] is False, 'contradictory_static_success')
    return {key: result[key] for key in FIELDS}
