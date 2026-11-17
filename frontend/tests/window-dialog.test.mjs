import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

// A hook/JSX harness: all requests and timers are mocked, with no browser or network.
const source = await fs.readFile(new URL('../src/Dialogs.tsx', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
const fixedNow = '2026-10-25T14:06:57+08:00'
class FixedDate extends Date { constructor(...args) { super(...(args.length ? args : [fixedNow])) } static now() { return new Date(fixedNow).getTime() } }
const text = node => node == null || typeof node === 'boolean' ? '' : typeof node !== 'object' ? String(node) : Array.isArray(node) ? node.map(text).join('') : text(node.props?.children)
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props?.children)]
const windowJob = (status, id = 'window-job-1') => ({ id, status, purpose: 'crawl', collection_mode: 'window', campaign_id: 'window-1', platform: 'wb', keywords: '主词', message: '后端单批次消息', log: [] })
const query = (keyword, status = 'pending', extra = {}) => ({ keyword, next_page: 1, pages_scanned: 0, status, observed_posts: 0, outside_window: 0, unknown_dates: 0, aliases_omitted: ['遗漏别名'], ...extra })
const makeReport = (extra = {}) => ({ id: 'window-1', status: 'budget_paused', start_date: '2026-09-25', end_date: '2026-10-24', query_count: 2, queried_count: 1, observed_posts: 8, imported_observed_posts: 5, unimported_observed_posts: 3, search_pages: 2, window_complete: false, first_round_complete: false, queries: [query('未查主词'), query('已查主词', 'in_progress', { next_page: 3, pages_scanned: 2, observed_posts: 8, unknown_dates: 2 })], statistics: { sample_denominator_posts: 8, per_term: [{ keyword: '未查主词', records_with_wordform: null, wordform_occurrences: null, sample_per_1000: null }, { keyword: '已查主词', records_with_wordform: 3, wordform_occurrences: 4, sample_per_1000: 375 }], global_frequency: null, methodology: '测试样本方法说明' }, warning: '测试覆盖不完整警告', jobs: ['window-job-1'], last_job_status: 'completed', ...extra })

function mount({ initial = null, initialJobStatus = 'completed', startJobStatus = 'running', nextJobStatus = 'completed', planError = '', listError = '', otherJobActive = false, pollFailure = false, deferReports = false, crawlerJobs = [], component = 'WindowFrequencyPanel' } = {}) {
  const states = []; const refs = []; const effects = []; const timers = new Map(); const requests = []; const apiPaths = []
  const pendingReports = []
  const reports = new Map(initial ? [[initial.id, initial]] : [])
  const jobs = new Map(initial?.jobs?.length ? [[initial.jobs.at(-1), windowJob(initialJobStatus, initial.jobs.at(-1))]] : [])
  let listData = { campaigns: [...reports.values()] }
  let cursor = 0; let dirty = false; let tree; let timerId = 0; let changes = 0; let alive = true
  const hooks = {
    useState(initialValue) { const index = cursor++; if (!(index in states)) states[index] = initialValue; return [states[index], value => { const next = typeof value === 'function' ? value(states[index]) : value; if (!Object.is(next, states[index])) { states[index] = next; dirty = true } }] },
    useRef(initialValue) { const index = cursor++; return refs[index] ||= { current: initialValue } },
    useEffect(run, deps) { const index = cursor++; const previous = effects[index]; if (!previous || deps.some((value, i) => !Object.is(value, previous.deps[i]))) effects[index] = { run, deps, cleanup: previous?.cleanup, pending: true } },
  }
  const jsx = (type, props) => ({ type, props })
  const planQueries = [{ keyword: '主词原文', meme_ids: ['m1', 'm2'], source_rows: [2, 5], aliases_omitted: ['主词别名'] }]
  const api = {
    useApi(path) {
      apiPaths.push(path)
      let data = null; let error = ''
      if (path?.startsWith('/crawler/window-plan?')) { const params = new URLSearchParams(path.split('?')[1]); data = { start_date: params.get('start_date'), end_date: params.get('end_date'), time_zone: 'Asia/Shanghai', source_count: 30, query_count: 1, queries: planQueries, warning: '预览不保证完整覆盖' }; error = planError }
      else if (path === '/crawler/windows') { data = listData; error = listError }
      else if (path?.startsWith('/crawler/windows/')) data = reports.get(decodeURIComponent(path.split('/').at(-1))) || null
      else if (path?.startsWith('/crawler/jobs/')) data = jobs.get(decodeURIComponent(path.split('/').at(-1))) || null
      else if (path === '/crawler/status') data = { installed: true, ready: true, jobs: crawlerJobs }
      else if (path === '/status') data = { real_posts: 0, real_comments: 0, catalog_count: 30 }
      return { data: error ? null : data, error, loading: false }
    },
    number: value => value == null ? '—' : String(value),
    async post(path, body) {
      requests.push({ method: 'POST', path, body })
      if (path.endsWith('/stop')) return {}
      const result = makeReport({ status: startJobStatus === 'running' ? 'running' : 'budget_paused', jobs: ['window-job-2'], last_job_status: startJobStatus })
      const job = windowJob(startJobStatus, 'window-job-2')
      reports.set(result.id, result); jobs.set(job.id, job); listData = { campaigns: [...reports.values()] }
      return { campaign: result, job }
    },
    async api(path, options) {
      requests.push({ method: 'GET', path, signal: options?.signal })
      if (pollFailure) throw new Error('GET 状态读取失败')
      if (path.startsWith('/crawler/jobs/')) {
        const id = decodeURIComponent(path.split('/').at(-1)); const job = windowJob(nextJobStatus, id); jobs.set(id, job)
        const existing = reports.get('window-1'); if (existing) { reports.set(existing.id, { ...existing, status: nextJobStatus === 'running' ? 'running' : nextJobStatus === 'transport_interrupted' ? 'transport_interrupted' : 'budget_paused', last_job_status: nextJobStatus }); listData = { campaigns: [...reports.values()] } }
        return job
      }
      if (deferReports) return new Promise(resolve => pendingReports.push(resolve))
      return reports.get(decodeURIComponent(path.split('/').at(-1)))
    },
  }
  const exports = {}
  const require = name => name === './Select' ? { default: 'select' } : name === './WorkspaceTabs' ? { default: 'workspace-tabs' } : name === 'react' ? hooks : name === 'react/jsx-runtime' ? { jsx, jsxs: jsx, Fragment: 'fragment' } : name === 'lucide-react' ? new Proxy({}, { get: (_, key) => `icon-${String(key)}` }) : name === './api' ? api : name === './ui' ? { Modal: 'modal', Loading: 'loading', ErrorState: 'error-state', Success: 'success', PLATFORMS: { wb: '微博', bili: 'B站', xhs: '小红书' } } : (() => { throw new Error(`Unexpected import ${name}`) })()
  const fakeWindow = { setTimeout(fn, delay) { timers.set(++timerId, { fn, delay }); return timerId }, clearTimeout(id) { timers.delete(id) } }
  new Function('require', 'exports', 'window', 'Date', code)(require, exports, fakeWindow, FixedDate)
  function flush() {
    if (!alive) return
    let count = 0
    do {
      assert.ok(count++ < 30, 'effects must settle without autoqueue')
      dirty = false; cursor = 0; tree = exports[component]({ onClose() {}, onChanged() { changes++ }, otherJobActive })
      for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() }
    } while (dirty)
  }
  flush()
  const h = { requests, apiPaths, timers, exports, flush, get jobTimers() { return [...timers.values()].filter(timer => timer.delay < 15000) }, setServerReport(value, jobValue) { reports.set(value.id, value); listData = { campaigns: [...reports.values()] }; if (jobValue) jobs.set(jobValue.id, jobValue) }, releaseReport(value) { assert.ok(pendingReports.length); pendingReports.shift()(value) }, async reportTick() { const entry = [...timers.entries()].find(([, timer]) => timer.delay === 15000); assert.ok(entry, 'expected selected report GET timer'); timers.delete(entry[0]); entry[1].fn(); await h.settle() }, get changes() { return changes }, get tree() { return tree }, get all() { return nodes(tree) }, button(label) { const found = nodes(tree).find(node => node.type === 'button' && text(node) === label); assert.ok(found, `missing button ${label}`); return found }, input(label) { const found = nodes(tree).find(node => node.type === 'input' && node.props['aria-label'] === label); assert.ok(found, `missing input ${label}`); return found }, change(input, value) { input.props.onChange({ target: { value, checked: value } }); flush() }, click(label) { h.button(label).props.onClick(); flush() }, async settle() { await new Promise(resolve => setImmediate(resolve)); flush() }, async tick() { const entry = [...timers.entries()].sort((left, right) => left[1].delay - right[1].delay)[0]; assert.ok(entry, 'expected one finite poll timer'); timers.delete(entry[0]); await entry[1].fn(); await h.settle() }, unmount() { alive = false; for (const effect of effects) effect?.cleanup?.() } }
  return h
}
test('frontend TypeScript has no diagnostics without emitting build artifacts', async () => {
  const configPath = new URL('../tsconfig.app.json', import.meta.url)
  const raw = JSON.parse(await fs.readFile(configPath, 'utf8'))
  const { fileURLToPath } = await import('node:url')
  const { dirname } = await import('node:path')
  const config = ts.parseJsonConfigFileContent(raw, ts.sys, dirname(fileURLToPath(configPath)), { noEmit: true, incremental: false })
  const program = ts.createProgram(config.fileNames, config.options)
  const diagnostics = ts.getPreEmitDiagnostics(program)
  assert.equal(diagnostics.length, 0, ts.formatDiagnosticsWithColorAndContext(diagnostics, { getCanonicalFileName: file => file, getCurrentDirectory: ts.sys.getCurrentDirectory, getNewLine: () => '\n' }))
})

const consent = h => h.input('确认时间窗采集账号风险')
const posts = h => h.requests.filter(request => request.method === 'POST')

test('last30 full dates use explicit Shanghai calendar and validate real past full days', () => {
  const h = mount()
  assert.equal(h.input('时间窗开始日期').props.value, '2026-09-25')
  assert.equal(h.input('时间窗结束日期').props.value, '2026-10-24')
  assert.deepEqual(h.exports.windowDefaultDates(new Date('2026-10-24T16:30:00Z')), { start: '2026-09-25', end: '2026-10-24' })
  assert.equal(h.exports.validWindowDates('2026-09-25', '2026-10-24', '2026-10-24'), true)
  for (const [start, end] of [['2026-02-30', '2026-10-24'], ['2026-10-24', '2026-10-23'], ['', '2026-10-24'], ['2026-09-25', '2026-10-25'], ['2025-01-01', '2026-10-24']]) assert.equal(h.exports.validWindowDates(start, end, '2026-10-24'), false)
})

test('window tab is independent and accessible from existing data dialog without requests', () => {
  const h = mount({ component: 'DataDialog' })
  const tab = h.button('时间窗频次测试'); assert.equal(tab.props.role, 'tab'); assert.equal(tab.props['aria-selected'], false)
  h.click('时间窗频次测试'); assert.equal(h.button('时间窗频次测试').props['aria-selected'], true)
  assert.ok(h.all.some(node => typeof node.type === 'function' && node.type.name === 'WindowFrequencyPanel'))
  assert.ok(!h.all.some(node => node.type === 'button' && ['登录微博', '开始真实采集', '小红书'].includes(text(node))))
  assert.equal(posts(h).length, 0)
})

test('preview, GET refresh, selection and consent never create or resume a batch', () => {
  const h = mount({ initial: makeReport() })
  assert.ok(h.apiPaths.includes('/crawler/window-plan?limit=30&start_date=2026-09-25&end_date=2026-10-24'))
  assert.ok(h.apiPaths.includes('/crawler/windows')); assert.ok(h.apiPaths.includes('/crawler/windows/window-1'))
  assert.match(text(h.tree), /原始梗词目录前 30 行/); assert.match(text(h.tree), /主词原文/); assert.match(text(h.tree), /别名未搜索：主词别名/)
  h.change(consent(h), true); h.click('刷新预览与报告（仅 GET）'); h.click('刷新批次状态（仅 GET）')
  const selection = h.all.find(node => node.type === 'select' && node.props['aria-label'] === '选择已有时间窗'); h.change(selection, 'window-1')
  assert.equal(posts(h).length, 0); assert.equal(h.jobTimers.length, 0)
})

test('create requires explicit consent, valid dates and available preview, sends exact one-batch body', async () => {
  const h = mount({ startJobStatus: 'completed' })
  assert.equal(h.button('创建并启动一个批次').props.disabled, true); h.click('创建并启动一个批次'); assert.equal(posts(h).length, 0)
  h.change(consent(h), true); assert.equal(posts(h).length, 0)
  h.change(h.input('时间窗结束日期'), '2026-10-25'); assert.equal(consent(h).props.checked, false)
  h.change(consent(h), true); const before = h.apiPaths.length; h.flush(); assert.ok(h.apiPaths.slice(before).every(path => !path?.startsWith('/crawler/window-plan?')))
  assert.equal(h.button('创建并启动一个批次').props.disabled, true); h.click('创建并启动一个批次'); assert.equal(posts(h).length, 0)
  h.change(h.input('时间窗结束日期'), '2026-10-24'); h.change(consent(h), true); h.click('创建并启动一个批次'); await h.settle()
  assert.deepEqual(posts(h), [{ method: 'POST', path: '/crawler/windows', body: { limit: 30, start_date: '2026-09-25', end_date: '2026-10-24', risk_acknowledged: true } }])
  assert.equal(consent(h).props.checked, false); assert.equal(h.jobTimers.length, 0)
  assert.match(text(h.tree), /本批次已结束（不代表时间窗完整）/)
  h.flush(); h.click('刷新预览与报告（仅 GET）'); assert.equal(posts(h).length, 1)
})

test('missing preview or shared active pilot job blocks create even when manually invoking handler', async () => {
  for (const options of [{ planError: '计划不可用' }, { listError: '窗口列表不可用' }, { otherJobActive: true }]) {
    const h = mount(options); h.change(consent(h), true)
    assert.equal(h.button('创建并启动一个批次').props.disabled, true); h.click('创建并启动一个批次'); await h.settle(); assert.equal(posts(h).length, 0)
  }
})

test('resume is a separate manual consent-gated POST, with no automatic next batch', async () => {
  const h = mount({ initial: makeReport(), startJobStatus: 'completed' })
  assert.equal(h.button('手动继续一个批次').props.disabled, true); h.click('手动继续一个批次'); assert.equal(posts(h).length, 0)
  h.change(consent(h), true); assert.equal(posts(h).length, 0); assert.equal(h.button('手动继续一个批次').props.disabled, false)
  h.click('手动继续一个批次'); await h.settle()
  assert.deepEqual(posts(h), [{ method: 'POST', path: '/crawler/windows/window-1/resume', body: { risk_acknowledged: true } }])
  assert.equal(consent(h).props.checked, false); assert.equal(h.jobTimers.length, 0)
  h.click('手动继续一个批次'); await h.settle(); assert.equal(posts(h).length, 1)
})

test('running batches finish with GET-only job and report refresh, never autoPOST/resume', async () => {
  const h = mount({ initial: makeReport({ status: 'running', last_job_status: 'running' }), initialJobStatus: 'running', nextJobStatus: 'completed' })
  assert.equal(h.jobTimers.length, 1); assert.equal(h.jobTimers[0].delay, 1000)
  await h.tick(); assert.equal(h.jobTimers.length, 0); assert.equal(posts(h).length, 0)
  assert.deepEqual(h.requests.map(({ method, path }) => ({ method, path })), [{ method: 'GET', path: '/crawler/jobs/window-job-1' }])
  assert.match(text(h.tree), /本批次已结束，自动刷新已停止/); assert.equal(h.changes, 1)
  assert.equal(h.button('手动继续一个批次').props.disabled, true)
})

test('poll GET failures stop after existing 24-round bound; unmount clears timer and aborts signal', async () => {
  const initial = makeReport({ status: 'running', last_job_status: 'running' })
  const h = mount({ initial, initialJobStatus: 'running', pollFailure: true })
  for (let index = 0; index < 24; index++) { assert.ok(h.jobTimers[0].delay <= 10000); await h.tick() }
  assert.equal(h.jobTimers.length, 0); assert.equal(h.requests.length, 24); assert.equal(posts(h).length, 0)
  assert.match(text(h.tree), /自动 GET 刷新已达上限/); assert.match(text(h.tree), /GET 状态读取失败/)
  const another = mount({ initial, initialJobStatus: 'running', nextJobStatus: 'running' }); await another.tick()
  assert.equal(another.jobTimers.length, 1); const signal = another.requests[0].signal; assert.equal(signal.aborted, false)
  another.unmount(); assert.equal(another.jobTimers.length, 0); assert.equal(signal.aborted, true)
})

test('unknown/null wordform metrics and unqueried observations stay unknown; counts distinguish observed/imported', () => {
  const h = mount({ initial: makeReport() })
  const content = text(h.tree)
  assert.match(content, /已观察窗口内帖子8/); assert.match(content, /已导入观察帖子5/); assert.match(content, /未导入观察帖子3/)
  const pendingRow = h.all.find(node => node.type === 'tr' && text(node).startsWith('未查主词') && text(node).includes('未检索'))
  assert.ok(pendingRow); assert.equal(nodes(pendingRow).filter(node => node.type === 'td')[2].props.children, '未检索')
  const statsRow = h.all.find(node => node.type === 'tr' && text(node) === '未查主词—/未知—/未知—/未知'); assert.ok(statsRow)
  assert.match(content, /总体频率：—\/未知/); assert.match(content, /字面词形命中不等于用梗，也不等于有害表达/)
  assert.match(content, /第一阶段保存帖子及互动快照/); assert.match(content, /评论正文补充是独立阶段/)
  assert.ok(!/零热度|热度为\s*0/.test(content.replace('未检索不是零热度', '')))
  assert.equal(h.all.filter(node => node.type === 'div' && node.props.className === 'window-table-scroll').length, 3)
})

test('visible exhaustion, repeat and unusable responses remain explicitly incomplete and never auto-retry', () => {
  for (const status of ['visible_results_ended', 'review', 'risk_stopped']) {
    const h = mount({ initial: makeReport({ status, first_round_complete: true, queries: [query('结束主词', 'visible_end', { pages_scanned: 2 }), query('重复主词', 'repeat_stopped', { pages_scanned: 2 }), query('失败主词', 'unusable_response', { pages_scanned: 1 })] }) })
    h.change(consent(h), true); assert.equal(h.button('手动继续一个批次').props.disabled, true); h.click('手动继续一个批次')
    assert.match(text(h.tree), /仅可见列表已耗尽 · 非完整覆盖/); assert.match(text(h.tree), /重复页已停止 · 非完整覆盖/); assert.match(text(h.tree), /响应不可用 · 需核查/)
    assert.match(text(h.tree), /首轮主词均已尝试检索；仍不代表所有页面或时间窗完整/); assert.equal(posts(h).length, 0)
  }
})

test('captured duplicate clicks create only one batch and all-unqueried observations are not zero popularity', async () => {
  const h = mount({ startJobStatus: 'completed' }); h.change(consent(h), true)
  const click = h.button('创建并启动一个批次').props.onClick; click(); click(); await h.settle()
  assert.equal(posts(h).length, 1)
  const empty = mount({ initial: makeReport({ queried_count: 0, observed_posts: 0, imported_observed_posts: 0, unimported_observed_posts: 0, search_pages: 0, queries: [query('未查主词')], statistics: { sample_denominator_posts: 0, per_term: [{ keyword: '未查主词', records_with_wordform: null, wordform_occurrences: null, sample_per_1000: null }], global_frequency: null, methodology: '无可用分母不生成频率' } }) })
  assert.match(text(empty.tree), /已观察窗口内帖子未检索/)
  assert.ok(empty.all.some(node => node.type === 'tr' && text(node) === '未查主词—/未知—/未知—/未知'))
  assert.equal(posts(empty).length, 0)
})

test('unconfirmed interrupted requests show unavailable valid samples and prohibit resume without replay', () => {
  for (const status of ['review', 'risk_stopped']) {
    const h = mount({ initial: makeReport({ status, queried_count: 0, observed_posts: 0, imported_observed_posts: 0, unimported_observed_posts: 0, search_pages: 0, queries: [query('请求失败主词', 'request_unconfirmed')], last_job_message: '导入未完成；部分导出已保留，不重放未确认请求' }) })
    assert.match(text(h.tree), /已观察窗口内帖子未获取有效窗口样本/)
    const row = h.all.find(node => node.type === 'tr' && text(node).startsWith('请求失败主词'))
    assert.ok(row); assert.match(text(row), /请求未确认 · 不重试/)
    assert.equal(nodes(row).filter(node => node.type === 'td')[2].props.children, '未确认/无有效窗口样本')
    assert.match(text(h.tree), /导入未完成；部分导出已保留，不重放未确认请求/)
    h.change(consent(h), true); assert.equal(h.button('手动继续一个批次').props.disabled, true); h.click('手动继续一个批次')
    assert.equal(posts(h).length, 0); assert.equal(h.jobTimers.length, 0)
  }
})

test('transport interruption is distinct, terminal and requires human review in window and pilot panels', async () => {
  const h = mount({ initial: makeReport({ status: 'transport_interrupted', queried_count: 0, observed_posts: 0, last_job_status: 'transport_interrupted', unconfirmed_pages: 1 }), initialJobStatus: 'transport_interrupted' })
  assert.match(text(h.tree), /网络中断 · 待复核/); assert.match(text(h.tree), /已观察窗口内帖子未获取有效窗口样本/)
  assert.match(text(h.tree), /本页不自动复核、不重试、不排队/); assert.equal(h.jobTimers.length, 0)
  h.change(consent(h), true); assert.equal(h.button('手动继续一个批次').props.disabled, true); h.click('手动继续一个批次'); h.click('刷新预览与报告（仅 GET）')
  assert.equal(posts(h).length, 0); assert.equal(h.jobTimers.length, 0)
  const running = mount({ initial: makeReport({ status: 'running' }), initialJobStatus: 'running', nextJobStatus: 'transport_interrupted' })
  await running.tick(); assert.equal(running.jobTimers.length, 0); assert.equal(posts(running).length, 0)
  assert.match(text(running.tree), /网络中断 · 待复核/); assert.equal(running.button('手动继续一个批次').props.disabled, true)
  const pilot = mount({ component: 'DataDialog', crawlerJobs: [windowJob('transport_interrupted')] }); pilot.click('真实数据采集')
  const selection = pilot.all.find(node => node.type === 'select' && node.props.children?.[0]?.type === 'option' && text(node.props.children[0]) === '选择一个已有任务')
  assert.ok(selection); pilot.change(selection, 'window-job-1')
  assert.match(text(pilot.tree), /网络中断 · 待复核/); assert.match(text(pilot.tree), /任务已结束，自动刷新已停止/)
  assert.equal(pilot.jobTimers.length, 0); assert.equal(posts(pilot).length, 0)
})

test('redundant same-id selection preserves report and consent without POST', () => {
  const h = mount({ initial: makeReport() }); h.change(consent(h), true)
  const selection = h.all.find(node => node.type === 'select' && node.props['aria-label'] === '选择已有时间窗')
  assert.equal(selection.props.value, 'window-1'); h.change(selection, 'window-1')
  assert.ok(h.all.some(node => node.props?.['aria-label'] === '时间窗不完整覆盖报告'))
  assert.equal(consent(h).props.checked, true); assert.equal(posts(h).length, 0)
})

test('candidate counts and saved UTC date examples are visible but missing earlier diagnostics stay unknown', () => {
  const h = mount({ initial: makeReport({ query_count: 30, returned_candidate_posts: 148, outside_window_candidates_by_query: 148, visible_queries_ended: 0, unconfirmed_pages: 1, queries: [query('早期缺日期主词', 'in_progress', { pages_scanned: 15, outside_window: 146, earliest_seen_at: null, latest_seen_at: null, dated_candidates_recorded: 0, candidate_ids_without_date_diagnostics: 146, date_examples: [] }), query('新日期主词', 'in_progress', { earliest_seen_at: '2026-08-01T00:00:00+00:00', latest_seen_at: '2026-08-02T00:00:00+00:00', dated_candidates_recorded: 2, candidate_ids_without_date_diagnostics: 0, date_examples: [{ source_id: '123456789', published_at: '2026-08-01T00:00:00+00:00', relation: 'before_window' }] })] }) })
  const content = text(h.tree)
  assert.match(content, /已核验搜索页2/); assert.ok(!content.includes('搜索分页请求'))
  assert.match(content, /实际返回去重候选148/); assert.match(content, /窗口外候选（逐词合计）148/)
  assert.match(content, /可见列表已结束主词0 \/ 30/); assert.match(content, /请求未确认页1/)
  assert.match(content, /不是整月覆盖率/); assert.match(content, /不从帖子 ID 推测日期/)
  const oldRow = h.all.find(node => node.type === 'tr' && text(node).startsWith('早期缺日期主词') && text(node).includes('未留存日期样例'))
  assert.ok(oldRow); const oldCells = nodes(oldRow).filter(node => node.type === 'td')
  assert.equal(oldCells[0].props.children, '—/未知'); assert.equal(oldCells[1].props.children, '—/未知'); assert.equal(oldCells[3].props.children, '146')
  assert.match(content, /2026-08-01T00:00:00\+00:00/); assert.match(content, /2026-08-02T00:00:00\+00:00/)
  assert.match(content, /帖子 ID：123456789/); assert.match(content, /早于时间窗/)
  assert.equal(posts(h).length, 0)
})

test('saved human transport reviews are GET-only diagnostics without review or replay controls', () => {
  const h = mount({ initial: makeReport({ transport_reviews: [{ campaign_id: 'window-1', job_id: 'window-job-1', index: 15, page: 1, error_class: 'httpx.RemoteProtocolError', reviewed_at: '2026-10-25T07:42:00+00:00', authorization: 'direct_user_requested_continuation', prior_request_outcome: 'unconfirmed_no_response' }] }) })
  assert.match(text(h.tree), /既有人工网络复核记录 · 仅查看/); assert.match(text(h.tree), /httpx.RemoteProtocolError/)
  assert.match(text(h.tree), /2026-10-25T07:42:00\+00:00/); assert.match(text(h.tree), /未确认／未收到响应/)
  h.click('刷新预览与报告（仅 GET）'); assert.equal(posts(h).length, 0)
  assert.ok(!h.all.some(node => node.type === 'button' && /复核|重发/.test(text(node))))
})

test('selected-report GET watcher spans budget/ready gaps and observes external job, count and date updates', async () => {
  const h = mount({ initial: makeReport() }); assert.match(text(h.tree), /本批预算用尽 · 可续页/)
  h.setServerReport(makeReport({ status: 'ready', queried_count: 30, search_pages: 81 })); await h.reportTick()
  assert.match(text(h.tree), /已核验搜索页81/); assert.equal(posts(h).length, 0)
  h.setServerReport(makeReport({ status: 'running', jobs: ['external-job-2'], search_pages: 83, queries: [query('外部采集主词', 'in_progress', { pages_scanned: 83, earliest_seen_at: '2026-08-01T00:00:00+00:00', dated_candidates_recorded: 4 })] }), windowJob('running', 'external-job-2')); await h.reportTick()
  assert.match(text(h.tree), /本批次运行中/); assert.match(text(h.tree), /已核验搜索页83/); assert.match(text(h.tree), /2026-08-01T00:00:00\+00:00/)
  assert.equal(h.jobTimers.length, 1)
  h.setServerReport(makeReport({ status: 'budget_paused', jobs: ['external-job-2'], search_pages: 84 }), windowJob('completed', 'external-job-2')); await h.reportTick()
  assert.match(text(h.tree), /本批预算用尽 · 可续页/); assert.match(text(h.tree), /已核验搜索页84/)
  assert.equal(h.jobTimers.length, 0); assert.equal(posts(h).length, 0)
  assert.ok(h.requests.every(request => request.method === 'GET' && request.path === '/crawler/windows/window-1'))
  h.unmount(); assert.equal(h.timers.size, 0)
})

test('report observation is capped at 720 GETs or three hours and never starts a batch', async () => {
  const h = mount({ initial: makeReport() })
  for (let index = 0; index < 720; index++) await h.reportTick()
  assert.equal(h.requests.length, 720); assert.equal(posts(h).length, 0); assert.equal(h.timers.size, 0)
  assert.match(text(h.tree), /持续 GET 刷新已达上限/)
  const deadline = mount({ initial: makeReport() }); const entry = [...deadline.timers.entries()].find(([, timer]) => timer.delay === 10800000)
  assert.ok(entry); entry[1].fn(); deadline.flush(); assert.equal(deadline.timers.size, 0); assert.equal(deadline.requests.length, 0)
})

test('late report GET cannot overwrite a newer manual refresh and is aborted on close or selection change', async () => {
  const h = mount({ initial: makeReport(), deferReports: true }); await h.reportTick()
  const staleSignal = h.requests[0].signal
  h.setServerReport(makeReport({ status: 'ready', search_pages: 101 })); h.click('刷新预览与报告（仅 GET）')
  h.releaseReport(makeReport({ search_pages: 2 })); await h.settle(); assert.match(text(h.tree), /已核验搜索页101/)
  await h.reportTick(); const closingSignal = h.requests.at(-1).signal; h.unmount(); assert.equal(h.timers.size, 0); assert.equal(closingSignal.aborted, true); assert.equal(staleSignal.aborted, true)
  const selection = mount({ initial: makeReport(), deferReports: true }); await selection.reportTick(); const oldSignal = selection.requests[0].signal
  selection.setServerReport(makeReport({ id: 'window-2', jobs: [], search_pages: 202 })); selection.flush()
  const input = selection.all.find(node => node.type === 'select' && node.props['aria-label'] === '选择已有时间窗'); selection.change(input, 'window-2')
  assert.equal(oldSignal.aborted, true); selection.releaseReport(makeReport({ search_pages: 2 })); await selection.settle()
  assert.match(text(selection.tree), /已核验搜索页202/); assert.equal(posts(selection).length, 0); selection.unmount(); assert.equal(selection.timers.size, 0)
})

test('stop uses only the existing explicit job stop endpoint and never schedules a batch', async () => {
  const h = mount({ initial: makeReport({ status: 'running' }), initialJobStatus: 'running' })
  h.click('停止 / 暂停本批次'); await h.settle()
  assert.deepEqual(posts(h), [{ method: 'POST', path: '/crawler/jobs/window-job-1/stop', body: {} }]); h.unmount(); assert.equal(h.jobTimers.length, 0)
})
