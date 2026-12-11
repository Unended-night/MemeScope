import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const files = ['word-introductions.ts', 'api.ts', 'ui.tsx', 'SemanticReview.tsx', 'SemanticReviewIntegration.tsx', 'Atlas.tsx', 'Catalog.tsx', 'Analysis.tsx']
const sources = Object.fromEntries(await Promise.all(files.map(async name => [name, await fs.readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')])))
const compiled = Object.fromEntries(files.map(name => [name, ts.transpileModule(sources[name], { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText]))
const nodes = value => value == null || typeof value !== 'object' ? [] : Array.isArray(value) ? value.flatMap(nodes) : [value, ...nodes(value.props?.children)]
const text = value => value == null ? '' : typeof value !== 'object' ? String(value) : Array.isArray(value) ? value.map(text).join('') : text(value.props?.children)
const meta = { status: 'ready', reviewer_kind: 'ai', source_snapshot: { start_date: '2025-10-29', end_date: '2026-10-28', time_zone: 'Asia/Shanghai', sample_posts: 20, source_bundle_sha256: 'a'.repeat(64) }, relation_decisions: { accepted: 2, pending: 1 } }
const word = (id = 'a') => ({ id, reading_summary: `${id}分义摘要`, senses: [{ key: 'ordinary', meaning: `${id}普通义`, usage_function: '保留普通表达' }], support_status: 'unresolved', boundary_notes: ['不可把引用算作作者攻击'], evidence_reviews: [], proposed_corrections: [] })
const node = (id, count = 0, category = '甲') => ({ id, name: `词${id}`, category, literal_posts: count, mentions: 9999, value: 9999, heat_score: 99, original_meaning: `原始${id}`, current_meaning: `旧表${id}`, review: word(id) })
const edge = (patch = {}) => ({ id: 'ab', source: 'a', target: 'b', type: 'near_meaning', status: 'accepted', source_sense: 'ordinary', target_sense: 'ordinary', claim: '限局部场合的关联', rationale: '逐边研读理由', counterexample_or_limit: '不泛化到全部义项', confidence: 'medium', cross_review: { reviewer: 'AI对抗复核', decision: 'accepted', reason: '保留主张边界' }, weight: 1, ...patch })
const graph = (patch = {}) => ({ nodes: [node('a'), node('b', 4), node('z', 0, '乙')], links: [edge()], data_mode: 'real', methodology: '仅AI研读记录，非训练模型。', review_meta: meta, ...patch })
const detail = (id = 'a', patch = {}) => ({ meme: { ...node(id), aliases: ['原表别名'], stats: { mentions: 2, heat_score: null, interactions: null }, provenance: { file: '原表.xlsx', sheet: '词表', row: 2 }, source_status: '原始记录', mechanism: '原表机制', risk_note: '原表边界' }, review: word(id), review_meta: meta, examples: [], relations: [edge()], ...patch })

// Emulated hooks execute real components, useApi and transport with deferred GETs.
// Child components are inspected as JSX records, not a browser/WebGL renderer.
function mount(entry = 'Atlas.tsx', exportName = 'default', initialProps = {}, webgl = false) {
  const state = [], effects = [], requests = [], renders = [], timers = new Map()
  let cursor = 0, dirty = false, alive = true, tree, timerId = 0
  let props = { mode: 'real', revision: 0, focusId: null, onMeme() {}, onAnalyze() {}, onData() {}, onAtlas() {}, onClose() {}, ...initialProps }
  const hooks = {
    Component: class {}, Suspense: 'suspense', lazy: () => 'forcegraph',
    useState(initial) { const i = cursor++; if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial; return [state[i], update => { if (!alive) return; const next = typeof update === 'function' ? update(state[i]) : update; if (!Object.is(next, state[i])) { state[i] = next; dirty = true } }] },
    useRef(initial) { const i = cursor++; if (!(i in state)) state[i] = { current: initial }; return state[i] },
    useMemo(run, deps) { const i = cursor++, previous = state[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) state[i] = { value: run(), deps }; return state[i].value },
    useCallback(run, deps) { return hooks.useMemo(() => run, deps) },
    useEffect(run, deps) { const i = cursor++, previous = effects[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) effects[i] = { run, deps, pending: true, cleanup: previous?.cleanup } },
  }
  const window = { addEventListener() {}, removeEventListener() {}, setTimeout(fn, delay) { const id = ++timerId; timers.set(id, { fn, delay }); return id }, clearTimeout(id) { timers.delete(id) }, devicePixelRatio: 1 }
  const document = { createElement: () => ({ getContext: () => webgl ? { getExtension: () => null } : null }) }
  const fetch = (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject }))
  const jsx = (type, props, key) => ({ type, props, key })
  const markers = new Proxy({}, { get: (_, key) => `marker-${String(key)}` })
  const modules = { './Select': { default: 'select' }, './WorkspaceTabs': { default: 'workspace-tabs' }, './TiebaAnnual': { default: 'tieba-annual' }, './catalog-workspace.css': {}, react: hooks, 'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' }, 'react-dom': { createPortal: value => value }, 'lucide-react': markers, 'echarts/core': { use() {} }, 'echarts/charts': markers, 'echarts/components': markers, 'echarts/renderers': markers, three: {}, './semantic-review.css': {}, './CorpusEvidence': { CorpusEvidencePanel: 'corpus-evidence', CorpusWordEvidence: 'corpus-word-evidence', CorpusRelationCandidates: 'corpus-pair-evidence' }, './semantic-integration.css': {}, './Annual': { default: 'annual' }, './useCatalogReads': { useCatalogReads: () => ({ waitingForAnnual: props.waitingForAnnual ?? false, catalog: { data: null, loading: false, error: '' }, overview: { data: null }, onAnnualUpdated() {}, onAnnualSettled() {} }) } }
  function load(name) {
    const exports = {}
    new Function('require', 'exports', 'window', 'document', 'fetch', compiled[name])(dependency => { assert.ok(dependency in modules, dependency); return modules[dependency] }, exports, window, document, fetch)
    return exports
  }
  modules['./word-introductions'] = load('word-introductions.ts')
  modules['./api'] = load('api.ts'); modules['./ui'] = load('ui.tsx'); modules['./SemanticReview'] = load('SemanticReview.tsx'); modules['./SemanticReviewIntegration'] = load('SemanticReviewIntegration.tsx')
  const exports = entry === 'SemanticReviewIntegration.tsx' ? modules['./SemanticReviewIntegration'] : load(entry)
  function flush() {
    if (!alive) return
    let rounds = 0
    do {
      assert.ok(rounds++ < 30, 'render/effect cycle settles')
      cursor = 0; dirty = false; tree = exports[exportName](props); renders.push(tree)
      for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() }
    } while (dirty)
  }
  async function settle() { await new Promise(resolve => setImmediate(resolve)); flush() }
  flush()
  return { requests, renders, modules, helpers: modules['./SemanticReviewIntegration'], get tree() { return tree }, flush,
    query(type) { return nodes(tree).filter(node => node.type === type) },
    find(type) { return nodes(tree).find(node => node.type === type) },
    update(patch) { props = { ...props, ...patch }; flush() },
    click(label) { const button = nodes(tree).find(node => node.type === 'button' && text(node).includes(label)); assert.ok(button, label); button.props.onClick(); flush() },
    async resolve(index, body, status = 200) { assert.ok(requests[index]); requests[index].resolve({ ok: status >= 200 && status < 300, status, headers: { get: () => 'application/json' }, json: async () => body }); await settle() },
    async reject(index) { requests[index].reject(new Error('offline')); await settle() },
    unmount() { alive = false; effects.forEach(effect => effect?.cleanup?.()) },
  }
}
const helperHarness = () => mount('SemanticReviewIntegration.tsx', 'ReviewStatus')

for (const status of ['candidate', 'pending', 'rejected', 'downgraded', undefined, null, 'ACCEPTED', 'unknown', 1]) {
  test(`nonaccepted or abnormal edge status is never promoted: ${String(status)}`, () => {
    const h = helperHarness(); assert.equal(h.helpers.acceptedRelation(edge({ status })), null); h.unmount()
  })
}
test('known types stay separate; legacy and prototype-key types are rejected', () => {
  const h = helperHarness()
  for (const type of Object.keys(h.modules['./ui'].RELATIONS)) assert.equal(h.helpers.acceptedRelation(edge({ type })).type, type)
  for (const type of ['cooccurrence', 'shared_mechanism', 'variant', 'toString', 'made_up']) assert.equal(h.helpers.acceptedRelation(edge({ type })), null)
  assert.deepEqual(Object.keys(h.modules['./ui'].RELATIONS), Object.keys(h.modules['./SemanticReview'].SEMANTIC_RELATION_LABELS)); h.unmount()
})
for (const type of ['construction_extension', 'evaluative_application']) {
  test(`new reviewed type ${type} is filterable but never generates or promotes an edge`, async () => {
    const h = mount(), fixture = edge({ type })
    await h.resolve(0, graph({ links: [fixture, edge({ id: 'not-accepted', type, status: 'candidate' })] }))
    assert.equal(h.find(h.modules['./ui'].Chart).props.option.series[0].links.length, 1)
    const label = h.query('label').find(item => text(item) === h.modules['./ui'].RELATIONS[type].title)
    assert.ok(label)
    nodes(label).find(item => item.type === 'input').props.onChange({ target: { checked: false } }); h.flush()
    assert.equal(h.find(h.modules['./ui'].Chart).props.option.series[0].links.length, 0)
    assert.equal(h.find(h.modules['./ui'].Chart).props.option.series[0].data.length, 3)
    for (const status of ['candidate', 'pending', 'rejected', 'downgraded', undefined]) assert.equal(h.helpers.acceptedRelation(edge({ type, status })), null)
    assert.equal(h.helpers.acceptedRelation(edge({ type, cross_review: { decision: 'pending' } })), null)
    assert.equal(h.helpers.filteredReviewGraph(graph({ links: [fixture] }), 'demo').links.length, 0)
    assert.equal(h.helpers.filteredReviewGraph(graph({ links: [], nodes: [node('a'), node('b')] }), 'real', '', '', [type]).links.length, 0)
    h.unmount()
  })
}

test('missing or rejecting cross review and empty claims do not become accepted', () => {
  const h = helperHarness()
  for (const patch of [{ cross_review: null }, { cross_review: { decision: 'rejected' } }, { claim: '' }, { rationale: null }, { confidence: '90%' }, { source: null }]) assert.equal(h.helpers.acceptedRelation(edge(patch)), null)
  h.unmount()
})
test('ForceGraph object endpoints normalize without mutating evidence or input', () => {
  const h = helperHarness(), original = edge({ source: { id: 'a', x: 1 }, target: { id: 'b', z: 3 } }), normalized = h.helpers.acceptedRelation(original)
  assert.equal(normalized.source, 'a'); assert.equal(normalized.target, 'b'); assert.equal(original.source.x, 1)
  assert.notEqual(normalized, original); assert.equal(h.helpers.relationKey(normalized), h.helpers.relationKey(original)); h.unmount()
})
for (const status of ['unavailable', 'invalid', 'real_only', undefined, 'ready-ish']) {
  test(`graph fails closed without confirmed readiness: ${String(status)}`, () => {
    const h = helperHarness(), actual = h.helpers.filteredReviewGraph(graph({ review_meta: { ...meta, status } }), 'real')
    assert.equal(actual.nodes.length, 3); assert.equal(actual.links.length, 0); assert.ok(actual.nodes.every(node => node.literal_posts === null && node.review === null)); h.unmount()
  })
}
test('all 150 rows, isolated nodes and literal zero remain; legacy mentions never fill counts', () => {
  const h = helperHarness(), data = graph({ nodes: Array.from({ length: 150 }, (_, i) => node(`n${i}`, i === 0 ? 0 : null)), links: [] })
  const actual = h.helpers.filteredReviewGraph(data, 'real')
  assert.equal(actual.nodes.length, 150); assert.equal(actual.nodes[0].literal_posts, 0); assert.equal(actual.nodes[1].literal_posts, null)
  for (const literal_posts of [undefined, null, -1, 1.5, '12', NaN]) assert.equal(h.helpers.literalPosts({ ...node('a'), literal_posts }), null)
  h.unmount()
})
test('category, query, relation filter and neighbors agree without weight sorting', () => {
  const h = helperHarness(), data = graph({ links: [edge({ id: 'first', weight: 1 }), edge({ id: 'second', type: 'lexical_variant', weight: 999 })] })
  const all = h.helpers.filteredReviewGraph(data, 'real')
  assert.deepEqual(h.helpers.visibleNeighbors(all.nodes, all.links, 'a').map(item => item.link.id), ['first', 'second'])
  const filtered = h.helpers.filteredReviewGraph(data, 'real', '', '', ['near_meaning'])
  assert.equal(filtered.nodes.length, 3); assert.deepEqual(h.helpers.visibleNeighbors(filtered.nodes, filtered.links, 'a').map(item => item.link.id), ['first'])
  assert.equal(h.helpers.filteredReviewGraph(data, 'real', '乙').links.length, 0)
  assert.equal(h.helpers.filteredReviewGraph(data, 'real', '', 'z分义摘要').nodes[0].id, 'z')
  assert.equal(h.helpers.filteredReviewGraph(data, 'real', '', '', []).nodes.length, 3); h.unmount()
})
test('demo and mismatched graph modes never expose real reviews, counts or edges', () => {
  const h = helperHarness()
  for (const [data, mode] of [[graph(), 'demo'], [graph({ data_mode: 'demo' }), 'real']]) {
    const result = h.helpers.filteredReviewGraph(data, mode)
    assert.equal(result.nodes.length, 3); assert.deepEqual(result.links, []); assert.ok(result.nodes.every(item => item.review === null && item.literal_posts === null))
  }
  h.unmount()
})
test('2D edge click and keyboard list open the same canonical evidence; no overview fetch', async () => {
  const h = mount(); await h.resolve(0, graph({ links: [edge(), edge({ id: 'pending', status: 'pending' })] }))
  assert.deepEqual(h.requests.map(request => request.url), ['/api/graph?data_mode=real'])
  assert.equal(h.query('details').find(item => item.props.className === 'semantic-list-panel').props.open, undefined)
  let chart = h.find(h.modules['./ui'].Chart)
  assert.equal(chart.props.option.series[0].links.length, 1)
  assert.equal(chart.props.option.tooltip.renderMode, 'richText')
  assert.ok(!chart.props.option.tooltip.formatter({ dataType: 'edge', data: { name: '<img onerror=alert(1)>' } }).includes('<img'))
  chart.props.onClick({ dataType: 'edge', data: chart.props.option.series[0].links[0] }); h.flush()
  let panel = h.find(h.modules['./SemanticReview'].RelationEvidencePanel); assert.equal(panel.props.relation.id, 'ab')
  h.find(h.modules['./ui'].Modal).props.onClose(); h.flush(); h.click('词a — 局部语义近似 — 词b')
  panel = h.find(h.modules['./SemanticReview'].RelationEvidencePanel); assert.equal(panel.props.relation.id, 'ab')
  assert.equal(h.query('option').filter(item => item.props.value === 'z').length, 1); h.unmount()
})
test('3D click handles mutated endpoint objects using canonical unmutated source records', async () => {
  const h = mount('Atlas.tsx', 'default', {}, true), original = graph(); await h.resolve(0, original)
  assert.ok(h.find(h.modules['./ui'].Chart), '2D is the default even with WebGL')
  h.click('3D')
  const force = h.find('forcegraph'); assert.ok(force)
  const link = force.props.graphData.links[0]; link.source = { id: 'a', x: 8 }; link.target = { id: 'b', z: 9 }
  force.props.onLinkClick(link); h.flush()
  const relation = h.find(h.modules['./SemanticReview'].RelationEvidencePanel).props.relation
  assert.equal(relation.source, 'a'); assert.equal(relation.target, 'b'); assert.equal(original.links[0].source, 'a')
  assert.equal(force.props.nodeLabel, ''); assert.equal(force.props.linkLabel, ''); assert.equal(typeof force.props.linkWidth, 'number'); h.unmount()
})
test('actual relation checkbox removes edge, neighbors and open evidence together but keeps nodes', async () => {
  const h = mount('Atlas.tsx', 'default', { focusId: 'a' }); await h.resolve(0, graph())
  assert.equal(h.query('ul').find(item => item.props.className === 'semantic-neighbors').props.children.length, 1)
  h.click('关系详情')
  const label = h.query('label').find(item => text(item) === '局部语义近似'); assert.ok(label)
  nodes(label).find(item => item.type === 'input').props.onChange({ target: { checked: false } }); h.flush()
  assert.equal(h.find(h.modules['./ui'].Chart).props.option.series[0].links.length, 0)
  assert.equal(h.find(h.modules['./ui'].Chart).props.option.series[0].data.length, 3)
  assert.equal(h.query('ul').find(item => item.props.className === 'semantic-neighbors').props.children.length, 0)
  assert.equal(h.find(h.modules['./SemanticReview'].RelationEvidencePanel), undefined); h.unmount()
})
test('full-review dialog is explicit, compact node review is bound to its id, original text is folded', async () => {
  const h = mount('Atlas.tsx', 'default', { focusId: 'a' }); await h.resolve(0, graph())
  assert.equal(h.find(h.modules['./SemanticReview'].WordReviewPanel).props.compact, true)
  assert.equal(h.find(h.helpers.LoadedWordReview), undefined)
  const original = h.query('details').find(item => text(item).includes('原词表资料'))
  assert.ok(original); assert.equal(original.props.open, undefined); assert.ok(text(original).includes('旧表a'))
  h.click('完整词义与来源'); assert.equal(h.find(h.helpers.LoadedWordReview).props.id, 'a'); h.unmount()
})
test('unknown graph payload keeps original nodes but does not repeat old methodology or fake summaries', async () => {
  const h = mount('Atlas.tsx', 'default', { focusId: 'a' }); await h.resolve(0, graph({ review_meta: undefined, methodology: '旧类别邻接伪结论' }))
  assert.equal(h.find(h.modules['./ui'].Chart).props.option.series[0].links.length, 0)
  assert.equal(h.find(h.modules['./SemanticReview'].WordReviewPanel), undefined)
  assert.ok(!text(h.tree).includes('旧类别邻接伪结论')); assert.ok(!text(h.tree).includes('9999')); h.unmount()
})
test('compact wrong-id review is withheld even if the envelope reports ready', async () => {
  const h = mount('Atlas.tsx', 'default', { focusId: 'a' }); await h.resolve(0, graph({ nodes: [{ ...node('a'), review: word('wrong') }] }))
  assert.equal(h.find(h.modules['./SemanticReview'].WordReviewPanel), undefined); h.unmount()
})
test('full review rapid A→B→A discards obsolete successes and failures', async () => {
  const h = mount('SemanticReviewIntegration.tsx', 'LoadedWordReview', { id: 'a' })
  h.update({ id: 'b' }); h.update({ id: 'a' })
  assert.ok(h.requests[0].options.signal.aborted && h.requests[1].options.signal.aborted)
  await h.resolve(0, { review: word('stale'), review_meta: meta }); await h.reject(1)
  assert.equal(h.tree.type, h.modules['./ui'].Loading)
  await h.resolve(2, { review: word('a'), review_meta: meta }); assert.equal(h.tree.props.review.id, 'a'); assert.equal(h.requests.length, 3); h.unmount()
})
test('full review hides old id synchronously before effect cleanup and does not leak into demo', async () => {
  const h = mount('SemanticReviewIntegration.tsx', 'LoadedWordReview', { id: 'a' }); await h.resolve(0, { review: word('a'), review_meta: meta })
  const before = h.renders.length; h.update({ id: 'b' })
  assert.equal(h.renders[before].type, h.modules['./ui'].Loading)
  h.update({ mode: 'demo' }); assert.equal(h.tree.type, h.helpers.ReviewStatus); assert.ok(h.requests[1].options.signal.aborted)
  await h.resolve(1, { review: word('b'), review_meta: meta }); assert.equal(h.tree.type, h.helpers.ReviewStatus); assert.equal(h.requests.length, 2)
  h.update({ mode: 'real' }); assert.equal(h.requests.length, 3); h.unmount()
})
test('demo full review never issues HTTP; ready, absent and wrong-id word payloads stay distinct', () => {
  const h = mount('SemanticReviewIntegration.tsx', 'LoadedWordReview', { id: 'a', mode: 'demo' }); assert.equal(h.requests.length, 0)
  const input = { id: 'a', mode: 'real', meta }
  const good = h.helpers.EmbeddedWordReview({ ...input, review: word('a') }); assert.ok(nodes(good).some(item => item.type === h.modules['./SemanticReview'].WordReviewPanel))
  for (const review of [null, word('b'), { ...word('a'), senses: [] }, { ...word('a'), support_status: 'accepted' }]) {
    const result = h.helpers.EmbeddedWordReview({ ...input, review }); assert.ok(!nodes(result).some(item => item.type === h.modules['./SemanticReview'].WordReviewPanel)); assert.ok(text(result).includes('此词条资料暂不可用'))
  }
  h.unmount()
})
test('404/offline error offers explicit retry and never fabricates an empty completed review', async () => {
  const h = mount('SemanticReviewIntegration.tsx', 'LoadedWordReview', { id: 'a' }); await h.resolve(0, { detail: '未找到词条' }, 404)
  assert.equal(h.tree.type, h.modules['./ui'].ErrorState); assert.match(h.tree.props.message, /未找到词条/)
  h.tree.props.retry(); h.flush(); assert.equal(h.requests.length, 2); assert.equal(h.tree.type, h.modules['./ui'].Loading)
  await h.reject(1); assert.equal(h.tree.type, h.modules['./ui'].ErrorState); h.unmount()
})
test('unmount aborts full review and late completion cannot render; revisions queue only one refresh', async () => {
  const h = mount('SemanticReviewIntegration.tsx', 'LoadedWordReview', { id: 'a' })
  h.update({ revision: 1 }); h.update({ revision: 2 }); assert.equal(h.requests.length, 1)
  await h.resolve(0, { review: word('a'), review_meta: meta }); assert.equal(h.requests.length, 2)
  const count = h.renders.length; h.unmount(); assert.ok(h.requests[1].options.signal.aborted)
  await h.resolve(1, { review: word('a'), review_meta: meta }); assert.equal(h.renders.length, count)
})
test('dictionary editing proposals live only in the original-material tab and never cross IDs', async () => {
  const h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a' })
  const review = { ...word('a'), proposed_corrections: [{ field: 'current_meaning', proposal: '保留普通用法', reason: '来源中的例句' }] }
  await h.resolve(0, detail('a', { review }))
  const panel = id => nodes(h.tree).find(item => item.props?.id === `word-detail-panel-${id}`)
  assert.equal(panel('original').props.hidden, true)
  assert.ok(text(panel('original')).includes('保留普通用法'))
  assert.ok(!text(panel('review')).includes('保留普通用法'))
  h.update({ id: 'b' })
  await h.resolve(1, detail('b', { review }))
  assert.ok(!text(panel('original')).includes('保留普通用法'))
  h.unmount()
})

test('analysis starts with compact options and no empty history or scanning decoration', () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '', llmConfigured: false })
  const options = h.query('details').find(item => item.props.className === 'analysis-options')
  assert.ok(options)
  assert.equal(options.props.open, undefined)
  assert.equal(nodes(options).find(item => item.type === 'summary').props.tabIndex, 0)
  assert.equal(h.query('input').find(item => item.props.type === 'checkbox').props.disabled, true)
  assert.ok(!text(h.tree).includes('本次记录'))
  assert.ok(!text(h.tree).includes('什么上下文有帮助'))
  assert.deepEqual(h.query('option').map(text), ['自动选择', '模型分析', '规则匹配'])
  assert.equal(h.requests.length, 0)
  h.unmount()
})

test('review status retains sample scope and checksum without internal process disclaimers', () => {
  const h = helperHarness(), result = h.helpers.ReviewStatus({ mode: 'real', meta }), output = text(result)
  for (const expected of ['2025-10-29', '2026-10-28', 'Asia/Shanghai', '20', 'SHA256', '词形命中帖数', '颜色对应词表分类']) assert.ok(output.includes(expected), expected)
  assert.doesNotMatch(output, /不能推断|不回退|未训练实时识别模型|合同/)
  assert.equal(nodes(result).find(item => item.type === 'summary').props.tabIndex, 0)
  assert.ok(text(h.helpers.ReviewStatus({ mode: 'real' })).includes('暂时无法获取资料状态')); h.unmount()
})
test('catalog detail uses its existing response, isolates original material and exposes reviewed evidence', async () => {
  const h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a' }); await h.resolve(0, detail())
  assert.deepEqual(h.requests.map(request => request.url), ['/api/memes/a?data_mode=real'])
  assert.equal(h.find(h.helpers.EmbeddedWordReview).props.review.id, 'a'); assert.equal(h.find(h.helpers.ReviewedRelations).props.links[0].id, 'ab')
  const panel = id => nodes(h.tree).find(item => item.props?.id === `word-detail-panel-${id}`)
  assert.equal(panel('review').props.hidden, false)
  assert.equal(panel('original').props.hidden, true)
  assert.ok(text(panel('original')).includes('旧表a')); assert.ok(text(panel('original')).includes('原始工作表中保存的词条资料'))
  const tabs = h.query('workspace-tabs')[0]
  tabs.props.onChange('original'); h.flush()
  assert.equal(panel('original').props.hidden, false); assert.equal(panel('review').props.hidden, true)
  assert.equal(panel('stats').props.hidden, true)
  tabs.props.onChange('examples'); h.flush()
  assert.equal(h.find(h.modules['./CorpusEvidence'].CorpusWordEvidence).props.id, 'a')
  assert.equal(h.requests.length, 1); h.unmount()
})
test('catalog wrong-id result is withheld; id switch cancels old detail', async () => {
  const h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a' }); await h.resolve(0, detail('b'))
  assert.equal(h.find(h.helpers.EmbeddedWordReview), undefined); assert.ok(h.find(h.modules['./ui'].EmptyState))
  h.update({ id: 'b' }); h.update({ id: 'c' }); assert.ok(h.requests[1].options.signal.aborted)
  await h.resolve(1, detail('b')); assert.equal(h.find(h.helpers.EmbeddedWordReview), undefined)
  await h.resolve(2, detail('c')); assert.equal(h.find(h.helpers.EmbeddedWordReview).props.id, 'c'); h.unmount()
})
test('catalog relations include only accepted matching endpoints and preserve native evidence folds', () => {
  const h = helperHarness(), result = h.helpers.ReviewedRelations({ id: 'a', mode: 'real', meta, links: [edge(), edge({ id: 'other', source: 'q', target: 'z' }), edge({ id: 'bad', status: 'pending' })] })
  const panels = nodes(result).filter(item => item.type === h.modules['./SemanticReview'].RelationEvidencePanel)
  assert.equal(panels.length, 1); assert.equal(panels[0].props.relation.id, 'ab')
  assert.equal(nodes(result).find(item => item.type === 'summary').props.tabIndex, 0)
  assert.ok(!nodes(h.helpers.ReviewedRelations({ id: 'a', mode: 'demo', meta, links: [edge()] })).some(item => item.type === h.modules['./SemanticReview'].RelationEvidencePanel)); h.unmount()
})
test('legacy catalog sample links also reject credentials and active schemes', async () => {
  const h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a' }), urls = ['https://user:secret@example.test/x', 'javascript:alert(1)', 'https://example.test/safe']
  await h.resolve(0, detail('a', { examples: urls.map(url => ({ url, text: '引用并非攻击', platform: 'wb', published_at: '2026-01-01', data_mode: 'real' })) }))
  assert.deepEqual(h.query('a').map(item => item.props.href), ['https://example.test/safe']); h.unmount()
})
test('Catalog focus drawer participates in the annual-first gate', () => {
  const h = mount('Catalog.tsx', 'default', { focusId: 'a', clearFocus() {}, waitingForAnnual: true })
  const drawer = () => nodes(h.tree).find(n => n.type?.name === 'MemeDrawer')
  assert.equal(drawer().props.id, 'a')
  assert.equal(drawer().props.enabled, false)
  h.update({ waitingForAnnual: false })
  assert.equal(drawer().props.enabled, true)
  h.unmount()
})
test('gated drawer makes no detail GET, hides stale data and loads current ID after annual settles', async () => {
  const h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a', enabled: false })
  assert.equal(h.requests.length, 0)
  assert.match(text(h.tree), /正在加载词条资料/)
  assert.doesNotMatch(text(h.tree), /未找到此词条/)
  h.update({ id: 'b', enabled: true })
  assert.equal(h.requests.length, 1)
  assert.equal(h.requests[0].url, '/api/memes/b?data_mode=real')
  await h.resolve(0, detail('b'))
  assert.equal(h.find(h.modules['./SemanticReviewIntegration'].EmbeddedWordReview).props.id, 'b')
  h.update({ enabled: false })
  assert.equal(h.find(h.modules['./SemanticReviewIntegration'].EmbeddedWordReview), undefined)
  h.unmount()
})

test('catalog analysis forwards the saved context without an extra request', async () => {
  const calls = [], h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a', onAnalyze: (...args) => calls.push(args) })
  await h.resolve(0, detail('a', { examples: [{ text: '你真是人才', context: '朋友真诚夸奖修好的设备', platform: 'wb', data_mode: 'real' }] }))
  const link = h.query(h.modules['./ui'].TextLink).find(item => text(item) === '分析此句')
  link.props.onClick()
  assert.deepEqual(calls, [['你真是人才', '朋友真诚夸奖修好的设备']]); assert.equal(h.requests.length, 1); h.unmount()
})
test('analysis exposes imported context and submits it only after explicit action', () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '你真是人才', initialContext: '朋友真诚夸奖修好的设备', llmConfigured: false })
  assert.equal(h.requests.length, 0)
  assert.equal(h.query('textarea')[1].props.value, '朋友真诚夸奖修好的设备')
  h.query('select')[0].props.onChange({ target: { value: 'rules' } }); h.flush(); h.click('识别句子含义')
  assert.equal(h.requests.length, 1)
  assert.deepEqual(JSON.parse(h.requests[0].options.body), { text: '你真是人才', context: '朋友真诚夸奖修好的设备', mode: 'rules' }); h.unmount()
})
test('reviewed examples default off and the original analyze request is unchanged', () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '人才', llmConfigured: true })
  const checkbox = h.query('input').find(node => node.props.type === 'checkbox')
  assert.equal(checkbox.props.checked, false); assert.equal(checkbox.props.disabled, false)
  h.click('识别句子含义'); assert.deepEqual(JSON.parse(h.requests[0].options.body), { text: '人才', mode: 'auto' }); h.unmount()
})
test('only explicit opt-in sends true and a valid empty reference result stays visibly empty', async () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '人才', llmConfigured: true })
  h.query('input').find(node => node.props.type === 'checkbox').props.onChange({ target: { checked: true } }); h.flush()
  h.click('识别句子含义'); assert.equal(JSON.parse(h.requests[0].options.body).use_reviewed_examples, true)
  await h.resolve(0, { engine: 'llm', model: 'mock-only', warning: '测试渲染夹具', overall_label: 'normal', summary: '仅测试界面，不是真实模型结果', matches: [], request_id: 'mock', reviewed_examples: { enabled: true, snapshot_id: 'ev1-synthetic', status: 'empty', reviewer_kind: 'ai_semantic_reading', examples: [], methodology: '非人工金标', prompt_version: 'meaning-v1.1-reviewed' } })
  assert.ok(h.query('summary').some(node => text(node).includes('本次参考资料 · 0 条')))
  assert.ok(text(h.tree).includes('暂无适用的参考片段')); h.unmount()
})
test('rule mode never sends a previously checked reference authorization', () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '人才', llmConfigured: true })
  h.query('input').find(node => node.props.type === 'checkbox').props.onChange({ target: { checked: true } }); h.flush()
  h.query('select')[0].props.onChange({ target: { value: 'rules' } }); h.flush()
  assert.equal(h.query('input').find(node => node.props.type === 'checkbox').props.disabled, true)
  h.click('识别句子含义'); assert.deepEqual(JSON.parse(h.requests[0].options.body), { text: '人才', mode: 'rules' }); h.unmount()
})
test('analysis replaces context with each selected input including a text-only one', () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '甲', initialContext: '旧语境' })
  h.update({ initialText: '乙', initialContext: '新语境' }); assert.equal(h.query('textarea')[1].props.value, '新语境')
  h.update({ initialText: '乙', initialContext: '' }); assert.equal(h.query('textarea').length, 1)
  h.click('补充上下文'); assert.equal(h.query('textarea')[1].props.value, ''); assert.equal(h.requests.length, 0); h.unmount()
})
test('choosing a standalone sample clears imported context instead of contaminating it', () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '原帖', initialContext: '旧语境' })
  h.click('本义场景'); h.click('补充上下文'); assert.equal(h.query('textarea')[1].props.value, '')
  assert.equal(h.requests.length, 0); h.unmount()
})
test('oversize source context is preserved visibly and never silently truncated or posted', () => {
  const context = '甲'.repeat(3001), h = mount('Analysis.tsx', 'default', { initialText: '人才', initialContext: context })
  assert.equal(h.query('textarea')[1].props.value, context)
  assert.equal(h.query('button').find(item => text(item).includes('识别句子含义')).props.disabled, true)
  h.click('识别句子含义'); assert.equal(h.requests.length, 0); assert.ok(text(h.tree).includes('未自动截断')); h.unmount()
})

test('integration CSS bounds the long lists and scopes responsive layout', async () => {
  const css = await fs.readFile(new URL('../src/semantic-integration.css', import.meta.url), 'utf8')
  for (const expected of ['.semantic-atlas', 'overflow-wrap:anywhere', 'max-height:480px', 'overflow:auto', 'focus-visible', '@media(max-width:600px)']) assert.ok(css.includes(expected))
  assert.ok(!sources['Atlas.tsx'].includes('/overview?')); assert.ok(!sources['Atlas.tsx'].includes('b.weight - a.weight'))
})
