"""Real production-browser checks of manual plan; NEVER starts login/crawl."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts'
URL = os.environ.get('MEMESCOPE_URL', 'http://127.0.0.1:8765')


def main():
    OUT.mkdir(exist_ok=True)
    errors, mutations = [], []
    browser_paths = [Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'), Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')]
    executable = next(str(p) for p in browser_paths if p.exists())
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=executable)
        context = browser.new_context(viewport={'width': 1500, 'height': 1000})
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: mutations.append(r.url) if r.method == 'POST' else None)
        # Fail-safe: even a frontend regression cannot cause an actual job here.
        page.route('**/api/crawler/start', lambda route: route.abort())
        page.route('**/api/crawler/login', lambda route: route.abort())
        before = context.request.get(URL + '/api/status').json()
        jobs_before = context.request.get(URL + '/api/crawler/status').json()['jobs']
        page.goto(URL, wait_until='networkidle')
        page.get_by_role('button', name='管理语料', exact=True).click()
        page.get_by_role('tab', name='真实数据采集', exact=True).click()
        expect(page.get_by_role('button', name='微博', exact=True)).to_have_attribute('aria-pressed', 'true')
        panel = page.get_by_role('region', name='前 30 行微博采集计划')
        expect(panel).to_contain_text('来源行数 30')
        expect(panel.get_by_role('button', name='填入关键词').first).to_be_visible()
        expect(page.get_by_role('button', name='开始真实采集')).to_be_disabled()
        expect(page.get_by_role('button', name='登录微博', exact=True)).to_be_enabled()
        panel.get_by_role('button', name='填入关键词').first.click()
        expect(page.get_by_role('textbox', name='搜索关键词（单个）')).to_have_value('人机 梗')
        expect(page.get_by_role('spinbutton', name='保留帖子上限')).to_have_value('1')
        expect(page.get_by_role('spinbutton', name='保留帖子上限')).to_have_attribute('max', '3')
        expect(page.get_by_role('button', name='开始真实采集')).to_be_disabled()
        page.get_by_role('checkbox').check()
        expect(page.get_by_role('button', name='开始真实采集')).to_be_enabled()
        page.get_by_role('textbox', name='搜索关键词（单个）').fill('牛马,绿茶')
        expect(page.get_by_role('button', name='开始真实采集')).to_be_disabled()
        page.get_by_role('textbox', name='搜索关键词（单个）').fill('人机 梗')
        page.screenshot(path=str(OUT / 'weibo-plan-desktop.png'), full_page=True)
        page.get_by_role('button', name='哔哩哔哩（本轮不可采集）', exact=True).click()
        expect(page.get_by_role('button', name='开始真实采集')).to_be_disabled()
        expect(page.get_by_role('button', name='登录微博', exact=True)).to_have_count(0)
        page.get_by_role('button', name='微博', exact=True).click()
        page.set_viewport_size({'width': 390, 'height': 844})
        overflow = page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 2')
        page.screenshot(path=str(OUT / 'weibo-plan-mobile.png'), full_page=True)
        after = context.request.get(URL + '/api/status').json()
        jobs_after = context.request.get(URL + '/api/crawler/status').json()['jobs']
        assert [j['id'] for j in jobs_before] == [j['id'] for j in jobs_after]
        assert (before['real_posts'], before['real_comments']) == (after['real_posts'], after['real_comments'])
        context.close()
        browser.close()
    report = {'url': URL, 'page_errors': errors, 'post_requests': mutations, 'mobile_overflow': overflow,
              'real_posts': after['real_posts'], 'real_comments': after['real_comments'],
              'checks': ['ordered plan 30 source entries', 'Weibo default', 'manual fill no job', 'consent required', 'single keyword and hard post cap', 'login-only entry exists', 'other platform blocked', 'mobile layout', 'unchanged real counts and task IDs'],
              'note': 'No login, crawler, import, or actual platform data requests started by this test.'}
    (OUT / 'weibo-browser-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert not errors and not mutations and not overflow


if __name__ == '__main__':
    main()
