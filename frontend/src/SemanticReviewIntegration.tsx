import type { DataMode } from './types'
import type { ReviewMeta, SemanticRelation, WordReview } from './semantic-review-types'
import { RelationEvidencePanel, SEMANTIC_RELATION_LABELS, WordReviewPanel } from './SemanticReview'
import './semantic-integration.css'

const nonempty = (value: unknown): value is string => typeof value === 'string' && Boolean(value.trim())
export function reviewReady(mode: DataMode, meta?: ReviewMeta | null) { return mode === 'real' && meta?.status === 'ready' }

function acceptedRelation(value: unknown): value is SemanticRelation {
  if (!value || typeof value !== 'object') return false
  const row = value as Partial<SemanticRelation>
  return nonempty(row.source) && nonempty(row.target) && row.status === 'accepted'
    && nonempty(row.type) && Object.hasOwn(SEMANTIC_RELATION_LABELS, row.type)
    && nonempty(row.claim) && nonempty(row.rationale) && nonempty(row.counterexample_or_limit)
    && ['high', 'medium', 'low'].includes(row.confidence || '')
    && row.cross_review?.decision === 'accepted' && nonempty(row.cross_review.reviewer) && nonempty(row.cross_review.reason)
}

function validWordReview(review: WordReview | null | undefined, id: string): review is WordReview {
  return Boolean(review && review.id === id && nonempty(review.reading_summary) && Array.isArray(review.senses) && review.senses.length && review.senses.every(sense => sense && nonempty(sense.key) && nonempty(sense.meaning))
    && ['saved_context_support', 'catalog_only', 'unresolved', 'external_evidence_support'].includes(review.support_status || '')
    && [review.evidence_reviews, review.external_evidence].every(items => items == null || Array.isArray(items)))
}

export function EmbeddedWordReview({ id, mode, review, meta }: { id: string; mode: DataMode; review?: WordReview | null; meta?: ReviewMeta | null }) {
  if (!reviewReady(mode, meta)) {
    const label = mode !== 'real' || meta?.status === 'real_only' ? '演示模式暂无词义资料。'
      : meta?.status === 'invalid' ? '资料校验失败，关系暂不可用。'
        : meta?.status === 'unavailable' ? '词义资料尚未加载。' : '暂时无法获取资料状态。'
    return <p className="semantic-status" role="status">{label}</p>
  }
  return <div className="semantic-integration">
    {validWordReview(review, id) ? <WordReviewPanel review={review} />
      : <p className="semantic-warning" role="status">此词条资料暂不可用，可查看原词表。</p>}
  </div>
}

export function ReviewedRelations({ links, id, mode, meta }: { links: unknown; id: string; mode: DataMode; meta?: ReviewMeta | null }) {
  const ready = reviewReady(mode, meta)
  const accepted = ready && Array.isArray(links) ? links.filter(acceptedRelation).filter(link => link.source === id || link.target === id) : []
  return <section className="semantic-integration" aria-label="词条审核关系证据"><h3>相关词条与依据</h3>
    {!ready ? <p className="semantic-warning">当前关系资料暂不可用。</p>
      : accepted.length ? accepted.map(link => <details className="semantic-relation-item" key={link.id || JSON.stringify([link.source, link.target, link.type, link.source_sense, link.target_sense, link.claim])}>
        <summary tabIndex={0}>{SEMANTIC_RELATION_LABELS[link.type]} · {link.source} → {link.target}</summary>
        <RelationEvidencePanel relation={link} />
      </details>) : <p>暂无收录关系。</p>}
  </section>
}
