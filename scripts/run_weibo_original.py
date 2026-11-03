"""Run MediaCrawler's original Weibo start/search with task configuration only.

No MemeScope request guard, custom pagination, retries, sleep or batch supervisor.
Run using external/MediaCrawler/.venv/Scripts/python.exe from the SDK directory.
MEMESCOPE_WEIBO_OUTPUT selects this run's original JSONL output directory.
"""
from __future__ import annotations

import inspect
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT / 'external' / 'MediaCrawler'
KEYWORDS = ['人机', '唐', '老登', '安卓', '预制', '主理人', '红温', '抽象', '偷感', '草台班子',
            '癫公', '出生', '飞舞', '逆天', '小丑', '老六', '显眼包', '公主', '破防', '下头',
            '普信', '油腻', '绿茶', '白莲花', '圣母', '巨婴', '舔狗', '牛马', '韭菜', '菊花']


def configure():
    os.chdir(REPO)  # The original SDK loads libs/ relative to its project root.
    sys.path.insert(0, str(REPO))
    import config
    config.PLATFORM = 'wb'
    config.KEYWORDS = ','.join(KEYWORDS)
    config.CRAWLER_MAX_NOTES_COUNT = 1000  # White's selected original parameter.
    config.USER_DATA_DIR = 'memescope_%s_user_data_dir'
    config.CDP_DEBUG_PORT = 9235
    config.CDP_CONNECT_EXISTING = True  # Only the owned, dedicated browser.
    config.AUTO_CLOSE_BROWSER = False
    config.ENABLE_GET_COMMENTS = False  # Requested corpus is posts, not comments.
    config.ENABLE_GET_MEDIA = False
    config.ENABLE_GET_WORDCLOUD = False
    return config


def main():
    check_only = '--check-only' in sys.argv
    config = configure()
    import main as native
    from media_platform.weibo.core import WeiboCrawler
    expected = (REPO / 'media_platform' / 'weibo' / 'core.py').resolve()
    binding = {
        'mode': 'original_mediacrawler_weibo',
        'native_start': Path(inspect.getsourcefile(WeiboCrawler.start)).resolve() == expected,
        'native_search': Path(inspect.getsourcefile(WeiboCrawler.search)).resolve() == expected,
        'custom_guard_loaded': 'backend.mediacrawler_guard' in sys.modules,
        'planned_keywords': KEYWORDS,
        'crawler_max_notes_count': config.CRAWLER_MAX_NOTES_COUNT,
        'sleep_seconds': config.CRAWLER_MAX_SLEEP_SEC,
        'search_type': config.WEIBO_SEARCH_TYPE,
        'full_text': config.ENABLE_WEIBO_FULL_TEXT,
        'comments': config.ENABLE_GET_COMMENTS,
        'cdp_port': config.CDP_DEBUG_PORT,
        'connect_existing': config.CDP_CONNECT_EXISTING,
        'window_complete': False,
    }
    assert binding['native_start'] and binding['native_search']
    assert not binding['custom_guard_loaded']
    assert binding['sleep_seconds'] == 2
    if check_only:
        print(json.dumps(binding, ensure_ascii=False))
        return
    output = Path(os.environ['MEMESCOPE_WEIBO_OUTPUT']).resolve()
    if output.parent.parent != (ROOT / 'data' / 'crawler').resolve() or output.name != 'output':
        raise ValueError('Output must be an owned data/crawler/<job>/output directory')
    output.mkdir(parents=True, exist_ok=True)
    (output.parent / 'native-binding.json').write_text(json.dumps(binding, ensure_ascii=False, indent=2), encoding='utf-8')
    sys.argv = [str(REPO / 'main.py'), '--platform', 'wb', '--lt', 'qrcode', '--type', 'search',
                '--keywords', config.KEYWORDS, '--crawler_max_notes_count', '1000',
                '--get_comment', 'false', '--get_sub_comment', 'false', '--get_media', 'false',
                '--enable_ip_proxy', 'false', '--headless', 'false',
                '--save_data_option', 'jsonl', '--save_data_path', str(output)]
    from tools.app_runner import run
    run(native.main, native.async_cleanup, cleanup_timeout_seconds=15.0)


if __name__ == '__main__':
    main()
