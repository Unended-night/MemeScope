import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const source = await fs.readFile(new URL('../src/Annual.tsx', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
const text = node => node == null || typeof node === 'boolean' ? '' : typeof node !== 'object' ? String(node) : Array.isArray(node) ? node.map(text).join('') : text(node.props?.children)
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props?.children)]
/** @param {number} count @param {import('../src/annual-types').AnnualScope} scope @returns {import('../src/annual-types').AnnualReport} */
const makeReport = (count = 2, scope = 'all', available = true) => {
  const currentCampaign = available ? scope === 'campaign' ? count : Math.min(1, count) : 0
  const other = scope === 'campaign' ? 0 : count - currentCampaign
  return {
    start_date: '2025-10-26', end_date: '2026-10-25', time_zone: 'Asia/Shanghai', days: 365, data_mode: 'real', platform: 'wb', catalog_count: 150, unique_names: 139, query_plan_available: true, generated_at: '2026-10-26T00:00:00+08:00',
    cohort: { scope, available, all_sample_posts: scope === 'all' ? count : count + 5, current_campaign_posts: currentCampaign, other_real_posts: scope === 'all' ? other : 5 },
    dates: ['2025-10-26', '2025-11-01'], daily_sample_posts: [null, count || null],
    months: [{ month: '2025-10', start_date: '2025-10-26', end_date: '2025-10-31', days: 6, sample_posts: null, current_campaign_posts: 0, other_real_posts: 0 }, { month: '2025-11', start_date: '2025-11-01', end_date: '2025-11-30', days: 30, sample_posts: count || null, current_campaign_posts: currentCampaign, other_real_posts: other }],
    summary: { sample_posts: count, matched_posts: count, occurrences: count * 2, current_campaign_posts: currentCampaign, other_real_posts: other, days_with_samples: count ? 1 : 0, months_with_samples: count ? 1 : 0, requested_keyword_months: 1, visible_end_keyword_months: 0, keyword_months: 1859, excluded: {} },
    campaign: { campaign_id: available ? 'year' : null, status: 'running', updated_at: null, request_count: 1, task_count: 1859, query_count: 143, window_complete: false },
    items: [1, 2].map(index => ({ id: `m00${index}`, name: '绿茶', aliases: ['绿茶'], provenance: { file: 'catalog.xlsx', sheet: '梗', row: index + 2 }, original_meaning: '茶', current_meaning: `释义${index}`, matched_posts: count || null, occurrences: count ? count * 2 : null, per_1000: count ? 1000 : null,
      monthly: [{ month: '2025-10', sample_posts: 0, matched_posts: null, occurrences: null, per_1000: null }, { month: '2025-11', sample_posts: count, matched_posts: count ? 1 : null, occurrences: count ? 2 : null, per_1000: count ? 1000 / count : null }], daily_posts: [null, count ? 1 : null], daily_occurrences: [null, count ? 2 : null],
      examples: count ? [{ source_id: 'post', text: '真实例帖', text_truncated: false, url: index === 1 ? 'https://weibo.com/detail/post' : 'javascript:alert(1)', published_date_shanghai: '2025-11-01', published_at: null, published_precision: 'day', current_campaign: scope === 'campaign', query: '绿茶' }] : [] })),
    coverage: [{ keyword: '绿茶', meme_ids: ['m001', 'm002'], months: [{ month: '2025-10', status: 'pending', visible_end: false, pages: 0, tasks: 0, requested: false }, { month: '2025-11', status: 'partial', visible_end: false, pages: 1, tasks: 1, requested: true }] }], warning: null, methodology: '样本来自关键词检索',
  }
}

function mount(initialReport = makeReport()) {
  const state = [], effects = [], timers = new Map(), requests = [], downloads = [], renders = []
  let cursor = 0, dirty = false, tree, alive = true, timerId = 0, updates = 0
  const onUpdated = () => { updates++ }
  let response = initialReport, failure = '', deferred = false
  const pending = []
  const hooks = {
    useState(initial) { const i = cursor++; if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial; return [state[i], update => { const next = typeof update === 'function' ? update(state[i]) : update; if (!Object.is(next, state[i])) { state[i] = next; dirty = true } }] },
    useEffect(run, deps) { const i = cursor++, previous = effects[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) effects[i] = { run, deps, pending: true, cleanup: previous?.cleanup } },
    useMemo(fn) { cursor++; return fn() },
  }
  const jsx = (type, props) => typeof type === 'function' ? type(props) : { type, props }
  const exports = {}
  const api = {
    async api(path, options) { requests.push({ path, options }); if (failure) throw new Error(failure); if (deferred) return new Promise((resolve, reject) => pending.push({ resolve, reject })); return response },
    number: value => value == null ? '—' : String(value), exportJson(filename, report) { downloads.push({ filename, report }) }, safeUrl(value) { try { const u = new URL(value); return ['http:', 'https:'].includes(u.protocol) ? u.href : undefined } catch { return undefined } },
  }
  const require = name => name === './Select' ? { default: 'select' } : name === './WorkspaceTabs' ? { default: 'workspace-tabs' } : name === 'react' ? hooks : name === 'react/jsx-runtime' ? { jsx, jsxs: jsx, Fragment: 'fragment' } : name === './api' ? api : name === './ui' ? { Chart: 'chart', EmptyState: 'empty', ErrorState: 'error', Loading: 'loading', ModeBadge: 'badge', SectionTitle: 'title', chartBase: {} } : name === 'lucide-react' ? new Proxy({}, { get: (_, key) => `icon-${String(key)}` }) : name === './AnnualMonthlyEvidence' ? { default: 'monthly-evidence' } : name === './annual.css' ? {} : (() => { throw new Error(`Unexpected dependency ${name}`) })()
  const fakeWindow = { setTimeout(fn, delay) { timers.set(++timerId, { fn, delay }); return timerId }, clearTimeout(id) { timers.delete(id) } }
  new Function('require', 'exports', 'window', code)(require, exports, fakeWindow)
  function flush() {
    if (!alive) return
    let count = 0
    do {
      assert.ok(count++ < 20, 'render settles without automatic collection')
      dirty = false; cursor = 0; tree = exports.default({ revision: 0, onMeme() {}, onUpdated }); renders.push(tree)
      for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() }
    } while (dirty)
  }
  flush()
  const h = {
    exports, requests, timers, downloads, renders, get updates() { return updates }, get tree() { return tree }, get all() { return nodes(tree) },
    setResponse(value) { response = value }, fail(message) { failure = message }, defer(value = true) { deferred = value },
    release(value, index = 0) { assert.ok(pending[index]); pending.splice(index, 1)[0].resolve(value) },
    reject(message, index = 0) { assert.ok(pending[index]); pending.splice(index, 1)[0].reject(new Error(message)) },
    async settle() { await new Promise(resolve => setImmediate(resolve)); flush() },
    async tick() { const entry = [...timers.entries()][0]; assert.ok(entry); timers.delete(entry[0]); const promise = entry[1].fn(); await h.settle(); return promise },
    click(label) { const button = nodes(tree).find(node => node.type === 'button' && text(node) === label); assert.ok(button, label); button.props.onClick(); flush() },
    change(label, value) { const control = nodes(tree).find(node => node.props?.['aria-label'] === label); assert.ok(control, label); control.props.onChange({ target: { value } }); flush() },
    view(value) { nodes(tree).find(node => node.type === 'workspace-tabs').props.onChange(value); flush() },
    toggle(index) { const choice = nodes(tree).filter(node => node.props?.className === 'annual-choice')[index]; assert.ok(choice); if (!choice.props.disabled) choice.props.onClick(); flush() },
    unmount() { alive = false; for (const effect of effects) effect?.cleanup?.() },
  }
  return h
}

const chartOf = h => h.all.find(node => node.type === 'chart')
const selectedScope = h => h.all.find(node => node.props?.['aria-label'] === '年度样本范围').props.value

test('annual report defaults to all, preserves duplicate definitions, and polls GET without collection', async () => {
  const h = mount(); await h.settle()
  assert.deepEqual(h.requests.map(request => request.path), ['/annual?cohort=all'])
  assert.equal(selectedScope(h), 'all')
  const scopeSelect = h.all.find(node => node.props?.['aria-label'] === '年度样本范围')
  assert.deepEqual(nodes(scopeSelect).filter(node => node.type === 'option').map(node => [node.props.value, text(node)]), [['all', '全部年度真实样本'], ['campaign', '仅本任务已观察样本']])
  assert.ok(h.requests.every(request => !request.options.method))
  assert.equal(h.timers.size, 1); assert.equal([...h.timers.values()][0].delay, 15000)
  assert.match(text(h.tree), /原表行3/); assert.match(text(h.tree), /原表行4/)
  assert.match(text(h.tree), /有样本的日期1 \/ 365 天/)
  h.click('导出当前报告')
  assert.equal(h.downloads[0].report.campaign.query_count, 143)
  assert.equal(h.downloads[0].report.campaign.request_count, 1)
  assert.doesNotMatch(text(h.tree), /累计请求/)
  h.setResponse(makeReport(37)); await h.tick(); await h.settle()
  assert.equal(h.requests.length, 2); assert.equal(h.updates, 2); assert.match(text(h.tree), /37/)
  assert.equal(h.timers.size, 1); h.unmount(); assert.equal(h.timers.size, 0)
})

test('poll failures keep the last real snapshot and disclose staleness only within its scope', async () => {
  const h = mount(); await h.settle(); h.fail('离线测试'); await h.tick(); await h.settle()
  assert.match(text(h.tree), /保留上次成功快照：离线测试/)
  assert.equal(h.updates, 1)
  assert.equal(h.all.find(node => node.type === 'button' && text(node) === '导出当前报告').props.disabled, true)
  assert.ok(h.all.some(node => node.props?.role === 'alert'))
  assert.ok(chartOf(h))
  assert.equal(h.timers.size, 1); h.unmount()
})

test('polling waits for previous request and cancels on unmount', async () => {
  const h = mount(); await h.settle(); h.defer()
  const pendingTick = h.tick(); await h.settle()
  assert.equal(h.requests.length, 2); assert.equal(h.timers.size, 0)
  h.unmount(); assert.ok(h.requests.at(-1).options.signal.aborted)
  h.release(makeReport(99)); await pendingTick; await h.settle()
  assert.equal(h.timers.size, 0); assert.doesNotMatch(text(h.tree), /99/)
})

test('scope switching hides the old snapshot even before effects, rejects stale responses, and polls the selected scope', async () => {
  const h = mount(); await h.settle(); h.defer()
  const oldPoll = h.tick(); await h.settle()
  const renderIndex = h.renders.length
  h.change('年度样本范围', 'campaign')
  assert.equal(selectedScope(h), 'campaign')
  assert.equal(h.requests.at(-1).path, '/annual?cohort=campaign')
  assert.ok(h.requests[1].options.signal.aborted)
  for (const render of h.renders.slice(renderIndex)) {
    assert.ok(!nodes(render).some(node => node.type === 'chart'), 'old counts never render under the new scope label')
    assert.doesNotMatch(text(render), /帖子总数/)
  }
  assert.equal(h.timers.size, 0)
  h.release(makeReport(7, 'campaign'), 1); await h.settle()
  assert.match(chartOf(h).props.label, /仅本任务已观察样本/)
  assert.match(text(h.tree), /帖子总数7/)
  assert.equal(h.updates, 2)
  h.release(makeReport(999)); await oldPoll; await h.settle()
  assert.doesNotMatch(text(h.tree), /999/); assert.equal(h.updates, 2)
  assert.equal(h.timers.size, 1); assert.equal([...h.timers.values()][0].delay, 15000)
  const campaignPoll = h.tick(); await h.settle()
  assert.equal(h.requests.at(-1).path, '/annual?cohort=campaign'); assert.equal(h.timers.size, 0)
  h.release(makeReport(8, 'campaign')); await campaignPoll; await h.settle()
  assert.match(text(h.tree), /帖子总数8/)
  h.unmount()
})

test('switch errors never fall back across scopes, but same-scope refresh errors preserve their snapshot', async () => {
  const h = mount(); await h.settle(); h.fail('范围读取失败')
  h.change('年度样本范围', 'campaign'); await h.settle()
  assert.equal(selectedScope(h), 'campaign')
  assert.ok(!chartOf(h)); assert.ok(h.all.some(node => node.type === 'error' && node.props.message === '范围读取失败'))
  assert.doesNotMatch(text(h.tree), /保留上次成功快照|帖子总数/)
  assert.equal(h.timers.size, 0, 'without a successful running status, no blind polling')
  h.fail(''); h.setResponse(makeReport(4, 'campaign')); h.click('刷新样本'); await h.settle()
  assert.ok(chartOf(h)); assert.match(text(h.tree), /帖子总数4/)
  h.fail('本范围暂时离线'); await h.tick(); await h.settle()
  assert.match(text(h.tree), /保留上次成功快照：本范围暂时离线/)
  assert.match(text(h.tree), /帖子总数4/)
  h.change('年度样本范围', 'all'); await h.settle()
  assert.ok(!chartOf(h)); assert.doesNotMatch(text(h.tree), /保留上次成功快照|帖子总数/)
  assert.equal(h.requests.at(-1).path, '/annual?cohort=all')
  h.unmount()
})

test('rapid all-campaign-all switching ignores stale same-scope responses and stale failures', async () => {
  const h = mount(); await h.settle(); h.defer()
  const oldPoll = h.tick(); await h.settle()
  h.change('年度样本范围', 'campaign')
  h.change('年度样本范围', 'all')
  h.release(makeReport(12), 2); await h.settle()
  h.reject('过期任务失败', 1); await h.settle()
  h.release(makeReport(999)); await oldPoll; await h.settle()
  assert.match(text(h.tree), /帖子总数12/)
  assert.doesNotMatch(text(h.tree), /过期任务失败|999/)
  assert.equal(h.updates, 2); assert.equal(h.timers.size, 1)
  h.unmount()
})

test('a response with the wrong cohort is never displayed or exported', async () => {
  const h = mount(); await h.settle()
  h.setResponse(makeReport(444, 'all')); h.change('年度样本范围', 'campaign'); await h.settle()
  assert.ok(!chartOf(h))
  assert.match(h.all.find(node => node.type === 'error').props.message, /报告样本范围与请求不符/)
  assert.doesNotMatch(text(h.tree), /444|导出当前报告/)
  h.unmount()
})

test('rejects non-Weibo and demo snapshots before chart or export', async () => {
  for (const invalid of [{ platform: 'zhihu' }, { data_mode: 'demo' }]) {
    const h = mount({ ...makeReport(), ...invalid }); await h.settle()
    assert.ok(h.all.some(n => n.type === 'error' && n.props.retry))
    assert.ok(!chartOf(h)); assert.doesNotMatch(text(h.tree), /帖子总数|导出当前报告/)
    assert.equal(h.updates, 0); h.unmount()
  }
})

test('normalization is the default while all three metrics and both grains remain available', async () => {
  const h = mount(); await h.settle()
  const metricSelect = h.all.find(node => node.props?.['aria-label'] === '年度对比指标')
  assert.equal(metricSelect.props.value, 'per_1000')
  assert.equal(nodes(metricSelect).filter(node => node.type === 'option').length, 3)
  assert.deepEqual(chartOf(h).props.option.series[0].data, [null, 500])
  h.change('年度对比指标', 'matched_posts'); assert.deepEqual(chartOf(h).props.option.series[0].data, [null, 1])
  h.change('年度对比指标', 'occurrences'); assert.deepEqual(chartOf(h).props.option.series[0].data, [null, 2])
  h.change('年度对比指标', 'per_1000'); h.change('年度时间粒度', 'day')
  assert.deepEqual(chartOf(h).props.option.series[0].data, [null, 500])
  assert.deepEqual(chartOf(h).props.option.xAxis.data, makeReport().dates)
  assert.equal(h.requests.length, 1, 'metric and grain changes do not fetch a different report')
  h.unmount()
})

test('chart retains null gaps, zero requires a positive denominator, and source links remain safe', async () => {
  const h = mount(); await h.settle()
  const report = makeReport()
  report.items[0].monthly[1] = { month: '2025-11', sample_posts: 2, matched_posts: 0, occurrences: 0, per_1000: 0 }
  assert.deepEqual(h.exports.annualValues(report.items[0], report, 'month', 'matched_posts'), [null, 0])
  report.items[0].daily_posts = [0, 0, 0, null, 1]
  report.items[0].daily_occurrences = [0, 0, 0, null, 2]
  report.daily_sample_posts = [null, 0, 10, 10, 2]
  assert.deepEqual(h.exports.annualValues(report.items[0], report, 'day', 'per_1000'), [null, null, 0, null, 500])
  assert.deepEqual(h.exports.annualValues(report.items[0], report, 'day', 'matched_posts'), [null, null, 0, null, 1])
  assert.deepEqual(h.exports.annualValues(report.items[0], report, 'day', 'occurrences'), [null, null, 0, null, 2])
  report.items[0].monthly[0] = { month: '2025-10', sample_posts: 0, matched_posts: 0, occurrences: 0, per_1000: 0 }
  assert.deepEqual(h.exports.annualValues(report.items[0], report, 'month', 'per_1000'), [null, 0])
  const chart = chartOf(h)
  assert.equal(chart.props.option.series.length, 2)
  assert.ok(chart.props.option.series.every(series => !series.connectNulls && !series.smooth))
  assert.notEqual(chart.props.option.series[0].name, chart.props.option.series[1].name)
  assert.equal(chart.props.option.series[0].data[0], null)
  h.view('table')
  assert.equal(h.all.filter(node => node.type === 'a').length, 0, 'the comparison table does not expose raw source URLs')
  assert.doesNotMatch(text(h.tree), /javascript:|真实例帖/)
  h.view('trend')
  const count = h.requests.length; h.click('清空选择'); assert.equal(h.requests.length, count)
  assert.ok(h.all.some(node => node.type === 'empty')); h.unmount()
})

test('monthly denominators in details and exported source composition follow scope', async () => {
  const h = mount(); await h.settle(); h.view('table')
  const denominators = () => nodes(h.all.find(n => n.props?.className === 'annual-denominator')).filter(n => n.type === 'td').map(text)
  assert.deepEqual(denominators(), ['2', '—', '2'])
  h.click('导出当前报告')
  assert.deepEqual(h.downloads[0].report.months.map(m => [m.sample_posts, m.current_campaign_posts, m.other_real_posts]), [[null, 0, 0], [2, 1, 1]])
  const report = makeReport(3, 'campaign')
  report.months[0].sample_posts = 0
  h.setResponse(report); h.change('年度样本范围', 'campaign'); await h.settle()
  assert.deepEqual(denominators(), ['3', '0', '3'])
  h.click('导出当前报告')
  const { cohort, months } = h.downloads[1].report
  assert.deepEqual([cohort.all_sample_posts, cohort.current_campaign_posts, cohort.other_real_posts], [8, 3, 5])
  assert.deepEqual(months.map(m => [m.sample_posts, m.current_campaign_posts, m.other_real_posts]), [[0, 0, 0], [3, 3, 0]])
  h.unmount()
})

test('missing campaign ID produces an explicitly empty campaign view without falling back to all', async () => {
  const h = mount(); await h.settle()
  h.setResponse(makeReport(0, 'campaign', false)); h.change('年度样本范围', 'campaign'); await h.settle()
  assert.match(text(h.tree), /尚未关联采集任务，请选择全部年度样本/)
  assert.match(text(h.tree), /帖子总数0/)
  assert.equal(chartOf(h), undefined)
  assert.ok(h.all.some(n => n.type === 'empty' && n.props.title.includes('暂无样本')))
  assert.ok(!h.all.some(node => node.type === 'a'))
  h.view('table')
  assert.deepEqual(h.all.filter(n => n.type === 'td').map(text), ['0', '—', '—', '—', '—', '—', '—', '—', '—'])
  h.click('导出当前报告'); assert.equal(h.downloads[0].report.campaign.request_count, 1)
  assert.equal(h.requests.at(-1).path, '/annual?cohort=campaign')
  h.unmount()
})

test('filters are editable in both tabs, independent of selection and trend grain', async () => {
  const h = mount(); await h.settle()
  const panel = id => h.all.find(node => node.props?.id === `annual-view-panel-${id}`)
  assert.equal(panel('trend').props.hidden, false); assert.equal(panel('table').props.hidden, true)
  h.change('年度时间粒度', 'day'); h.change('筛选年度释义', '  M002 ')
  assert.equal(chartOf(h).props.option.series.length, 2)
  h.view('table')
  assert.equal(panel('table').props.hidden, false); assert.equal(panel('trend').props.hidden, true)
  assert.equal(chartOf(h), undefined, 'hidden charts do not initialize at zero width')
  assert.equal(h.all.filter(n => n.type === 'tr').length, 3)
  assert.deepEqual(h.all.filter(n => n.type === 'td').map(text), ['2', '—', '2', '1000', '—', '500'])
  assert.ok(!h.all.some(n => n.props?.['aria-label'] === '年度时间粒度'))
  h.change('筛选年度释义', '不存在'); assert.match(text(h.tree), /没有匹配/)
  h.click('清除筛选'); assert.equal(h.all.filter(n => n.type === 'tr').length, 4)
  h.view('trend'); assert.deepEqual(chartOf(h).props.option.xAxis.data, makeReport().dates)
  assert.equal(h.requests.length, 1); h.unmount()
})

test('exports retain complete cohort metadata and use distinct scope filenames', async () => {
  const h = mount(); await h.settle(); h.click('导出当前报告')
  h.setResponse(makeReport(3, 'campaign')); h.change('年度样本范围', 'campaign'); await h.settle(); h.click('导出当前报告')
  assert.deepEqual(h.downloads.map(download => download.filename), ['memescope-weibo-20251026-20261025-all.json', 'memescope-weibo-20251026-20261025-campaign.json'])
  assert.deepEqual(h.downloads.map(download => download.report.cohort.scope), ['all', 'campaign'])
  assert.equal(h.downloads[1].report.cohort.all_sample_posts, 8)
  assert.equal(h.downloads[1].report.summary.sample_posts, 3)
  assert.deepEqual(h.downloads[0].report.coverage, h.downloads[1].report.coverage)
  assert.deepEqual(h.downloads[0].report.campaign, h.downloads[1].report.campaign)
  h.unmount()
})

test('all 150 definitions remain available and comparison selection is capped at six', async () => {
  const h = mount(); await h.settle()
  const report = makeReport()
  report.items = Array.from({ length: 150 }, (_, index) => ({ ...report.items[0], id: `m${String(index + 1).padStart(3, '0')}`, provenance: { ...report.items[0].provenance, row: index + 3 } }))
  h.setResponse(report); await h.tick(); await h.settle()
  const choices = () => h.all.filter(node => node.props?.className === 'annual-choice')
  assert.equal(choices().length, 150)
  h.toggle(3); h.toggle(4); h.toggle(5)
  assert.equal(choices().filter(node => node.props['aria-pressed']).length, 6)
  assert.ok(choices()[6].props.disabled); h.toggle(6)
  assert.equal(chartOf(h).props.option.series.length, 6)
  h.click('导出当前报告')
  const evidence = h.downloads[0].report
  assert.equal(evidence.items.length, 150)
  assert.deepEqual(evidence.months, report.months)
  assert.equal(evidence.cohort.scope, 'all')
  h.click('清空选择'); assert.ok(choices().every(node => !node.props['aria-pressed'] && !node.props.disabled))
  h.toggle(149); assert.match(chartOf(h).props.option.series[0].name, /原表行152/)
  h.unmount()
})

test('export retains counts and monthly end shares, never a missing-day zero', async () => {
  const h = mount(); await h.settle()
  const report = makeReport(12)
  report.summary.sampling_quality = {
    days_without_samples: 360, days_with_1_to_5_posts: 4,
    month_slice_end_sample_posts: 7, month_slice_end_sample_share: 7 / 12,
    month_slice_ends: [
      { month: '2025-10', end_date: '2025-10-31', sample_posts: null, share_of_month: null },
      { month: '2026-10', end_date: '2026-10-25', sample_posts: 7, share_of_month: 7 / 8 },
    ],
    items_with_literal_evidence: 2,
  }
  h.setResponse(report); await h.tick(); await h.settle()
  h.click('导出当前报告')
  const { cohort, methodology, summary } = h.downloads[0].report
  assert.equal(cohort.scope, 'all')
  assert.match(methodology, /样本来自关键词检索/)
  assert.deepEqual(summary.sampling_quality, report.summary.sampling_quality)
  const ends = summary.sampling_quality.month_slice_ends
  assert.equal(ends[0].sample_posts, null)
  assert.equal(ends[0].share_of_month, null)
  assert.equal(ends[1].share_of_month, 0.875)
  h.unmount()
})

test('sampling quality switches and refreshes only with its own scope snapshot', async () => {
  const h = mount(); await h.settle()
  const all = makeReport(12)
  all.summary.sampling_quality = {
    days_without_samples: 359, days_with_1_to_5_posts: 5,
    month_slice_end_sample_posts: 7, month_slice_end_sample_share: 7 / 12,
    month_slice_ends: [{ month: '2026-10', end_date: '2026-10-25', sample_posts: 7, share_of_month: 7 / 12 }],
    items_with_literal_evidence: 2,
  }
  h.setResponse(all); await h.tick(); await h.settle()
  h.click('导出当前报告')
  assert.equal(h.downloads[0].report.summary.sampling_quality.days_without_samples, 359)
  h.defer()
  const renderIndex = h.renders.length
  h.change('年度样本范围', 'campaign')
  for (const render of h.renders.slice(renderIndex)) {
    assert.doesNotMatch(text(render), /帖子总数12|导出当前报告/)
    assert.ok(!nodes(render).some(node => node.type === 'chart'))
  }
  const campaign = makeReport(3, 'campaign')
  campaign.summary.sampling_quality = {
    days_without_samples: 363, days_with_1_to_5_posts: 2,
    month_slice_end_sample_posts: 2, month_slice_end_sample_share: 2 / 3,
    month_slice_ends: [{ month: '2026-10', end_date: '2026-10-25', sample_posts: 2, share_of_month: 2 / 3 }],
    items_with_literal_evidence: 1,
  }
  h.release(campaign); await h.settle(); h.defer(false)
  h.click('导出当前报告')
  assert.equal(h.downloads[1].report.cohort.scope, 'campaign')
  assert.deepEqual(h.downloads[1].report.summary.sampling_quality, campaign.summary.sampling_quality)
  h.fail('采样质量离线'); await h.tick(); await h.settle()
  assert.match(text(h.tree), /帖子总数3/)
  assert.equal(h.all.find(n => n.type === 'button' && text(n) === '导出当前报告').props.disabled, true)
  assert.match(text(h.tree), /保留上次成功快照：采样质量离线/)
  h.fail('')
  const refreshed = structuredClone(campaign)
  refreshed.summary.sampling_quality.days_without_samples = 362
  refreshed.summary.sampling_quality.days_with_1_to_5_posts = 3
  h.setResponse(refreshed); await h.tick(); await h.settle()
  h.click('导出当前报告')
  assert.equal(h.downloads[2].report.summary.sampling_quality.days_without_samples, 362)
  assert.equal(h.downloads[2].report.summary.sampling_quality.days_with_1_to_5_posts, 3)
  h.unmount()
})

test('old snapshots omit optional quality safely and empty scopes keep unknown percentages', async () => {
  const h = mount(); await h.settle()
  assert.ok(chartOf(h)); h.click('导出当前报告')
  assert.equal(h.downloads[0].report.summary.sampling_quality, undefined)
  const report = makeReport(0, 'campaign', false)
  report.summary.sampling_quality = {
    days_without_samples: 365, days_with_1_to_5_posts: 0,
    month_slice_end_sample_posts: 0, month_slice_end_sample_share: null,
    month_slice_ends: [{ month: '2026-10', end_date: '2026-10-25', sample_posts: null, share_of_month: null }],
    items_with_literal_evidence: 0,
  }
  h.setResponse(report); h.change('年度样本范围', 'campaign'); await h.settle()
  h.click('导出当前报告')
  const quality = h.downloads[1].report.summary.sampling_quality
  assert.equal(quality.days_without_samples, 365)
  assert.equal(quality.days_with_1_to_5_posts, 0)
  assert.equal(quality.month_slice_end_sample_share, null)
  assert.equal(quality.month_slice_ends[0].share_of_month, null)
  assert.doesNotMatch(text(h.tree), /NaN|Infinity|0\.00%/)
  assert.equal(chartOf(h), undefined)
  assert.deepEqual(h.exports.annualValues(report.items[0], report, 'month', 'per_1000'), [null, null])
  h.unmount()
})

for (const status of ['paused', 'completed', 'not_started', 'ready', 'interrupted', 'needs_verification']) test(`${status} annual report never schedules polling; explicit refresh still works`, async () => {
  const report = makeReport(); report.campaign.status = status; report.data_revision = 'stable-source'
  const h = mount(report); await h.settle()
  assert.equal(h.requests.length, 1); assert.equal(h.timers.size, 0)
  assert.equal(h.all.find(node => node.type === 'button' && text(node) === '刷新样本').props.disabled, false)
  h.click('刷新样本'); await h.settle()
  assert.equal(h.requests.length, 2); assert.equal(h.timers.size, 0); assert.ok(chartOf(h))
  h.unmount()
})

test('running polling updates catalog only for stable source changes, not generation time or task progress', async () => {
  const report = makeReport(); report.data_revision = 'source-1'
  const h = mount(report); await h.settle(); assert.equal(h.updates, 1)
  h.setResponse({ ...report, generated_at: '2026-11-14T20:00:00+08:00', campaign: { ...report.campaign, request_count: 99 } })
  await h.tick(); assert.equal(h.updates, 1); assert.equal(h.requests.length, 2)
  h.setResponse({ ...report, data_revision: null }); await h.tick(); assert.equal(h.updates, 1)
  h.setResponse({ ...report, data_revision: 'source-2' }); await h.tick(); assert.equal(h.updates, 2)
  h.setResponse({ ...report, data_revision: 'source-2', campaign: { ...report.campaign, status: 'paused' } })
  await h.tick(); assert.equal(h.updates, 2); assert.equal(h.timers.size, 0)
  h.unmount()
})

test('annual panel stays in the existing catalog and never uses demo mode', async () => {
  const catalog = await fs.readFile(new URL('../src/Catalog.tsx', import.meta.url), 'utf8')
  const app = await fs.readFile(new URL('../src/App.tsx', import.meta.url), 'utf8')
  assert.match(catalog, /mode === 'real' && <AnnualPanel/)
  assert.deepEqual(
    [...app.matchAll(/\{ id: '([^']+)', label:/g)].map(([, id]) => id),
    ['catalog', 'atlas', 'analysis'],
  )
  assert.doesNotMatch(source, /post\(|\/crawler\/.*(?:start|resume)/)
})
