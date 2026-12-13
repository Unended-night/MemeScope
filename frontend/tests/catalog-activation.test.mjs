import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const files = ['word-introductions.ts', 'api.ts', 'useCatalogReads.ts', 'Annual.tsx', 'Catalog.tsx']
const sources = Object.fromEntries(await Promise.all(files.map(async name => [name, await fs.readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')])))
const compiled = Object.fromEntries(files.map(name => [name, ts.transpileModule(sources[name], { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText]))
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props?.children)]
const annualBody = (scope = 'all', marker = 'annual', status = 'running') => ({ cohort: { scope }, campaign: { status }, marker })
const catalogBody = (marker, mode = 'real') => ({ marker, items: [], categories: [], catalog_count: 150, total: 0, data_mode: mode, notes: [], overview: overviewBody(marker, mode) })
const overviewBody = (marker, mode = 'real') => ({ marker, data_mode: mode, series: [], top: [], total_posts: 0, total_comments: 0, total_mentions: null, coverage_start: null, coverage_end: null, platforms: [], categories: [], methodology: '当前数据集字面命中' })
const loadingState = { data: null, loading: true, error: '' }
function assertProjection(reads) {
  assert.equal(reads.overview.loading, reads.catalog.loading)
  assert.equal(reads.overview.error, reads.catalog.error)
  assert.equal(reads.overview.data, reads.catalog.data ? reads.catalog.data.overview : null, 'both consumers project the exact same response, not different snapshots')
}

// Deterministic emulated React scheduler, NOT browser proof. The actual Catalog
// component, catalog hook, useApi/api transport, and annual hook all run. Child
// annual effects have their own lifetime. Render-phase state adjustment finishes
// before committing effects; deferred fetches may finish even after cancellation.
function mount(initialMode = 'real') {
  const requests = [], records = [], timers = new Map(), cleanup = []
  let fiber, child = null, timerId = 0, alive = true, tree, reads, annual, scope = 'all'
  const makeFiber = () => ({ state: [], effects: [], cursor: 0, dirty: false, alive: true })
  let parent = makeFiber(), drawer = null, detailTree
  let props = { mode: initialMode, revision: 0, focusId: null, clearFocus() {}, onAtlas() {}, onAnalyze() {} }
  const hooks = {
    useState(initial) { const f = fiber, i = f.cursor++; if (!(i in f.state)) f.state[i] = typeof initial === 'function' ? initial() : initial; return [f.state[i], update => { if (!f.alive) return; const next = typeof update === 'function' ? update(f.state[i]) : update; if (!Object.is(next, f.state[i])) { f.state[i] = next; f.dirty = true } }] },
    useRef(initial) { const f = fiber, i = f.cursor++; if (!(i in f.state)) f.state[i] = { current: initial }; return f.state[i] },
    useMemo(run, deps) { const f = fiber, i = f.cursor++, previous = f.state[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) f.state[i] = { deps, value: run() }; return f.state[i].value },
    useCallback(run, deps) { return hooks.useMemo(() => run, deps) },
    useEffect(run, deps) { const f = fiber, i = f.cursor++, previous = f.effects[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) f.effects[i] = { run, deps, pending: true, cleanup: previous?.cleanup } },
  }
  const window = { setTimeout(fn, delay) { const id = ++timerId; timers.set(id, { fn, delay }); return id }, clearTimeout(id) { timers.delete(id) }, addEventListener() {}, removeEventListener() {} }
  const fetch = (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject }))
  const jsx = (type, props) => ({ type, props })
  const modules = { './Select': { default: 'select' }, './WorkspaceTabs': { default: 'workspace-tabs' }, './AnnotationPage': { default: 'annotation-page' }, './ZhihuAnnual': { default: 'zhihu-annual' }, './TiebaAnnual': { default: 'tieba-annual' }, './catalog-workspace.css': {}, react: hooks, 'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' },
    'lucide-react': new Proxy({}, { get: (_, key) => `icon-${String(key)}` }),
    './ui': { Loading: 'loading', EmptyState: 'empty', ErrorState: 'error', Chart: 'chart', ModeBadge: 'badge', SectionTitle: 'title', TextLink: 'textlink', Modal: 'modal', chartBase: {}, COLORS: ['violet'] },
    './AnnualMonthlyEvidence': { default: 'monthly-evidence' }, './annual.css': {},
    './SemanticReviewIntegration': { EmbeddedWordReview: 'word-review', ReviewedRelations: 'reviewed-relations', reviewReady: () => false },
    './CorpusEvidence': { CorpusEvidencePanel: 'corpus-evidence', CorpusWordEvidence: 'corpus-word-evidence' },
  }
  function load(name) {
    const exports = {}
    new Function('require', 'exports', 'window', 'fetch', 'setTimeout', 'clearTimeout', compiled[name])(dependency => { assert.ok(dependency in modules, dependency); return modules[dependency] }, exports, window, fetch, window.setTimeout, window.clearTimeout)
    return exports
  }
  modules['./word-introductions'] = load('word-introductions.ts')
  modules['./api'] = load('api.ts')
  const readsModule = load('useCatalogReads.ts')
  modules['./useCatalogReads'] = { useCatalogReads(...args) { reads = readsModule.useCatalogReads(...args); return reads } }
  modules['./Annual'] = load('Annual.tsx')
  const catalog = load('Catalog.tsx')
  function dispose(f) { if (!f) return; f.alive = false; for (const effect of f.effects) effect?.cleanup?.() }
  function commit(f) { for (const effect of f.effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() } }
  function render(f, run) {
    let count = 0
    do { assert.ok(count++ < 20, 'render phase settles'); f.cursor = 0; f.dirty = false; fiber = f; run() } while (f.dirty)
  }
  function flush() {
    if (!alive) return
    let count = 0
    do {
      assert.ok(count++ < 30, 'effects settle without request/render loop')
      render(parent, () => { tree = catalog.default(props); assertProjection(reads); records.push({ mode: props.mode, ...reads }) })
      const panel = nodes(tree).find(node => node.type === modules['./Annual'].default)
      if (panel) {
        if (!child) { child = makeFiber(); scope = 'all' }
        render(child, () => { annual = modules['./Annual'].useAnnualReport(panel.props.revision, panel.props.onUpdated, scope) })
        commit(child)
      } else { dispose(child); child = null; annual = null }
      const detail = nodes(tree).find(node => node.type === catalog.MemeDrawer)
      if (detail) {
        drawer ??= makeFiber()
        render(drawer, () => { detailTree = catalog.MemeDrawer(detail.props) })
        commit(drawer)
      } else { dispose(drawer); drawer = null; detailTree = null }
      commit(parent)
    } while (parent.dirty || child?.dirty || drawer?.dirty)
    for (const { url, options } of requests) {
      assert.ok(!options.method, 'these reads never write data')
      if (url.startsWith('/api/annual?')) continue
      const request = new URL(url, 'http://localhost')
      if (/^\/api\/memes\/[^/?]+\?data_mode=/.test(url)) continue
      assert.equal(request.pathname, '/api/memes', 'no standalone overview or fallback request')
      assert.equal(request.searchParams.get('include_overview'), 'true')
    }
  }
  async function settle() { await new Promise(resolve => setImmediate(resolve)); flush() }
  flush()
  const h = { requests, records, timers,
    get detailTree() { return detailTree },
    get reads() { return reads }, get annual() { return annual }, get tree() { return tree },
    dataRequests() { return requests.filter(request => !request.url.startsWith('/api/annual?')) },
    update(patch) { props = { ...props, ...patch }; flush() },
    change(label, value) { const control = nodes(tree).find(node => node.props?.['aria-label'] === label); assert.ok(control, label); control.props.onChange({ target: { value } }); flush() },
    section(value) { nodes(tree).find(n => n.props?.id === 'catalog-section').props.onChange(value); flush() },
    changeScope(value) { scope = value; flush() }, flush,
    async resolve(index, body, status = 200, contentType = 'application/json') { assert.ok(requests[index], `request ${index}`); requests[index].resolve({ ok: status >= 200 && status < 300, status, headers: { get: () => contentType }, json: async () => body }); await settle() },
    async reject(index, error = new Error('offline')) { assert.ok(requests[index], `request ${index}`); requests[index].reject(error); await settle() },
    async fire(delay) { const entry = [...timers.entries()].find(([, timer]) => timer.delay === delay); assert.ok(entry, `timer ${delay}`); timers.delete(entry[0]); entry[1].fn(); await settle() },
    remount() { dispose(child); child = null; dispose(parent); parent = makeFiber(); flush() },
    unmount() { alive = false; dispose(drawer); dispose(child); dispose(parent); cleanup.forEach(fn => fn()) },
  }
  return h
}

function assertSnapshot(h, body) {
  assert.equal(h.reads.catalog.data, body, 'catalog preserves all returned fields, items and notes')
  assert.equal(h.reads.overview.data, body.overview, 'overview is projected without copying or recalculating values')
  assert.equal(h.reads.catalog.loading, false); assert.equal(h.reads.catalog.error, '')
}

function assertRefreshing(h, body) {
  assert.equal(h.reads.catalog.data, body); assert.equal(h.reads.catalog.loading, true); assert.equal(h.reads.catalog.error, '')
  assertProjection(h.reads)
  assert.ok(!nodes(h.tree).some(n => n.props?.['aria-label'] === '词条加载中'))
  assert.ok(nodes(h.tree).some(n => n.props?.role === 'status' && n.props?.className === 'notice'))
}

function assertLoading(h) {
  assert.deepEqual(h.reads.catalog, loadingState); assert.deepEqual(h.reads.overview, loadingState)
  assert.ok(nodes(h.tree).some(n => n.props?.['aria-label'] === '词条加载中'))
  assert.ok(nodes(h.tree).some(n => n.type === 'loading'))
  assert.ok(!nodes(h.tree).some(n => n.type === 'chart' || n.type === 'error' || n.type === 'empty'))
}

const text = node => Array.isArray(node) ? node.map(text).join('') : node != null && typeof node === 'object' ? text(node.props?.children) : String(node ?? '')
const cards = h => nodes(h.tree).filter(node => node.type?.name === 'MemeCard').map(node => node.type(node.props))
const names = h => cards(h).map(card => text(nodes(card).find(n => n.type === 'h3')))
const byClass = (h, name) => nodes(h.tree).find(node => node.props?.className === name)
const cardBody = names => ({ ...catalogBody('definitions'), total: names.length, catalog_count: names.length,
  items: names.map((name, index) => ({ name, id: `d${index}`, category: '语义', current_meaning: `解释${index}`, stats: { mentions: 100 - index, trend_pct: null } })) })

test('representative order is local and paginates names without changing stats or the cached response', async () => {
  const h = mount()
  const featured = ['人机', '破防', '抽象', '老六', '牛马', '神金', '绿茶', '鸡你太美']
  const body = cardBody(['给', '米', '抽象', '其他甲', '其他乙', '其他丙', ...featured.toReversed()])
  await h.resolve(0, body)
  assert.deepEqual(names(h).slice(0, 8), featured)
  assert.equal(names(h).length, 12)
  assert.match(text(cards(h)[2]), /2 条释义/)
  assert.match(text(cards(h)[2]), /词形出现 98 次/)
  assert.match(text(byClass(h, 'catalog-meta')), /13 个名称.*14 条释义/)
  assert.match(text(byClass(h, 'pagination')), /1–12 \/ 13 个名称/)
  nodes(h.tree).find(n => n.props?.['aria-label'] === '下一页').props.onClick(); h.flush()
  assert.deepEqual(names(h), ['其他丙'])
  assert.equal(h.requests.length, 1)
  assert.equal(body.items[0].name, '给')
  h.remount(); assertSnapshot(h, body); assert.deepEqual(names(h).slice(0, 8), featured)
  await h.resolve(1, body)
  h.change('词条排序', 'heat')
  assert.deepEqual(names(h).slice(0, 3), ['给', '米', '抽象'])
  assert.equal(h.requests.length, 2, 'existing heat data can serve either presentation')
  h.unmount()
})

const detailBody = (card, graph_id) => ({ meme: { ...card, graph_id, aliases: [], provenance: {} }, examples: [] })

test('search prioritizes the exact name, with a separate detail request per selected definition', async () => {
  const h = mount()
  await h.resolve(0, cardBody(['人机']))
  h.change('搜索梗词条', ' 老六 '); await h.fire(220)
  const body = cardBody(['你个老六', '老六', '老六'])
  body.catalog_count = 150
  await h.resolve(1, body)
  assert.deepEqual(names(h), ['老六', '你个老六'])
  assert.match(text(byClass(h, 'catalog-meta')), /“老六” 的搜索结果.*2 个名称.*3 条释义/)
  assert.match(text(byClass(h, 'stat-grid')), /150词条/)
  cards(h)[0].props.onClick(); h.flush()
  assert.equal(h.requests[2].url, '/api/memes/d1?data_mode=real')
  await h.resolve(2, detailBody(body.items[1], 'd1'))
  const choices = () => nodes(h.detailTree).filter(n => n.type === 'button' && n.props['aria-pressed'] != null)
  assert.equal(choices().length, 2)
  assert.match(text(choices()[1]), /解释2/)
  choices()[1].props.onClick(); h.flush()
  assert.equal(h.requests[3].url, '/api/memes/d2?data_mode=real')
  await h.resolve(3, detailBody(body.items[2], 'd1'))
  assert.equal(choices()[1].props['aria-pressed'], true)
  assert.equal(nodes(h.detailTree).find(n => n.type === 'word-review').props.id, 'd2')
  h.unmount()
})

test('relation navigation uses the resolved node and never falls back to an unlinked definition', async () => {
  for (const [name, graphId] of [['给', null], ['米', null], ['绿茶', 'main'], ['人机', 'd0']]) {
    const h = mount(), visits = []
    h.update({ onAtlas: id => visits.push(id) })
    const body = cardBody([name])
    body.items[0].graph_id = graphId
    await h.resolve(0, body)
    cards(h)[0].props.onClick(); h.flush()
    await h.resolve(1, detailBody(body.items[0], graphId))
    const action = nodes(h.detailTree).find(n => n.type === 'button' && text(n).includes('探索词条关系'))
    if (graphId) {
      assert.ok(action)
      action.props.onClick(); h.flush()
      assert.deepEqual(visits, [graphId])
    } else {
      assert.equal(action, undefined)
      assert.match(text(h.detailTree), /分析词条用义/)
    }
    assert.equal(h.requests.length, 2)
    h.unmount()
  }
})

test('first paint requests only compact cards and overview, annual is opt-in', async () => {
  const h = mount()
  assert.equal(h.requests.length, 1)
  assert.match(h.requests[0].url, /^\/api\/memes\?.*cards=true/)
  assertLoading(h)
  const body = catalogBody('cards')
  await h.resolve(0, body); assertSnapshot(h, body)
  assert.equal(h.annual, null)
  h.section('annual')
  assert.equal(h.requests[1].url, '/api/annual?cohort=all')
  await h.reject(1); assertSnapshot(h, body)
  assert.ok(h.annual.error)
  h.unmount()
})

test('catalog trend reserves space for full axis labels without abbreviating counts in real and demo', async () => {
  const series = [{ date: '2026-10-24', count: 12000 }, { date: '2026-10-25', count: 18000 }]
  for (const mode of ['real', 'demo']) {
    const h = mount(mode)
    const body = catalogBody(mode, mode)
    body.overview = { ...body.overview, series, total_posts: 1 }
    await h.resolve(0, body)
    assertSnapshot(h, body); assert.equal(h.dataRequests().length, 1)
    const chart = nodes(h.tree).find(n => n.type === 'chart' && n.props.label === '当前数据集每日词形出现趋势')
    assert.ok(chart)
    assert.equal(chart.props.option.grid.containLabel, true, 'ECharts must include tick labels in the available canvas')
    assert.equal(chart.props.option.yAxis.axisLabel.fontSize, 12)
    assert.equal(chart.props.option.yAxis.axisLabel.formatter, undefined, 'do not hide clipped digits through abbreviation')
    assert.deepEqual(chart.props.option.series[0].data, [12000, 18000])
    h.unmount()
  }
})

test('a quick return paints the previous home snapshot while revalidating; filters never use it', async () => {
  const h = mount(), first = catalogBody('first')
  await h.resolve(0, first); h.remount(); assertSnapshot(h, first)
  assert.equal(h.requests.length, 2)
  const next = catalogBody('fresh'); await h.resolve(1, next); assertSnapshot(h, next)
  h.change('梗类别', '新词'); assertLoading(h)
  h.change('梗类别', ''); assertLoading(h)
  h.unmount()
})

test('failed revalidation clears the quick-return copy and shows the real error', async () => {
  const h = mount(), body = catalogBody('cached')
  await h.resolve(0, body); h.remount(); assertSnapshot(h, body)
  await h.reject(1); assert.equal(h.reads.catalog.data, null); assert.match(h.reads.catalog.error, /无法连接后端 API/)
  h.remount(); assertLoading(h); h.unmount()
})

test('a different revision or expired home snapshot requires a fresh read', async t => {
  let now = 0
  t.mock.method(Date, 'now', () => now)
  const h = mount(); await h.resolve(0, catalogBody('old'))
  now = 30001; h.remount(); assertLoading(h)
  await h.resolve(1, catalogBody('new')); h.remount(); h.update({ revision: 1 }); assertLoading(h)
  h.unmount()
})

test('real → demo → real aborts old reads and cannot leak results from a different mode', async () => {
  const h = mount()
  h.update({ mode: 'demo' }); assert.ok(h.requests[0].options.signal.aborted)
  const demo = catalogBody('demo', 'demo'); await h.resolve(1, demo); assertSnapshot(h, demo)
  h.section('annual'); assert.equal(h.annual, null); h.section('library')
  const start = h.records.length; h.update({ mode: 'real' })
  for (const record of h.records.slice(start)) { assert.equal(record.catalog.data, null); assert.equal(record.overview.data, null) }
  await h.resolve(0, catalogBody('late')); assertLoading(h)
  const latest = catalogBody('real'); await h.resolve(2, latest); assertSnapshot(h, latest)
  assert.equal(h.requests.length, 3); h.unmount()
})

test('leaving annual cancels the request and no late response starts polling or refreshes cards', async () => {
  const h = mount(); h.section('annual'); h.section('library')
  assert.ok(h.requests[1].options.signal.aborted)
  await h.resolve(1, annualBody()); await h.resolve(0, catalogBody('landing'))
  assert.equal(h.requests.length, 2); assert.equal(h.timers.size, 1) // input debounce only
  h.unmount()
})

test('changing annual scope rejects old and mismatched responses without disturbing cards', async () => {
  const h = mount(), body = catalogBody('landing'); await h.resolve(0, body)
  h.section('annual'); h.changeScope('campaign')
  assert.ok(h.requests[1].options.signal.aborted); assert.equal(h.requests[2].url, '/api/annual?cohort=campaign')
  await h.reject(1); await h.resolve(2, annualBody('all'))
  assert.match(h.annual.error, /范围与请求不符/); assertSnapshot(h, body); h.unmount()
})

test('annual refreshes queue behind the current read and unchanged polls do not repeat it', async () => {
  const h = mount(), report = { ...annualBody(), data_revision: 'v1' }
  h.section('annual'); await h.resolve(1, report)
  assert.equal(h.dataRequests().length, 1); assert.equal(h.requests[0].options.signal.aborted, false)
  const initial = catalogBody('initial'); await h.resolve(0, initial); assertRefreshing(h, initial)
  const latest = catalogBody('latest'); await h.resolve(2, latest); assertSnapshot(h, latest)
  await h.fire(15000); await h.resolve(3, report); assert.equal(h.dataRequests().length, 2)
  await h.fire(15000); await h.reject(4); assert.ok(h.annual.error); assertSnapshot(h, latest)
  await h.fire(15000); await h.resolve(5, { ...report, data_revision: 'v2' }); assertRefreshing(h, latest)
  const fresh = catalogBody('v2'); await h.resolve(6, fresh); assertSnapshot(h, fresh)
  h.section('library'); assert.ok(![...h.timers.values()].some(t => t.delay === 15000)); h.unmount()
})

test('unmount discards pending revisions, both reads and their timers', async () => {
  const h = mount(); h.update({ revision: 1 }); h.section('annual'); h.unmount()
  assert.ok(h.requests.every(r => r.options.signal.aborted))
  await h.resolve(1, annualBody()); await h.reject(0)
  assert.equal(h.requests.length, 2); assert.equal(h.timers.size, 0)
})

for (const mode of ['real', 'demo']) test(`combined ${mode} response preserves items, categories, notes, nulls and unfiltered overview statistics`, async () => {
  const h = mount(mode)
  const body = catalogBody('same-snapshot', mode)
  body.items = [{ id: 'definition-1', name: '词条', category: '语义', stats: { mentions: 0, trend_pct: null } }]
  body.total = 1; body.categories = ['语义', '谐音']; body.notes = ['原表重复定义保留']
  body.overview.total_posts = 100; body.overview.total_comments = 0
  body.overview.top = [{ id: 'definition-2', name: '未被筛选的词条', count: 90 }]
  await h.resolve(0, body); assertSnapshot(h, body)
  assert.equal(h.reads.overview.data.total_posts, 100, 'overview is not recalculated from filtered catalog items')
  assert.equal(h.reads.overview.data.total_mentions, null); assert.equal(h.reads.catalog.data.items[0].stats.trend_pct, null)
  const category = nodes(h.tree).find(n => n.props?.['aria-label'] === '梗类别')
  assert.deepEqual(nodes(category).filter(n => n.type === 'option').map(n => n.props.value), ['', '语义', '谐音'])
  const rank = nodes(h.tree).find(n => n.props?.className === 'ranking-list')
  assert.ok(nodes(rank).some(n => n.type === 'strong' && n.props.children[0] === '90'))
  h.unmount()
})

for (const kind of ['http', 'network', 'non-json', 'timeout']) test(`combined ${kind} failure gives both consumers the same error, no fabricated success or automatic retry`, async () => {
  const h = mount('demo'); assertLoading(h)
  if (kind === 'http') await h.resolve(0, { detail: 'COMBINED_UNAVAILABLE' }, 503)
  else if (kind === 'non-json') await h.resolve(0, '<html>proxy</html>', 200, 'text/html')
  else if (kind === 'timeout') {
    assert.equal([...h.timers.values()].filter(t => t.delay === 20000).length, 1)
    await h.fire(20000); assert.ok(h.requests[0].options.signal.aborted)
    await h.reject(0, new DOMException('Aborted', 'AbortError'))
  } else await h.reject(0)
  const error = h.reads.catalog.error
  assert.match(error, kind === 'http' ? /COMBINED_UNAVAILABLE/ : kind === 'non-json' ? /非 JSON/ : kind === 'timeout' ? /超时或已取消/ : /无法连接后端 API/)
  assert.deepEqual(h.reads.catalog, { data: null, loading: false, error }); assert.deepEqual(h.reads.overview, h.reads.catalog)
  assert.ok(nodes(h.tree).some(n => n.type === 'error' && n.props.message === error))
  assert.ok(nodes(h.tree).some(n => n.props?.className === 'compact-error' && n.props.children === error))
  assert.ok(!nodes(h.tree).some(n => n.type === 'chart' || n.type === 'empty'))
  h.flush(); assert.equal(h.requests.length, 1); assert.ok(![...h.timers.values()].some(t => t.delay === 20000))
  const retry = nodes(h.tree).find(n => n.type === 'error').props.retry
  retry(); h.flush(); assert.equal(h.requests.length, 2); assertLoading(h)
  const body = catalogBody('recovered', 'demo'); await h.resolve(1, body); assertSnapshot(h, body)
  h.unmount()
})

test('explicit revisions preserve one-in-flight/one-queued refresh and retain both consumers together', async () => {
  const h = mount('demo')
  h.update({ revision: 1 }); h.update({ revision: 2 }); h.update({ revision: 3 })
  assert.equal(h.requests.length, 1); assert.equal(h.requests[0].options.signal.aborted, false)
  assert.equal([...h.timers.values()].filter(t => t.delay === 20000).length, 1)
  const old = catalogBody('old', 'demo'); await h.resolve(0, old); assert.equal(h.requests.length, 2); assertRefreshing(h, old)
  const latest = catalogBody('latest', 'demo'); await h.resolve(1, latest); assertSnapshot(h, latest)
  h.update({ revision: 3 }); h.flush(); assert.equal(h.requests.length, 2)
  h.update({ revision: 4 }); assert.equal(h.requests.length, 3); assertRefreshing(h, latest)
  const refreshed = catalogBody('explicit', 'demo'); await h.resolve(2, refreshed); assertSnapshot(h, refreshed)
  h.unmount()
})

test('active query/category/sort changes each use one combined request and reject old path success and error', async () => {
  const h = mount('demo'), body = catalogBody('initial', 'demo')
  body.categories = ['语义 &']; await h.resolve(0, body)
  h.change('搜索梗词条', '旧词'); assert.equal(h.requests.length, 1, 'query stays debounced')
  await h.fire(220); assert.equal(h.requests.length, 2); assertLoading(h)
  h.update({ revision: 1 }); assert.equal(h.requests.length, 2, 'revision is queued, not simultaneous')
  h.change('梗类别', '语义 &'); assert.equal(h.requests.length, 3); assert.ok(h.requests[1].options.signal.aborted)
  h.change('词条排序', 'frequency'); assert.equal(h.requests.length, 4); assert.ok(h.requests[2].options.signal.aborted)
  const params = new URL(h.requests[3].url, 'http://localhost').searchParams
  assert.deepEqual(Object.fromEntries(params), { q: '旧词', category: '语义 &', sort: 'frequency', data_mode: 'demo', include_overview: 'true', cards: 'true' })
  const latest = catalogBody('filtered', 'demo'); latest.overview.total_posts = 70
  await h.resolve(3, latest); await h.resolve(1, catalogBody('OLD_QUERY', 'demo')); await h.reject(2)
  assert.equal(h.requests.length, 4, 'old dirty revision cannot enqueue another path request'); assertSnapshot(h, latest)
  h.change('搜索梗词条', '新词 &'); assertSnapshot(h, latest)
  const start = h.records.length; await h.fire(220)
  for (const record of h.records.slice(start)) { assert.equal(record.catalog.data, null); assert.equal(record.overview.data, null) }
  assert.equal(new URL(h.requests[4].url, 'http://localhost').searchParams.get('q'), '新词 &')
  await h.resolve(4, { detail: 'OLD_QUERY_ERROR' }, 500)
  const errorStart = h.records.length; h.change('词条排序', 'name')
  for (const record of h.records.slice(errorStart)) { assert.equal(record.catalog.error, ''); assert.equal(record.overview.error, '') }
  assertLoading(h); assert.equal(h.requests.length, 6); h.unmount()
})
