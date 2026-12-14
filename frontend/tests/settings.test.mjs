import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

test('select menus cap height, scroll long lists, and stay within the viewport', async () => {
  const source = await fs.readFile(new URL('../src/Select.tsx', import.meta.url), 'utf8')
  const css = await fs.readFile(new URL('../src/select.css', import.meta.url), 'utf8')
  const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
  const exports = {}
  const dependencies = {
    react: { Children: { toArray: value => [value] }, isValidElement: () => false },
    'lucide-react': { Check: 'check', ChevronDown: 'chevron' },
    'react/jsx-runtime': { jsx() {}, jsxs() {} },
    './select.css': {},
  }
  new Function('require', 'exports', code)(name => dependencies[name], exports)
  const place = exports.calculateSelectPopoverPosition
  const lower = place({ left: 1100, top: 780, bottom: 820, width: 160 }, 30, 1600, 900)
  assert.equal(lower.height, 320)
  assert.equal(lower.top, 454)
  assert.ok(lower.top >= 12 && lower.top + lower.height <= 888)
  const upper = place({ left: 350, top: 20, bottom: 60, width: 220 }, 4, 900, 700)
  assert.equal(upper.top, 66)
  assert.ok(upper.left >= 12 && upper.left + upper.width <= 888)
  assert.ok(css.includes('max-height:calc(100vh - 24px)'))
  assert.ok(css.includes('flex:1;overflow:auto'))
  assert.ok(!source.includes('输入关键词筛选'))
  assert.ok(!source.includes('select-search'))
  const sourceFiles = (await fs.readdir(new URL('../src/', import.meta.url))).filter(name => name.endsWith('.tsx'))
  for (const name of sourceFiles) {
    const content = await fs.readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')
    assert.ok(!/<select(?:\s|>)/.test(content), `${name} should use the shared selector`)
  }
})

test('model settings omits the two redundant cards while analysis retains the send destination notice', async () => {
  const settings = await fs.readFile(new URL('../src/Dialogs.tsx', import.meta.url), 'utf8')
  const analysis = await fs.readFile(new URL('../src/Analysis.tsx', import.meta.url), 'utf8')
  assert.ok(!settings.includes('尚未配置模型服务'))
  assert.ok(!settings.includes('分析文本在 LLM 模式下会由后端发送至此服务'))
  assert.ok(analysis.includes('调用模型时，原句、上下文和候选词义会发送至配置的服务。'))
})

// Render the component handlers against deferred, in-memory requests. A response
// may arrive after cancellation, so deliberately do not auto-reject on abort.
const text = node => node == null || typeof node === 'boolean' ? '' : typeof node !== 'object' ? String(node) : Array.isArray(node) ? node.map(text).join('') : text(node.props.children)
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props.children)]
const config = { configured: true, base_url: 'https://example.test/v1', model: 'test', has_key: true }
async function mount(file, props = {}, saved = config) {
  const source = await fs.readFile(new URL(`../src/${file}.tsx`, import.meta.url), 'utf8')
  const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
  let cursor, tree, dirty
  const state = [], effects = [], requests = []
  const hooks = {
    useState(initial) {
      const i = cursor++
      if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial
      return [state[i], update => {
        const next = typeof update === 'function' ? update(state[i]) : update
        if (!Object.is(state[i], next)) { state[i] = next; dirty = true }
      }]
    },
    useRef(initial) { return state[cursor++] ||= { current: initial } },
    useEffect(run, deps) {
      const i = cursor++, old = effects[i]
      if (!old || deps.some((v, j) => !Object.is(v, old.deps[j]))) effects[i] = { run, deps, cleanup: old?.cleanup, pending: true }
    },
  }
  const jsx = (type, props) => ({ type, props })
  const markers = new Proxy({}, { get: (_, key) => String(key) })
  const post = (path, body) => new Promise((resolve, reject) => requests.push({ path, body: JSON.parse(JSON.stringify(body)), resolve, reject }))
  const deps = { react: hooks, 'react/jsx-runtime': { jsx, jsxs: jsx }, 'lucide-react': markers, './ui': markers, './Select': { default: 'select' }, './comparison.css': {}, './AnalysisComparison': { default: 'comparison' },
    './api': { post, api: (path, options) => post(path, JSON.parse(options.body)), useApi: () => ({ data: saved, loading: false, error: '' }) } }
  const exports = {}
  new Function('require', 'exports', code)(name => deps[name], exports)
  const Component = file === 'Dialogs' ? exports.SettingsDialog : exports.default
  function render(patch) {
    props = { ...props, ...patch }
    let count = 0
    do {
      assert.ok(count++ < 15, 'effects should settle')
      cursor = 0; dirty = false; tree = Component(props)
      for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() }
    } while (dirty)
  }
  render()
  const all = type => nodes(tree).filter(node => node.type === type)
  const button = label => { const item = all('button').find(node => text(node).includes(label)); assert.ok(item, label); return item.props }
  return { requests, render, all, button, get content() { return text(tree) }, click(label) { button(label).onClick(); render() },
    change(node, value) { node.props.onChange({ target: { value, checked: value } }); render() },
    async settle() { await new Promise(resolve => setImmediate(resolve)); render() } }
}

test('unconfirmed model configuration forces auto to rules, and blocks explicit model calls including shortcuts', async () => {
  const h = await mount('Analysis', { initialText: '原句', initialContext: '背景', llmConfigured: false })
  h.change(h.all('select')[0], 'llm')
  assert.equal(h.button('识别句子含义').disabled, true)
  h.all('textarea')[0].props.onKeyDown({ ctrlKey: true, key: 'Enter', preventDefault() {}, nativeEvent: {} })
  assert.equal(h.requests.length, 0)
  h.change(h.all('select')[0], 'auto')
  h.click('识别句子含义')
  assert.deepEqual(h.requests[0].body, { text: '原句', context: '背景', mode: 'rules' })
})

const result = { request_id: 'test-only', engine: 'rules', matches: [], overall_label: 'normal', summary: '新结果', warning: '仅供测试' }
test('changing source while a request is pending discards late analysis, comparison and errors without unlocking a later run', async () => {
  const h = await mount('Analysis', { initialText: '旧', initialContext: '甲', llmConfigured: true })
  h.click('识别句子含义')
  h.render({ initialText: '新' })
  assert.equal(h.button('运行同句对比').disabled, false)
  h.click('运行同句对比')
  h.requests[0].resolve({ ...result, summary: '过期分析' }); await h.settle()
  assert.doesNotMatch(h.content, /过期分析|本次记录/)
  assert.equal(h.button('识别句子含义').disabled, true)
  h.render({ initialContext: '乙' })
  h.click('识别句子含义')
  h.render({ initialContext: '丙' })
  h.requests[1].resolve({ text: '新', context: '甲', columns: [] })
  h.requests[2].reject(new Error('过期错误')); await h.settle()
  assert.equal(h.all('comparison').length, 0)
  assert.doesNotMatch(h.content, /过期错误/)
})

test('changing the sentence detaches the previous context and clears the reference opt-in; reattaching is explicit', async () => {
  const h = await mount('Analysis', { initialText: '甲', initialContext: '语境', llmConfigured: true })
  h.change(h.all('input')[0], true)
  h.change(h.all('textarea')[0], '乙')
  assert.equal(h.all('input')[0].props.checked, false)
  assert.doesNotMatch(h.content, /运行同句对比/)
  h.click('识别句子含义')
  assert.deepEqual(h.requests[0].body, { text: '乙', mode: 'auto' })
  h.requests[0].resolve(result); await h.settle()
  assert.match(h.content, /仅供测试/)
  h.click('查看上下文')
  assert.equal(h.all('textarea')[1].props.value, '语境')
  h.click('收起上下文')
  h.click('识别句子含义')
  assert.equal(h.requests[1].body.context, undefined)
})

test('history restores the analyzed sentence and context without resending examples or making a call', async () => {
  const h = await mount('Analysis', { initialText: '示例甲', initialContext: '甲背景', llmConfigured: true })
  h.change(h.all('input')[0], true)
  h.click('识别句子含义')
  assert.equal(h.requests[0].body.use_reviewed_examples, true)
  h.requests[0].resolve({ ...result, engine: 'llm', reviewed_examples: { examples: [] } }); await h.settle()
  assert.equal(h.all('input')[0].props.checked, false)
  h.render({ initialText: '示例乙', initialContext: '' })
  h.change(h.all('input')[0], true)
  h.click('示例甲')
  assert.deepEqual(h.all('textarea').map(node => node.props.value), ['示例甲', '甲背景'])
  assert.equal(h.requests.length, 1)
  assert.equal(h.all('input')[0].props.checked, false)
  h.click('识别句子含义')
  assert.equal(h.requests[1].body.use_reviewed_examples, undefined)
})

test('same-sentence comparison hides mismatched replies and preserves partial results alongside errors', async () => {
  const h = await mount('Analysis', { initialText: '原句', initialContext: '背景', llmConfigured: true })
  h.click('运行同句对比')
  h.requests[0].resolve({ text: '不同', context: '背景', columns: [] }); await h.settle()
  assert.equal(h.all('comparison').length, 0)
  assert.match(h.content, /不一致/)
  const comparison = { text: '原句', context: '背景', model: 'fixture', columns: [
    { id: 'rules', title: '规则', elapsed_ms: 20, status: 'ok', result },
    { id: 'context', title: '模型', elapsed_ms: 300, status: 'error', error: '模拟错误' },
  ] }
  const panel = await mount('AnalysisComparison', { comparison })
  assert.match(panel.content, /新结果/)
  assert.match(panel.content, /模拟错误/)
  assert.match(panel.content, /暂无匹配词条/)
})

test('a prior opt-in does not survive engine or configuration changes and no comparison is offered in rule mode', async () => {
  const h = await mount('Analysis', { initialText: '原句', initialContext: '背景', llmConfigured: true })
  h.change(h.all('input')[0], true)
  h.change(h.all('select')[0], 'rules')
  assert.doesNotMatch(h.content, /运行同句对比/)
  h.change(h.all('select')[0], 'auto')
  assert.equal(h.all('input')[0].props.checked, false)
  h.change(h.all('input')[0], true)
  h.render({ llmConfigured: false }); h.render({ llmConfigured: true })
  assert.equal(h.all('input')[0].props.checked, false)
  assert.equal(h.requests.length, 0)
})

test('settings can save incomplete defaults without claiming the model is ready or allowing a connection test', async () => {
  const incomplete = { ...config, has_key: false, configured: false }
  const h = await mount('Dialogs', { onSaved() {} }, incomplete)
  assert.equal(h.button('测试连接').disabled, true)
  h.click('测试连接')
  assert.equal(h.requests.length, 0)
  h.all('form')[0].props.onSubmit({ preventDefault() {} })
  h.requests[0].resolve(incomplete); await h.settle()
  assert.match(h.content, /仍需填写 API 密钥/)
  assert.equal(h.button('测试连接').disabled, true)
})

test('settings validates the destination before testing or saving and detaches a typed key when it changes', async () => {
  const h = await mount('Dialogs')
  h.change(h.all('input')[2], 'fixture')
  h.change(h.all('input')[0], 'https://other.test/v1')
  assert.equal(h.all('input')[2].props.value, '')
  assert.equal(h.button('测试连接').disabled, true)
  assert.equal(h.button('保存配置').disabled, true)
  h.change(h.all('input')[0], 'https://other.test/v1?query=invalid')
  h.change(h.all('input')[2], 'fixture')
  h.click('测试连接')
  h.all('form')[0].props.onSubmit({ preventDefault() {} })
  assert.equal(h.requests.length, 0)
})

test('settings distinguishes testing from saving, invalidates feedback on edit and keeps a saved key out of the payload', async () => {
  let saved = 0
  const h = await mount('Dialogs', { onSaved() { saved++ } })
  h.click('测试连接')
  assert.equal(h.requests[0].path, '/config/test')
  assert.equal(h.button('保存配置').disabled, true)
  h.requests[0].resolve({ model: 'test', elapsed_ms: 100, summary: '模拟结果' }); await h.settle()
  assert.match(h.content, /模拟结果/)
  assert.equal(saved, 0)
  h.change(h.all('input')[1], 'next')
  assert.doesNotMatch(h.content, /模拟结果/)
  h.all('form')[0].props.onSubmit({ preventDefault() {} })
  assert.deepEqual(h.requests[1].body, { base_url: config.base_url, model: 'next' })
  h.requests[1].resolve({ ...config, model: 'next' }); await h.settle()
  assert.equal(saved, 1)
  assert.match(h.content, /配置已保存/)
})
