import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const source = await fs.readFile(new URL('../src/AnnualMonthlyEvidence.tsx', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
const text = n => n == null || typeof n === 'boolean' ? '' : typeof n !== 'object' ? String(n) : Array.isArray(n) ? n.map(text).join('') : text(n.props?.children)
const nodes = n => n == null || typeof n !== 'object' ? [] : Array.isArray(n) ? n.flatMap(nodes) : [n, ...nodes(n.props?.children)]
const items = Array.from({ length: 150 }, (_, i) => ({ id: `m${String(i + 1).padStart(3, '0')}`, name: '绿茶', provenance: { row: i + 3 } }))
const months = [{ month: '2025-10', start_date: '2025-10-26', end_date: '2025-10-31' }, { month: '2026-01', start_date: '2026-01-01', end_date: '2026-01-31' }]
function result(overrides = {}) {
  return { generated_at: '2026-10-26T05:00:00+08:00', time_zone: 'Asia/Shanghai', data_mode: 'real', platform: 'wb',
    cohort: { scope: 'all', available: true, all_sample_posts: 50, current_campaign_posts: 40, other_real_posts: 10 },
    meme_id: 'm001', name: '绿茶', source_row: 3, month: '2025-10', start_date: '2025-10-26', end_date: '2025-10-31',
    sample_posts: 10, matched_posts: 1, occurrences: 2, per_1000: 100, current_campaign_posts: 8, other_real_posts: 2, limit: 10,
    examples: [{ source_id: 'source-1', text: '可核查正文', url: 'https://weibo.com/detail/1', published_date_shanghai: '2025-10-27', published_at: null, published_precision: 'day', query: '另一实际检索词', current_campaign: true, text_truncated: false, body_truncated: null }],
    warning: null, methodology: '独立快照统计口径', ...overrides }
}
function mount() {
  const state = [], effects = [], requests = [], pending = [], renders = []
  let cursor = 0, dirty = false, alive = true, tree, props = { items, months, scope: 'all' }
  const hooks = {
    useState(initial) { const i = cursor++; if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial; return [state[i], change => { const next = typeof change === 'function' ? change(state[i]) : change; if (!Object.is(next, state[i])) { state[i] = next; dirty = true } }] },
    useRef(initial) { const i = cursor++; if (!(i in state)) state[i] = { current: initial }; return state[i] },
    useEffect(run, deps) { const i = cursor++, old = effects[i]; if (!old || deps.some((v, j) => !Object.is(v, old.deps[j]))) effects[i] = { run, deps, pending: true, cleanup: old?.cleanup } },
  }
  const jsx = (type, props) => ({ type, props })
  const require = name => name === './Select' ? { default: 'select' } : name === './WorkspaceTabs' ? { default: 'workspace-tabs' } : name === 'react' ? hooks : name === 'react/jsx-runtime' ? { jsx, jsxs: jsx, Fragment: 'fragment' } : name === './api' ? {
    api(path, options) { requests.push({ path, options }); return new Promise((resolve, reject) => pending.push({ resolve, reject })) },
    number: n => n == null ? '—' : String(n), safeUrl(value) { try { const u = new URL(value); return ['http:', 'https:'].includes(u.protocol) ? u.href : undefined } catch { return undefined } },
  } : name === 'lucide-react' ? { ArrowUpRight: 'arrow' } : name === './annual-evidence.css' ? {} : (() => { throw new Error(name) })()
  const exports = {}; new Function('require', 'exports', code)(require, exports)
  function flush() { if (!alive) return; let count = 0; do { assert.ok(count++ < 20); dirty = false; cursor = 0; tree = exports.default(props); renders.push(tree); for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() } } while (dirty) }
  flush()
  return { requests, renders, exports, get tree() { return tree }, get all() { return nodes(tree) },
    change(label, value) { const control = nodes(tree).find(n => n.props?.['aria-label'] === label); assert.ok(control); control.props.onChange({ target: { value } }); flush() },
    click() { const button = nodes(tree).find(n => n.type === 'button'); assert.equal(text(button), '读取该月例帖'); if (!button.props.disabled) button.props.onClick(); flush() },
    rerender(update) { props = { ...props, ...update }; flush() },
    async resolve(value, index = 0) { pending.splice(index, 1)[0].resolve(value); await new Promise(r => setImmediate(r)); flush() },
    async reject(message, index = 0) { pending.splice(index, 1)[0].reject(new Error(message)); await new Promise(r => setImmediate(r)); flush() },
    unmount() { alive = false; for (const effect of effects) effect?.cleanup?.() },
  }
}

test('all 150 distinct source rows and report months are selectable; only clicking issues GET', async () => {
  const h = mount()
  assert.equal(h.requests.length, 0)
  assert.ok(h.all.some(n => n.type === 'section' && n.props['aria-label'] === '按月查找原句'))
  const select = h.all.find(n => n.props?.['aria-label'] === '月度核查释义')
  const options = nodes(select).filter(n => n.type === 'option')
  assert.equal(options.length, 150); assert.notEqual(text(options[0]), text(options[1])); assert.match(text(options[149]), /原表行152.*m150/)
  h.change('月度核查释义', 'm150'); h.change('月度核查月份', '2026-01')
  assert.equal(h.requests.length, 0); h.click()
  const query = new URL(h.requests[0].path, 'http://localhost')
  assert.equal(query.pathname, '/annual/examples'); assert.deepEqual(Object.fromEntries(query.searchParams), { meme_id: 'm150', month: '2026-01', cohort: 'all' })
  assert.equal(h.requests[0].options.method, undefined); assert.ok(h.requests[0].options.signal)
  h.click(); assert.equal(h.requests.length, 1, 'busy button prevents duplicate clicks')
  h.unmount(); assert.equal(h.requests[0].options.signal.aborted, true)
})

test('independent snapshot survives parent report object refresh without requests or abort', async () => {
  const h = mount(); h.click(); await h.resolve(result())
  h.rerender({ items: structuredClone(items), months: structuredClone(months) })
  assert.equal(h.requests.length, 1); assert.equal(h.requests[0].options.signal.aborted, false)
  assert.match(text(h.tree), /可核查正文/); assert.match(text(h.tree), /已读取.*上海/)
  assert.match(text(h.tree), /展示 1 \/ 最多10条，按发表日期从近到远排列/)
  assert.match(text(h.tree), /该次读取的全年度来源构成.*年度合计/)
  h.unmount()
})

for (const selection of ['meme', 'month', 'scope']) test(`${selection} changes clear even before effects, abort, and never auto-read`, async () => {
  const h = mount(); h.click(); await h.resolve(result()); h.click()
  const before = h.renders.length
  if (selection === 'meme') h.change('月度核查释义', 'm002')
  if (selection === 'month') h.change('月度核查月份', '2026-01')
  if (selection === 'scope') h.rerender({ scope: 'campaign' })
  assert.equal(h.requests.length, 2); assert.equal(h.requests[1].options.signal.aborted, true)
  for (const render of h.renders.slice(before)) assert.doesNotMatch(text(render), /可核查正文/)
  await h.resolve(result({ examples: [{ ...result().examples[0], text: 'STALE_BODY' }] }))
  assert.doesNotMatch(text(h.tree), /STALE_BODY|可核查正文/); assert.match(text(h.tree), /尚未读取/)
  h.unmount()
})

test('rapid same-selection return rejects obsolete success and error', async () => {
  const h = mount(); h.click()
  h.change('月度核查释义', 'm002'); h.click()
  h.change('月度核查释义', 'm001'); assert.equal(h.requests.length, 2); h.click()
  await h.resolve(result(), 2); await h.reject('过期错误', 1)
  await h.resolve(result({ examples: [{ ...result().examples[0], text: 'STALE_BODY' }] }))
  assert.match(text(h.tree), /可核查正文/); assert.doesNotMatch(text(h.tree), /STALE_BODY|过期错误/)
  h.unmount()
})

for (const wrong of [ { meme_id: 'm002' }, { month: '2026-01' }, { cohort: { ...result().cohort, scope: 'campaign' } }, { source_row: 4 }, { name: '错误释义' }, { start_date: '2025-10-01' }, { end_date: '2025-11-01' }, { data_mode: 'demo' }, { platform: 'xhs' }, { time_zone: 'UTC' }, { limit: 3 }, { examples: Array.from({ length: 11 }, () => result().examples[0]) } ]) {
  test(`rejects incompatible response ${JSON.stringify(wrong).slice(0, 80)}`, async () => {
    const h = mount(); h.click(); await h.resolve(result(wrong))
    assert.match(text(h.tree), /读取失败/); assert.doesNotMatch(text(h.tree), /可核查正文/)
    h.unmount()
  })
}

test('same selection error preserves labeled old evidence, never across another selection', async () => {
  const h = mount(); h.click(); await h.resolve(result()); h.click(); await h.reject('暂时离线')
  assert.match(text(h.tree), /正在显示上次成功读取的结果/); assert.match(text(h.tree), /可核查正文/)
  h.change('月度核查月份', '2026-01'); h.click(); await h.reject('新月份失败')
  assert.doesNotMatch(text(h.tree), /可核查正文|正在显示上次成功/); assert.match(text(h.tree), /新月份失败/)
  h.unmount()
})

test('unknown metrics for empty months stay distinct from measured zero hits', async () => {
  const h = mount(); h.click(); await h.resolve(result({ sample_posts: 0, matched_posts: null, occurrences: null, per_1000: null, current_campaign_posts: 0, other_real_posts: 0, examples: [] }))
  assert.match(text(h.tree), /样本分母 N0.*含词帖子数—.*字面出现次数—.*每千样本帖含词帖数—/)
  assert.match(text(h.tree), /该月所选范围暂无样本/)
  h.click(); await h.resolve(result({ matched_posts: 0, occurrences: 0, per_1000: 0, examples: [] }))
  assert.match(text(h.tree), /样本分母 N10.*含词帖子数0.*字面出现次数0.*每千样本帖含词帖数0/)
  assert.match(text(h.tree), /该月样本中未匹配到此词形/)
  h.unmount()
})

test('10 safe examples preserve source order, query and two separate truncation flags', async () => {
  const h = mount(); h.click()
  const examples = Array.from({ length: 10 }, (_, i) => ({ ...result().examples[0], source_id: String(100 - i), text: `BODY_${i}`, body_truncated: [true, false, null][i % 3], text_truncated: i === 0, url: i === 1 ? 'javascript:alert(1)' : result().examples[0].url }))
  await h.resolve(result({ examples, source_row: null, warning: '服务端警示' }))
  assert.equal(h.all.filter(n => n.type === 'article').length, 10)
  assert.deepEqual(h.all.filter(n => n.type === 'article').map(n => text(n).match(/BODY_\d+/)[0]), examples.map(e => e.text))
  assert.match(text(h.tree), /显示|展示 10 \/ 最多10条/); assert.match(text(h.tree), /另一实际检索词/)
  assert.match(text(h.tree), /采集正文状态：已截断/); assert.match(text(h.tree), /采集正文状态：未检测到截断/); assert.match(text(h.tree), /采集正文状态：未记录/)
  assert.match(text(h.tree), /界面节选，最多700字符/); assert.match(text(h.tree), /未作展示节选/); assert.match(text(h.tree), /原表行未知/)
  assert.match(text(h.tree), /服务端警示/)
  const links = h.all.filter(n => n.type === 'a'); assert.equal(links.length, 9)
  assert.ok(links.every(n => n.props.target === '_blank' && n.props.rel === 'noopener noreferrer' && n.props.href.startsWith('https:')))
  const list = h.all.find(n => n.props?.['aria-label'] === '该月真实例帖列表'); assert.equal(list.props.tabIndex, 0)
  h.unmount()
})

test('unmount aborts pending request and ignores completion; unavailable scope stays explicit', async () => {
  const h = mount(); h.rerender({ scope: 'campaign' }); h.click()
  assert.equal(new URL(h.requests[0].path, 'http://localhost').searchParams.get('cohort'), 'campaign')
  await h.resolve(result({ cohort: { ...result().cohort, scope: 'campaign', available: false }, sample_posts: 0, matched_posts: null, occurrences: null, per_1000: null, examples: [] }))
  assert.match(text(h.tree), /尚未关联采集任务/)
  h.click(); const count = h.renders.length; h.unmount(); assert.ok(h.requests[1].options.signal.aborted)
  await h.resolve(result()); assert.equal(h.renders.length, count)
})

test('CSS bounds the evidence list and keeps small screens keyboard-accessible', async () => {
  const css = await fs.readFile(new URL('../src/annual-evidence.css', import.meta.url), 'utf8')
  assert.match(css, /annual-evidence-list\{[^}]*max-height:[^}]*overflow:auto/)
  assert.match(css, /focus-visible/); assert.match(css, /@media\(max-width:600px\)/)
  // Parent annual.css is loaded later: a single-class rule loses the cascade.
  const mobile = css.slice(css.indexOf('@media(max-width:600px)'))
  assert.match(mobile, /\.annual-controls\.annual-evidence-controls\{[^}]*align-items:stretch/)
  assert.match(mobile, /\.annual-controls\.annual-evidence-controls label\{[^}]*width:100%;[^}]*flex:0 0 auto;[^}]*min-width:0/)
  assert.doesNotMatch(source, /setInterval|setTimeout|exportJson|\/crawler|post\(/)
})
