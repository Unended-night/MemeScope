"""Official MediaCrawler subprocess adapter with a fail-closed Weibo pilot."""
from __future__ import annotations
import json
import os
import re
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .store import ROOT
from .collector_safety import (redact_log_line, LEGACY_NETWORK_MESSAGE,
                               LEGACY_REMOTE_DISCONNECT, TRANSPORT_CLASSES,
                               PLATFORM_RISK_EVIDENCE)
from .collection_plan import LIMITS, WARNING

REPO = ROOT / 'external' / 'MediaCrawler'
PYTHON = REPO / '.venv' / 'Scripts' / 'python.exe'
READY = ROOT / 'data' / 'mediacrawler_ready.json'
JOBS = ROOT / 'data' / 'crawler'
LOCK = threading.RLock()
ACTIVE = {}
IMPORTER = None
TERMINAL = {'completed', 'failed', 'stopped', 'timeout', 'interrupted', 'login_ready', 'risk_stopped', 'transport_interrupted'}
RISK_STATUSES = {'risk_stopped', 'transport_interrupted'}


def configure_importer(callback):
    global IMPORTER
    IMPORTER = callback


def _browser():
    for path in [r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe']:
        if Path(path).exists():
            return path
    return ''


def _folder(jid):
    if not re.fullmatch(r'[a-f0-9]{32}', jid):
        raise ValueError('无效任务ID')
    return JOBS / jid


def _save(job):
    folder = _folder(job['id'])
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / 'job.json'
    temporary = folder / 'job.tmp'
    temporary.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(target)


def _guard_state(folder):
    try:
        value = json.loads((folder / 'guard-state.json').read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def _logs(folder):
    log = folder / 'crawler.log'
    if not log.exists():
        return []
    with log.open('rb') as f:
        f.seek(max(0, log.stat().st_size - 48000))
        content = f.read().decode('utf-8', errors='replace')
    return [redact_log_line(line) for line in content.splitlines()[-100:]]


def _history():
    history = []
    if JOBS.exists():
        for p in JOBS.glob('*/job.json'):
            try:
                job = json.loads(p.read_text(encoding='utf-8'))
                if re.fullmatch(r'[a-f0-9]{32}', str(job.get('id', ''))) and job['id'] == p.parent.name:
                    history.append(job)
            except (ValueError, OSError):
                continue
    return sorted(history, key=lambda j: j.get('created_at', ''), reverse=True)


def get_job(jid):
    try:
        folder = _folder(jid)
    except ValueError:
        return None
    with LOCK:
        if jid in ACTIVE:
            job = dict(ACTIVE[jid]['job'])
            state = _guard_state(folder)
            if state.get('status') in {'waiting_login', 'running', 'starting'}:
                job.update(status=state['status'], message=state['message'])
            elif state.get('status') in {'completed', 'login_ready'}:
                job['message'] = state['message'] + ' 正在关闭本任务浏览器。'
            elif state.get('status') in RISK_STATUSES:
                # Persist the pause immediately; process cleanup may still be running.
                ACTIVE[jid]['job'].update(status=state['status'], message=state['message'])
                _save(ACTIVE[jid]['job'])
                job.update(status=state['status'], message=state['message'])
            job['guard'] = state
        elif (folder / 'job.json').exists():
            job = json.loads((folder / 'job.json').read_text(encoding='utf-8'))
            if job['status'] not in TERMINAL:
                job.update(status='interrupted', message='服务曾重启；原任务状态不再可信，请人工确认。')
                _save(job)
        else:
            return None
    job['log'] = _logs(folder)
    return job


def status():
    installed = (REPO / 'main.py').exists()
    ready = installed and PYTHON.exists() and READY.exists() and bool(_browser())
    message = ('MediaCrawler可启动；本轮仅开放微博受控试采。请先完成独立登录，再逐词确认。' if ready
               else '源码或独立依赖/浏览器尚未就绪，请运行设置脚本。')
    jobs = [get_job(j['id']) for j in _history()[:8]]
    return {'installed': installed, 'ready': ready, 'path': str(REPO), 'message': message,
            'jobs': [j for j in jobs if j], 'enabled_platforms': ['wb'], 'limits': dict(LIMITS), 'warning': WARNING}


def _utc_time(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.tzinfo is not None and stamp.utcoffset().total_seconds() == 0 else None
    except (ValueError, TypeError, AttributeError):
        return None


def _transport_evidence(job):
    """Validate immutable guard evidence; legacy logs are read only, sanitized.

    A generic network message alone is NEVER a reviewable transport failure.
    Legacy support deliberately recognizes just the observed exact exception.
    """
    if (job.get('platform') != 'wb' or job.get('purpose') != 'crawl'
            or job.get('collection_mode') != 'window' or not job.get('campaign_id')
            or job.get('status') not in RISK_STATUSES or not _utc_time(job.get('finished_at'))):
        return None
    guard = _guard_state(_folder(job['id']))
    snapshot = job.get('guard')
    if isinstance(snapshot, dict) and snapshot and snapshot != guard:
        return None
    try:
        log_path = _folder(job['id']) / 'crawler.log'
        with log_path.open(encoding='utf-8', errors='replace') as stream:
            lines = [redact_log_line(line.rstrip('\r\n')) for line in stream]
    except FileNotFoundError:
        lines = []
    if any(PLATFORM_RISK_EVIDENCE.search(line) for line in lines):
        return None
    if PLATFORM_RISK_EVIDENCE.search(str(job.get('message', '')) + str(guard.get('message', ''))):
        return None
    if guard.get('status') == 'transport_interrupted' and job['status'] == 'transport_interrupted':
        evidence = guard.get('transport_error')
        if (not isinstance(evidence, dict) or evidence.get('version') != 1
                or evidence.get('kind') != 'transport_interrupted'
                or evidence.get('http_response_received') is not False
                or evidence.get('error_class') not in TRANSPORT_CLASSES
                or evidence.get('job_id') != job['id']
                or evidence.get('campaign_id') != job['campaign_id']
                or guard.get('purpose') != 'window'
                or not isinstance(evidence.get('request_number'), int)
                or isinstance(evidence['request_number'], bool)
                or not 1 <= evidence['request_number'] <= 12
                or evidence['request_number'] != guard.get('requests')):
            return None
        return evidence['error_class']
    if (guard.get('status') == job['status'] == 'risk_stopped'
            and guard.get('purpose') == 'window'
            and guard.get('message') == LEGACY_NETWORK_MESSAGE
            and job.get('message') == LEGACY_NETWORK_MESSAGE):
        exact = 'httpx.RemoteProtocolError: ' + LEGACY_REMOTE_DISCONNECT
        if any(line.strip() == exact for line in lines):
            # Any other terminal HTTP exception makes this ambiguous, not safe.
            exceptions = [line.strip() for line in lines if re.match(r'httpx\.[A-Za-z]+(?:Error|Timeout):', line.strip())]
            if exceptions and all(line == exact for line in exceptions):
                return 'httpx.RemoteProtocolError'
    return None


def _reviewed_transport(job):
    """Only an owning campaign's durable review can waive this one failure."""
    try:
        error_class = _transport_evidence(job)
        if not error_class:
            return False
        from . import window_sampling as windows
        state = windows.load(job['campaign_id'])
        if job['id'] not in state.get('jobs', []):
            return False
        reviews = state.get('transport_reviews', [])
        matches = [r for r in reviews if isinstance(r, dict) and r.get('job_id') == job['id']]
        if len(matches) != 1:
            return False
        review = matches[0]
        index, page = review.get('index'), review.get('page')
        when, finished = _utc_time(review.get('reviewed_at')), _utc_time(job.get('finished_at'))
        if (review.get('campaign_id') != state['id'] or review.get('error_class') != error_class
                or not isinstance(index, int) or isinstance(index, bool)
                or not 0 <= index < len(state['queries'])
                or not isinstance(page, int) or isinstance(page, bool) or page < 1
                or when is None or finished is None or when < finished
                or when > datetime.now(timezone.utc)):
            return False
        return sum(isinstance(r, dict) and r.get('index') == index and r.get('page') == page for r in reviews) == 1
    except (ValueError, OSError, TypeError, KeyError, AttributeError):
        return False


def _risk_jobs(history):
    for job in history:
        guard = _guard_state(_folder(job['id']))
        snapshot = job.get('guard')
        if (job.get('status') in RISK_STATUSES or guard.get('status') in RISK_STATUSES
                or isinstance(snapshot, dict) and snapshot.get('status') in RISK_STATUSES):
            yield job


def review_window_transport(cid, risk_acknowledged=True):
    """Explicit human review authorizes ONE resend; never starts collection.

    Original job/guard/log files are not overwritten. The campaign ledger is
    the sole durable waiver and is revalidated by the shared launch preflight.
    """
    from . import window_sampling as windows
    with LOCK:
        if risk_acknowledged is not True:
            raise ValueError('请明确确认账号风险并人工复核本次传输中断；不会自动重试。')
        if ACTIVE:
            raise ValueError('仍有任务或监控清理在运行，不能复核或重发。')
        state = windows.load(cid)
        ids = state.get('jobs', [])
        history = [j for j in _history() if j.get('platform') == 'wb']
        owned = [j for j in history if j.get('campaign_id') == cid]
        if not ids or not owned or owned[0]['id'] != ids[-1]:
            raise ValueError('未找到此时间窗所属的最新已结束任务，不能复核。')
        job = owned[0]
        error_class = _transport_evidence(job)
        if not error_class:
            raise ValueError('最新任务缺少经验证的无响应传输证据；平台风险或不明失败不能解除。')
        for other in _risk_jobs(history):
            if other['id'] != job['id'] and not _reviewed_transport(other):
                raise ValueError('还有未复核的风险任务，已暂停；本复核不能解除平台风险。')
        reviewed = windows.review_transport(cid, job['id'], error_class)
        return {'campaign': windows.report(reviewed), 'review': reviewed['transport_reviews'][-1]}


def _startup_evidence(job):
    """Narrow legacy proof of an owned browser exiting before local CDP discovery.

    No platform request was issued. A generic failed/zero-counter job is NOT
    sufficient: exact local CDP traceback, ready checks and exit evidence bind
    this recovery to the one known technical failure, not login/navigation risk.
    """
    if (job.get('platform') != 'wb' or job.get('purpose') != 'crawl'
            or job.get('collection_mode') != 'window' or not job.get('campaign_id')
            or job.get('status') != 'failed' or not _utc_time(job.get('finished_at'))):
        return None
    guard = _guard_state(_folder(job['id']))
    if (guard.get('status') != 'starting' or guard.get('purpose') != 'window'
            or job.get('guard') != guard
            or any(type(guard.get(key)) is not int or guard[key] != 0
                   for key in ('requests', 'search_pages', 'posts', 'comments'))):
        return None
    output = _folder(job['id']) / 'output'
    if output.exists() and any(path.is_file() for path in output.rglob('*')):
        return None
    try:
        with (_folder(job['id']) / 'crawler.log').open(encoding='utf-8', errors='replace') as stream:
            lines = [redact_log_line(line.rstrip('\r\n')) for line in stream]
    except (FileNotFoundError, OSError):
        return None
    if any(PLATFORM_RISK_EVIDENCE.search(line) for line in lines):
        return None
    text = '\n'.join(lines)
    required = (
        '[BrowserLauncher] Browser is ready on port 9235',
        '[CDPBrowserManager] CDP port 9235 is accessible',
        '[CDPBrowserManager] Failed to get WebSocket URL: All connection attempts failed',
        '[BrowserLauncher] Browser process already exited, no cleanup needed',
    )
    if not all(marker in text for marker in required):
        return None
    if any(marker in text for marker in ('Got browser WebSocket URL:', 'Successfully connected to browser',
                                         'Page.goto', 'get_note_by_keyword', 'API低频请求中')):
        return None
    frames = [match.group(1) for line in lines if (match := re.search(r', in ([A-Za-z_][A-Za-z0-9_]*)$', line))]
    frames = ['_get_browser_websocket_url' if frame == 'owned_loopback_websocket_url' else frame
              for frame in frames if frame not in {'discover', 'owned_cdp_discovery'}]
    expected = ['window_start', 'launch', 'launch_and_connect', '_connect_via_cdp', '_get_browser_websocket_url']
    if not any(frames[index:index+len(expected)] == expected for index in range(len(frames))):
        return None
    exact = 'httpx.ConnectError: All connection attempts failed'
    exceptions = [line.strip() for line in lines if re.match(r'httpx\.[A-Za-z]+(?:Error|Timeout):', line.strip())]
    if not exceptions or any(line != exact for line in exceptions):
        return None
    return {'kind': 'owned_cdp_startup_failure_before_api', 'error_class': 'httpx.ConnectError',
            'cdp_port': 9235, 'requests': 0, 'search_pages': 0}


def review_window_startup(cid, risk_acknowledged=True):
    """Authorize one bounded relaunch for a proven local pre-API startup failure.

    This does not retry any platform page, erase a risk record, touch a profile,
    or launch a job. Normal shared preflight still governs any later resume.
    """
    from . import window_sampling as windows
    with LOCK:
        if risk_acknowledged is not True:
            raise ValueError('本地启动恢复需要明确授权；不自动解除未知失败。')
        if ACTIVE:
            raise ValueError('仍有任务或监控清理在运行，不能恢复启动。')
        state = windows.load(cid)
        history = [j for j in _history() if j.get('platform') == 'wb']
        owned = [j for j in history if j.get('campaign_id') == cid]
        if not state.get('jobs') or not owned or state['jobs'][-1] != owned[0]['id']:
            raise ValueError('只能恢复本时间窗所属最新且已结束的启动任务。')
        job = owned[0]
        evidence = _startup_evidence(job)
        if not evidence:
            raise ValueError('缺少经验证的本地CDP零API启动失败证据；不能解除平台或未知风险。')
        if (state.get('status') != 'review' or state.get('inflight')
                or any(q.get('status') == 'request_unconfirmed' for q in state['queries'])
                or windows.report(state)['unimported_observed_posts']):
            raise ValueError('仍有未确认页或本地导入缺口，不允许启动恢复。')
        if any(not _reviewed_transport(other) for other in _risk_jobs(history)):
            raise ValueError('还有未复核的风险任务，本地启动恢复不能解除平台风险。')
        reviews = state.setdefault('startup_recoveries', [])
        if any(review.get('job_id') == job['id'] for review in reviews):
            raise ValueError('该启动任务已有一次恢复授权，不递归重新授权。')
        review = {'campaign_id': cid, 'job_id': job['id'],
                  'reviewed_at': datetime.now(timezone.utc).isoformat(),
                  'authorization': 'prior_bulk_human_bounded_technical_recovery',
                  'new_human_choice_per_failure': False, **evidence}
        reviews.append(review)
        state['status'] = 'ready'
        state['last_job_message'] = '已核验本地CDP启动失败且API请求为零；保留原任务，只授权一次受限重新启动。'
        windows.save(state)
        return {'campaign': windows.report(state), 'review': review}


def _preflight(platform, purpose, risk_acknowledged):
    if platform != 'wb':
        raise ValueError('本轮先验收微博；其他平台仍支持手动导入，暂不开放自动采集。')
    if not status()['ready']:
        raise RuntimeError('MediaCrawler尚未就绪，请先执行设置脚本。')
    if ACTIVE:
        raise ValueError('已有登录或采集任务在运行，请先完成或停止。')
    if purpose == 'login':
        return
    if not risk_acknowledged:
        raise ValueError('请先确认账号风险；低频和小规模不能保证不受账号处罚。')
    history = [j for j in _history() if j.get('platform') == platform]
    # Any risk signal persists across service restart. Login does not silently clear it.
    if any(not _reviewed_transport(j) for j in _risk_jobs(history)):
        raise ValueError('微博试采曾出现访问风险或未复核传输中断，已暂停后续采集。请先人工核验；本系统不会自动解封或重试。')
    if not any(j.get('purpose') == 'login' and j.get('status') == 'login_ready' for j in history):
        raise ValueError('请先点击“登录微博”并完成独立登录验证；普通浏览器的登录不等于采集器已登录。')
    now = datetime.now(timezone.utc)
    times = []
    for job in history:
        try:
            when = datetime.fromisoformat(job.get('finished_at') or job['created_at'])
            times.append((job, when if when.tzinfo else when.replace(tzinfo=timezone.utc)))
        except (ValueError, KeyError):
            continue
    if times and (now - max(t for _, t in times)).total_seconds() < LIMITS['min_job_gap_seconds']:
        raise ValueError('任务间至少间隔60秒；请稍后再人工确认，不会自动续采。')
    if sum(j.get('purpose') == 'crawl' and 0 <= (now - t).total_seconds() < 86400 for j, t in times) >= LIMITS['max_daily_jobs']:
        raise ValueError('达到本地24小时30个试采任务上限，已暂停；这不是平台认可的安全配额。')


def _kill_owned(proc):
    if proc.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def _monitor(jid):
    entry = ACTIVE[jid]
    job, proc, handle = entry['job'], entry['process'], entry['handle']
    try:
        try:
            code = proc.wait(timeout=600)
        except subprocess.TimeoutExpired:
            _kill_owned(proc)
            code = None
            job.update(status='timeout', message='任务超时已停止；不会自动重试。')
        state = _guard_state(_folder(jid))
        job['guard'] = state
        if job['status'] not in {'stopped', 'timeout'}:
            if state.get('status') in RISK_STATUSES:
                job.update(status=state['status'], message=state['message'])
            elif code == 0 and state.get('status') in {'completed', 'login_ready'}:
                job.update(status=state['status'], message=state['message'])
            else:
                job.update(status='failed', message='任务未完成，已停止；查看脱敏日志，不会自动重试。')
        # Login never imports output. Partial genuine crawl output is retained on failure.
        output = _folder(jid) / 'output'
        if job.get('purpose') == 'crawl' and IMPORTER and output.exists():
            try:
                job['import_result'] = IMPORTER(output, job['platform'], query=job['keywords'])
            except Exception:
                job.update(status='failed', message='实际导出已保留，但导入失败；请检查字段，不自动重采。')
    finally:
        handle.close()
        job['finished_at'] = datetime.now(timezone.utc).isoformat()
        if job.get('campaign_id'):
            try:
                from . import window_sampling as windows
                windows.finish_job(job['campaign_id'], job)
            except Exception:
                job.update(status='failed', message='真实输出已保留，但窗口状态核验失败；不自动重采。')
        with LOCK:
            _save(job)
            ACTIVE.pop(jid, None)


def start_login(platform='wb'):
    return _start(platform, '', 1, 'login', False)


def start_job(platform, keywords, max_notes=1, risk_acknowledged=False):
    if platform not in {'bili', 'wb', 'xhs', 'dy', 'ks', 'tieba', 'zhihu'}:
        raise ValueError('不支持的平台。')
    if not isinstance(keywords, str) or not keywords.strip() or len(keywords) > 80 or keywords.lstrip().startswith('-') or any(x in keywords for x in ',，\n\r\x00'):
        raise ValueError('试采只接受一个关键词（1—80字符），不能用逗号批量提交。')
    if not isinstance(max_notes, int) or isinstance(max_notes, bool) or not 1 <= max_notes <= 3:
        raise ValueError('微博试采保留帖子上限为1—3；先用1帖验证。')
    return _start(platform, keywords.strip(), max_notes, 'crawl', risk_acknowledged)


def start_window(start_date, end_date, limit=30, risk_acknowledged=False, search_page_budget=11):
    from . import window_sampling as windows
    with LOCK:
        _preflight('wb', 'crawl', risk_acknowledged)
        _validate_page_budget(search_page_budget)
        state = windows.create(start_date, end_date, limit)
        job = _start('wb', '__window_batch__', 1, 'crawl', risk_acknowledged,
                     window_id=state['id'], request_budget=search_page_budget+1)
        return {'campaign': windows.report(windows.load(state['id'])), 'job': job}


def _validate_page_budget(value):
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 11:
        raise ValueError('单批最多11个搜索请求，加1次登录验证不超过12次API请求。')


def resume_window(cid, risk_acknowledged=False, search_page_budget=11):
    from . import window_sampling as windows
    with LOCK:
        _preflight('wb', 'crawl', risk_acknowledged)
        _validate_page_budget(search_page_budget)
        state = windows.load(cid)
        if state['status'] not in {'ready', 'budget_paused'} or state.get('inflight'):
            raise ValueError('批次已结束、风险暂停或请求状态未确认，不能自动重试/续采。')
        job = _start('wb', '__window_batch__', 1, 'crawl', risk_acknowledged,
                     window_id=cid, request_budget=search_page_budget+1)
        return {'campaign': windows.report(windows.load(cid)), 'job': job}


def _start(platform, keywords, max_notes, purpose, risk_acknowledged, window_id=None, request_budget=12):
    with LOCK:
        _preflight(platform, purpose, risk_acknowledged)
        jid = uuid.uuid4().hex
        folder = _folder(jid)
        folder.mkdir(parents=True, exist_ok=True)
        wrapper = folder / 'runner.py'
        wrapper.write_text(f'''import sys, asyncio
sys.path.insert(0, {str(ROOT)!r})
sys.path.insert(0, {str(REPO)!r})
import config
config.ENABLE_CDP_MODE = True
config.CDP_CONNECT_EXISTING = False
config.USER_DATA_DIR = 'memescope_%s_user_data_dir'
config.CUSTOM_BROWSER_PATH = {_browser()!r}
config.CDP_DEBUG_PORT = 9235
config.CDP_HEADLESS = False
config.ENABLE_IP_PROXY = False
config.MAX_CONCURRENCY_NUM = 1
config.CRAWLER_MAX_SLEEP_SEC = 15
config.ENABLE_GET_WORDCLOUD = False
config.DISABLE_SSL_VERIFY = False
from backend.mediacrawler_guard import install
install({str(folder)!r}, purpose={('window' if window_id else purpose)!r}, max_posts={max_notes}, max_comments={0 if window_id else 3}, window_id={window_id!r}, request_budget={request_budget})
import main
from tools.app_runner import run
run(main.main, main.async_cleanup, cleanup_timeout_seconds=15.0)
''', encoding='utf-8')
        argv = [str(PYTHON), str(wrapper), '--platform', platform, '--lt', 'qrcode', '--type', 'search',
                '--keywords', keywords or '__login_only__', '--crawler_max_notes_count', str(max_notes),
                '--max_concurrency_num', '1', '--get_comment', 'true', '--get_sub_comment', 'false',
                '--max_comments_count_singlenotes', '3', '--get_media', 'false', '--headless', 'false',
                '--enable_ip_proxy', 'false', '--save_data_option', 'jsonl', '--save_data_path', str(folder / 'output')]
        if window_id:
            from . import window_sampling as windows
            state = windows.load(window_id)
            state['jobs'].append(jid)
            state['status'] = 'running'
            windows.save(state)
            argv[argv.index('--get_comment') + 1] = 'false'
        handle = (folder / 'crawler.log').open('w', encoding='utf-8')
        try:
            proc = subprocess.Popen(argv, cwd=str(REPO), stdout=handle, stderr=subprocess.STDOUT,
                                    shell=False, env={**os.environ, 'PYTHONUTF8': '1'})
        except Exception:
            handle.close()
            if window_id:
                state['status'] = 'review'
                windows.save(state)
            raise RuntimeError('无法启动MediaCrawler独立进程。')
        job = {'id': jid, 'status': 'starting', 'purpose': purpose, 'platform': platform,
               'keywords': keywords, 'max_notes': None if window_id else max_notes, 'limits': dict(LIMITS),
               'risk_acknowledged': bool(risk_acknowledged), 'created_at': datetime.now(timezone.utc).isoformat(),
               'log': [], 'message': '请在独立浏览器正常登录；此任务仅登录，不采集。' if purpose == 'login' else '已启动单关键词受控试采，不自动续采。'}
        if window_id:
            job.update(collection_mode='window', campaign_id=window_id, message='时间窗受控批次已启动：保存全部有效页内帖子，不自动续批。')
            job['limits'].update(max_posts=None, max_comments=0, request_budget=request_budget)
        ACTIVE[jid] = {'job': job, 'process': proc, 'handle': handle}
        _save(job)
        threading.Thread(target=_monitor, args=(jid,), daemon=True).start()
        return dict(job)


def shutdown():
    with LOCK:
        ids = list(ACTIVE)
    for jid in ids:
        stop_job(jid)


def stop_job(jid):
    with LOCK:
        entry = ACTIVE.get(jid)
        if not entry:
            existing = get_job(jid)
            if not existing:
                raise ValueError('未找到任务')
            return existing
        entry['job'].update(status='stopped', message='已停止本任务；仅保留实际写出的采集记录，不自动续采。')
        _save(entry['job'])
        _kill_owned(entry['process'])
        return dict(entry['job']) | {'log': _logs(_folder(jid))}
