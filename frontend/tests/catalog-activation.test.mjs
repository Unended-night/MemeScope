import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const files = ['word-introductions.ts', 'api.ts', 'useCatalogReads.ts', 'Annual.tsx', 'Catalog.tsx']
const sources = Object.fromEntries(await Promise.all(files.map(async name => [name, await fs.readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')])))
const compiled = Object.fromEntries(files.map(name => [name, ts.transpileModule(sources[name], { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText]))
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props?.children)]
const annualBody = (scope = 'all', marker = 'annual', status = 'running') => ({ cohort: { scope }, campaign: { status }, marker })
const catalogBody = (marker, mode = 'real') => ({ marker, items: [], categories: [], total: 0, data_mode: mode, notes: [], overview: overviewBody(marker, mode) })
const overviewBody = (marker, mode = 'real') => ({ marker, data_mode: mode, series: [], top: [], total_posts: 0, total_comments: 0, total_mentions: null, coverage_start: null, coverage_end: null, platforms: [], categories: [], methodology: '当前数据集字面命中' })
const loadingState = { data: null, loading: true, error: '' }
function assertProjection(reads) {
  assert.equal(reads.overview.loading, reads.catalog.loading)
  assert.equal(reads.overview.error, reads.catalog.error)
  assert.equal(reads.overview.data, reads.catalog.data ? reads.catalog.data.overview : null, 'both consumers project the exact same response, not different snapshots')
}

// Deterministic emulated React scheduler, NOT browser proof. The actual Catalog
// component, gate helper, useApi/api transport, and annual hook all run. Child
// annual effects have their own lifetime. Render-phase state adjustment finishes
// before committing effects; deferred fetches may finish even after cancellation.
function mount(initialMode = 'real') {
  const requests = [], records = [], timers = new Map(), cleanup = []
  let fiber, child = null, timerId = 0, alive = true, tree, reads, annual, scope = 'all'
  const makeFiber = () => ({ state: [], effects: [], cursor: 0, dirty: false, alive: true })
  const parent = makeFiber()
  let props = { mode: initialMode, revision: 0, status: null, focusId: null, clearFocus() {}, onAtlas() {}, onAnalyze() {}, onData() {} }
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
  const modules = { './Select': { default: 'select' }, './WorkspaceTabs': { default: 'workspace-tabs' }, './TiebaAnnual': { default: 'tieba-annual' }, './catalog-workspace.css': {}, react: hooks, 'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' },
    'lucide-react': new Proxy({}, { get: (_, key) => `icon-${String(key)}` }),
    './ui': { Loading: 'loading', EmptyState: 'empty', ErrorState: 'error', Chart: 'chart', ModeBadge: 'badge', SectionTitle: 'title', TextLink: 'textlink', Modal: 'modal', chartBase: {}, COLORS: ['violet'], RELATIONS: {} },
    './AnnualMonthlyEvidence': { default: 'monthly-evidence' }, './annual.css': {},
    './SemanticReviewIntegration': { EmbeddedWordReview: 'word-review', ReviewedRelations: 'reviewed-relations' },
    './CorpusEvidence': { CorpusEvidencePanel: 'corpus-evidence', CorpusWordEvidence: 'corpus-word-evidence' },
  }
  function load(name) {
    const exports = {}
    new Function('require', 'exports', 'window', 'fetch', 'setTimeout', 'clearTimeout', compiled[name])(dependency => { assert.ok(dependency in modules, dependency); return modules[dependency] }, exports, window, fetch, window.setTimeout, window.clearTimeout)
    return exports
  }
  modules['./word-introductions'] = load('word-introductions.ts')
  modules['./api'] = load('api.ts')
  const gate = load('useCatalogReads.ts')
  modules['./useCatalogReads'] = { useCatalogReads(...args) { reads = gate.useCatalogReads(...args); return reads } }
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
        render(child, () => { annual = modules['./Annual'].useAnnualReport(panel.props.revision, panel.props.onUpdated, scope, panel.props.onSettled) })
        commit(child)
      } else { dispose(child); child = null; annual = null }
      commit(parent)
    } while (parent.dirty || child?.dirty)
    for (const { url, options } of requests) {
      assert.ok(!options.method, 'these reads never write data')
      if (url.startsWith('/api/annual?')) continue
      const request = new URL(url, 'http://localhost')
      assert.equal(request.pathname, '/api/memes', 'no standalone overview or fallback request')
      assert.equal(request.searchParams.get('include_overview'), 'true')
    }
  }
  async function settle() { await new Promise(resolve => setImmediate(resolve)); flush() }
  flush()
  const h = { requests, records, timers,
    get reads() { return reads }, get annual() { return annual }, get tree() { return tree },
    dataRequests() { return requests.filter(request => !request.url.startsWith('/api/annual?')) },
    update(patch) { props = { ...props, ...patch }; flush() },
    change(label, value) { const control = nodes(tree).find(node => node.props?.['aria-label'] === label); assert.ok(control, label); control.props.onChange({ target: { value } }); flush() },
    changeScope(value) { scope = value; flush() }, flush,
    async resolve(index, body, status = 200, contentType = 'application/json') { assert.ok(requests[index], `request ${index}`); requests[index].resolve({ ok: status >= 200 && status < 300, status, headers: { get: () => contentType }, json: async () => body }); await settle() },
    async reject(index, error = new Error('offline')) { assert.ok(requests[index], `request ${index}`); requests[index].reject(error); await settle() },
    async fire(delay) { const entry = [...timers.entries()].find(([, timer]) => timer.delay === delay); assert.ok(entry, `timer ${delay}`); timers.delete(entry[0]); entry[1].fn(); await settle() },
    unmount() { alive = false; dispose(child); dispose(parent); cleanup.forEach(fn => fn()) },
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

test('catalog trend reserves space for full axis labels without abbreviating counts in real and demo', async () => {
  const series = [{ date: '2026-10-24', count: 12000 }, { date: '2026-10-25', count: 18000 }]
  for (const mode of ['real', 'demo']) {
    const h = mount(mode)
    if (mode === 'real') await h.resolve(0, annualBody())
    const body = catalogBody(mode, mode)
    body.overview = { ...body.overview, series, total_posts: 1 }
    await h.resolve(mode === 'real' ? 1 : 0, body)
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

test('real activation reads annual alone, shows Loading not empty, then starts exactly one combined request', async () => {
  const h = mount()
  assert.deepEqual(h.requests.map(r => r.url), ['/api/annual?cohort=all'])
  assert.equal(h.reads.waitingForAnnual, true); assertLoading(h)
  assert.equal(nodes(h.tree).filter(n => n.type === 'loading').length, 2)
  assert.ok(!nodes(h.tree).some(n => n.props?.className === 'waiting-ranking'))
  assert.ok(![...h.timers.values()].some(t => t.delay === 15000), 'annual poll starts only after completion')
  await h.resolve(0, annualBody())
  assert.equal(h.reads.waitingForAnnual, false); assertLoading(h)
  assert.deepEqual(h.dataRequests().map(r => r.url), ['/api/memes?q=&category=&sort=heat&data_mode=real&include_overview=true'])
  const body = catalogBody('real'); await h.resolve(1, body)
  h.flush(); assert.equal(h.dataRequests().length, 1, 'success+settlement did not queue another read')
  assertSnapshot(h, body); h.unmount()
})

test('unbatched initial success notification stays gated until settlement and still launches one request', async () => {
  const h = mount(); const callbacks = h.reads
  callbacks.onAnnualUpdated(); h.flush(); assert.equal(h.dataRequests().length, 0)
  callbacks.onAnnualSettled(); h.flush(); assert.equal(h.dataRequests().length, 1)
  callbacks.onAnnualSettled(); h.flush(); assert.equal(h.dataRequests().length, 1)
  const body = catalogBody('real'); await h.resolve(1, body)
  assertSnapshot(h, body); assert.equal(h.dataRequests().length, 1)
  h.unmount(); await h.resolve(0, annualBody())
})

test('first annual failure releases combined functionality and retains annual error without blind polling', async () => {
  const h = mount(); await h.resolve(0, { detail: 'ANNUAL_UNAVAILABLE' }, 503)
  assert.equal(h.annual.error, 'ANNUAL_UNAVAILABLE'); assert.equal(h.annual.busy, false)
  assert.equal(h.reads.waitingForAnnual, false); assert.equal(h.dataRequests().length, 1)
  assert.ok(![...h.timers.values()].some(t => t.delay === 15000))
  const body = catalogBody('available'); await h.resolve(1, body)
  assertSnapshot(h, body); h.unmount()
})

test('identical stable annual versions never refresh the combined snapshot or re-arm its gate', async () => {
  const h = mount(), report = { ...annualBody(), data_revision: 'source-v1' }, body = catalogBody('first')
  await h.resolve(0, report); await h.resolve(1, body)
  const updated = h.reads.onAnnualUpdated, settled = h.reads.onAnnualSettled
  for (let poll = 1; poll <= 3; poll++) {
    await h.fire(15000)
    assert.equal(h.requests[poll + 1].url, '/api/annual?cohort=all'); assert.equal(h.reads.waitingForAnnual, false)
    assertSnapshot(h, body); assert.equal(h.dataRequests().length, 1)
    assert.equal(h.reads.onAnnualUpdated, updated); assert.equal(h.reads.onAnnualSettled, settled)
    await h.resolve(poll + 1, { ...report, generated_at: `read-${poll}`, campaign: { status: 'running', request_count: poll } })
    assertSnapshot(h, body); assert.equal(h.dataRequests().length, 1)
  }
  await h.fire(15000); await h.resolve(5, { ...report, data_revision: 'source-v2' })
  assert.equal(h.dataRequests().length, 2); assertRefreshing(h, body)
  const changed = catalogBody('changed'); await h.resolve(6, changed); assertSnapshot(h, changed)
  h.unmount()
})

test('demo mount starts one combined request immediately, no annual and no effect from real-only callbacks', async () => {
  const h = mount('demo')
  assert.equal(h.requests.length, 1); assert.equal(h.reads.waitingForAnnual, false); assertLoading(h)
  assert.ok(h.requests.every(r => r.url.includes('data_mode=demo')))
  h.reads.onAnnualUpdated(); h.reads.onAnnualSettled(); h.flush(); assert.equal(h.requests.length, 1)
  const body = catalogBody('demo', 'demo'); await h.resolve(0, body)
  assertSnapshot(h, body); h.unmount()
})

test('real→demo→real pending ABA rejects stale callbacks and annual work and hides demo data synchronously', async () => {
  const h = mount(); const old = h.reads
  h.update({ mode: 'demo' }); assert.ok(h.requests[0].options.signal.aborted); assert.equal(h.dataRequests().length, 1)
  old.onAnnualUpdated(); old.onAnnualSettled(); h.flush(); assert.equal(h.dataRequests().length, 1)
  const demo = catalogBody('demo-visible', 'demo'); await h.resolve(1, demo); assertSnapshot(h, demo)
  h.update({ revision: 1 }); assert.equal(h.requests.length, 3)
  const start = h.records.length; h.update({ mode: 'real' })
  assert.equal(h.requests.length, 4); assert.equal(h.requests[3].url, '/api/annual?cohort=all')
  for (const record of h.records.slice(start)) { assert.equal(record.waitingForAnnual, true); assert.equal(record.catalog.data, null); assert.equal(record.overview.data, null) }
  assert.ok(h.requests[2].options.signal.aborted)
  old.onAnnualUpdated(); old.onAnnualSettled(); h.flush(); assert.equal(h.reads.waitingForAnnual, true)
  await h.resolve(0, annualBody('all', 'OLD_ANNUAL')); await h.resolve(2, catalogBody('OLD_DEMO', 'demo'))
  assert.equal(h.reads.waitingForAnnual, true); assert.equal(h.requests.length, 4)
  await h.resolve(3, annualBody('all', 'NEW_ANNUAL')); assert.equal(h.dataRequests().length, 3)
  const body = catalogBody('new-real'); await h.resolve(4, body)
  old.onAnnualUpdated(); old.onAnnualSettled(); h.flush()
  assert.equal(h.requests.length, 5); assertSnapshot(h, body); h.unmount()
})

test('already-open real gate is re-armed on a later real activation, not reused from old success', async () => {
  const h = mount(); await h.resolve(0, annualBody()); const old = h.reads
  await h.resolve(1, catalogBody('old-real'))
  const demoStart = h.records.length; h.update({ mode: 'demo' })
  for (const record of h.records.slice(demoStart)) { assert.equal(record.catalog.data, null); assert.equal(record.overview.data, null) }
  const demo = catalogBody('visible-demo', 'demo'); await h.resolve(2, demo); assertSnapshot(h, demo)
  const realStart = h.records.length; h.update({ mode: 'real' }); assert.equal(h.requests[3].url, '/api/annual?cohort=all')
  for (const record of h.records.slice(realStart)) { assert.equal(record.waitingForAnnual, true); assert.equal(record.catalog.data, null); assert.equal(record.overview.data, null) }
  assert.equal(h.dataRequests().length, 2); assert.equal(h.reads.waitingForAnnual, true)
  old.onAnnualSettled(); h.flush(); assert.equal(h.reads.waitingForAnnual, true)
  await h.reject(3); assert.equal(h.dataRequests().length, 3); assert.equal(h.reads.waitingForAnnual, false)
  h.unmount(); await h.resolve(4, catalogBody('late-real')); assert.equal(h.requests.length, 5)
})

test('gate uses latest debounced query/category/sort/revision without data requests while closed', async () => {
  const h = mount(); const updated = h.reads.onAnnualUpdated
  h.change('搜索梗词条', '新词 &'); await h.fire(220)
  h.change('梗类别', '语义'); h.change('词条排序', 'name'); h.update({ revision: 7 })
  assert.equal(h.dataRequests().length, 0); assert.equal(h.requests.length, 2)
  assert.equal(h.reads.onAnnualUpdated, updated, 'filter/revision changes do not churn annual callbacks')
  assert.ok(h.requests[0].options.signal.aborted)
  await h.resolve(0, annualBody()); assert.equal(h.reads.waitingForAnnual, true)
  await h.resolve(1, annualBody()); assert.equal(h.dataRequests().length, 1)
  const query = new URL(h.dataRequests()[0].url, 'http://localhost').searchParams
  assert.deepEqual(Object.fromEntries(query), { q: '新词 &', category: '语义', sort: 'name', data_mode: 'real', include_overview: 'true' })
  await h.resolve(2, catalogBody('latest')); assert.equal(h.requests.length, 3)
  h.change('词条排序', 'frequency'); assert.equal(h.dataRequests().length, 2)
  assert.equal(h.reads.waitingForAnnual, false); h.unmount()
})

test('scope supersession cannot release first-read gate; live wrong-scope failure releases it', async () => {
  const h = mount(); h.changeScope('campaign')
  assert.ok(h.requests[0].options.signal.aborted); assert.equal(h.requests[1].url, '/api/annual?cohort=campaign')
  await h.reject(0); assert.equal(h.reads.waitingForAnnual, true); assert.equal(h.dataRequests().length, 0)
  await h.resolve(1, annualBody('all'))
  assert.match(h.annual.error, /范围与请求不符/); assert.equal(h.reads.waitingForAnnual, false)
  assert.equal(h.dataRequests().length, 1); h.unmount()
})

test('unmount aborts annual and prevents late settlement callbacks, reads or polling', async () => {
  const h = mount(); const old = h.reads; h.unmount()
  assert.ok(h.requests[0].options.signal.aborted)
  await h.resolve(0, annualBody()); old.onAnnualUpdated(); old.onAnnualSettled(); h.flush()
  assert.equal(h.requests.length, 1); assert.ok(![...h.timers.values()].some(t => t.delay === 15000))
})

test('existing 20s timeout failure also releases gate; there is no shorter deadline or auto collection', async () => {
  const h = mount()
  assert.ok([...h.timers.values()].some(t => t.delay === 20000)); assert.ok(![...h.timers.values()].some(t => t.delay === 18000))
  await h.fire(20000); assert.ok(h.requests[0].options.signal.aborted)
  await h.reject(0, new DOMException('Aborted', 'AbortError'))
  assert.match(h.annual.error, /超时或已取消/); assert.equal(h.reads.waitingForAnnual, false); assert.equal(h.dataRequests().length, 1)
  assert.ok(h.requests.every(r => !r.options.method))
  assert.doesNotMatch(sources['useCatalogReads.ts'], /setTimeout|setInterval|post\(|\/crawler|\/annual\/examples/)
  h.unmount()
})

for (const mode of ['real', 'demo']) test(`combined ${mode} response preserves items, categories, notes, nulls and unfiltered overview statistics`, async () => {
  const h = mount(mode)
  if (mode === 'real') await h.resolve(0, annualBody())
  const body = catalogBody('same-snapshot', mode)
  body.items = [{ id: 'definition-1', name: '词条', category: '语义', stats: { mentions: 0, heat_score: null, trend_pct: null } }]
  body.total = 1; body.categories = ['语义', '谐音']; body.notes = ['原表重复定义保留']
  body.overview.total_posts = 100; body.overview.total_comments = 0
  body.overview.top = [{ id: 'definition-2', name: '未被筛选的词条', count: 90 }]
  await h.resolve(mode === 'real' ? 1 : 0, body); assertSnapshot(h, body)
  assert.equal(h.reads.overview.data.total_posts, 100, 'overview is not recalculated from filtered catalog items')
  assert.equal(h.reads.overview.data.total_mentions, null); assert.equal(h.reads.catalog.data.items[0].stats.heat_score, null)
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
  assert.match(error, kind === 'http' ? /COMBINED_UNAVAILABLE/ : kind === 'non-json' ? /非 JSON/ : kind === 'timeout' ? /超时或已取消/ : /数据不会由前端伪造/)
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

test('open real gate keeps revision and annual refreshes without cancelling the in-flight combined read', async () => {
  const h = mount(); await h.resolve(0, annualBody())
  const updated = h.reads.onAnnualUpdated
  h.update({ revision: 1 }); assert.equal(h.requests[2].url, '/api/annual?cohort=all')
  assert.equal(h.reads.onAnnualUpdated, updated); assert.equal(h.reads.waitingForAnnual, false)
  assert.equal(h.dataRequests().length, 1); assert.equal(h.requests[1].options.signal.aborted, false)
  await h.resolve(2, annualBody()); assert.equal(h.dataRequests().length, 1)
  const superseded = catalogBody('superseded'); await h.resolve(1, superseded); assert.equal(h.dataRequests().length, 2); assertRefreshing(h, superseded)
  const body = catalogBody('revision-and-annual'); await h.resolve(3, body); assertSnapshot(h, body)
  assert.equal(h.requests.length, 4); h.unmount()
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
  assert.deepEqual(Object.fromEntries(params), { q: '旧词', category: '语义 &', sort: 'frequency', data_mode: 'demo', include_overview: 'true' })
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

test('failed annual poll keeps the last combined snapshot; next successful poll refreshes even with identical report', async () => {
  const h = mount(), report = annualBody(), first = catalogBody('first')
  await h.resolve(0, report); await h.resolve(1, first)
  await h.fire(15000); await h.reject(2)
  assert.ok(h.annual.error); assertSnapshot(h, first); assert.equal(h.dataRequests().length, 1)
  assert.equal(h.reads.waitingForAnnual, false)
  await h.fire(15000); await h.resolve(3, report)
  assert.equal(h.dataRequests().length, 2); assertRefreshing(h, first)
  const body = catalogBody('recovered-poll'); await h.resolve(4, body); assertSnapshot(h, body)
  h.unmount()
})

test('unmount aborts the combined request and discards pending revision, late failure and annual callbacks', async () => {
  const h = mount(); await h.resolve(0, annualBody()); const callbacks = h.reads
  callbacks.onAnnualUpdated(); h.flush(); assert.equal(h.dataRequests().length, 1)
  const start = h.records.length; h.unmount(); assert.ok(h.requests[1].options.signal.aborted)
  await h.reject(1); callbacks.onAnnualUpdated(); callbacks.onAnnualSettled(); h.flush()
  assert.equal(h.requests.length, 2); assert.equal(h.records.length, start)
  assert.ok(![...h.timers.values()].some(t => t.delay === 15000 || t.delay === 20000))
})
