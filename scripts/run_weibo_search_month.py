"""Owned-cookie bridge to the unchanged date-aware weibo-search spider."""
import argparse
import asyncio
import inspect
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT / 'external' / 'weibo-search'
sys.path.insert(0, str(ROOT))
from scripts.run_weibo_original import KEYWORDS


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def native_child(folder):
    sys.path.insert(0, str(REPO))
    os.chdir(folder)
    os.environ['SCRAPY_SETTINGS_MODULE'] = 'weibo.settings'
    from scrapy import signals
    from scrapy.crawler import CrawlerProcess
    from scrapy.utils.project import get_project_settings
    from weibo.spiders.search import SearchSpider
    settings = get_project_settings()
    settings.set('KEYWORD_LIST', KEYWORDS, priority='cmdline')
    settings.set('START_DATE', '2026-09-25', priority='cmdline')
    settings.set('END_DATE', '2026-10-24', priority='cmdline')
    settings.set('WEIBO_TYPE', 0, priority='cmdline')
    settings.set('CONTAIN_TYPE', 0, priority='cmdline')
    settings.set('REGION', ['全部'], priority='cmdline')
    settings.set('LIMIT_RESULT', 0, priority='cmdline')
    settings.set('FEEDS', {str(folder / 'output' / 'weibo-search.jsonl'):
                         {'format': 'jsonlines', 'encoding': 'utf-8', 'overwrite': True}}, priority='cmdline')
    if Path(inspect.getsourcefile(SearchSpider.start_requests)).resolve() != REPO / 'weibo' / 'spiders' / 'search.py':
        raise RuntimeError('Native date-search binding mismatch')
    if settings.get('JOBDIR') or settings.getbool('HTTPCACHE_ENABLED'):
        raise RuntimeError('Persistent request/header storage is not enabled for this task')
    process = CrawlerProcess(settings)
    crawler = process.create_crawler(SearchSpider)
    progress = {'planned_keywords': KEYWORDS, 'seen_keywords': [], 'responses': 0, 'items': 0,
                'source_stop': None, 'window_complete': False}

    def received(response, request, spider=None):
        spider = spider or crawler.spider
        progress['responses'] += 1
        keyword = request.meta.get('keyword')
        if keyword in KEYWORDS and keyword not in progress['seen_keywords']:
            progress['seen_keywords'].append(keyword)
        if response.status in {401, 403, 429} and not progress['source_stop']:
            progress['source_stop'] = f'source_http_{response.status}'
            crawler.engine.close_spider(spider, reason=progress['source_stop'])
        write_json(folder / 'native-progress.json', progress)

    def scraped(item, response, spider):
        progress['items'] += 1
        write_json(folder / 'native-progress.json', progress)

    crawler.signals.connect(received, signal=signals.response_downloaded, weak=False)
    crawler.signals.connect(scraped, signal=signals.item_scraped, weak=False)
    binding = {'project': 'dataabc/weibo-search', 'commit': 'b4535b71d36ae61d13ab0083a18a152914f14ba7',
               'native_start_requests': True, 'keywords': KEYWORDS, 'start_date': '2026-09-25',
               'end_date': '2026-10-24', 'weibo_type': 0, 'limit_result': 0,
               'download_delay': settings.getfloat('DOWNLOAD_DELAY'),
               'further_threshold': settings.getint('FURTHER_THRESHOLD'),
               'cookies_saved': False, 'window_complete': False}
    write_json(folder / 'native-binding.json', binding)
    startup_errors = []
    starting = process.crawl(crawler)
    starting.addErrback(lambda failure: startup_errors.append(failure.type.__name__))
    process.start()
    stats = crawler.stats.get_stats()
    progress['startup_errors'] = startup_errors
    progress['finish_reason'] = stats.get('finish_reason')
    progress['finished_at'] = datetime.now(timezone.utc).isoformat()
    write_json(folder / 'native-progress.json', progress)
    print(json.dumps(progress, ensure_ascii=False))
    return 1 if startup_errors or not progress['finish_reason'] else (2 if progress['source_stop'] else 0)


async def owned_cookie():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp('http://127.0.0.1:9235')
        cookies = await browser.contexts[0].cookies(['https://s.weibo.com/'])
        if not any(c['name'] == 'SUB' for c in cookies):
            raise RuntimeError('Existing owned browser has no search-domain login cookie')
        return '; '.join(f"{c['name']}={c['value']}" for c in cookies)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--job', required=True)
    parser.add_argument('--scrapy-child', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-f0-9]{32}', args.job):
        raise ValueError('Invalid owned job id')
    folder = ROOT / 'data' / 'crawler' / args.job
    if args.scrapy_child:
        return native_child(folder)
    (folder / 'output').mkdir(parents=True, exist_ok=False)
    cookie = asyncio.run(owned_cookie())
    env = os.environ.copy()
    env.update({'WEIBO_COOKIE': cookie, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
    command = [str(REPO / '.venv' / 'Scripts' / 'python.exe'), str(Path(__file__).resolve()),
               '--scrapy-child', '--job', args.job]
    with (folder / 'native.log').open('w', encoding='utf-8') as log:
        child = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        print(json.dumps({'date_search_job': args.job, 'native_pid': child.pid}, ensure_ascii=False), flush=True)
        del cookie
        env.pop('WEIBO_COOKIE', None)
        return child.wait()


if __name__ == '__main__':
    raise SystemExit(main())
