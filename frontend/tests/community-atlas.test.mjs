import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const read = path => fs.readFile(new URL(path, import.meta.url), 'utf8')
const snapshot = async name => JSON.parse(await read(`../../data/research/${name}.json`))
const graph = { ...await snapshot('community-graph'), records: await snapshot('meme-features') }
const sources = await Promise.all(['communityModel.ts', 'CommunityAtlas.tsx'].map(async file => {
  const code = ts.transpileModule(await read(`../src/${file}`), { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
  return [`./${file.split('.')[0]}`, code]
}))
const text = node => node == null || typeof node === 'boolean' ? '' : typeof node !== 'object' ? String(node) : Array.isArray(node) ? node.map(text).join('') : text(node.props.children)
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props.children)]

// Render the page with the frozen graph; leave the canvas and select boundaries inert.
function mount(focusId) {
  const opened = [], state = []
  let cursor, tree
  const hooks = {
    useMemo: fn => fn(),
    useState(initial) {
      const i = cursor++
      if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial
      return [state[i], update => { state[i] = typeof update === 'function' ? update(state[i]) : update }]
    },
  }
  const jsx = (type, props) => typeof type === 'function' ? type(props) : { type, props }
  const modules = {
    react: hooks, 'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' },
    './CommunityCanvas': { default: 'canvas', communityColor: () => '#123456', edgeColor: { 共现: '#fff' } }, './Select': { default: 'select' },
    './api': { useApi(path) { assert.equal(path, '/community-graph'); return { data: graph } }, safeUrl: url => url },
    './ui': {}, './community.css': {},
  }
  for (const [name, code] of sources) new Function('require', 'exports', code)(key => modules[key], modules[name] = {})
  const render = () => {
    cursor = 0
    tree = jsx(modules['./CommunityAtlas'].default, { focusId, onMeme: id => opened.push(id) })
  }
  const get = (type, label) => {
    const element = nodes(tree).find(n => n.type === type && (!label || n.props['aria-label'] === label || text(n) === label))
    assert.ok(element, `${type}: ${label ?? ''}`)
    return element.props
  }
  render()
  return { get, opened, render, click(label) { get('button', label).onClick(); render() }, all: () => nodes(tree) }
}

test('atlas only requests the community graph and has no research panel or global relation list', () => {
  const page = mount('m001')
  assert.equal(page.get('canvas').nodes.length, 183)
  assert.equal(page.get('canvas').edges.length, 471)
  assert.doesNotMatch(text(page.get('section').children), /关系列表|查看同帖研究|月度网络|代表词曲线|成因分类/)
  assert.ok(!page.all().some(n => ['研究图表', '关系排序'].includes(n.props['aria-label'])))
  assert.match(text(page.get('aside').children), /直接关系 · 21/)
  page.click('只看邻居')
  assert.equal(page.get('canvas').edges.length, 21)
  page.click('查看词条和原句 ↗')
  assert.deepEqual(page.opened, ['m001'])
})

test('overview has no permanent sidebar and community buttons focus the map', () => {
  const page = mount(null)
  assert.ok(!page.all().some(n => n.type === 'aside'))
  const panel = graph.panels[0]
  page.click(panel.name)
  assert.equal(page.get('canvas').nodes.length, panel.count)
  page.click(panel.name)
  assert.equal(page.get('canvas').nodes.length, graph.nodes.length)
})

test('grouped definitions still open their own dictionary entries', () => {
  const page = mount('m008')
  page.click('查看词条和原句 ↗')
  page.click('查看词条 ↗')
  assert.deepEqual(page.opened, ['m008', 'm112'])
})

test('a selected relationship keeps nested forms, source scope and support', () => {
  const page = mount('m037')
  assert.match(text(page.get('section').children), /主图共现.*2025\.10\.26–2026\.10\.25.*79,624 篇主帖/)
  assert.ok(text(page.get('aside').children).includes('词形嵌套'))
  const edge = graph.edges.find(([a, b]) => a === 'm037' && b === 'm142')
  page.get('canvas').onSelectRelation(edge); page.render()
  const detail = text(page.get('aside').children)
  assert.match(detail, /143 篇同帖/)
  assert.match(detail, /“乐子人”包含“乐子”/)
})
