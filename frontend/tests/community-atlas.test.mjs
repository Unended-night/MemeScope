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
    useMemo: fn => fn(), useRef: current => ({current}), useEffect: () => {},
    useState(initial) {
      const i = cursor++
      if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial
      return [state[i], update => { state[i] = typeof update === 'function' ? update(state[i]) : update }]
    },
  }
  const jsx = (type, props) => typeof type === 'function' ? type(props) : { type, props }
  const modules = {
    react: hooks, 'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' }, 'lucide-react': { Search: 'search-icon' },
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
  assert.ok(!page.all().some(n => n.type === 'datalist'))
  assert.match(text(page.get('aside').children), /直接关系 · 21/)
  page.click('只看邻居')
  assert.equal(page.get('canvas').edges.length, 21)
  page.click('查看词条和原句 ↗')
  assert.deepEqual(page.opened, ['m001'])
})

test('overview has no permanent sidebar and community buttons focus the map', () => {
  const page = mount(null)
  assert.ok(!page.all().some(n => n.type === 'aside'))
  assert.doesNotMatch(text(page.get('form').children), /全部社区/)
  const panel = graph.panels[0]
  page.click(panel.name)
  assert.equal(page.get('button', panel.name)['aria-pressed'], true)
  assert.equal(page.get('canvas').nodes.length, panel.count)
  page.click(panel.name)
  assert.equal(page.get('button', panel.name)['aria-pressed'], false)
  assert.equal(page.get('canvas').nodes.length, graph.nodes.length)
  page.click(panel.name)
  page.click('重置')
  assert.equal(page.get('button', panel.name)['aria-pressed'], false)
  assert.equal(page.get('canvas').edges.length, graph.edges.length)
})

test('filters use the available years and only show endpoints for a chosen relationship', () => {
  const page = mount(null)
  const filter = (label, value) => { page.get('select', label).onChange({target:{value}}); page.render() }
  filter('关系类型', '语义')
  const { nodes, edges } = page.get('canvas')
  assert.equal(nodes.length, 15)
  assert.equal(edges.length, 8)
  assert.ok(nodes.every(node => edges.some(([a,b]) => [a,b].includes(node.id))))
  page.click(graph.panels.find(panel => panel.group === 10).name)
  assert.ok(!page.all().some(n => n.type === 'canvas'))
  page.click('清除筛选')
  assert.equal(page.get('canvas').nodes.length, 183)
  page.click('更多筛选')
  assert.match(text(page.get('select', '记录年份').children), /1991 年/)
  filter('记录年份', '2006')
  assert.equal(page.get('canvas').nodes.length, 1)
  assert.match(text(page.get('section').children), /当前范围内没有关系/)
})

test('atlas search suggestions distinguish duplicate names, support keyboard selection and find external nodes', () => {
  const page = mount(null)
  const search = () => page.get('input', '搜索图谱')
  search().onChange({ target: { value: '老六' } }); search().onFocus(); page.render()
  const list = page.get('ul', '图谱搜索结果')
  assert.match(text(list.children), /m016.*m071.*m134/)
  assert.equal(search()['aria-expanded'], true)
  search().onKeyDown({ key: 'ArrowDown', keyCode: 40, nativeEvent: {}, preventDefault() {} }); page.render()
  assert.equal(search()['aria-activedescendant'], 'atlas-hit-1')
  search().onKeyDown({ key: 'Enter', keyCode: 13, nativeEvent: {}, preventDefault() {} })
  page.get('form').onSubmit({ preventDefault() {} }); page.render()
  assert.equal(search().value, '老六 · m071')
  assert.match(text(page.get('aside').children), /老六/)
  search().onChange({ target: { value: '上头' } }); search().onFocus(); page.render()
  const externalList = page.get('ul', '图谱搜索结果')
  assert.match(text(externalList.children), /上头.*补录节点.*ext-上头/)
  externalList.children[0].props.onClick(); page.render()
  assert.match(text(page.get('aside').children), /上头补录/)
})

test('atlas empty search explains misses and Escape closes the suggestions without selecting', () => {
  const page = mount(null)
  const search = () => page.get('input', '搜索图谱')
  search().onChange({ target: { value: '__no-match__' } }); search().onFocus(); page.render()
  assert.match(text(page.all().find(node => node.type === 'p' && node.props.role === 'status')), /没有匹配结果/)
  assert.equal(search()['aria-expanded'], true)
  search().onKeyDown({ key: 'Escape', keyCode: 27, nativeEvent: {}, preventDefault() {} }); page.render()
  assert.equal(search()['aria-expanded'], false)
  assert.equal(search().value, '__no-match__')
})

test('full view exits detail and neighbor mode without dropping the active filter', () => {
  const page = mount(null)
  page.get('select','关系类型').onChange({target:{value:'语义'}}); page.render()
  page.get('canvas').onSelectNode('m016'); page.render()
  page.click('只看邻居')
  assert.equal(page.get('canvas').nodes.length, 2)
  page.get('canvas').onOverview(); page.render()
  assert.equal(page.get('canvas').edges.length, 8)
  assert.equal(page.get('canvas').selectedNodeId, null)
  assert.ok(!page.all().some(n => n.type === 'aside'))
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

const canvasCode = ts.transpileModule(await read('../src/CommunityCanvas.tsx'), { compilerOptions: {
  target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX,
} }).outputText

// Exercise real pointer handlers against the positions actually painted, not a
// second copy of the canvas projection. Include page offset and a high DPR.
function mountCanvas(dataset = graph) {
  const labels = new Map(), clicks = [], effects = [], dots = [], refs = []
  let cursor = 0
  const context = new Proxy({
    measureText: s => ({ width: s.length * 12 }),
    fillText: (s,x,y) => labels.set(s, [x,y]), clearRect: () => {labels.clear(); dots.length = 0},
    arc: (x,y,r) => { if (r < 10) dots.push([x,y,r]) },
  }, {get: (obj,key) => obj[key] ?? (() => {})})
  const surface = {
    style: {}, getContext: () => context, setPointerCapture() {}, addEventListener() {},
    getBoundingClientRect: () => ({width: 960, height: 600, left: 110, top: 40}),
  }
  const jsx = (type, props) => { if (type === 'canvas') props.ref.current = surface; return { type, props } }
  const modules = {
    react: { useMemo: f => f(), useRef: current => refs[cursor++] ||= {current}, useEffect: f => effects.push(f), useState: x => [x, () => {}] },
    'react/jsx-runtime': {jsx, jsxs: jsx}, './communityModel': {relationText: () => '', adjacent: (e,id) => e[0] === id || e[1] === id},
  }
  const exports = {}
  new Function('require','exports','window','ResizeObserver',canvasCode)(key => modules[key],exports,{devicePixelRatio:2},class { observe() {} })
  const render = patch => {
    cursor = 0; effects.length = 0
    const tree = exports.default({ ...dataset, overviewId:0, selectedNodeId:null, selectedRelation:null, ...patch,
      onSelectNode: id => clicks.push(id), onSelectRelation: e => clicks.push(e), onOverview: () => clicks.push('overview') })
    effects.forEach(f => f())
    return nodes(tree).find(el => el.type === 'canvas').props
  }
  const props = render()
  const pointer = (event, [x,y], pointerType = 'mouse') => props[event]({ currentTarget:surface,
    pointerType, pointerId:1, button:0, isPrimary:true, clientX:110+x, clientY:40+y })
  return {labels,clicks,props,pointer,dots,render}
}

test('selecting a node or relationship and closing it preserve manual zoom, pan and dot sizes', () => {
  const { props, pointer, dots, render } = mountCanvas()
  const original = dots.slice()
  props.onKeyDown({key:'+', currentTarget:props.ref.current, preventDefault() {}})
  pointer('onPointerDown',[10,10]); pointer('onPointerMove',[50,25]); pointer('onPointerUp',[50,25])
  const manual = dots.slice()
  render({selectedNodeId:graph.nodes[0].id})
  assert.deepEqual(dots, manual)
  render({selectedRelation:graph.edges[0]})
  assert.deepEqual(dots, manual)
  render()
  assert.deepEqual(dots, manual)
  assert.notDeepEqual(dots, original)
  render({overviewId:1})
  assert.deepEqual(dots, original)
})

test('dot size counts visible links at both endpoints, not post totals, and shrinks after filtering', () => {
  const nodes = graph.nodes.slice(0, 4)
  const [a,b,c,d] = nodes.map(n => n.id)
  const edges = [[a,b,'共现',1000], [c,a,'共现',5], [a,d,'语义',1]]
  const { dots, render } = mountCanvas({ nodes, edges, panels: [] })
  const radius = i => dots[i][2]
  assert.ok(radius(0) > radius(1))
  assert.equal(radius(1), radius(2))
  const largest = radius(0)
  render({edges:edges.slice(0,1)})
  assert.ok(radius(0) < largest)
  assert.equal(radius(0), radius(1))
  assert.ok(radius(1) > radius(2) && radius(2) > 0)
})

test('touch picks a painted node and a mouse click on the connecting line opens its relation', () => {
  const edge = graph.edges.find(([a,b]) => a === 'm037' && b === 'm142')
  const nodes = graph.nodes.filter(n => n.id === edge[0] || n.id === edge[1])
  const {dots,pointer,clicks} = mountCanvas({nodes,edges:[edge],panels:[]})
  const [a,b] = dots
  pointer('onPointerDown',a,'touch'); pointer('onPointerUp',a,'touch')
  const midpoint = [(a[0]+b[0])/2,(a[1]+b[1])/2]
  for (const event of ['onPointerMove','onPointerDown','onPointerUp']) pointer(event,midpoint)
  assert.deepEqual(clicks,[nodes[0].id,edge])
})

test('visible labels keep their click target through hover and small pointer movements', () => {
  const {labels,clicks,pointer} = mountCanvas()
  const positions = graph.nodes.filter(n => labels.has(n.name)).map(n => [n, labels.get(n.name)])
  assert.ok(positions.length > 10)
  for (const [n,[x,y]] of positions) {
    pointer('onPointerMove',[x,y])
    pointer('onPointerDown',[x,y])
    pointer('onPointerMove',[x+1,y+1])
    pointer('onPointerUp',[x+1,y+1])
    assert.equal(clicks.at(-1),n.id,n.name)
  }
})

test('a cancelled touch or drag cannot select, and keyboard activation opens a node', () => {
  const {labels,clicks,pointer,props} = mountCanvas()
  const [x,y] = labels.get(graph.nodes.find(n => labels.has(n.name)).name)
  for (const end of ['onPointerCancel','onPointerUp']) {
    pointer('onPointerDown',[x,y],'touch')
    pointer('onPointerMove',[x,y+60],'touch')
    pointer(end,[x,y],'touch')
  }
  assert.deepEqual(clicks,[])
  assert.equal(props.tabIndex,0)
  for (const key of ['ArrowRight','Enter','Home']) props.onKeyDown({key, currentTarget:props.ref.current, preventDefault() {}})
  assert.ok(graph.nodes.some(n => n.id === clicks[0]))
  assert.equal(clicks[1],'overview')
})
