"""Verify one normal date-scoped public search in the owned browser; no crawl."""
import asyncio
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://s.weibo.com/weibo?' + urlencode({
    'q': '人机', 'typeall': '1', 'suball': '1',
    'timescope': 'custom:2026-09-25-0:2026-10-25-0', 'page': '1'})


async def main():
    report = {'requested_url': URL, 'month_window': ['2026-09-25', '2026-10-24'],
              'window_complete': False, 'cookies_saved': False}
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp('http://127.0.0.1:9235')
        context = browser.contexts[0]
        cookies = await context.cookies(['https://s.weibo.com/'])
        report['search_cookie_count'] = len(cookies)
        report['has_sub_cookie'] = any(c['name'] == 'SUB' for c in cookies)
        page = await context.new_page()
        try:
            response = await page.goto(URL, wait_until='domcontentloaded', timeout=60000)
            report['http_status'] = response.status if response else None
            try:
                await page.wait_for_selector('div.card-wrap[mid], div.card-no-result', timeout=15000)
            except PlaywrightTimeout:
                pass
            parsed = urlsplit(page.url)
            report['final_origin_path'] = f'{parsed.scheme}://{parsed.netloc}{parsed.path}'
            report['weibo_cards'] = await page.locator('div.card-wrap[mid]').count()
            report['native_layout_cards'] = await page.locator('div.card-wrap[mid] div.card-feed div.content div.info').count()
            report['no_result_marker'] = await page.locator('div.card-no-result').count() > 0
            report['visible_date_samples'] = [text.strip() for text in (
                await page.locator('div.card-wrap[mid] div.from a:first-child').all_text_contents())[:8]]
            title = await page.title()
            report['login_or_visitor_title'] = any(marker in title for marker in ['登录', 'Visitor', '访客'])
            report['usable_date_search'] = bool(report['http_status'] == 200 and report['weibo_cards'] > 0
                                                and report['native_layout_cards'] > 0
                                                and not report['login_or_visitor_title'])
        finally:
            await page.close()
    (ROOT / 'artifacts' / 'weibo-search-date-probe.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    asyncio.run(main())
