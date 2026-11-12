import type { ReactNode } from 'react'
import type { CatalogEvidence, ExternalEvidence, ReviewSupportStatus, SavedContext, SemanticRelation, SemanticRelationType, WordReview, WordSense } from './semantic-review-types'
import './semantic-review.css'
import { CorpusRelationCandidates } from './CorpusEvidence'

export const SEMANTIC_RELATION_LABELS: Record<SemanticRelationType, string> = {
  duplicate_entry: '同词形资料', lexical_variant: '词形变体', shared_referent: '同一指称', near_meaning: '局部语义近似',
  contextual_contrast: '语境对照', derived_expression: '衍生表达', shared_origin: '共同来源', paired_quotation: '成组引用',
  construction_extension: '共时称呼构式', evaluative_application: '语境评价套用',
}
const SUPPORT_LABELS: Record<ReviewSupportStatus, string> = {
  saved_context_support: '冻结语境支持（限所注义项）', catalog_only: '所列网络义仍待语境补证',
  unresolved: '尚未消歧 / 依据不足', external_evidence_support: '外部来源支持（限所注主张）',
}
const STATUS_LABELS = {
  accepted: 'AI复核接受', candidate: '候选 · 尚未通过复核', pending: '待核 · 尚未确定',
  rejected: '已拒绝 · 不作为成立关系', downgraded: '已降级 · 不作为成立关系',
}
const hasText = (value?: string | null) => Boolean(value?.trim())

/** Never resolve relative URLs against the application or create links from source IDs. */
function httpUrl(value?: string | null) {
  if (!value) return undefined
  try {
    const url = new URL(value)
    return (url.protocol === 'http:' || url.protocol === 'https:') && !url.username && !url.password ? url.href : undefined
  } catch { return undefined }
}
function SourceLink({ url, label }: { url?: string | null; label: string }) {
  const href = httpUrl(url)
  return href ? <a href={href} target="_blank" rel="noopener noreferrer">{label}（新标签页）</a> : <span className="sr-note">未提供可用的 HTTP(S) 来源链接</span>
}
function Fold({ title, children }: { title: string; children: ReactNode }) {
  // Explicit tabindex also lets the existing parent Modal focus trap discover summaries.
  return <details className="sr-fold"><summary tabIndex={0}>{title}</summary><div className="sr-fold-body">{children}</div></details>
}
function IdentityNote() {
  return <p className="sr-note">AI逐义研读与逐边复核，不是人类专家审核；未测得语义准确率。</p>
}
function ContextCaution() {
  return <p className="sr-note">引用或元语言讨论不等于作者在攻击；不能仅凭词形推断作者意图。来源链接未作在线可用性核验。</p>
}
function SavedEvidence({ context }: { context: SavedContext }) {
  const body = hasText(context.excerpt)
  const metadata = [
    ['发表时间（原记录）', context.published_at], ['发表日期（上海）', context.published_date_shanghai],
    ['发表精度', context.published_precision], ['样本来源标记', context.sample_source],
    ['完整冻结正文 SHA256', context.frozen_body_sha256], ['完整冻结正文字符数', context.frozen_body_chars],
    ['片段起始偏移（原记录）', context.excerpt_start], ['片段结束偏移（原记录）', context.excerpt_end],
  ].filter(([, value]) => value !== undefined && value !== null && value !== '')
  return <div className="sr-evidence">
    <p className="sr-note">源ID：<code>{context.source_id || '未提供'}</code></p>
    {body ? <>
      <p className="sr-note">{context.excerpt_is_full_frozen_body === true
        ? '以下为完整冻结正文；冻结正文仍可能被平台截断，不等于原帖完整长文。'
        : context.excerpt_is_full_frozen_body === false
          ? '以下为冻结正文片段，不是完整冻结正文；冻结正文自身仍可能被平台截断。'
          : '正文完整性未标注，不能视为完整冻结正文；冻结正文仍可能被平台截断。'}</p>
      <blockquote>{context.excerpt}</blockquote>
    </> : <p className="sr-notice">暂无正文；仅保留来源标识或元信息，不补造例句。</p>}
    <SourceLink url={context.url} label="打开语境来源" />
    {metadata.length > 0 && <Fold title="来源与冻结校验信息"><dl className="sr-facts">{metadata.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></Fold>}
  </div>
}
function ExternalEvidenceList({ evidence }: { evidence: ExternalEvidence[] }) {
  if (!evidence.length) return null
  return <Fold title={`外部证据（${evidence.length} 条）`}>
    <p className="sr-note">外部来源短摘录，不是全页存档；只支持各条注明的主张。</p>
    {evidence.map((item, index) => <article className="sr-evidence" key={`${item.url || 'missing'}-${index}`}>
      <h4>{item.title || '未提供来源标题'}</h4>
      {hasText(item.excerpt) ? <blockquote>{item.excerpt}</blockquote> : <p className="sr-notice">未提供外部证据摘录；链接本身不能替代已核实证据。</p>}
      <dl className="sr-facts"><div><dt>支持的具体主张</dt><dd>{item.supported_claim || '未注明；不能由链接推断支持范围。'}</dd></div>
        {item.not_supported && <div><dt>此来源不能支持</dt><dd>{item.not_supported}</dd></div>}
      </dl>
      <SourceLink url={item.url} label="打开外部来源" />
    </article>)}
  </Fold>
}
function CatalogEvidenceList({ evidence, mismatched }: { evidence: CatalogEvidence[]; mismatched: number }) {
  if (!evidence.length && !mismatched) return null
  return <Fold title={`原表字段引用（${evidence.length} 条双端记录）`}>
    <p className="sr-note">只证明原表有此记录，不证明词义/起源事实或全部同义。原表引用不是已核实的自然语料；字符串按原文展示，其他字段值以 JSON 展示，原表未被修改。</p>
    {mismatched > 0 && <p className="sr-notice" role="note">有 {mismatched} 条原表引用不属于关系双端，已隐藏错配ID与字段原文。</p>}
    {evidence.map((item, index) => <article className="sr-evidence" key={`${item.definition_id}-${index}`}>
      <h4>原表词条ID：<code>{item.definition_id}</code></h4>
      {Object.keys(item.quoted_fields ?? {}).length > 0 ? <dl className="sr-facts">{Object.entries(item.quoted_fields).map(([field, value]) => <div key={field}>
        <dt><code>{field}</code></dt><dd>{typeof value === 'string' ? value : JSON.stringify(value, null, 2)}</dd>
      </div>)}</dl> : <p className="sr-note">未提供可展示的原表字段；仅有词条ID不构成字段原文引用。</p>}
    </article>)}
  </Fold>
}
function SenseList({ senses, start = 1 }: { senses: WordSense[]; start?: number }) {
  return <ol className="sr-senses" start={start}>{senses.map((sense, index) => <li key={`${sense.key}-${index}`}>
    <code>{sense.key || '未提供义项key'}</code><p>{sense.meaning || '未提供义项释义。'}</p>
    {sense.usage_function && <p className="sr-note">语用功能：{sense.usage_function}</p>}
  </li>)}</ol>
}
function WordDetails({ review }: { review: WordReview }) {
  const boundaries = review.boundary_notes ?? [], corrections = review.proposed_corrections ?? []
  const evidence = review.evidence_reviews ?? [], external = review.external_evidence ?? []
  return <>
    <Fold title={`义项边界与常见误判（${boundaries.length} 条）`}>
      {boundaries.length ? <ul className="sr-list">{boundaries.map((note, index) => <li key={index}>{note}</li>)}</ul> : <p className="sr-note">未提供边界说明；不表示此词没有歧义。</p>}
    </Fold>
    <Fold title={`原表修订建议（${corrections.length} 条，未改原表）`}>
      <p className="sr-note">以下只是另列的AI修订建议及理由，不表示原词表已经修改。</p>
      {corrections.length ? corrections.map((item, index) => <article className="sr-evidence" key={`${item.field}-${index}`}>
        <h4>建议字段：{item.field}</h4><p>{item.proposal}</p><p className="sr-note">理由：{item.reason || '未提供修订理由。'}</p>
      </article>) : <p className="sr-note">未提供修订建议，不等于原表已获证实。</p>}
    </Fold>
    <Fold title={`逐源判读与冻结语境（${evidence.length} 条已提供记录）`}>
      <ContextCaution />
      {evidence.length ? evidence.map((item, index) => <article className="sr-evidence" key={`${item.source_id}-${index}`}>
        <h4>判读来源：<code>{item.source_id || '未提供'}</code></h4>
        <dl className="sr-facts"><div><dt>判读</dt><dd>{item.reading || '未提供判读。'}</dd></div><div><dt>理由</dt><dd>{item.reason || '未提供判读理由。'}</dd></div>
          <div><dt>此条支持的义项</dt><dd>{item.supports_sense_keys?.length ? item.supports_sense_keys.join('、') : '未注明支持任何义项；可能是反例或不足以判断。'}</dd></div>
        </dl>
        {item.context && item.context.source_id === item.source_id ? <SavedEvidence context={item.context} />
          : <p className="sr-notice">{item.context ? '语境源ID与判读记录不一致，未展示错配正文。' : '暂无已附正文；仅有源ID与判读记录，不补造来源链接或例句。'}</p>}
      </article>) : <p className="sr-note">本面板未提供逐源判读正文；不能据此补出已核实证据。</p>}
    </Fold>
    <ExternalEvidenceList evidence={external} />
  </>
}

export function WordReviewPanel({ review, compact = false }: { review: WordReview; compact?: boolean }) {
  const senses = review.senses ?? [], evidence = review.evidence_reviews ?? [], external = review.external_evidence ?? []
  const hasBody = evidence.some(item => item.context?.source_id === item.source_id && hasText(item.context?.excerpt)) || external.some(item => hasText(item.excerpt))
  return <section className={`semantic-review${compact ? ' sr-compact' : ''}`} aria-label={`${review.id} 的AI逐义研读`}>
    <div className="sr-header"><h3>逐义研读 <code>{review.id}</code></h3><span className="sr-badge">{review.support_status ? SUPPORT_LABELS[review.support_status] || '证据状态未识别' : '证据状态未提供'}</span></div>
    <IdentityNote />
    <p className="sr-summary">{review.reading_summary || '尚未提供研读摘要，不补写词义结论。'}</p>
    <p className="sr-note">证据状态来自研读稿，只支持所注明的义项或主张，不代表整词全语境已核实；判读条数不等于语义频率或支持强度。</p>
    {review.evidence_count != null && <p className="sr-note">摘要报告的证据记录数：{review.evidence_count}；本面板实际附逐源记录：{evidence.length}。计数不替代证据正文。</p>}
    {!hasBody && <p className="sr-notice" role="note">本面板暂无可展示的已核实证据正文；这不表示其他记录不存在，也不据摘要状态补造证据。</p>}
    <h4>明确义项（{senses.length} 项）</h4>
    {senses.length ? <SenseList senses={compact ? senses.slice(0, 2) : senses} /> : <p className="sr-note">未提供分义项记录。</p>}
    {compact && senses.length > 2 && <Fold title={`展开其余 ${senses.length - 2} 个义项`}><SenseList senses={senses.slice(2)} start={3} /></Fold>}
    {compact ? <Fold title="完整研读：边界、修订与逐源证据"><WordDetails review={review} /></Fold> : <WordDetails review={review} />}
  </section>
}

export function RelationEvidencePanel({ relation }: { relation: SemanticRelation }) {
  const evidence = relation.evidence_details ?? [], external = relation.external_evidence ?? [], catalog = relation.catalog_evidence ?? []
  const relatedCatalog = catalog.filter(item => item.definition_id === relation.source || item.definition_id === relation.target)
  const hasCatalogQuotation = relatedCatalog.some(item => Object.keys(item.quoted_fields ?? {}).length > 0)
  const hasBody = evidence.some(item => hasText(item.excerpt)) || external.some(item => hasText(item.excerpt))
  const accepted = relation.status === 'accepted', duplicate = relation.type === 'duplicate_entry'
  const sides = [
    { title: '来源词条 / 义项', id: relation.source, key: relation.source_sense, label: relation.source_sense_label },
    { title: '目标词条 / 义项', id: relation.target, key: relation.target_sense, label: relation.target_sense_label },
  ]
  return <section className="semantic-review" aria-label={`${relation.source} 与 ${relation.target} 的逐边证据`}>
    <div className="sr-header"><h3>{SEMANTIC_RELATION_LABELS[relation.type] || '未识别关系类型'}</h3><span className={`sr-badge${accepted ? '' : relation.status === 'rejected' ? ' sr-badge-rejected' : ' sr-badge-pending'}`}>{STATUS_LABELS[relation.status] || '状态未识别'}</span></div>
    {!accepted && <p className="sr-notice" role="note"><strong>不是已成立关系。</strong> 此条仅展示候选或处置记录，不应作为已接受的语义边。</p>}
    <IdentityNote />
    {relation.type === 'construction_extension' && <p className="sr-notice" role="note">共时称呼构式只分析当前形式与称呼功能：核心称呼进入另一表达框架；不表示已核实历史先后或首创。</p>}
    {relation.type === 'evaluative_application' && <p className="sr-notice" role="note">语境评价套用方向：评价表达 → 被套用标签。只限已读具体语境中对该标签所称对象的评价，不是近义、因果或全称事实。</p>}
    {relation.id && <p className="sr-note">关系记录：<code>{relation.id}</code></p>}
    <h4>具体主张</h4><p className="sr-summary">{relation.claim || '未提供主张。'}</p>
    <dl className="sr-sides">{sides.map(side => <div key={side.title}><dt>{side.title}</dt><dd><code>{side.id}</code>{side.key && <p>义项key：<code>{side.key}</code></p>}{side.label && <p>{side.label}</p>}{!side.key && !side.label && <p className="sr-note">{duplicate ? '未绑定义项；同词形资料不自动表示同义。' : '未提供限定义项；不能推断全语境关系。'}</p>}</dd></div>)}</dl>
    <h4>判断理由</h4><p>{relation.rationale || '未提供关系理由。'}</p>
    <Fold title="限定条件、反例与不能推出的结论"><p>{relation.counterexample_or_limit || '未提供反例或限制；不能据此扩大主张。'}</p><p className="sr-note">分类邻接、未消歧共现或图上距离不是这条语义关系的证明；成组引用不自动证明共同来源。</p></Fold>
    <p className="sr-note">定性信心：{({ high: '高', medium: '中', low: '低' })[relation.confidence] || '未提供'}。高 / 中 / 低是AI定性判断，不是概率或准确率。</p>
    <Fold title="AI逐边复核身份与决定">
      {relation.cross_review ? <dl className="sr-facts"><div><dt>AI复核者标识（不是人类专家身份）</dt><dd>{relation.cross_review.reviewer || '未提供'}</dd></div><div><dt>记录中的复核决定</dt><dd>{relation.cross_review.decision || '未提供'}</dd></div><div><dt>复核理由</dt><dd>{relation.cross_review.reason || '未提供'}</dd></div></dl>
        : <p className="sr-notice">未提供AI复核者、决定或理由记录；状态标签不能替代逐边复核记录。</p>}
      <p className="sr-note">AI之间结论一致不等于独立人类验证；接受也只限于上面的具体主张与义项。</p>
    </Fold>
    {!hasBody && (hasCatalogQuotation
      ? <p className="sr-note">已附双端范围内的原表字段引用；未附自然语料或外部证据摘录，不能据原表引用补出语境结论。</p>
      : <p className="sr-notice" role="note">暂无可展示的已核实证据正文；不补造例句、链接或关系依据。</p>)}
    <CatalogEvidenceList evidence={relatedCatalog} mismatched={catalog.length - relatedCatalog.length} />
    <Fold title={`冻结语境证据（${evidence.length} 条）`}><ContextCaution />{evidence.length ? evidence.map((item, index) => <SavedEvidence key={`${item.source_id}-${index}`} context={item} />) : <p className="sr-note">未附冻结语境正文。外部来源若有，则单独列示。</p>}</Fold>
    <ExternalEvidenceList evidence={external} />
    {accepted && <CorpusRelationCandidates key={`${relation.source}-${relation.target}`} leftId={relation.source} rightId={relation.target} />}
  </section>
}
