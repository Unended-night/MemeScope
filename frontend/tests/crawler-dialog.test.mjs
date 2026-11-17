import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

// Exercise component handlers and effects without a browser or any real API requests.
const source = await fs.readFile(new URL('../src/Dialogs.tsx', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
const sampleJob = (status, purpose = 'crawl') => ({ id: 'job-123456789', platform: 'wb', keywords: purpose === 'login' ? '' : '测试词', purpose, status, message: '实际服务端消息', log: [] })
const plan = { platform: 'wb', source_count: 30, unique_keywords: 3, limits: { max_posts: 3, max_comments: 3, request_interval_seconds: 15, min_job_gap_seconds: 60 }, warning: '真实计划警告', items: [
  { keyword: '待采集词', meme_ids: ['one'], source_rows: [2, 5], status: 'pending', reason: '无真实语料' },
  { keyword: '核查词', meme_ids: ['two'], source_rows: [9], status: 'review', reason: '词义需人工核查' },
  { keyword: '已覆盖词', meme_ids: ['three'], source_rows: [12], status: 'covered', reason: '已有真实帖子' },
] }
const text = node => node == null || typeof node === 'boolean' ? '' : typeof node !== 'object' ? String(node) : Array.isArray(node) ? node.map(text).join('') : text(node.props?.children)
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props?.children)]

function mount({ jobs = [], nextStatus = 'waiting_login', planError = '' } = {}) {
  const states = []; const refs = []; const effects = []; const timers = new Map(); const requests = []; const apiPaths = []
  let cursor = 0; let dirty = false; let tree; let timerId = 0
  const hooks = {
    useState(initial) { const index = cursor++; if (!(index in states)) states[index] = initial; return [states[index], value => { const next = typeof value === 'function' ? value(states[index]) : value; if (!Object.is(next, states[index])) { states[index] = next; dirty = true } }] },
    useRef(initial) { const index = cursor++; return refs[index] ||= { current: initial } },
    useEffect(run, deps) { const index = cursor++; const previous = effects[index]; if (!previous || deps.some((value, i) => !Object.is(value, previous.deps[i]))) effects[index] = { run, deps, cleanup: previous?.cleanup, pending: true } },
  }
  const jsx = (type, props) => ({ type, props })
  const api = {
    useApi(path) { apiPaths.push(path); if (path?.startsWith('/crawler/plan')) return { data: planError ? null : plan, error: planError, loading: false }; return { data: path === '/crawler/status' ? { installed: true, ready: true, jobs } : { real_posts: 0, real_comments: 0, catalog_count: 30 }, error: '', loading: false } },
    number: value => value == null ? '—' : String(value),
    async post(path, body) { requests.push({ method: 'POST', path, body }); return { job: sampleJob(nextStatus, path === '/crawler/login' ? 'login' : 'crawl') } },
    async api(path) { requests.push({ method: 'GET', path }); return sampleJob(nextStatus) },
  }
  const exports = {}
  const require = name => name === './Select' ? { default: 'select' } : name === './WorkspaceTabs' ? { default: 'workspace-tabs' } : name === 'react' ? hooks : name === 'react/jsx-runtime' ? { jsx, jsxs: jsx, Fragment: 'fragment' } : name === 'lucide-react' ? new Proxy({}, { get: (_, key) => `icon-${String(key)}` }) : name === './api' ? api : name === './ui' ? { Modal: 'modal', Loading: 'loading', ErrorState: 'error-state', Success: 'success', PLATFORMS: { wb: '微博', bili: 'B站', xhs: '小红书' } } : (() => { throw new Error(`Unexpected import ${name}`) })()
  const fakeWindow = { setTimeout(fn) { timers.set(++timerId, fn); return timerId }, clearTimeout(id) { timers.delete(id) } }
  new Function('require', 'exports', 'window', code)(require, exports, fakeWindow)
  function flush() {
    let count = 0
    do {
      assert.ok(count++ < 20, 'effects must settle without automatic job creation')
      dirty = false; cursor = 0; tree = exports.DataDialog({ onClose() {}, onChanged() {} })
      for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() }
    } while (dirty)
  }
  flush()
  const h = { requests, apiPaths, timers, flush, get tree() { return tree }, get all() { return nodes(tree) }, button(label) { const found = nodes(tree).find(node => node.type === 'button' && text(node) === label); assert.ok(found, `missing button ${label}`); return found }, change(input, value) { input.props.onChange({ target: { value, checked: value } }); flush() }, click(label) { h.button(label).props.onClick(); flush() }, async settle() { await new Promise(resolve => setImmediate(resolve)); flush() } }
  return h
}
const keywordInput = h => h.all.find(node => node.type === 'input' && node.props.placeholder?.startsWith('填写一个'))
const countInput = h => h.all.find(node => node.type === 'input' && node.props.type === 'number')
const checkbox = h => h.all.find(node => node.type === 'input' && node.props.type === 'checkbox')

test('plan GET is gated to the wb crawler tab and never creates jobs', () => {
  const h = mount(); assert.ok(h.apiPaths.every(path => !path?.startsWith('/crawler/plan')))
  h.click('真实数据采集'); assert.ok(h.apiPaths.includes('/crawler/plan?limit=30&platform=wb'))
  assert.match(text(h.tree), /来源行 2、5 · 待采集/); assert.match(text(h.tree), /词义需人工核查/)
  assert.equal(h.all.filter(node => node.type === 'button' && text(node) === '填入关键词').length, 2)
  const fills = h.all.filter(node => node.type === 'button' && text(node) === '填入关键词')
  fills[1].props.onClick(); h.flush(); assert.equal(keywordInput(h).props.value, '核查词')
  assert.equal(h.requests.length, 0)
  h.click('小红书（本轮不可采集）'); const before = h.apiPaths.length; h.flush()
  assert.ok(h.apiPaths.slice(before).every(path => !path?.startsWith('/crawler/plan')))
  assert.equal(h.button('开始真实采集').props.disabled, true)
  h.click('内容导入'); assert.equal(h.requests.length, 0)
})

test('consent and single-keyword guards prevent requests; tiny wb start sends explicit consent', async () => {
  const h = mount(); h.click('真实数据采集')
  assert.equal(countInput(h).props.value, 1); assert.equal(countInput(h).props.max, 3)
  h.change(keywordInput(h), '测试词'); assert.equal(h.button('开始真实采集').props.disabled, true)
  h.click('开始真实采集'); assert.equal(h.requests.length, 0)
  h.change(checkbox(h), true); assert.equal(h.requests.length, 0)
  for (const keyword of ['词一,词二', '词一，词二', '词一\n词二']) { h.change(keywordInput(h), keyword); assert.equal(h.button('开始真实采集').props.disabled, true); h.click('开始真实采集'); assert.equal(h.requests.length, 0) }
  h.change(keywordInput(h), ' 测试词 '); h.click('开始真实采集'); await h.settle()
  assert.deepEqual(h.requests, [{ method: 'POST', path: '/crawler/start', body: { platform: 'wb', keywords: '测试词', max_notes: 1, risk_acknowledged: true } }])
})

test('wb count is capped at 3; other platforms retain 1..30 but cannot start', async () => {
  const h = mount(); h.click('真实数据采集'); h.change(countInput(h), 99); assert.equal(countInput(h).props.value, 3)
  h.change(countInput(h), 2.9); assert.equal(countInput(h).props.value, 2)
  h.click('B站（本轮不可采集）'); assert.equal(countInput(h).props.max, 30); h.change(countInput(h), 99); assert.equal(countInput(h).props.value, 30)
  h.change(keywordInput(h), '测试词'); h.change(checkbox(h), true); h.click('开始真实采集'); await h.settle(); assert.equal(h.requests.length, 0)
  h.click('微博'); assert.equal(countInput(h).props.value, 3); assert.equal(checkbox(h).props.checked, false)
  h.change(checkbox(h), true); h.click('开始真实采集'); await h.settle(); assert.equal(h.requests[0].body.max_notes, 3)
})

test('login is a distinct manual login-only POST and does not require crawler consent', async () => {
  const h = mount({ nextStatus: 'login_ready' }); h.click('真实数据采集'); assert.equal(checkbox(h).props.checked, false)
  h.click('登录微博'); await h.settle()
  assert.deepEqual(h.requests, [{ method: 'POST', path: '/crawler/login', body: { platform: 'wb' } }])
  assert.match(text(h.tree), /微博登录已就绪/); assert.match(text(h.tree), /未执行搜索或采集/); assert.equal(h.timers.size, 0)
})

test('interrupted, login_ready and risk_stopped are terminal; waiting_login keeps polling and stop', () => {
  for (const status of ['interrupted', 'login_ready', 'risk_stopped']) {
    const job = sampleJob(status, status === 'login_ready' ? 'login' : 'crawl'); const h = mount({ jobs: [job] }); h.click('真实数据采集')
    const selection = h.all.find(node => node.type === 'select' && node.props.value === '')
    h.change(selection, job.id); assert.equal(h.timers.size, 0); assert.match(text(h.tree), /任务已结束，自动刷新已停止/)
    assert.ok(!h.all.some(node => node.type === 'button' && text(node) === '停止 / 暂停任务'))
    if (status === 'risk_stopped') assert.match(text(h.tree), /不会自动重试或继续采集/)
  }
  const h = mount({ jobs: [sampleJob('waiting_login', 'login')] }); h.click('真实数据采集')
  assert.equal(h.timers.size, 1); assert.ok(h.button('停止 / 暂停任务')); assert.equal(h.button('登录微博').props.disabled, true); assert.equal(h.requests.length, 0)
})

test('polling stops on interrupted and risk_stopped without retrying or creating jobs', async () => {
  for (const status of ['interrupted', 'risk_stopped', 'login_ready']) {
    const h = mount({ jobs: [sampleJob('waiting_login', 'login')], nextStatus: status }); h.click('真实数据采集')
    const [timerId, tick] = [...h.timers.entries()][0]; h.timers.delete(timerId); tick(); await h.settle()
    assert.deepEqual(h.requests, [{ method: 'GET', path: '/crawler/jobs/job-123456789' }])
    assert.equal(h.timers.size, 0); assert.match(text(h.tree), /任务已结束，自动刷新已停止/)
  }
})

test('failed optional plan fetch is visible without blocking explicit login or queuing work', () => {
  const h = mount({ planError: '计划读取失败' }); h.click('真实数据采集')
  assert.ok(h.all.some(node => node.type === 'error-state' && node.props.message === '计划读取失败'))
  assert.equal(h.button('登录微博').props.disabled, false); assert.equal(h.requests.length, 0)
})
