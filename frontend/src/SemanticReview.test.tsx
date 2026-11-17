import { renderToStaticMarkup } from 'react-dom/server'
import { RelationEvidencePanel, SEMANTIC_RELATION_LABELS, WordReviewPanel } from './SemanticReview'
import type { ExternalEvidence, RelationStatus, SavedContext, SemanticRelation, WordReview } from './semantic-review-types'

// Match the project's node:test + TypeScript transpilation approach; no browser,
// installation, production build or API calls. The invocation below provides CJS.
// Node built-ins have local minimal typings so this test does not add @types/node.
declare const require: (name: string) => unknown
declare const __dirname: string
const test = require('node:test') as (name: string, run: () => void) => void
const assert = require('node:assert/strict') as {
  equal: (actual: unknown, expected: unknown, message?: string) => void
  match: (actual: string, expected: RegExp) => void
  doesNotMatch: (actual: string, expected: RegExp) => void
  ok: (actual: unknown, message?: string) => void
}
const fs = require('node:fs') as { readFileSync: (path: string, encoding: string) => string }
const context: SavedContext = {
  source_id: 'test-source', url: 'https://example.test/post/1', excerpt: '仅用于组件测试的冻结正文片段。',
  published_at: '2026-01-01T00:00:00+08:00', published_date_shanghai: '2026-01-01', published_precision: 'day',
  sample_source: 'test fixture', frozen_body_sha256: 'abc-test-hash', frozen_body_chars: 120, excerpt_start: 0, excerpt_end: 22,
  excerpt_is_full_frozen_body: false,
}
const external: ExternalEvidence = {
  url: 'https://example.test/reference', title: '测试外部来源', excerpt: '仅测试摘录，不是词义研究。',
  supported_claim: '只支持测试主张', not_supported: '不支持最早年份或全部语境',
}
const review: WordReview = {
  id: 'fixture-word', reading_summary: '组件测试摘要，不是真实词条的研读结论。', support_status: 'saved_context_support',
  senses: [
    { key: 'literal', meaning: '测试普通义', usage_function: '正常指称' },
    { key: 'quoted', meaning: '测试引用义', usage_function: '元语言讨论' },
    { key: 'other', meaning: '测试第三义项' },
  ], boundary_notes: ['普通义不能自动判为网络义。', '引用攻击表达不等于作者在攻击他人。'],
  proposed_corrections: [{ field: 'definition', proposal: '建议区分普通义。', reason: '仅测试修订理由。' }],
  evidence_reviews: [{ source_id: context.source_id, reading: '普通义反例', reason: '正文用于测试正常指称', supports_sense_keys: ['literal'], context }],
}
const relation: SemanticRelation = {
  id: 'fixture-edge', source: 'fixture-left', target: 'fixture-right', type: 'near_meaning',
  claim: '仅在测试义项下局部相近。', rationale: '测试理由：共享一项特征但不能全语境替换。',
  source_sense: 'left-key', target_sense: 'right-key', source_sense_label: '左侧测试义项', target_sense_label: '右侧测试义项',
  counterexample_or_limit: '不能推出两词同源或完全同义。', confidence: 'medium', status: 'accepted',
  cross_review: { reviewer: 'AI fixture reviewer', decision: 'accepted', reason: '只接受上述限定主张。' }, evidence_details: [context],
}
const word = (patch: Partial<WordReview> = {}, compact = false) => renderToStaticMarkup(<WordReviewPanel review={{ ...review, ...patch }} compact={compact} />)
const edge = (patch: Partial<SemanticRelation> = {}) => renderToStaticMarkup(<RelationEvidencePanel relation={{ ...relation, ...patch }} />)
const text = (html: string) => html.replace(/<[^>]*>/g, '')
const links = (html: string) => html.match(/<a\b[^>]*>/g) ?? []

// Verified PowerShell invocation from frontend: pipe this JS through a literal
// here-string into the mandated Node executable with --input-type=commonjs.
// const fs=require('node:fs'),ts=require('typescript');
// require.extensions['.tsx']=(m,f)=>m._compile(ts.transpileModule(fs.readFileSync(f,'utf8'),{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText,f);
// require.extensions['.css']=()=>{};require('./src/SemanticReview.test.tsx');

test('word summary, distinct senses, usage and scoped support are retained', () => {
  const output = text(word())
  assert.match(output, /组件测试摘要/); assert.match(output, /明确义项（3 项）/)
  assert.match(output, /literal测试普通义语用功能：正常指称/)
  assert.match(output, /quoted测试引用义语用功能：元语言讨论/)
  assert.match(output, /只支持所注明的义项或主张，不代表整词全语境已核实/)
  assert.match(output, /自动研读结果；未标注人工确认的记录不视为人工结论/)
})

test('ordinary meaning boundaries and correction proposals are separate, folded, not applied', () => {
  const html = word(), output = text(html)
  assert.match(output, /普通义不能自动判为网络义/)
  assert.match(output, /引用攻击表达不等于作者在攻击他人/)
  assert.match(output, /原表修订建议（1 条，未改原表）/)
  assert.match(output, /不表示原词表已经修改/)
  assert.match(output, /建议字段：definition建议区分普通义/)
  assert.match(output, /仅测试修订理由/)
  assert.match(html, /<details[^>]*><summary tabindex="0">义项边界/)
  assert.doesNotMatch(html, /<details[^>]*\bopen(?:=|>)/)
})

test('minimal record and catalog-only state invent no senses or evidence', () => {
  const html = renderToStaticMarkup(<WordReviewPanel review={{ id: 'empty-fixture', support_status: 'catalog_only' }} />)
  assert.match(text(html), /所列网络义仍待语境补证/)
  assert.match(text(html), /暂无可展示的已核实证据正文/)
  assert.match(text(html), /尚未提供研读摘要/)
  assert.match(text(html), /未提供分义项记录/)
  assert.equal(links(html).length, 0)
})

test('compact overview count is not mistaken for attached or verified evidence', () => {
  const html = word({ evidence_reviews: undefined, evidence_count: 6 }, true)
  assert.match(text(html), /摘要报告的证据记录数：6；本面板实际附逐源记录：0/)
  assert.match(text(html), /暂无可展示的已核实证据正文/)
  assert.match(html, /sr-compact/)
  assert.match(html, /<ol class="sr-senses" start="1">/)
  assert.match(html, /<summary tabindex="0">展开其余 1 个义项/)
  assert.match(html, /<ol class="sr-senses" start="3">/)
  assert.match(text(html), /测试第三义项/)
  assert.match(html, /<summary tabindex="0">更多用法与来源/)
})

test('source ID with reading and reason never becomes an invented link', () => {
  const html = word({ support_status: 'unresolved', evidence_reviews: [{ source_id: 'only-id', reading: '不足以判断', reason: '没有正文', supports_sense_keys: [] }] })
  assert.match(text(html), /尚未消歧/); assert.match(text(html), /only-id/)
  assert.match(text(html), /不足以判断/); assert.match(text(html), /没有正文/)
  assert.match(text(html), /暂无已附正文/)
  assert.match(text(html), /未注明支持任何义项/)
  assert.equal(links(html).length, 0)
})

test('excerpt, frozen metadata and zero offset are shown without claiming full original text', () => {
  const html = word(), output = text(html)
  assert.match(output, /冻结正文片段，不是完整冻结正文/)
  assert.match(output, /冻结正文自身仍可能被平台截断/)
  assert.match(output, /abc-test-hash/)
  assert.match(output, /片段起始偏移（原记录）0/)
  assert.match(output, /片段结束偏移（原记录）22/)
  assert.match(output, /发表日期（上海）2026-01-01/)
  assert.match(output, /此条支持的义项literal/)
})

test('full frozen body and unknown completeness retain distinct caveats', () => {
  const full = edge({ evidence_details: [{ ...context, excerpt_is_full_frozen_body: true }] })
  assert.match(text(full), /以下为完整冻结正文；冻结正文仍可能被平台截断，不等于原帖完整长文/)
  const unknown = edge({ evidence_details: [{ ...context, excerpt_is_full_frozen_body: undefined }] })
  assert.match(text(unknown), /正文完整性未标注，不能视为完整冻结正文/)
})

test('mismatched source IDs suppress the accidentally attached context', () => {
  const html = word({ evidence_reviews: [{ source_id: 'different-id', reading: 'test', context }] })
  assert.match(text(html), /语境源ID与判读记录不一致/)
  assert.doesNotMatch(text(html), /仅用于组件测试的冻结正文片段/)
  assert.equal(links(html).length, 0)
})

for (const url of ['javascript:alert(1)', 'JaVaScRiPt:alert(1)', 'data:text/html,<script>alert(1)</script>', 'file:///C:/private', 'vbscript:msgbox(1)', '//example.test/path', '/local/path', 'not a url', '', 'https://username@example.test/path', 'http://:password@example.test/path', 'https://user:password@example.test/path', 'https://%75ser:%70ass@example.test/path']) {
  test(`unsafe or missing URL is not linked: ${url}`, () => {
    const html = edge({ evidence_details: [{ ...context, url }], external_evidence: [{ ...external, url }] })
    assert.equal(links(html).length, 0)
    assert.match(text(html), /未提供可用的 HTTP\(S\) 来源链接/)
  })
}

test('HTTP and HTTPS links have noopener noreferrer and new-tab disclosure', () => {
  const html = edge({ evidence_details: [{ ...context, url: 'http://example.test/body' }], external_evidence: [external] })
  assert.equal(links(html).length, 2)
  for (const link of links(html)) { assert.match(link, /href="https?:\/\//); assert.match(link, /target="_blank"/); assert.match(link, /rel="noopener noreferrer"/) }
  assert.match(text(html), /新标签页/)
  assert.match(text(html), /来源链接未作在线可用性核验/)
})

test('external-only evidence is explicit, claim-scoped and not a full-page archive', () => {
  const html = word({ support_status: 'external_evidence_support', evidence_reviews: [], external_evidence: [external] })
  const output = text(html)
  assert.match(output, /外部来源支持（限所注主张）/)
  assert.match(output, /短摘录，不是全页存档/)
  assert.match(output, /只支持测试主张/)
  assert.match(output, /不支持最早年份或全部语境/)
  assert.doesNotMatch(output, /本面板暂无可展示的已核实证据正文/)
})

test('a URL without an excerpt cannot substitute for verified evidence', () => {
  const output = text(edge({ evidence_details: [], external_evidence: [{ url: external.url }] }))
  assert.match(output, /暂无可展示的已核实证据正文/)
  assert.match(output, /未提供外部证据摘录；链接本身不能替代已核实证据/)
  assert.match(output, /未注明；不能由链接推断支持范围/)
})

test('accepted edge shows claim, both senses, rationale, limits and AI reviewer', () => {
  const html = edge(), output = text(html)
  for (const expected of [/已收录/, /仅在测试义项下局部相近/, /left-key/, /right-key/, /左侧测试义项/, /右侧测试义项/, /测试理由/, /不能推出两词同源或完全同义/, /AI fixture reviewer/, /只接受上述限定主张/]) assert.match(output, expected)
  assert.match(output, /记录来源/)
  assert.match(output, /自动研读结果，不代表独立人工验证/)
  assert.doesNotMatch(output, /不是已成立关系。/)
})

for (const status of ['candidate', 'pending', 'rejected', 'downgraded'] as RelationStatus[]) {
  test(`${status} edge cannot masquerade as established or accepted`, () => {
    const html = edge({ status, cross_review: null }), output = text(html)
    assert.match(output, /不是已成立关系/)
    assert.match(output, /不应作为已接受的语义边/)
    assert.match(output, /未提供复核者、决定或理由记录/)
    assert.doesNotMatch(output, /已收录/)
    assert.ok(html.indexOf('不是已成立关系') < html.indexOf('<details'))
  })
}

for (const confidence of ['high', 'medium', 'low'] as const) {
  test(`confidence ${confidence} stays qualitative, never a probability`, () => {
    const output = text(edge({ confidence }))
    assert.match(output, /定性信心：[高中低]/)
    assert.match(output, /是定性判断，不是概率或准确率/)
    assert.doesNotMatch(output, /\d+(?:\.\d+)?%/)
  })
}

test('all ten relation types retain separate labels and missing sense boundaries', () => {
  assert.equal(Object.keys(SEMANTIC_RELATION_LABELS).length, 10)
  for (const type of Object.keys(SEMANTIC_RELATION_LABELS) as SemanticRelation['type'][]) {
    const html = edge({ type, source_sense: null, target_sense: null, source_sense_label: null, target_sense_label: null })
    assert.ok(text(html).includes(SEMANTIC_RELATION_LABELS[type]))
    assert.match(text(html), type === 'duplicate_entry' ? /同词形资料不自动表示同义/ : /未提供限定义项；不能推断全语境关系/)
  }
})

test('construction extension keeps synchronic-only boundary visible before evidence folds', () => {
  for (const status of ['accepted', 'candidate'] as const) {
    const html = edge({ type: 'construction_extension', status })
    const outsideFolds = text(html.split('<details')[0])
    assert.match(outsideFolds, /共时称呼构式/)
    assert.match(outsideFolds, /只分析当前形式与称呼功能/)
    assert.match(outsideFolds, /不表示已核实历史先后或首创/)
    if (status === 'candidate') assert.match(outsideFolds, /不是已成立关系/)
  }
})

test('evaluative application exposes direction and rejects synonymy causation and universal claims', () => {
  for (const status of ['accepted', 'candidate'] as const) {
    const html = edge({ type: 'evaluative_application', status })
    const outsideFolds = text(html.split('<details')[0])
    assert.match(outsideFolds, /语境评价套用/)
    assert.match(outsideFolds, /评价表达 → 被套用标签/)
    assert.match(outsideFolds, /只限已读具体语境/)
    assert.match(outsideFolds, /不是近义、因果或全称事实/)
    if (status === 'candidate') assert.match(outsideFolds, /不是已成立关系/)
  }
})

test('React escapes body, summary, reviewer and external text rather than injecting HTML', () => {
  const attack = '<script>alert("test")</script><img src=x onerror=alert(1)>'
  const html = word({ reading_summary: attack, evidence_reviews: [{ source_id: context.source_id, context: { ...context, excerpt: attack } }], external_evidence: [{ ...external, title: attack, excerpt: attack }] })
  assert.match(html, /&lt;script&gt;/); assert.match(html, /&lt;img/)
  assert.doesNotMatch(html, /<script|<img/)
  const edgeHtml = edge({ cross_review: { reviewer: attack, decision: attack, reason: attack } })
  assert.match(edgeHtml, /&lt;script&gt;/); assert.doesNotMatch(edgeHtml, /<script|<img/)
})

const catalogEvidence: NonNullable<SemanticRelation['catalog_evidence']> = [
  { definition_id: 'fixture-left', quoted_fields: { name: '双端同词形测试', aliases: ['测试别名'], original_meaning: '左条原义原文', current_meaning: '左条现义原文', provenance: { row: 0, verified: false, source: null } } },
  { definition_id: 'fixture-right', quoted_fields: { name: '双端同词形测试', original_meaning: '右条原义原文', current_meaning: '右条现义原文' } },
]

test('duplicate-entry evidence quotes both original rows without claiming natural-corpus support', () => {
  const html = edge({ type: 'duplicate_entry', evidence_details: [], external_evidence: [], catalog_evidence: catalogEvidence }), output = text(html)
  assert.match(html, /<summary tabindex="0">原表字段引用（2 条双端记录）/)
  assert.match(output, /原表词条ID：fixture-left/); assert.match(output, /原表词条ID：fixture-right/)
  for (const field of ['name', 'aliases', 'original_meaning', 'current_meaning', 'provenance']) assert.ok(output.includes(field))
  assert.match(output, /左条原义原文/); assert.match(output, /右条现义原文/); assert.match(output, /测试别名/)
  assert.match(output, /row.*0/s); assert.match(output, /verified.*false/s); assert.match(output, /source.*null/s)
  assert.match(output, /只证明原表有此记录，不证明词义\/起源事实或全部同义/)
  assert.match(output, /原表引用不是已核实的自然语料/)
  assert.match(output, /未附自然语料或外部证据摘录/)
  assert.match(output, /未附冻结语境正文/)
  assert.doesNotMatch(output, /暂无可展示的已核实证据正文/)
  assert.doesNotMatch(html, /<blockquote/); assert.equal(links(html).length, 0)
})

test('mismatched catalog IDs and their original fields are withheld, not counted as evidence', () => {
  const html = edge({ evidence_details: [], catalog_evidence: [{ definition_id: 'foreign-catalog-id', quoted_fields: { name: 'WRONG_ROW_TEXT' } }] }), output = text(html)
  assert.match(output, /1 条原表引用不属于关系双端/)
  assert.match(output, /已隐藏错配ID与字段原文/)
  assert.doesNotMatch(html, /foreign-catalog-id|WRONG_ROW_TEXT/)
  assert.match(output, /暂无可展示的已核实证据正文/)
})

test('mixed catalog references retain the matching endpoint while warning about mismatches', () => {
  const html = edge({ evidence_details: [], catalog_evidence: [catalogEvidence[0], { definition_id: 'foreign-id', quoted_fields: { name: 'HIDDEN_OTHER_ROW' } }] }), output = text(html)
  assert.match(output, /原表字段引用（1 条双端记录）/)
  assert.match(output, /左条原义原文/); assert.match(output, /1 条原表引用不属于关系双端/)
  assert.doesNotMatch(html, /foreign-id|HIDDEN_OTHER_ROW/)
  assert.doesNotMatch(output, /暂无可展示的已核实证据正文/)
})

test('an endpoint ID with no quoted fields does not suppress missing-evidence warning', () => {
  const output = text(edge({ evidence_details: [], catalog_evidence: [{ definition_id: relation.source, quoted_fields: {} }] }))
  assert.match(output, /仅有词条ID不构成字段原文引用/)
  assert.match(output, /暂无可展示的已核实证据正文/)
})

test('catalog keys, strings, nested JSON and source IDs are safely escaped', () => {
  const attack = '<script>alert("catalog")</script><img src=x onerror=alert(1)>'
  const html = edge({ source: attack, evidence_details: [], catalog_evidence: [{ definition_id: attack, quoted_fields: { name: attack, [attack]: { list: [attack] } } }] })
  assert.match(html, /&lt;script&gt;/); assert.match(html, /&lt;img/)
  assert.doesNotMatch(html, /<script|<img/)
  assert.equal(links(html).length, 0)
})

test('catalog evidence never upgrades a pending relation into an accepted semantic edge', () => {
  const output = text(edge({ status: 'pending', evidence_details: [], catalog_evidence: catalogEvidence }))
  assert.match(output, /不是已成立关系/)
  assert.match(output, /原表字段引用/)
  assert.doesNotMatch(output, /已收录/)
})

test('catalog-only support label does not deny separately supplied external evidence', () => {
  const output = text(word({ support_status: 'catalog_only', evidence_reviews: [], external_evidence: [external] }))
  assert.match(output, /所列网络义仍待语境补证/)
  assert.match(output, /测试外部来源/); assert.match(output, /只支持测试主张/)
  assert.match(output, /只支持所注明的义项或主张，不代表整词全语境已核实/)
  assert.doesNotMatch(output, /仅原词表材料/)
})

test('word presentation leads with meaning and keeps provenance in a closed disclosure', () => {
  const html = word(), primary = text(html.split('<details')[0])
  assert.match(primary, /词义与用法/)
  assert.match(primary, /组件测试摘要/)
  assert.doesNotMatch(primary, /AI逐义研读|人类专家审核|已人工复核/)
  assert.match(html, /<summary tabindex="0">资料说明/)
  assert.match(text(html), /未标注人工确认的记录不视为人工结论/)
})

test('relationship explanation integrates the decision reason and limits without a review-only section', () => {
  const html = edge(), primary = text(html.split('<details')[0])
  for (const expected of [/已收录/, /测试理由/, /只接受上述限定主张/, /不能推出两词同源或完全同义/]) assert.match(primary, expected)
  assert.doesNotMatch(primary, /AI fixture reviewer|AI复核|已人工复核/)
  assert.match(html, /<summary tabindex="0">依据与来源/)
  assert.match(text(html), /AI fixture reviewer/)
  assert.doesNotMatch(html, /<summary[^>]*>[^<]*复核身份/)
})

test('native closed details have accessible summaries; CSS is scoped and responsive', () => {
  const html = word() + edge()
  const summaries = html.match(/<summary\b[^>]*>/g) ?? []
  assert.ok(summaries.length > 5)
  summaries.forEach(summary => assert.match(summary, /tabindex="0"/))
  assert.doesNotMatch(html, /<details[^>]*\bopen(?:=|>)/)
  const css = fs.readFileSync(`${__dirname}/semantic-review.css`, 'utf8')
  assert.match(css, /\.semantic-review summary:focus-visible/)
  assert.match(css, /overflow-wrap:anywhere/)
  assert.match(css, /@media\(max-width:600px\)/)
})
