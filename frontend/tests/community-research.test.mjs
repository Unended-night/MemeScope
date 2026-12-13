import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const read = path => fs.readFile(new URL(path, import.meta.url), 'utf8')
const snapshot = async name => JSON.parse(await read(`../../data/research/${name}.json`))
const graph = { ...await snapshot('community-graph'), records: await snapshot('meme-features') }
const report = { ...await snapshot('cooccurrence'), monthly: await snapshot('monthly-network'), curves: await snapshot('representative-curves'), models: await snapshot('classification') }
const sources = await Promise.all(['communityModel.ts', 'Research.tsx', 'CommunityAtlas.tsx'].map(async file => {
  const code = ts.transpileModule(await read(`../src/${file}`), { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
  return [`./${file.split('.')[0]}`, code]
}))
const text = node => node == null || typeof node === 'boolean' ? '' : typeof node !== 'object' ? String(node) : Array.isArray(node) ? node.map(text).join('') : text(node.props.children)
const nodes = node => node == null || typeof node !== 'object' ? [] : Array.isArray(node) ? node.flatMap(nodes) : [node, ...nodes(node.props.children)]

// Render the actual page and tabs with the frozen API payloads; only chart and control boundaries are inert.
function mount(focusId) {
  const opened = [], sections = [], states = new Map()
  let cursor, state, tree, path = ''
  const hooks = {
    useMemo: fn => fn(),
    useEffect(fn, deps) {
      const i = cursor++
      if (!state[i] || deps.some((value, j) => value !== state[i][j])) { state[i] = deps; fn() }
    },
    useState(initial) {
      const local = state, i = cursor++
      if (!(i in local)) local[i] = typeof initial === 'function' ? initial() : initial
      return [local[i], update => { local[i] = typeof update === 'function' ? update(local[i]) : update }]
    },
  }
  const jsx = (type, props, key) => {
    if (typeof type !== 'function') return { type, props }
    const previous = [cursor, state, path]
    path += `/${type.name}:${key ?? ''}`
    if (!states.has(path)) states.set(path, [])
    state = states.get(path); cursor = 0
    const result = type(props)
    ;[cursor, state, path] = previous
    return result
  }
  const modules = {
    react: hooks, 'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' },
    './CommunityCanvas': { default: 'canvas', edgeColor: { 共现: '#fff' } }, './Select': { default: 'select' }, './WorkspaceTabs': { default: 'tabs' },
    './api': { useApi: path => ({ data: { '/community-graph': graph, '/research': report }[path] }), safeUrl: url => url },
    './ui': { Chart: 'chart', chartBase: {}, COLORS: ['#fff'] }, './community.css': {}, './research.css': {},
  }
  const document = { getElementById: id => ({ scrollIntoView: () => sections.push(id), focus() {} }) }
  for (const [name, code] of sources) new Function('require', 'exports', 'document', code)(key => modules[key], modules[name] = {}, document)
  const render = () => { tree = jsx(modules['./CommunityAtlas'].default, { focusId, onMeme: id => opened.push(id) }) }
  const get = (type, label) => {
    const element = nodes(tree).find(n => n.type === type && (!label || n.props.label === label || n.props['aria-label'] === label || text(n) === label))
    assert.ok(element, `${type}: ${label ?? ''}`)
    return element.props
  }
  render()
  return { get, opened, sections, render, click(label) { get('button', label).onClick(); render() }, change(label, value) { get('select', label).onChange({ target: { value } }); render() } }
}

test('research opens on features and keeps the five sections in reading order', () => {
  const page = mount(null)
  assert.deepEqual(page.get('tabs').items.map(t => t.label), ['词条特征', '同帖关系', '月度网络', '代表词曲线', '成因分类'])
  assert.equal(page.get('tabs').value, 'features')
  assert.match(text(page.get('section', '研究图表').children), /150 条目录记录/)
})

test('a core map node opens its own network even after switching tabs or filtering the previous visit', () => {
  const page = mount('m001')
  page.get('tabs').onChange('monthly'); page.render()
  page.click('查看同帖研究 ↓')
  assert.equal(page.get('tabs').value, 'network')
  assert.equal(page.get('select', '同帖词条').value, 'm001')
  assert.equal(page.sections.at(-1), 'community-research')
  page.change('同帖数下限', '200')
  page.change('同帖词条', 'm037')
  page.click('查看同帖研究 ↓')
  assert.equal(page.get('select', '同帖数下限').value, '10')
  assert.equal(page.get('select', '同帖词条').value, 'm001')
  const links = page.get('chart', '同帖词形共现网络').option.series[0].links
  assert.ok(links.length && links.every(e => e.source === 'm001' || e.target === 'm001'))
})

test('both endpoints return to the map or open the dictionary without conflating homonyms', () => {
  const page = mount('m001')
  page.click('查看同帖研究 ↓')
  page.click('在主图查看：抽象 · m008')
  assert.equal(page.get('canvas').selectedNodeId, 'm008')
  assert.equal(page.get('input', '搜索图谱').value, '抽象 · m008')
  assert.equal(page.sections.at(-1), 'community-map')
  page.click('词典查原句：人机 · m001')
  page.change('同帖词条', 'm112')
  page.click('词典查原句：抽象 · m112')
  assert.deepEqual(page.opened, ['m001', 'm112'])
  page.click('在主图查看：抽象 · m112')
  assert.equal(page.get('input', '搜索图谱').value, '抽象 · m112')
  assert.equal(page.get('canvas').selectedNodeId, 'm008')
  page.click('查看词条和原句 ↗')
  assert.equal(page.opened.at(-1), 'm112')
  page.click('查看同帖研究 ↓')
  assert.equal(page.get('select', '同帖词条').value, 'm112')
})

test('nested forms keep the two source counts distinct in the map and research network', () => {
  const page = mount('m037')
  assert.match(text(page.get('section').children), /主图共现.*2025\.10\.26–2026\.10\.25.*79,624 篇主帖/)
  assert.ok(text(page.get('aside').children).includes('词形嵌套'))
  const edge = graph.edges.find(([a, b]) => a === 'm037' && b === 'm142')
  page.get('canvas').onSelectRelation(edge); page.render()
  const detail = text(page.get('aside').children)
  assert.match(detail, /143 篇同帖/)
  assert.match(detail, /“乐子人”包含“乐子”/)
  page.get('tabs').onChange('network'); page.render()
  const research = text(page.get('section', '研究图表').children)
  assert.ok(research.includes('66,730 篇跨平台主帖'))
  assert.ok(research.includes('同帖 291 篇'))
  assert.ok(research.includes('“乐子人”包含“乐子”'))
})

test('non-core nodes have no dead network action; features and curves can still open the dictionary', () => {
  const page = mount('m016')
  assert.ok(!text(page.get('aside').children).includes('查看同帖研究'))
  page.get('tabs').onChange('features'); page.render()
  page.click('词典查原句：老六 · m071')
  page.get('tabs').onChange('curves'); page.render()
  assert.match(text(page.get('section', '研究图表').children), /56,328 篇清洗主帖/)
  page.click('词典查原句：内卷 · m132')
  assert.deepEqual(page.opened, ['m071', 'm132'])
})
