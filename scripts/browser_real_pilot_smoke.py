"""Production-browser read-only checks after the first real pilot."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts'
URL = 'http://127.0.0.1:8765'
SOURCE = 'https://m.weibo.cn/detail/5234586180912769'


def main():
    errors, collector_posts = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
        context = browser.new_context(viewport={'width': 1600, 'height': 1050})
        # Restrict this check to local application resources; never visit the source.
        context.route('**/*', lambda route: route.continue_() if route.request.url.startswith(URL + '/') else route.abort())
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('request', lambda request: collector_posts.append(request.url) if request.method == 'POST' and '/api/crawler/' in request.url else None)
        response = page.goto(URL, wait_until='networkidle')
        assert response.status == 200
        expect(page.get_by_role('button', name='真实数据', exact=True)).to_have_attribute('aria-pressed', 'true')
        posts = page.locator('.stat-card').filter(has=page.get_by_text('已采集帖子', exact=True))
        comments = page.locator('.stat-card').filter(has=page.get_by_text('评论语料', exact=True))
        expect(posts.locator('.stat-value')).to_have_text('1篇')
        expect(comments.locator('.stat-value')).to_have_text('3条')
        screenshot = OUT / 'catalog-first-real-pilot.png'
        page.screenshot(path=str(screenshot), full_page=True)
        page.get_by_label('搜索梗词条').fill('人机')
        card = page.locator('.meme-card').filter(has=page.get_by_role('heading', name='人机', exact=True)).first
        expect(card).to_be_visible()
        card.click()
        expect(page.get_by_role('dialog')).to_be_visible()
        expect(page.locator('.example-card')).to_have_count(1)
        expect(page.locator('.example-card p')).to_contain_text('外国人眼里中国人就是人机吗？')
        expect(page.get_by_role('link', name='查看来源')).to_have_attribute('href', SOURCE)
        assert not errors and not collector_posts
        context.close()
        browser.close()
    report = {'url': URL, 'real_posts_displayed': 1, 'real_comments_displayed': 3,
              'matching_examples_displayed': 1, 'source_href': SOURCE,
              'page_errors': errors, 'collector_posts': collector_posts,
              'checks': ['same production URL HTTP200', 'real default', 'real post count',
                         'real comment count', 'meme search', 'actual matching text',
                         'stored source URL', 'no page errors', 'zero collector POSTs'],
              'note': 'Actual browser with real local database; no platform source visit or collection.'}
    target = OUT / 'real-pilot-browser-report.json'
    if target.exists():
        json.loads(target.read_text(encoding='utf-8'))
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True))


if __name__ == '__main__':
    main()
