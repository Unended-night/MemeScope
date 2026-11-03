"""Run in MediaCrawler's own environment. Imports only, never runs main()."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT / 'external' / 'MediaCrawler'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(REPO))
from backend.mediacrawler_guard import install

import os
os.chdir(REPO)
guard = install(ROOT / 'artifacts' / 'guard-import-check', purpose='login')
import main
from media_platform.weibo.client import WeiboClient
from media_platform.weibo.core import WeiboCrawler

assert not hasattr(WeiboClient.request, 'retry')
assert WeiboClient.request.__module__ == 'backend.mediacrawler_guard'
assert WeiboCrawler.start.__name__ == 'login_start'
assert WeiboCrawler.search.__module__ == 'backend.mediacrawler_guard'
assert main.CrawlerFactory.CRAWLERS['wb'] is WeiboCrawler
assert guard.requests == guard.posts == guard.comments == 0
report = {'official_main_imported': True, 'retry_removed': True,
          'login_only_start_installed': True, 'bounded_search_installed': True,
          'requests': 0, 'posts': 0, 'comments': 0,
          'note': 'Imports only; no browser, login, upstream main(), or collection executed.'}
(ROOT / 'artifacts' / 'guard-import-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report))
