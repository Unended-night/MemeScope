"""Pure log redaction shared by the collector and its subprocess guard."""
from __future__ import annotations
import re

LEGACY_NETWORK_MESSAGE = '网络请求失败，已停止，不自动重试；请人工检查平台状态。'
LEGACY_REMOTE_DISCONNECT = 'Server disconnected without sending a response.'
TRANSPORT_CLASSES = frozenset({
    'httpx.ConnectError', 'httpx.ConnectTimeout', 'httpx.ReadError',
    'httpx.ReadTimeout', 'httpx.WriteError', 'httpx.WriteTimeout',
    'httpx.PoolTimeout', 'httpx.RemoteProtocolError',
})
# Evidence of platform denial/verification must never become a transport waiver.
# Log counters, fractional timestamps and traceback source-line numbers are not
# HTTP evidence. Status codes require protocol/status context or a standalone
# status message. Native exception/cause text is checked more conservatively.
PLATFORM_RISK_EVIDENCE = re.compile(
    r'HTTP(?:/\d(?:\.\d)?)?\s*[:=]?\s*[345]\d\d\b|'
    r'\b(?:status(?:[_ ]code)?|response(?:[_ ]status)?|error[_ ]code|code|returned)\b'
    r'\s*[:=]?\s*[345]\d\d\b|'
    r'\b(?:403\s+Forbidden|429\s+Too\s+Many\s+Requests)\b|'
    r'(?:^|\|)\s*(?:403|429)\s*$|'
    r'captcha|challenge|verification|verify\s+(?:account|identity)|'
    r'验证码|访问限制|额外验证|登录失效|登录失败|未登录|'
    r'not[ _-]*logged[ _-]*in|login[ _-]*(?:required|failed)|'
    r'\bredirect(?:ed|s|ion)?\b|重定向|平台要求跳转', re.I)
EXCEPTION_STATUS_EVIDENCE = re.compile(r'\b(?:403|429)\b')


def verified_transport_exception(error):
    """Return an allowlisted class only, never arbitrary exception text.

    A RemoteProtocolError is not inherently a safe transport interruption: only
    the exact no-response disconnect is accepted, not malformed server replies.
    The caller must separately establish that no HTTP response was received.
    """
    import httpx
    name = f'{type(error).__module__}.{type(error).__name__}'
    if name not in TRANSPORT_CLASSES or type(error) is not getattr(httpx, type(error).__name__, None):
        return None
    if name == 'httpx.RemoteProtocolError' and str(error) != LEGACY_REMOTE_DISCONNECT:
        return None
    seen, current = set(), error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        # Inspect in memory only: never persist native exception text. Redaction
        # must not hide denial evidence inside an exception mentioning secrets.
        text = str(current)
        if EXCEPTION_STATUS_EVIDENCE.search(text) or PLATFORM_RISK_EVIDENCE.search(text):
            return None
        current = current.__cause__ or current.__context__
    return name

# Drop the whole line rather than attempting to expose part of a credential.
SENSITIVE = re.compile(
    r'cookie|authorization|bearer\s|sessdata|wbpsess|ssologinstate|'
    r'access[_-]?token|refresh[_-]?token|xsec[_-]?token|'
    r'api[_-]?key|password|passwd|[?&](?:token|ticket|signature|sign|auth)=|'
    r'https?://[^\s/]+:[^\s/]+@', re.I)


def redact_log_line(line: str) -> str:
    line = re.sub(r'\x1b\[[0-9;]*m', '', line)
    return '[敏感登录字段已隐藏]' if SENSITIVE.search(line) else line[:1000]
