import type { ReactNode } from 'react'
import type { CatalogEvidence, ExternalEvidence, ReviewSupportStatus, SavedContext, SemanticRelation, SemanticRelationType, WordReview, WordSense } from './semantic-review-types'
import './semantic-review.css'
import { CorpusRelationCandidates } from './CorpusEvidence'
import { WORD_INTRODUCTIONS } from './word-introductions'

export const SEMANTIC_RELATION_LABELS: Record<SemanticRelationType, string> = {
  duplicate_entry: '同词形资料', lexical_variant: '词形变体', shared_referent: '同一指称', near_meaning: '局部语义近似',
  contextual_contrast: '语境对照', derived_expression: '衍生表达', shared_origin: '共同来源', paired_quotation: '成组引用',
  construction_extension: '共时称呼构式', evaluative_application: '语境评价套用',
}
const SUPPORT_LABELS: Record<ReviewSupportStatus, string> = {
  saved_context_support: '附原句', catalog_only: '待补用例',
  unresolved: '用法待核对', external_evidence_support: '附外部资料',
}
const STATUS_LABELS = {
  accepted: '已收录', candidate: '候选 · 尚未通过复核', pending: '待核 · 尚未确定',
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
        ? '保存的正文全文（平台可能截断）。'
        : context.excerpt_is_full_frozen_body === false
          ? '保存的正文片段（平台可能截断）。'
          : '保存的正文（完整性未知）。'}</p>
      <blockquote>{context.excerpt}</blockquote>
    </> : <p className="sr-notice">暂无正文。</p>}
    <SourceLink url={context.url} label="打开语境来源" />
    {metadata.length > 0 && <Fold title="来源与冻结校验信息"><dl className="sr-facts">{metadata.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></Fold>}
  </div>
}
function ExternalEvidenceList({ evidence }: { evidence: ExternalEvidence[] }) {
  if (!evidence.length) return null
  return <Fold title={`外部证据（${evidence.length} 条）`}>
    <p className="sr-note">以下为外部来源摘录。</p>
    {evidence.map((item, index) => <article className="sr-evidence" key={`${item.url || 'missing'}-${index}`}>
      <h4>{item.title || '未提供来源标题'}</h4>
      {hasText(item.excerpt) ? <blockquote>{item.excerpt}</blockquote> : <p className="sr-notice">暂无来源摘录。</p>}
      <dl className="sr-facts"><div><dt>支持的具体主张</dt><dd>{item.supported_claim || '未注明'}</dd></div>
        {item.not_supported && <div><dt>适用范围之外</dt><dd>{item.not_supported}</dd></div>}
      </dl>
      <SourceLink url={item.url} label="打开外部来源" />
    </article>)}
  </Fold>
}
function CatalogEvidenceList({ evidence, mismatched }: { evidence: CatalogEvidence[]; mismatched: number }) {
  if (!evidence.length && !mismatched) return null
  return <Fold title={`原表字段引用（${evidence.length} 条双端记录）`}>
    <p className="sr-note">以下引用原始词表字段。</p>
    {mismatched > 0 && <p className="sr-notice" role="note">有 {mismatched} 条原表引用不属于关系双端，已隐藏错配ID与字段原文。</p>}
    {evidence.map((item, index) => <article className="sr-evidence" key={`${item.definition_id}-${index}`}>
      <h4>原表词条ID：<code>{item.definition_id}</code></h4>
      {Object.keys(item.quoted_fields ?? {}).length > 0 ? <dl className="sr-facts">{Object.entries(item.quoted_fields).map(([field, value]) => <div key={field}>
        <dt><code>{field}</code></dt><dd>{typeof value === 'string' ? value : JSON.stringify(value, null, 2)}</dd>
      </div>)}</dl> : <p className="sr-note">未提供字段原文。</p>}
    </article>)}
  </Fold>
}
function SenseList({ senses, start = 1 }: { senses: WordSense[]; start?: number }) {
  return <ol className="sr-senses" start={start}>{senses.map((sense, index) => <li key={`${sense.key}-${index}`}>
    <p>{sense.meaning || '暂无释义。'}</p>
  </li>)}</ol>
}
function WordDetails({ review }: { review: WordReview }) {
  const boundaries = review.boundary_notes ?? []
  const evidence = review.evidence_reviews ?? [], external = review.external_evidence ?? []
  return <>
    {boundaries.length > 0 && <Fold title="用法补充"><ul className="sr-list">{boundaries.map((note, index) => <li key={index}>{note}</li>)}</ul></Fold>}
    <Fold title={`原句与来源（${evidence.length} 条）`}>
      {evidence.length ? evidence.map((item, index) => <article className="sr-evidence" key={`${item.source_id}-${index}`}>
        {item.context && item.context.source_id === item.source_id ? <SavedEvidence context={item.context} />
          : <p className="sr-notice">{item.context ? '来源记录不匹配，正文暂不可用。' : '暂无已附正文。'}</p>}
        <Fold title="例句解读"><p>{item.reading || '暂无解读。'}</p>{item.reason && <p>{item.reason}</p>}
          <p className="sr-note">来源编号：{item.source_id}</p>
          <p className="sr-note">对应义项：{item.supports_sense_keys?.map(key => review.senses?.find(sense => sense.key === key)?.meaning || key).join('；') || '未注明'}</p>
        </Fold>
      </article>) : <p className="sr-note">暂无原句记录。</p>}
    </Fold>
    <ExternalEvidenceList evidence={external} />
  </>
}

export function WordReviewPanel({ review, compact = false }: { review: WordReview; compact?: boolean }) {
  const senses = review.senses ?? [], evidence = review.evidence_reviews ?? [], external = review.external_evidence ?? []
  const hasBody = evidence.some(item => item.context?.source_id === item.source_id && hasText(item.context?.excerpt)) || external.some(item => hasText(item.excerpt))
  return <section className={`semantic-review${compact ? ' sr-compact' : ''}`} aria-label={`${review.id} 的词义与用法`}>
    <div className="sr-header"><h3>词义与用法</h3><span className="sr-badge">{review.support_status ? SUPPORT_LABELS[review.support_status] || '资料状态未知' : '资料状态未知'}</span></div>
    <p className="sr-summary">{WORD_INTRODUCTIONS[review.id] || review.reading_summary || '暂无词义摘要。'}</p>
    {senses.length > 0 && <Fold title={`详细用法（${senses.length} 项）`}><SenseList senses={senses} /></Fold>}
    {!hasBody && <p className="sr-note">暂无来源正文。</p>}
    {compact ? <Fold title="原句与更多资料"><WordDetails review={review} /></Fold> : <WordDetails review={review} />}
    <Fold title="资料说明">
      <p className="sr-note">资料含自动整理内容，尚未经独立人工核验。</p>
      <p className="sr-note">词条编号：{review.id}</p>
      {review.reading_summary && <Fold title="原始整理摘要"><p>{review.reading_summary}</p></Fold>}
      {review.evidence_count != null && <p className="sr-note">摘要记录数：{review.evidence_count}；已附来源记录：{evidence.length}。</p>}
    </Fold>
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
    {!accepted && <p className="sr-notice" role="note"><strong>关系尚未收录。</strong> 当前状态：{STATUS_LABELS[relation.status] || '未知'}。</p>}
    {relation.type === 'construction_extension' && <p className="sr-notice" role="note">核心称呼进入另一表达框架。</p>}
    {relation.type === 'evaluative_application' && <p className="sr-notice" role="note">评价表达 → 被套用标签，适用于所附语境。</p>}
    <h4>关系说明</h4><p className="sr-summary">{relation.claim || '未提供主张。'}</p>
    <dl className="sr-sides">{sides.map(side => <div key={side.title}><dt>{side.title}</dt><dd>{side.label || (duplicate ? '同词形记录' : '未注明义项')}</dd></div>)}</dl>
    <Fold title="解释与适用范围"><p>{relation.rationale || '暂无解释。'}</p>
      {relation.cross_review?.reason && <p>{relation.cross_review.reason}</p>}
      {relation.counterexample_or_limit && <p>{relation.counterexample_or_limit}</p>}
    </Fold>
    {!hasBody && (hasCatalogQuotation
      ? <p className="sr-note">已附原词表引用，暂无语料摘录。</p>
      : <p className="sr-notice" role="note">暂无来源正文。</p>)}
    <Fold title="依据与来源">
      <dl className="sr-facts">{sides.map(side => <div key={side.title}><dt>{side.title}</dt><dd>{side.id}{side.key && ` · ${side.key}`}</dd></div>)}</dl>
      {relation.id && <p className="sr-note">关系记录：<code>{relation.id}</code></p>}
      <p className="sr-note">定性信心：{({ high: '高', medium: '中', low: '低' })[relation.confidence] || '未提供'}。</p>
      {relation.cross_review ? <dl className="sr-facts"><div><dt>记录来源</dt><dd>{relation.cross_review.reviewer || '未提供'}</dd></div><div><dt>记录决定</dt><dd>{relation.cross_review.decision || '未提供'}</dd></div></dl>
        : <p className="sr-notice">暂无复核记录。</p>}
      <p className="sr-note">资料含自动整理内容，尚未经独立人工核验。</p>
      <CatalogEvidenceList evidence={relatedCatalog} mismatched={catalog.length - relatedCatalog.length} />
      <Fold title={`原句记录（${evidence.length} 条）`}>{evidence.length ? evidence.map((item, index) => <SavedEvidence key={`${item.source_id}-${index}`} context={item} />) : <p className="sr-note">暂无保存的语境正文。</p>}</Fold>
      <ExternalEvidenceList evidence={external} />
    </Fold>
    {accepted && <CorpusRelationCandidates key={`${relation.source}-${relation.target}`} leftId={relation.source} rightId={relation.target} />}
  </section>
}
