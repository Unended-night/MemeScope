"""Open only the dedicated Tieba browser for the user's manual verification.

No crawler, search, API requests, stealth scripts, challenge solving or credential
export. Complete the site's normal verification/login, close this dedicated
window, and tell the assistant to continue. A later collector invocation still
checks the real HTTP response; closing the window is not proof of success.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'external/MediaCrawler/browser_data/memescope_tieba_year_user_data_dir'


async def open_manual_window(timeout):
    from playwright.async_api import async_playwright, TimeoutError as BrowserTimeout, Error as BrowserError
    evidence = {'mode': 'manual_verification_only', 'started_at': datetime.now(timezone.utc).isoformat(),
                'automatic_search_requests': 0, 'verification_success_asserted': False}
    path = ROOT / 'data/tieba_year/manual' / (uuid.uuid4().hex + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        context = None
        try:
            context = await pw.chromium.launch_persistent_context(str(PROFILE), channel='chrome', headless=False)
            page = context.pages[0] if context.pages else await context.new_page()
            response = await page.goto('https://tieba.baidu.com', wait_until='domcontentloaded', timeout=45000)
            evidence['initial_http_status'] = response.status if response else None
            evidence['initial_same_origin'] = urlsplit(page.url).hostname == 'tieba.baidu.com'
            evidence['initial_verification_page'] = '验证' in await page.title()
            print('贴吧专用窗口已打开：请本人完成站点验证或登录，随后关闭这个专用窗口并回复“继续”。', flush=True)
            path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
            await context.wait_for_event('close', timeout=timeout * 1000)
            evidence['status'] = 'window_closed_by_user_result_not_assumed'
        except BrowserTimeout:
            evidence['status'] = 'manual_window_timeout'
        except BrowserError as exc:
            evidence['status'] = 'browser_error'
            evidence['error_type'] = type(exc).__name__
        finally:
            if context is not None:
                try:
                    await context.close()
                except BrowserError:
                    pass  # User may already have closed the entire dedicated browser.
            evidence['finished_at'] = datetime.now(timezone.utc).isoformat()
            path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
            print(json.dumps({'evidence': str(path.relative_to(ROOT)), 'status': evidence.get('status')}, ensure_ascii=False), flush=True)
    return 0 if evidence.get('status') == 'window_closed_by_user_result_not_assumed' else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout', type=int, default=900, help='Seconds to wait for the user; no automated retry')
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error('--timeout must be positive')
    return asyncio.run(open_manual_window(args.timeout))


if __name__ == '__main__':
    raise SystemExit(main())
