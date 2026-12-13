import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const files = ['word-introductions.ts', 'api.ts', 'ui.tsx', 'SemanticReview.tsx', 'SemanticReviewIntegration.tsx', 'Catalog.tsx', 'AnalysisComparison.tsx', 'Analysis.tsx']
const sources = Object.fromEntries(await Promise.all(files.map(async name => [name, await fs.readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')])))
const compiled = Object.fromEntries(files.map(name => [name, ts.transpileModule(sources[name], { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText]))
const nodes = value => value == null || typeof value !== 'object' ? [] : Array.isArray(value) ? value.flatMap(nodes) : [value, ...nodes(value.props?.children)]
const text = value => value == null ? '' : typeof value !== 'object' ? String(value) : Array.isArray(value) ? value.map(text).join('') : text(value.props?.children)
const meta = { status: 'ready' }
const word = (id = 'a') => ({ id, reading_summary: `${id}分义摘要`, senses: [{ key: 'ordinary', meaning: `${id}普通义` }], support_status: 'unresolved', evidence_reviews: [], proposed_corrections: [] })
const relation = (patch = {}) => ({ id: 'ab', source: 'a', target: 'b', type: 'near_meaning', status: 'accepted', source_sense: 'ordinary', target_sense: 'ordinary', claim: '限局部场合的关联', rationale: '研读理由', counterexample_or_limit: '不泛化到全部义项', confidence: 'medium', cross_review: { reviewer: 'AI复核', decision: 'accepted', reason: '保留主张边界' }, ...patch })
const detail = (id = 'a', patch = {}) => ({ meme: { id, name: `词${id}`, category: '甲', original_meaning: `原始${id}`, current_meaning: `旧表${id}`, aliases: ['原表别名'], stats: { mentions: 2, heat_score: null, interactions: null }, provenance: { file: '原表.xlsx', sheet: '词表', row: 2 }, source_status: '原始记录', mechanism: '原表机制', risk_note: '原表边界' }, review: word(id), review_meta: meta, examples: [], relations: [relation()], ...patch })

// Emulated hooks execute real components, useApi and transport with deferred GETs.
function mount(entry, exportName, initialProps = {}) {
  const state = [], effects = [], requests = [], timers = new Map()
  let cursor = 0, dirty = false, alive = true, tree, timerId = 0
  let props = { mode: 'real', revision: 0, focusId: null, onMeme() {}, onAnalyze() {}, onData() {}, onAtlas() {}, onClose() {}, ...initialProps }
  const hooks = {
    useState(initial) { const i = cursor++; if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial; return [state[i], update => { if (!alive) return; const next = typeof update === 'function' ? update(state[i]) : update; if (!Object.is(next, state[i])) { state[i] = next; dirty = true } }] },
    useRef(initial) { const i = cursor++; if (!(i in state)) state[i] = { current: initial }; return state[i] },
    useMemo(run, deps) { const i = cursor++, previous = state[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) state[i] = { value: run(), deps }; return state[i].value },
    useCallback(run, deps) { return hooks.useMemo(() => run, deps) },
    useEffect(run, deps) { const i = cursor++, previous = effects[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) effects[i] = { run, deps, pending: true, cleanup: previous?.cleanup } },
  }
  const window = { addEventListener() {}, removeEventListener() {}, setTimeout(fn, delay) { const id = ++timerId; timers.set(id, { fn, delay }); return id }, clearTimeout(id) { timers.delete(id) } }
  const fetch = (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve, reject }))
  const jsx = (type, props, key) => ({ type, props, key })
  const markers = new Proxy({}, { get: (_, key) => `marker-${String(key)}` })
  const modules = {
    './comparison.css': {}, './Select': { default: 'select' }, './WorkspaceTabs': { default: 'workspace-tabs' }, './TiebaAnnual': { default: 'tieba-annual' }, './catalog-workspace.css': {},
    react: { ...hooks, lazy: () => 'chart-canvas', Suspense: 'suspense' }, 'react/jsx-runtime': { jsx, jsxs: jsx, Fragment: 'fragment' }, 'react-dom': { createPortal: value => value }, 'lucide-react': markers,
    './semantic-review.css': {}, './semantic-integration.css': {}, './CorpusEvidence': { CorpusEvidencePanel: 'corpus-evidence', CorpusWordEvidence: 'corpus-word-evidence', CorpusRelationCandidates: 'corpus-pair-evidence' },
    './Annual': { default: 'annual' }, './useCatalogReads': { useCatalogReads: () => ({ catalog: { data: null, loading: true, error: '' }, overview: { data: null }, onAnnualUpdated() {} }) },
  }
  function load(name) {
    const exports = {}
    new Function('require', 'exports', 'window', 'document', 'fetch', compiled[name])(dependency => { assert.ok(dependency in modules, dependency); return modules[dependency] }, exports, window, {}, fetch)
    return exports
  }
  modules['./word-introductions'] = load('word-introductions.ts')
  modules['./api'] = load('api.ts'); modules['./ui'] = load('ui.tsx'); modules['./SemanticReview'] = load('SemanticReview.tsx'); modules['./SemanticReviewIntegration'] = load('SemanticReviewIntegration.tsx')
  modules['./AnalysisComparison'] = load('AnalysisComparison.tsx')
  const exports = entry === 'SemanticReviewIntegration.tsx' ? modules['./SemanticReviewIntegration'] : load(entry)
  function flush() {
    if (!alive) return
    let rounds = 0
    do {
      assert.ok(rounds++ < 30, 'render/effect cycle settles')
      cursor = 0; dirty = false; tree = exports[exportName](props)
      for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() }
    } while (dirty)
  }
  async function settle() { await new Promise(resolve => setImmediate(resolve)); flush() }
  flush()
  return { requests, modules, helpers: modules['./SemanticReviewIntegration'], get tree() { return tree }, flush,
    query(type) { return nodes(tree).filter(node => node.type === type) },
    find(type) { return nodes(tree).find(node => node.type === type) },
    update(patch) { props = { ...props, ...patch }; flush() },
    click(label) { const button = nodes(tree).find(node => node.type === 'button' && text(node).includes(label)); assert.ok(button, label); button.props.onClick(); flush() },
    async resolve(index, body, status = 200) { assert.ok(requests[index]); requests[index].resolve({ ok: status >= 200 && status < 300, status, headers: { get: () => 'application/json' }, json: async () => body }); await settle() },
    async reject(index) { requests[index].reject(new Error('offline')); await settle() },
    unmount() { alive = false; effects.forEach(effect => effect?.cleanup?.()) },
  }
}

test('catalog relations show only reviewed records matching this entry and retain evidence folds', () => {
  const h = mount('SemanticReviewIntegration.tsx', 'ReviewedRelations', { id: 'a', meta, links: [relation(), relation({ id: 'other', source: 'q', target: 'z' }), relation({ id: 'bad', status: 'pending' })] })
  const panel = h.modules['./SemanticReview'].RelationEvidencePanel
  assert.equal(h.query(panel).length, 1)
  assert.equal(h.find(panel).props.relation.claim, '限局部场合的关联')
  assert.equal(h.find('summary').props.tabIndex, 0)
  assert.equal(h.find('details').props.open, undefined)
  for (const type of Object.keys(h.modules['./SemanticReview'].SEMANTIC_RELATION_LABELS)) {
    h.update({ id: 'b', links: [relation({ type })] })
    assert.equal(h.find(panel).props.relation.type, type)
  }
  h.unmount()
})

test('unreviewed, malformed and unknown catalog relations are withheld', () => {
  const h = mount('SemanticReviewIntegration.tsx', 'ReviewedRelations', { id: 'a', meta })
  const patches = [
    ...['candidate', 'pending', 'rejected', 'downgraded', undefined, null, 'ACCEPTED', 'unknown', 1].map(status => ({ status })),
    ...['cooccurrence', 'shared_mechanism', 'variant', 'toString', 'made_up'].map(type => ({ type })),
    { cross_review: null }, { cross_review: { decision: 'rejected' } }, { claim: '' }, { rationale: null }, { confidence: '90%' }, { source: null }, { target: { id: 'b' } },
  ]
  h.update({ links: patches.map(relation) })
  assert.equal(h.query(h.modules['./SemanticReview'].RelationEvidencePanel).length, 0)
  assert.match(text(h.tree), /暂无收录关系/)
  h.unmount()
})

test('demo and unconfirmed review states expose neither reviews nor relations nor process messages', () => {
  const h = mount('SemanticReviewIntegration.tsx', 'EmbeddedWordReview', { id: 'a', review: word(), meta })
  for (const status of ['unavailable', 'invalid', 'real_only', undefined, 'ready-ish', 'ready']) {
    const state = { mode: status === 'ready' ? 'demo' : 'real', meta: { status, message: '不能推断' } }
    h.update(state)
    assert.equal(h.find(h.modules['./SemanticReview'].WordReviewPanel), undefined)
    assert.equal(h.tree.props.role, 'status')
    assert.doesNotMatch(text(h.tree), /不能推断/)
    const result = h.helpers.ReviewedRelations({ id: 'a', links: [relation()], ...state })
    assert.ok(!nodes(result).some(item => item.type === h.modules['./SemanticReview'].RelationEvidencePanel))
  }
  assert.equal(h.requests.length, 0)
  h.unmount()
})

test('ready, absent and wrong-id word payloads stay distinct without a second request', () => {
  const h = mount('SemanticReviewIntegration.tsx', 'EmbeddedWordReview', { id: 'a', review: word(), meta })
  const panel = h.modules['./SemanticReview'].WordReviewPanel
  assert.equal(h.find(panel).props.review.id, 'a')
  for (const review of [null, word('b'), { ...word(), senses: [] }, { ...word(), support_status: 'accepted' }]) {
    h.update({ review })
    assert.equal(h.find(panel), undefined)
    assert.match(text(h.tree), /此词条资料暂不可用/)
  }
  assert.equal(h.requests.length, 0)
  h.unmount()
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
test('legacy catalog sample links also reject credentials and active schemes', async () => {
  const h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a' }), urls = ['https://user:secret@example.test/x', 'javascript:alert(1)', 'https://example.test/safe']
  await h.resolve(0, detail('a', { examples: urls.map(url => ({ url, text: '引用并非攻击', platform: 'wb', published_at: '2026-01-01', data_mode: 'real' })) }))
  assert.deepEqual(h.query('a').map(item => item.props.href), ['https://example.test/safe']); h.unmount()
})
test('catalog focus immediately requests detail even while the catalog is loading', async () => {
  const page = mount('Catalog.tsx', 'default', { focusId: 'a', clearFocus() {} })
  const drawer = nodes(page.tree).find(n => n.type?.name === 'MemeDrawer')
  assert.equal(drawer.props.id, 'a')
  assert.ok(!Object.hasOwn(drawer.props, 'enabled'))
  const h = mount('Catalog.tsx', 'MemeDrawer', drawer.props)
  assert.deepEqual(h.requests.map(request => request.url), ['/api/memes/a?data_mode=real'])
  await h.resolve(0, detail())
  assert.equal(h.find(h.helpers.EmbeddedWordReview).props.id, 'a')
  h.unmount(); page.unmount()
})
test('a research citation opens the requested definition directly on its original examples', async () => {
  const page = mount('Catalog.tsx', 'default', { focusId: 'a', focusExamples: true, clearFocus() {} })
  const drawer = nodes(page.tree).find(n => n.type?.name === 'MemeDrawer')
  const h = mount('Catalog.tsx', 'MemeDrawer', drawer.props)
  await h.resolve(0, detail('a'))
  assert.equal(h.query('workspace-tabs')[0].props.value, 'examples')
  assert.equal(h.find(h.modules['./CorpusEvidence'].CorpusWordEvidence).props.id, 'a')
  h.unmount(); page.unmount()
})
test('catalog detail offers an explicit retry after a failed lookup', async () => {
  const h = mount('Catalog.tsx', 'MemeDrawer', { id: 'a' })
  await h.resolve(0, { detail: '未找到词条' }, 404)
  const error = h.find(h.modules['./ui'].ErrorState)
  assert.match(error.props.message, /未找到词条/)
  error.props.retry(); h.flush()
  assert.equal(h.requests.length, 2)
  await h.reject(1)
  assert.ok(h.find(h.modules['./ui'].ErrorState))
  assert.equal(h.find(h.helpers.EmbeddedWordReview), undefined)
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
  h.click('识别句子含义'); assert.equal(h.requests.length, 0); assert.ok(text(h.tree).includes('请编辑后再提交')); h.unmount()
})

test('comparison is explicit and previous output clears after editing', async () => {
  const h = mount('Analysis.tsx', 'default', { initialText: '人才', initialContext: '反话', llmConfigured: true })
  assert.equal(h.requests.length, 0)
  h.click('运行同句对比')
  assert.equal(h.requests[0].url, '/api/analyze/compare')
  assert.deepEqual(JSON.parse(h.requests[0].options.body), { text: '人才', context: '反话' })
  await h.resolve(0, { text: '人才', context: '反话', columns: [] })
  assert.equal(h.query(h.modules['./AnalysisComparison'].default).length, 1)
  h.query('textarea')[0].props.onChange({target: { value: '新原句' }}); h.flush()
  assert.equal(h.query(h.modules['./AnalysisComparison'].default).length, 0)
  h.unmount()
})
