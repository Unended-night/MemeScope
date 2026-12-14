import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const compile = async name => ts.transpileModule(await fs.readFile(new URL(`../src/${name}.tsx`, import.meta.url), 'utf8'), { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
const [code, annual] = await Promise.all(['TiebaAnnual', 'Annual'].map(compile))
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props?.children)]
const text = node => node == null ? '' : typeof node !== 'object' ? String(node) : Array.isArray(node) ? node.map(text).join('') : text(node.props?.children)
const report = () => {
  const items = Array.from({ length: 150 }, (_, i) => ({ meme_id: `m${String(i + 1).padStart(3, '0')}`, name: i < 2 ? '同名' : `词${i + 1}`, matched_records: 2, occurrences: 3 }))
  return { snapshot_id: 'ev1-fixture', filters: { platform: 'tieba', role: 'all', month: 'all' }, window: { start: '2025-10-26', end: '2026-10-25' }, summary: { denominator_records: 10, literal_records: 2, literal_occurrences: 3 }, items,
    months: [{ month: '2025-10', days: 6, summary: { denominator_records: 0 }, items: items.map(item => ({ ...item, matched_records: null, occurrences: null })) }, { month: '2025-11', days: 30, summary: { denominator_records: 10 }, items }] }
}
function mount() {
  const states = [], paths = [], exports = {}, downloads = []
  let cursor = 0, tree, body = report(), loading = false, error = ''
  const jsx = (type, props, key) => typeof type === 'function' ? type(props) : { type, props, key }
  const opened = [], onMeme = id => opened.push(id)
  const modules = {
    react: { useState(initial) { const i = cursor++; if (!(i in states)) states[i] = initial; return [states[i], value => { states[i] = typeof value === 'function' ? value(states[i]) : value }] }, useMemo(fn) { return fn() } },
    'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' }, 'lucide-react': { Download: 'download', RefreshCw: 'refresh' },
    './api': { number: value => value == null ? '—' : String(value), exportJson(name, value) { downloads.push({ name, value }) }, useApi(path) { paths.push(path); return { data: body, loading, error } } },
    './ui': { Chart: 'chart', EmptyState: 'empty', ErrorState: 'error', Loading: 'loading', chartBase: {} }, './Select': { default: 'select' }, './WorkspaceTabs': { default: 'tabs' },
    './annual.css': {}, './CorpusEvidence': { sameEvidenceScope(data, filters) { return data && Object.entries(filters).every(([key, value]) => data.filters[key] === value) } },
  }
  const load = (code, exports) => new Function('require', 'exports', code)(name => { assert.ok(name in modules, name); return modules[name] }, exports)
  modules['./Annual'] = {}; load(annual, modules['./Annual']); load(code, exports)
  const flush = () => { cursor = 0; tree = exports.default({ onMeme }) }
  flush()
  return { exports, paths, downloads, opened, get all() { return nodes(tree) }, get tree() { return tree }, flush,
    reply(value, pending = false, failure = '') { body = value; loading = pending; error = failure; flush() },
    change(label, value) { nodes(tree).find(node => node.props?.['aria-label'] === label).props.onChange({ target: { value } }); flush() },
    view(value) { nodes(tree).find(node => node.type === 'tabs').props.onChange(value); flush() },
    click(label) { nodes(tree).find(node => node.type === 'button' && (node.props['aria-label'] === label || text(node) === label)).props.onClick(); flush() },
  }
}

test('monthly counts distinguish missing samples, measured zero, occurrences and normalization', () => {
  const { monthlyValue } = mount().exports
  const item = { matched_records: 2, occurrences: 5 }
  assert.equal(monthlyValue(item, 10, 'matched_records'), 2)
  assert.equal(monthlyValue(item, 10, 'occurrences'), 5)
  assert.equal(monthlyValue(item, 10, 'per1000'), 200)
  assert.equal(monthlyValue(item, 0, 'matched_records'), null)
  assert.equal(monthlyValue(undefined, 10, 'matched_records'), null)
  assert.equal(monthlyValue({ ...item, matched_records: null }, 10, 'matched_records'), null)
  assert.equal(monthlyValue({ matched_records: 0, occurrences: 0 }, 10, 'per1000'), 0)
})

test('all definitions remain separate and chart selection is capped at six with an empty state', () => {
  const h = mount(), checks = () => h.all.filter(node => node.props?.className === 'annual-choice')
  assert.equal(checks().length, 150)
  assert.equal(checks().filter(node => node.props['aria-pressed']).length, 3)
  for (const i of [3, 4, 5]) { checks()[i].props.onClick(); h.flush() }
  assert.equal(checks().filter(node => node.props['aria-pressed']).length, 6)
  assert.equal(checks()[6].props.disabled, true)
  const chart = h.all.find(node => node.type === 'chart')
  assert.notEqual(chart.props.option.series[0].name, chart.props.option.series[1].name)
  assert.deepEqual(chart.props.option.series[0].data, [null, 2])
  h.click('清空选择'); assert.ok(h.all.some(node => node.type === 'empty'))
})

test('table search preserves denominators; detail links and exports identify the displayed scope and snapshot', () => {
  const h = mount(); h.view('table'); h.change('筛选贴吧年度词条', ' M001 ')
  assert.equal(h.all.filter(node => node.type === 'tr').length, 3)
  const denominator = h.all.filter(node => node.type === 'tr')[1]
  assert.deepEqual(nodes(denominator).filter(node => node.type === 'td').map(text), ['10', '0', '10'])
  assert.ok(!h.all.some(node => node.type === 'chart'))
  h.click('同名'); assert.deepEqual(h.opened, ['m001'])
  h.change('贴吧年度对比指标', 'per1000')
  assert.deepEqual(nodes(h.all.filter(n => n.type === 'tr')[2]).filter(n => n.type === 'td').map(text), ['200', '—', '200'])
  h.click('导出报告')
  const snapshot = h.downloads[0].value
  assert.deepEqual(snapshot.filters, { platform: 'tieba', role: 'all', month: 'all' })
  assert.equal(snapshot.snapshot_id, 'ev1-fixture')
  assert.equal(snapshot.months[1].month, '2025-11')
  assert.equal(snapshot.months[1].summary.denominator_records, 10)
  assert.equal(snapshot.months[1].items.length, 150)
  h.change('贴吧年度记录类型', 'post')
  assert.ok(!h.all.some(node => node.type === 'table' || text(node) === '导出报告'))
  assert.equal(h.paths.at(-1), '/evidence/trends?platform=tieba&role=post')
})

test('wrong platform, role or month responses never appear in the annual workspace', () => {
  for (const filters of [{ platform: 'wb' }, { role: 'floor' }, { month: '2026-01' }]) {
    const h = mount(), body = report(); body.filters = { ...body.filters, ...filters }; h.reply(body)
    assert.ok(!h.all.some(node => node.type === 'chart' || node.type === 'table'))
    assert.ok(h.all.some(node => node.type === 'error' && node.props.retry))
  }
})

test('refresh and error states disable exporting stale data; successful export retains the snapshot', () => {
  const h = mount(), body = report(), exportButton = () => h.all.find(node => node.type === 'button' && text(node) === '导出报告')
  h.reply(body, true); assert.equal(exportButton().props.disabled, true)
  h.reply(body, false, '快照暂不可读'); assert.equal(exportButton().props.disabled, true)
  assert.ok(h.all.some(node => node.props?.role === 'alert' && text(node).includes('快照暂不可读')))
  assert.ok(h.all.some(n => n.type === 'chart'))
  h.reply(body); h.click('导出报告'); assert.equal(h.downloads[0].value, body)
  h.reply(null, true); assert.ok(h.all.some(n => n.type === 'loading'))
  h.reply(null, false, '离线'); assert.ok(h.all.some(n => n.type === 'error' && n.props.retry))
})

test('empty role has no chart, all missing metrics stay unknown in details', () => {
  const h = mount(), data = report()
  h.change('贴吧年度记录类型', 'preview')
  data.filters.role = 'preview'; data.summary.denominator_records = 0
  data.months[1].summary.denominator_records = 0
  h.reply(data)
  assert.ok(h.all.some(n => n.type === 'empty' && n.props.title.includes('暂无样本')))
  assert.ok(!h.all.some(n => n.type === 'chart'))
  h.view('table'); h.change('筛选贴吧年度词条', 'M002')
  assert.deepEqual(h.all.filter(n => n.type === 'td').map(text), ['0', '0', '0', '—', '—', '—'])
})
