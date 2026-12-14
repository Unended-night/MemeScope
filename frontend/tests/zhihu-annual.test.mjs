import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const compile = async name => ts.transpileModule(await fs.readFile(new URL(`../src/${name}.tsx`, import.meta.url), 'utf8'), { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
const [annual, zhihu] = await Promise.all(['Annual', 'ZhihuAnnual'].map(compile))
const nodes = n => n == null || typeof n !== 'object' ? [] : Array.isArray(n) ? n.flatMap(nodes) : [n, ...nodes(n.props.children)]
const text = n => n == null || typeof n === 'boolean' ? '' : typeof n !== 'object' ? String(n) : Array.isArray(n) ? n.map(text).join('') : text(n.props.children)
function report() {
  const months = [{ month: '2025-10', days: 6, sample_posts: 0 }, { month: '2025-11', days: 30, sample_posts: 10 }, { month: '2025-12', days: 31, sample_posts: 5 }]
  return {
    data_mode: 'real', platform: 'zhihu', start_date: '2025-10-26', end_date: '2025-12-31', months,
    summary: { sample_posts: 15, days_with_samples: 8, matched_records: 3, occurrences: 4, catalog_count: 7 },
    items: Array.from({ length: 7 }, (_, i) => ({
      name: '同名', meme_id: `z0${i}`, matched_records: 3, occurrences: 4, per_1000: 200,
      monthly: months.map((month, j) => ({ ...month, matched_records: j === 1 ? 3 : 0, occurrences: j === 1 ? 4 : 0, per_1000: j === 1 ? 300 : 0 })).reverse(),
    })),
  }
}
function mount(data = report(), withDrawer = true) {
  const states = [], reads = [], downloads = [], opened = []
  let snapshot = { data, loading: !data, error: '' }, cursor, tree
  const jsx = (type, props) => typeof type === 'function' ? type(props) : { type, props }
  const modules = {
    react: { useState(initial) { const i = cursor++; if (!(i in states)) states[i] = initial; return [states[i], value => { states[i] = typeof value === 'function' ? value(states[i]) : value }] }, useMemo(fn) { return fn() } },
    'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' }, 'lucide-react': { Download: 'download', RefreshCw: 'refresh' },
    './api': { number: value => value == null ? '—' : String(value), exportJson(name, value) { downloads.push({ name, value }) }, useApi(path, retry) { reads.push([path, retry]); return snapshot } },
    './ui': { Chart: 'chart', EmptyState: 'empty', ErrorState: 'error', Loading: 'loading', chartBase: {} }, './Select': { default: 'select' }, './WorkspaceTabs': { default: 'tabs' }, './annual.css': {},
  }
  const load = code => { const exports = {}; new Function('require', 'exports', code)(name => { assert.ok(name in modules, name); return modules[name] }, exports); return exports }
  modules['./Annual'] = load(annual)
  const panel = load(zhihu).default
  const flush = () => { cursor = 0; tree = panel(withDrawer ? { onMeme: id => opened.push(id) } : undefined) }
  const find = type => nodes(tree).find(n => n.type === type)
  const button = label => nodes(tree).find(n => n.type === 'button' && text(n) === label)
  flush()
  return { reads, opened, downloads, find, button, flush,
    get choices() { return nodes(tree).filter(n => n.props.className === 'annual-choice') },
    get tableValues() { return nodes(tree).filter(n => n.type === 'td').map(text) },
    get series() { return find('chart').props.option.series }, get text() { return text(tree) },
    reply(data, loading = false, error = '') { snapshot = { data, loading, error }; flush() },
    change(label, value) { nodes(tree).find(n => n.props['aria-label'] === label).props.onChange({ target: { value } }); flush() },
    view(value) { find('tabs').props.onChange(value); flush() },
    click(label) { const b = button(label); assert.ok(b && !b.props.disabled, label); b.props.onClick(); flush() },
  }
}

test('Zhihu aligns observations by month, distinguishes gaps from zero and applies the same metric to table and chart', () => {
  const h = mount()
  assert.deepEqual(h.reads[0], ['/annual/zhihu', 0]); assert.match(h.text, /8 \/ 67 天/)
  assert.deepEqual(h.series[0].data, [null, 3, 0]); assert.equal(h.series[0].connectNulls, false)
  assert.notEqual(h.series[0].name, h.series[1].name)
  h.change('知乎年度对比指标', 'occurrences'); assert.deepEqual(h.series[0].data, [null, 4, 0])
  h.change('知乎年度对比指标', 'per_1000'); assert.deepEqual(h.series[0].data, [null, 300, 0])
  h.change('筛选知乎年度词条', ' Z01 '); h.view('table')
  assert.ok(!h.find('chart')); assert.deepEqual(h.tableValues, ['15', '0', '10', '5', '200', '—', '300', '0'])
  h.click('同名'); assert.deepEqual(h.opened, ['z01'])
  h.change('筛选知乎年度词条', '未知'); assert.match(h.text, /没有匹配/)
  h.click('清除筛选'); assert.equal(h.tableValues.length, 32)
  h.view('trend'); assert.equal(h.series.length, 3)
})

test('selection caps at six actual IDs, clear survives refresh and does not clear search', () => {
  const h = mount()
  for (const i of [3, 4, 5]) { h.choices[i].props.onClick(); h.flush() }
  assert.equal(h.series.length, 6); assert.equal(h.choices[6].props.disabled, true)
  h.change('筛选知乎年度词条', 'z06'); h.click('清空选择'); h.reply(report())
  assert.equal(h.choices.length, 1); assert.ok(!h.choices[0].props.disabled)
  assert.ok(!h.find('chart')); assert.equal(h.find('empty').props.title, '选择要对比的词条')
  h.choices[0].props.onClick(); h.flush(); assert.match(h.series[0].name, /z06/)
})

test('no samples never become measured zeros, optional detail callback stays backward compatible', () => {
  const data = report(); data.summary.sample_posts = 0; data.months.forEach(m => { m.sample_posts = 0 })
  const h = mount(data, false)
  assert.match(h.find('empty').props.title, /暂无样本/); assert.ok(!h.find('chart'))
  h.view('table'); h.change('筛选知乎年度词条', 'z01')
  assert.deepEqual(h.tableValues, ['0', '0', '0', '0', '—', '—', '—', '—'])
  assert.ok(!h.button('同名')); assert.match(h.text, /同名z01/)
})

test('read failure retries, rejects wrong scope, keeps same-scope snapshots labeled and disables stale exports', () => {
  const h = mount(null), data = report(); assert.ok(h.find('loading'))
  h.reply(null, false, '断线'); h.find('error').props.retry(); h.flush()
  assert.deepEqual(h.reads.at(-1), ['/annual/zhihu', 1])
  for (const invalid of [{ platform: 'wb' }, { data_mode: 'demo' }]) {
    h.reply({ ...data, ...invalid }); assert.ok(h.find('error')); assert.ok(!h.find('chart') && !h.button('导出报告'))
  }
  h.reply(data, true); assert.ok(h.button('导出报告').props.disabled && h.button('刷新数据').props.disabled)
  h.reply(data, false, '断线'); assert.ok(h.button('导出报告').props.disabled); assert.match(h.text, /保留上次成功快照：断线/)
  h.reply(data); h.click('导出报告'); assert.equal(h.downloads[0].value, data)
})
