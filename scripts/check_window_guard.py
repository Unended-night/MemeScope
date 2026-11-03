"""Run in official collector environment: window bindings only, no platform calls."""
import json
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT / 'external' / 'MediaCrawler'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(REPO))
os.chdir(REPO)
from backend.mediacrawler_guard import install

guard = install(ROOT / 'artifacts' / 'window-guard-import-check', purpose='window', max_comments=0, window_id='0'*32)
import main
from media_platform.weibo.client import WeiboClient
from media_platform.weibo.core import WeiboCrawler
from media_platform.weibo.field import SearchType
assert WeiboCrawler.start.__name__ == 'window_start'
assert main.CrawlerFactory.CRAWLERS['wb'] is WeiboCrawler
assert WeiboClient.request.__module__ == 'backend.mediacrawler_guard'
assert not hasattr(WeiboClient.request, 'retry')
assert SearchType.REAL_TIME.value == '61'
assert guard.requests == guard.posts == guard.comments == 0 and guard.request_budget == 12
report = {'official_main_imported': True, 'window_start_installed': True, 'retry_removed': True,
          'official_real_time_value': SearchType.REAL_TIME.value, 'request_budget': guard.request_budget,
          'requests': 0, 'posts': 0, 'comments': 0, 'note': 'Imports only; no browser/profile, login, API or collection.'}
target = ROOT / 'artifacts' / 'window-guard-import-report.json'
if target.exists():
    json.loads(target.read_text(encoding='utf-8'))
target.write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report))
