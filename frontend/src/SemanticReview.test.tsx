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
const word = (patch: Partial<WordReview> = {}) => renderToStaticMarkup(<WordReviewPanel review={{ ...review, ...patch }} />)
const edge = (patch: Partial<SemanticRelation> = {}) => renderToStaticMarkup(<RelationEvidencePanel relation={{ ...relation, ...patch }} />)
const text = (html: string) => html.replace(/<[^>]*>/g, '')
const links = (html: string) => html.match(/<a\b[^>]*>/g) ?? []

// Verified PowerShell invocation from frontend: pipe this JS through a literal
// here-string into the mandated Node executable with --input-type=commonjs.
// const fs=require('node:fs'),ts=require('typescript');
// require.extensions['.tsx']=(m,f)=>m._compile(ts.transpileModule(fs.readFileSync(f,'utf8'),{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText,f);
// require.extensions['.css']=()=>{};require('./src/SemanticReview.test.tsx');

test('word summary and distinct senses remain without repeated keys or usage labels', () => {
  const output = text(word())
  assert.match(output, /组件测试摘要/); assert.match(output, /详细用法（3 项）/)
  assert.match(output, /测试普通义/)
  assert.match(output, /测试引用义/)
  assert.doesNotMatch(output, /literal|quoted|语用功能：/)
  assert.doesNotMatch(output, /尚未经独立人工核验|未经人工核验/)
  assert.doesNotMatch(output, /不补造|不能据此|不代表整词/)
})

test('lookup omits review caveats and proposals, preserving the original quotations', () => {
  const excerpt = '原话：不代表，不能说明。'
  const html = word({
    reading_summary: '词义摘要。不能推断起源。',
    evidence_reviews: [{ source_id: context.source_id, reading: '引用', reason: '按原义使用；不能说明频率。', context: { ...context, excerpt } }],
    external_evidence: [{ ...external, supported_claim: '词典记录。不能推断流行度。', excerpt }],
  }), output = text(html)
  assert.match(output, /词义摘要/); assert.match(output, /按原义使用/); assert.match(output, /词典记录/)
  assert.equal(html.split(`<blockquote>${excerpt}</blockquote>`).length - 1, 2)
  assert.doesNotMatch(output, /用法补充|普通义不能自动判为网络义|引用攻击表达不等于作者在攻击他人/)
  assert.doesNotMatch(output, /不能推断|不能说明频率|原表修订建议|建议字段|仅测试修订理由|建议区分普通义/)
  assert.doesNotMatch(html, /<details[^>]*\bopen(?:=|>)/)
})

test('minimal record and catalog-only state invent no senses or evidence', () => {
  const html = renderToStaticMarkup(<WordReviewPanel review={{ id: 'empty-fixture', support_status: 'catalog_only' }} />)
  assert.match(text(html), /待补用例/)
  assert.match(text(html), /暂无来源正文/)
  assert.match(text(html), /暂无词义摘要/)
  assert.doesNotMatch(text(html), /详细用法/)
  assert.equal(links(html).length, 0)
})

test('all senses remain available even without examples', () => {
  const html = word({ evidence_reviews: undefined })
  assert.match(text(html), /暂无来源正文/)
  assert.match(html, /<ol class="sr-senses">/)
  assert.match(html, /<summary tabindex="0">详细用法（3 项）/)
  assert.match(text(html), /测试第三义项/)
})

test('source ID with reading and reason never becomes an invented link', () => {
  const html = word({ support_status: 'unresolved', evidence_reviews: [{ source_id: 'only-id', reading: '不足以判断', reason: '没有正文', supports_sense_keys: [] }] })
  assert.match(text(html), /用法待核对/); assert.match(text(html), /only-id/)
  assert.match(text(html), /不足以判断/); assert.match(text(html), /没有正文/)
  assert.match(text(html), /暂无已附正文/)
  assert.match(text(html), /对应义项：未注明/)
  assert.equal(links(html).length, 0)
})

test('excerpt, frozen metadata and zero offset are shown without claiming full original text', () => {
  const html = word(), output = text(html)
  assert.match(output, /保存的正文片段/)
  assert.doesNotMatch(output, /平台可能截断/)
  assert.match(output, /abc-test-hash/)
  assert.match(output, /片段起始偏移（原记录）0/)
  assert.match(output, /片段结束偏移（原记录）22/)
  assert.match(output, /发表日期（上海）2026-01-01/)
  assert.match(output, /对应义项：测试普通义/)
})

test('source labels distinguish a full saved body from an unmarked one', () => {
  const full = edge({ evidence_details: [{ ...context, excerpt_is_full_frozen_body: true }] })
  assert.match(text(full), /保存的正文全文/)
  const unknown = edge({ evidence_details: [{ ...context, excerpt_is_full_frozen_body: undefined }] })
  assert.match(text(unknown), /保存的正文/)
  assert.doesNotMatch(text(unknown), /全文|片段（|完整性未知/)
})

test('mismatched source IDs suppress the accidentally attached context', () => {
  const html = word({ evidence_reviews: [{ source_id: 'different-id', reading: 'test', context }] })
  assert.match(text(html), /来源记录不匹配，正文暂不可用/)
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
})

test('external-only evidence is explicit, claim-scoped and not a full-page archive', () => {
  const html = word({ support_status: 'external_evidence_support', evidence_reviews: [], external_evidence: [external] })
  const output = text(html)
  assert.match(output, /附外部资料/)
  assert.match(output, /以下为外部来源摘录/)
  assert.match(output, /只支持测试主张/)
  assert.doesNotMatch(output, /适用范围之外|不支持最早年份或全部语境/)
  assert.doesNotMatch(output, /暂无来源正文/)
})

test('a URL without an excerpt cannot substitute for verified evidence', () => {
  const output = text(edge({ evidence_details: [], external_evidence: [{ url: external.url }] }))
  assert.match(output, /暂无来源正文/)
  assert.match(output, /暂无来源摘录/)
  assert.match(output, /支持的具体主张未注明/)
})

test('accepted relation shows claim, both senses, rationale and reviewer without review caveats', () => {
  const html = edge(), output = text(html)
  for (const expected of [/已收录/, /仅在测试义项下局部相近/, /left-key/, /right-key/, /左侧测试义项/, /右侧测试义项/, /测试理由/, /AI fixture reviewer/]) assert.match(output, expected)
  assert.doesNotMatch(output, /不能推出两词同源或完全同义|只接受上述限定主张/)
  assert.match(output, /记录来源/)
  assert.doesNotMatch(output, /尚未经独立人工核验|未经人工核验/)
  assert.doesNotMatch(output, /关系尚未收录/)
})

for (const status of ['candidate', 'pending', 'rejected', 'downgraded'] as RelationStatus[]) {
  test(`${status} edge cannot masquerade as established or accepted`, () => {
    const html = edge({ status, cross_review: null }), output = text(html)
    assert.match(output, /关系尚未收录/)
    assert.match(output, /当前状态/)
    assert.match(output, /暂无复核记录/)
    assert.doesNotMatch(output, /已收录/)
    assert.ok(html.indexOf('关系尚未收录') < html.indexOf('<details'))
  })
}

for (const confidence of ['high', 'medium', 'low'] as const) {
  test(`confidence ${confidence} stays qualitative, never a probability`, () => {
    const output = text(edge({ confidence }))
    assert.match(output, /定性信心：[高中低]/)
    assert.doesNotMatch(output, /概率|准确率/)
    assert.doesNotMatch(output, /\d+(?:\.\d+)?%/)
  })
}

test('all ten relation types retain separate labels and missing sense boundaries', () => {
  assert.equal(Object.keys(SEMANTIC_RELATION_LABELS).length, 10)
  for (const type of Object.keys(SEMANTIC_RELATION_LABELS) as SemanticRelation['type'][]) {
    const html = edge({ type, source_sense: null, target_sense: null, source_sense_label: null, target_sense_label: null })
    assert.ok(text(html).includes(SEMANTIC_RELATION_LABELS[type]))
    assert.match(text(html), type === 'duplicate_entry' ? /同词形记录/ : /未注明义项/)
  }
})

test('construction extension keeps synchronic-only boundary visible before evidence folds', () => {
  for (const status of ['accepted', 'candidate'] as const) {
    const html = edge({ type: 'construction_extension', status })
    const outsideFolds = text(html.split('<details')[0])
    assert.match(outsideFolds, /共时称呼构式/)
    assert.match(outsideFolds, /核心称呼进入另一表达框架/)
    assert.doesNotMatch(outsideFolds, /不表示已核实/)
    if (status === 'candidate') assert.match(outsideFolds, /关系尚未收录/)
  }
})

test('evaluative application exposes direction and rejects synonymy causation and universal claims', () => {
  for (const status of ['accepted', 'candidate'] as const) {
    const html = edge({ type: 'evaluative_application', status })
    const outsideFolds = text(html.split('<details')[0])
    assert.match(outsideFolds, /语境评价套用/)
    assert.match(outsideFolds, /评价表达 → 被套用标签/)
    assert.match(outsideFolds, /适用于所附语境/)
    assert.doesNotMatch(outsideFolds, /不是近义、因果或全称事实/)
    if (status === 'candidate') assert.match(outsideFolds, /关系尚未收录/)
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
  assert.match(output, /以下引用原始词表字段/)
  assert.match(output, /已附原词表引用，暂无语料摘录/)
  assert.match(output, /暂无保存的语境正文/)
  assert.doesNotMatch(output, /暂无来源正文/)
  assert.doesNotMatch(html, /<blockquote/); assert.equal(links(html).length, 0)
})

test('mismatched catalog IDs and their original fields are withheld, not counted as evidence', () => {
  const html = edge({ evidence_details: [], catalog_evidence: [{ definition_id: 'foreign-catalog-id', quoted_fields: { name: 'WRONG_ROW_TEXT' } }] }), output = text(html)
  assert.match(output, /1 条原表引用不属于关系双端/)
  assert.match(output, /已隐藏错配ID与字段原文/)
  assert.doesNotMatch(html, /foreign-catalog-id|WRONG_ROW_TEXT/)
  assert.match(output, /暂无来源正文/)
})

test('mixed catalog references retain the matching endpoint while warning about mismatches', () => {
  const html = edge({ evidence_details: [], catalog_evidence: [catalogEvidence[0], { definition_id: 'foreign-id', quoted_fields: { name: 'HIDDEN_OTHER_ROW' } }] }), output = text(html)
  assert.match(output, /原表字段引用（1 条双端记录）/)
  assert.match(output, /左条原义原文/); assert.match(output, /1 条原表引用不属于关系双端/)
  assert.doesNotMatch(html, /foreign-id|HIDDEN_OTHER_ROW/)
  assert.doesNotMatch(output, /暂无来源正文/)
})

test('an endpoint ID with no quoted fields does not suppress missing-evidence warning', () => {
  const output = text(edge({ evidence_details: [], catalog_evidence: [{ definition_id: relation.source, quoted_fields: {} }] }))
  assert.match(output, /未提供字段原文/)
  assert.match(output, /暂无来源正文/)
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
  assert.match(output, /关系尚未收录/)
  assert.match(output, /原表字段引用/)
  assert.doesNotMatch(output, /已收录/)
})

test('catalog-only support label does not deny separately supplied external evidence', () => {
  const output = text(word({ support_status: 'catalog_only', evidence_reviews: [], external_evidence: [external] }))
  assert.match(output, /待补用例/)
  assert.match(output, /测试外部来源/); assert.match(output, /只支持测试主张/)
  assert.doesNotMatch(output, /尚未经独立人工核验|未经人工核验/)
  assert.doesNotMatch(output, /仅原词表材料/)
})

test('word presentation leads with meaning and keeps provenance in a closed disclosure', () => {
  const html = word(), primary = text(html.split('<details')[0])
  assert.match(primary, /词义与用法/)
  assert.match(primary, /组件测试摘要/)
  assert.doesNotMatch(primary, /AI逐义研读|人类专家审核|已人工复核/)
  assert.match(html, /<summary tabindex="0">资料说明/)
  assert.doesNotMatch(text(html), /尚未经独立人工核验|未经人工核验/)
})

test('review explanations omit caveats without filtering source quotations', () => {
  const html = edge({
    claim: '两词同形；不能推断同源。', rationale: '资料同形，不代表同义。',
    source_sense_label: '左侧义项；不能说明出现频率。',
    catalog_evidence: [{ definition_id: relation.source, quoted_fields: { original_meaning: '原表：不代表同源。' } }],
  })
  const output = text(html)
  assert.match(output, /两词同形。/); assert.match(output, /资料同形。/); assert.match(output, /左侧义项。/)
  assert.match(output, /原表：不代表同源。/)
  assert.doesNotMatch(output, /不能推断同源|不代表同义|不能说明出现频率/)
})

test('relationship explanation and provenance are separate closed disclosures', () => {
  const html = edge(), primary = text(html.split('<details')[0])
  for (const expected of [/已收录/, /仅在测试义项下局部相近/, /左侧测试义项/, /右侧测试义项/]) assert.match(primary, expected)
  assert.match(html, /<summary tabindex="0">关系解读/)
  assert.match(text(html), /测试理由/)
  assert.doesNotMatch(primary, /AI fixture reviewer|AI复核|已人工复核/)
  assert.match(html, /<summary tabindex="0">依据与来源/)
  assert.match(text(html), /AI fixture reviewer/)
  assert.doesNotMatch(html, /<summary[^>]*>[^<]*复核身份/)
})

test('empty states stay brief without process disclaimers or fabricated content', () => {
  const html = word({ reading_summary: '', senses: [], boundary_notes: [], proposed_corrections: [], evidence_reviews: [] })
    + edge({ evidence_details: [], external_evidence: [], catalog_evidence: [], source_sense: null, target_sense: null, source_sense_label: null, target_sense_label: null, counterexample_or_limit: '' })
  assert.match(text(html), /暂无词义摘要/)
  assert.match(text(html), /暂无来源正文/)
  assert.doesNotMatch(text(html), /不补造|不补写|不能推断|不能据此|不代表整词|不表示其他记录|状态标签不能替代/)
  assert.equal(links(html).length, 0)
  assert.doesNotMatch(html, /<blockquote/)
})

test('display introductions cover every source row without changing the archived review', () => {
  const catalog = JSON.parse(fs.readFileSync(`${__dirname}/../../data/catalog.json`, 'utf8')) as { id: string }[]
  const raw = JSON.parse(fs.readFileSync(`${__dirname}/../../data/semantic_review.json`, 'utf8')) as { definition_reviews: WordReview[] }
  assert.equal(catalog.length, 150)
  for (const { id } of catalog) {
    const original = raw.definition_reviews.find(item => item.id === id)
    assert.ok(original)
    const before = JSON.stringify(original)
    const html = renderToStaticMarkup(<WordReviewPanel review={original!} />)
    const primary = text(html.split('<details')[0])
    assert.doesNotMatch(primary, /本包|主包|逐源|逐条复读|不能据此|不补造/)
    assert.ok(primary.length < 180, `${id}: introduction stays brief`)
    assert.doesNotMatch(text(html.replace(/<blockquote\b[^>]*>.*?<\/blockquote>/gs, '')), /原始整理摘要|不能说明|不能推断|不代表|不能据此|不能证明/)
    assert.equal(JSON.stringify(original), before)
  }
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
