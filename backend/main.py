"""MemeScope local API and production frontend server."""
from __future__ import annotations
import json
import sqlite3
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import annotation_stats, community, research, semantics, store, zhihu_annual

try:
    from . import crawler
except ImportError:
    crawler = None


@asynccontextmanager
async def lifespan(app):
    if not store.CATALOG_PATH.exists():
        raise RuntimeError('词表尚未导入，请先运行 python scripts/build_catalog.py')
    store.init_db()
    if crawler and hasattr(crawler, 'configure_importer'):
        crawler.configure_importer(store.import_directory)
    try:
        yield
    finally:
        if crawler:
            crawler.shutdown()


app = FastAPI(title='MemeScope', version='1.0.0', lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])

Mode = Literal['real', 'demo']
Platform = Literal['bili', 'wb', 'xhs', 'dy', 'ks', 'tieba', 'zhihu']


@app.middleware('http')
async def local_security(request: Request, call_next):
    if request.method in {'POST', 'PUT', 'DELETE', 'PATCH'}:
        origin = request.headers.get('origin')
        if origin:
            parsed = urlparse(origin)
            if parsed.scheme not in {'http', 'https'} or parsed.hostname not in {'127.0.0.1', 'localhost'} or parsed.port not in {8765, 5173}:
                return JSONResponse({'detail': '仅接受本地系统页面发起的操作。'}, status_code=403)
        if not request.headers.get('content-type', '').lower().startswith('application/json'):
            return JSONResponse({'detail': '接口只接受JSON请求。'}, status_code=415)
        try:
            if int(request.headers.get('content-length', '0')) > 12_000_000:
                return JSONResponse({'detail': '请求过大，请拆分为小批次。'}, status_code=413)
        except ValueError:
            return JSONResponse({'detail': '无效请求长度。'}, status_code=400)
        body = await request.body()
        if len(body) > 12_000_000:
            return JSONResponse({'detail': '请求过大，请拆分为小批次。'}, status_code=413)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    if request.url.path.startswith('/api'):
        response.headers['Cache-Control'] = 'no-store'
    return response


def crawler_status():
    return crawler.status() if crawler else {'installed': False, 'ready': False, 'path': '', 'message': 'MediaCrawler适配尚未安装，请运行设置脚本。', 'jobs': []}


@app.get('/api/status')
def status():
    with store.connect() as con:
        counts = {(r['data_mode'], r['kind']): r['n'] for r in con.execute('SELECT data_mode,kind,count(*) n FROM records GROUP BY data_mode,kind')}
    return {'catalog_count': len(store.load_catalog()), 'real_posts': counts.get(('real', 'post'), 0),
            'real_comments': counts.get(('real', 'comment'), 0), 'demo_posts': counts.get(('demo', 'post'), 0),
            'demo_comments': counts.get(('demo', 'comment'), 0), 'llm_configured': semantics.public_config()['configured'],
            'source_workbook': '150个梗.xlsx', 'crawler': crawler_status()}


@app.get('/api/memes')
def memes(q: str = '', category: str = '', sort: Literal['heat', 'name', 'frequency'] = 'heat', data_mode: Mode = 'real',
          include_overview: bool = False, cards: bool = False):
    if cards:
        all_items, overview = store.catalog_cards(data_mode)
    elif include_overview:
        all_items, overview = store.catalog_with_overview(data_mode)
    else:
        all_items = store.catalog_with_stats(data_mode)
    items = all_items
    if q.strip():
        query = q.casefold().strip()
        items = [m for m in items if query in (' '.join([m['name'], *m['aliases'], m['original_meaning'], m['current_meaning']])).casefold()]
    if category:
        items = [m for m in items if m['category'] == category]
    if sort == 'name':
        items.sort(key=lambda m: m['name'])
    else:
        items.sort(key=lambda m: (m['stats']['heat_score'] or -1) if sort == 'heat' else m['stats']['mentions'], reverse=True)
    result = {'items': items, 'total': len(items), 'categories': sorted({m['category'] for m in all_items}), 'data_mode': data_mode}
    if cards:
        graph_ids = community.catalog_links()
        result['catalog_count'] = len(all_items)
        result['items'] = [
            {**{key: item[key] for key in ('id', 'name', 'category', 'original_meaning', 'current_meaning')},
             'graph_id': graph_ids.get(item['id']),
             'stats': {key: item['stats'][key] for key in ('mentions', 'trend_pct')}}
            for item in items
        ]
    if include_overview:
        result['overview'] = overview
    return result


@app.get('/api/memes/{mid}')
def meme_detail(mid: str, data_mode: Mode = 'real'):
    result = store.detail(mid, data_mode)
    if result is None:
        raise HTTPException(404, '未找到词条')
    result['meme']['graph_id'] = community.catalog_links().get(mid)
    return result


@app.get('/api/overview')
def overview(data_mode: Mode = 'real'):
    return store.overview(data_mode)


@app.get('/api/annual/zhihu')
def zhihu_annual_report():
    try:
        return zhihu_annual.report()
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail='知乎年度数据暂时无法读取。') from exc


@app.get('/api/annual')
def annual_report(cohort: Literal['all', 'campaign'] = 'all'):
    from . import annual
    # report() already emits only JSON primitives; bypass a second recursive
    # jsonable_encoder walk over the 150 × 365 daily comparison cells.
    return JSONResponse(annual.report(cohort=cohort))


@app.get('/api/annual/examples')
def annual_monthly_examples(meme_id: str, month: str, cohort: Literal['all', 'campaign'] = 'all'):
    from . import annual
    try:
        return JSONResponse(annual.monthly_examples(meme_id, month, cohort=cohort))
    except annual.UnknownAnnualDefinition as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def _evidence_response(operation, **kwargs):
    from . import evidence
    try:
        return JSONResponse(operation(**kwargs))
    except evidence.EvidenceError as exc:
        return JSONResponse({'status': 'unavailable', 'code': exc.code, 'message': exc.message, 'detail': exc.message}, status_code=exc.status_code)


@app.get('/api/evidence')
def corpus_evidence(platform: str = 'tieba', role: str = 'all', month: str = 'all', snapshot_id: str | None = None):
    from . import evidence
    return _evidence_response(evidence.summary, platform=platform, role=role, month=month, snapshot_id=snapshot_id)


@app.get('/api/evidence/trends')
def corpus_evidence_trends(platform: str = 'tieba', role: str = 'all', snapshot_id: str | None = None):
    from . import evidence
    return _evidence_response(evidence.trends, platform=platform, role=role, snapshot_id=snapshot_id)


@app.get('/api/evidence/examples')
def corpus_evidence_examples(meme_id: str, platform: str = 'tieba', role: str = 'all', month: str = 'all',
                             limit: int = 6, snapshot_id: str | None = None):
    from . import evidence
    return _evidence_response(evidence.examples, meme_id=meme_id, platform=platform, role=role, month=month,
                              limit=limit, snapshot_id=snapshot_id)


@app.get('/api/evidence/cooccurrence')
def corpus_evidence_cooccurrence(platform: str = 'tieba', role: str = 'all', month: str = 'all', limit: int = 20,
                                 snapshot_id: str | None = None, left_id: str | None = None, right_id: str | None = None):
    from . import evidence
    return _evidence_response(evidence.cooccurrence, platform=platform, role=role, month=month, limit=limit,
                              snapshot_id=snapshot_id, left_id=left_id, right_id=right_id)


def _reviewed_product_response(operation, snapshot_id):
    from . import evidence, reviewed_examples

    def read_product():
        # Preserve wrong-ID 409 / missing-source 503 before pilot-specific errors.
        manifest, _ = evidence.require_snapshot(snapshot_id)
        try:
            return {**operation(manifest['snapshot_id']), 'snapshot_id': manifest['snapshot_id']}
        except reviewed_examples.Unavailable as exc:
            raise evidence.EvidenceError(503, 'reviewed_examples_unavailable',
                                         '旧AI研读参考或待人工标注资料暂不可用。') from exc

    return _evidence_response(read_product)


@app.get('/api/evidence/pilot')
def corpus_evidence_pilot(snapshot_id: str | None = None):
    from . import reviewed_examples
    return _reviewed_product_response(reviewed_examples.status, snapshot_id)


@app.get('/api/evidence/review-template')
def corpus_evidence_review_template(snapshot_id: str | None = None):
    from . import reviewed_examples
    return _reviewed_product_response(reviewed_examples.template, snapshot_id)


@app.get('/api/semantic-review/{mid}')
def semantic_review_detail(mid: str, data_mode: Mode = 'real'):
    result = store.semantic_detail(mid, data_mode)
    if result is None:
        raise HTTPException(404, '未找到词条')
    return result


class AnalysisInput(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    context: str = Field(default='', max_length=10000)
    mode: Literal['auto', 'llm', 'rules'] = 'auto'
    use_reviewed_examples: bool = False


@app.post('/api/analyze')
async def analyze(body: AnalysisInput):
    if not body.text.strip():
        raise HTTPException(422, '请输入非空句子。')
    try:
        if body.use_reviewed_examples:
            return await semantics.analyze(body.text, body.context, body.mode, use_reviewed_examples=True)
        return await semantics.analyze(body.text, body.context, body.mode)
    except ValueError as exc:
        from .reviewed_examples import Unavailable
        if isinstance(exc, Unavailable):
            raise HTTPException(503, '旧AI研读参考资料暂不可用。') from exc
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


@app.post('/api/analyze/compare')
async def compare_analysis(body: AnalysisInput):
    if not body.text.strip() or not body.context.strip():
        raise HTTPException(422, '对比需要原句和上下文。')
    try:
        return await semantics.compare(body.text, body.context)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


class ConfigInput(BaseModel):
    base_url: str = Field(max_length=1000)
    model: str = Field(max_length=200)
    api_key: str = Field(default='', max_length=1000)


@app.get('/api/config')
def get_config():
    return semantics.public_config()


@app.post('/api/config')
def set_config(body: ConfigInput):
    try:
        return semantics.save_config(body.base_url, body.model, body.api_key)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post('/api/config/test')
async def test_model_config(body: ConfigInput):
    try:
        return await semantics.test_connection(body.base_url, body.model, body.api_key)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


class ImportInput(BaseModel):
    platform: Platform
    content: str = Field(min_length=1, max_length=10_000_000)
    format: Literal['json', 'jsonl', 'csv'] = 'json'


@app.post('/api/import')
def import_data(body: ImportInput):
    try:
        pairs = store.parse_content(body.content, body.format)
        if len(pairs) > 30000:
            raise ValueError('每批最多30000条记录。')
        return store.import_records(pairs, body.platform, mode='real', batch='web-upload')
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(422, '导入失败：' + str(exc)[:200]) from exc


class CrawlInput(BaseModel):
    platform: Platform = 'wb'
    keywords: str = Field(min_length=1, max_length=80)
    max_notes: int = Field(default=1, ge=1, le=3)
    risk_acknowledged: bool = False


class LoginInput(BaseModel):
    platform: Literal['wb'] = 'wb'


@app.get('/api/crawler/plan')
def crawl_plan(limit: int = 30, platform: Literal['wb'] = 'wb'):
    from .collection_plan import build_plan
    try:
        return build_plan(limit, platform)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post('/api/crawler/login')
def crawl_login(body: LoginInput):
    if not crawler or not crawler_status()['ready']:
        raise HTTPException(503, crawler_status()['message'])
    try:
        return {'job': crawler.start_login(body.platform)}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get('/api/crawler/status')
def crawl_status():
    return crawler_status()


@app.post('/api/crawler/start')
def crawl_start(body: CrawlInput):
    if not crawler or not crawler_status()['ready']:
        raise HTTPException(503, crawler_status()['message'])
    try:
        return {'job': crawler.start_job(body.platform, body.keywords, body.max_notes, body.risk_acknowledged)}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get('/api/crawler/jobs/{jid}')
def crawl_job(jid: str):
    job = crawler.get_job(jid) if crawler else None
    if job is None:
        raise HTTPException(404, '未找到采集任务')
    return job


@app.post('/api/crawler/jobs/{jid}/stop')
def crawl_stop(jid: str):
    if not crawler or crawler.get_job(jid) is None:
        raise HTTPException(404, '未找到采集任务')
    return crawler.stop_job(jid)


class WindowInput(BaseModel):
    start_date: str = Field(min_length=10, max_length=10)
    end_date: str = Field(min_length=10, max_length=10)
    limit: int = Field(default=30, ge=1, le=30, strict=True)
    risk_acknowledged: bool = False
    search_page_budget: int = Field(default=11, ge=1, le=11, strict=True)


class WindowResumeInput(BaseModel):
    risk_acknowledged: bool = False
    search_page_budget: int = Field(default=11, ge=1, le=11, strict=True)


@app.get('/api/crawler/window-plan')
def window_plan(start_date: str, end_date: str, limit: int = 30):
    from . import window_sampling as windows
    try:
        return windows.plan(start_date, end_date, limit)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get('/api/crawler/windows')
def window_list():
    from . import window_sampling as windows
    return {'campaigns': windows.recent()}


@app.get('/api/crawler/windows/{cid}')
def window_report(cid: str):
    from . import window_sampling as windows
    try:
        return windows.report(windows.load(cid))
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post('/api/crawler/windows')
def window_start(body: WindowInput):
    if not crawler:
        raise HTTPException(503, '采集器不可用')
    try:
        return crawler.start_window(body.start_date, body.end_date, body.limit,
                                    body.risk_acknowledged, body.search_page_budget)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post('/api/crawler/windows/{cid}/resume')
def window_resume(cid: str, body: WindowResumeInput):
    if not crawler:
        raise HTTPException(503, '采集器不可用')
    try:
        return crawler.resume_window(cid, body.risk_acknowledged, body.search_page_budget)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post('/api/crawler/windows/{cid}/transport-review')
def window_transport_review(cid: str, body: WindowResumeInput):
    if not crawler:
        raise HTTPException(503, '采集器不可用')
    try:
        return crawler.review_window_transport(cid, body.risk_acknowledged)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post('/api/crawler/windows/{cid}/startup-review')
def window_startup_review(cid: str, body: WindowResumeInput):
    if not crawler:
        raise HTTPException(503, '采集器不可用')
    try:
        return crawler.review_window_startup(cid, body.risk_acknowledged)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get('/api/research')
def research_charts():
    try:
        return research.report()
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, '研究图表暂不可用。') from exc


@app.get('/api/community-graph')
def community_graph():
    try:
        return community.community_graph()
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, '社区图谱暂不可用。') from exc


@app.get('/api/annotations')
def annotation_counts():
    return annotation_stats.counts()


FRONTEND = store.ROOT / 'frontend' / 'dist'


@app.get('/{path:path}', include_in_schema=False)
def frontend(path: str):
    if path.startswith('api/'):
        raise HTTPException(404, '接口不存在')
    target = (FRONTEND / path).resolve()
    if not target.is_relative_to(FRONTEND.resolve()):
        raise HTTPException(404)
    if target.is_file():
        return FileResponse(target)
    index = FRONTEND / 'index.html'
    if index.exists():
        return FileResponse(index)
    return JSONResponse({'message': '前端尚未构建，请在frontend中运行pnpm build。', 'api_docs': '/docs'}, status_code=503)
