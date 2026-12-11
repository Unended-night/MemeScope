import { useState } from 'react'
import { number, useApi } from './api'
import type { DataMode, GraphData, GraphNode, Link } from './types'
import type { ReviewMeta, WordReview, WordReviewResponse } from './semantic-review-types'
import { RelationEvidencePanel, SEMANTIC_RELATION_LABELS, WordReviewPanel } from './SemanticReview'
import { ErrorState, Loading } from './ui'
import './semantic-integration.css'

export function endpointId(value: unknown): string | null {
  if (typeof value === 'string' && value) return value
  if (value && typeof value === 'object' && 'id' in value && typeof value.id === 'string' && value.id) return value.id
  return null
}
const nonempty = (value: unknown): value is string => typeof value === 'string' && Boolean(value.trim())
export function reviewReady(mode: DataMode, meta?: ReviewMeta | null) { return mode === 'real' && meta?.status === 'ready' }

/** ForceGraph mutates endpoints. Return new records; never mutate API data or promote old links. */
export function acceptedRelation(value: unknown): Link | null {
  if (!value || typeof value !== 'object') return null
  const row = value as Partial<Link>
  const source = endpointId(row.source), target = endpointId(row.target)
  if (!source || !target || row.status !== 'accepted' || !row.type || !Object.hasOwn(SEMANTIC_RELATION_LABELS, row.type)) return null
  if (!nonempty(row.claim) || !nonempty(row.rationale) || !nonempty(row.counterexample_or_limit) || !['high', 'medium', 'low'].includes(row.confidence || '')) return null
  if (row.cross_review?.decision !== 'accepted' || !nonempty(row.cross_review.reviewer) || !nonempty(row.cross_review.reason)) return null
  return { ...row, source, target } as Link
}
export function relationKey(link: Link) { return link.id || JSON.stringify([endpointId(link.source), endpointId(link.target), link.type, link.source_sense, link.target_sense, link.claim]) }
export function literalPosts(node: GraphNode): number | null {
  return Number.isInteger(node.literal_posts) && (node.literal_posts ?? -1) >= 0 ? node.literal_posts! : null
}
export function acceptedRelations(links: unknown, mode: DataMode, meta?: ReviewMeta | null): Link[] {
  if (!reviewReady(mode, meta) || !Array.isArray(links)) return []
  return links.map(acceptedRelation).filter((link): link is Link => link !== null)
}
export function filteredReviewGraph(data: GraphData | null, mode: DataMode, category = '', query = '', relationTypes = Object.keys(SEMANTIC_RELATION_LABELS)) {
  const ready = data?.data_mode === 'real' && reviewReady(mode, data.review_meta)
  const search = query.trim().toLowerCase()
  const allNodes = (Array.isArray(data?.nodes) ? data.nodes : []).map(node => ({ ...node, review: ready ? node.review : null, literal_posts: ready ? literalPosts(node) : null }))
  const nodes = allNodes.filter(node => (!category || node.category === category) && (!search || [node.id, node.name, node.original_meaning, node.current_meaning, node.review?.reading_summary].join(' ').toLowerCase().includes(search)))
  const ids = new Set(nodes.map(node => node.id))
  const links = ready ? acceptedRelations(data?.links, mode, data?.review_meta).filter(link => ids.has(link.source) && ids.has(link.target) && relationTypes.includes(link.type)) : []
  return { nodes, links }
}
export function visibleNeighbors(nodes: GraphNode[], links: Link[], selectedId: string | null) {
  return links.filter(link => endpointId(link.source) === selectedId || endpointId(link.target) === selectedId).map(link => ({
    link, node: nodes.find(node => node.id === (endpointId(link.source) === selectedId ? endpointId(link.target) : endpointId(link.source))),
  })).filter((entry): entry is { link: Link; node: GraphNode } => Boolean(entry.node))
}

export function ReviewStatus({ mode, meta }: { mode: DataMode; meta?: ReviewMeta | null }) {
  const ready = reviewReady(mode, meta)
  const label = mode !== 'real' || meta?.status === 'real_only' ? '演示模式暂无词义资料。'
    : meta?.status === 'invalid' ? '资料校验失败，关系暂不可用。'
      : ready ? '资料已加载。'
        : meta?.status === 'unavailable' ? '词义资料尚未加载。'
          : '暂时无法获取资料状态。'
  const snapshot = ready ? meta?.source_snapshot : null
  return <section className="semantic-status" aria-label="资料发布状态">
    {!ready && <p role="status">{label}</p>}
    {!ready && mode === 'real' && meta?.message && <p>{meta.message}</p>}
    {ready && <details><summary tabIndex={0}>资料范围与来源</summary>
    <p>节点大小按样本中的词形命中帖数计算，颜色对应词表分类。</p>
    {snapshot ? <><p>冻结窗口：{snapshot.start_date} — {snapshot.end_date}（{snapshot.time_zone}）；样本 {number(snapshot.sample_posts)} 帖。</p>
      {snapshot.source_bundle_sha256 && <details><summary tabIndex={0}>来源包校验信息</summary><p>SHA256：<code>{snapshot.source_bundle_sha256}</code></p></details>}
    </> : <p>暂无样本范围信息。</p>}</details>}
  </section>
}
export function validWordReview(review: WordReview | null | undefined, id: string): review is WordReview {
  return Boolean(review && review.id === id && nonempty(review.reading_summary) && Array.isArray(review.senses) && review.senses.length && review.senses.every(sense => sense && nonempty(sense.key) && nonempty(sense.meaning))
    && ['saved_context_support', 'catalog_only', 'unresolved', 'external_evidence_support'].includes(review.support_status || '')
    && [review.boundary_notes, review.proposed_corrections, review.evidence_reviews, review.external_evidence].every(items => items == null || Array.isArray(items)))
}
export function EmbeddedWordReview({ id, mode, review, meta, compact = false }: { id: string; mode: DataMode; review?: WordReview | null; meta?: ReviewMeta | null; compact?: boolean }) {
  return <div className="semantic-integration">
    {!reviewReady(mode, meta) && <ReviewStatus mode={mode} meta={meta} />}
    {reviewReady(mode, meta) && (validWordReview(review, id) ? <WordReviewPanel review={review} compact={compact} />
      : <p className="semantic-warning" role="status">此词条资料暂不可用，可查看原词表。</p>)}
  </div>
}
export function LoadedWordReview({ id, mode, revision }: { id: string; mode: DataMode; revision: number }) {
  const [retry, setRetry] = useState(0)
  // The existing useApi guards path identity before effects, aborts old paths and discards late results.
  const result = useApi<WordReviewResponse>(mode === 'real' ? `/semantic-review/${encodeURIComponent(id)}?data_mode=real` : null, revision + retry)
  if (mode !== 'real') return <ReviewStatus mode={mode} />
  if (result.loading) return <Loading text="正在读取词条资料" />
  if (result.error) return <ErrorState message={`此词条资料未能读取：${result.error}`} retry={() => setRetry(value => value + 1)} />
  return <EmbeddedWordReview id={id} mode={mode} review={result.data?.review} meta={result.data?.review_meta} />
}
export function ReviewedRelations({ links, id, mode, meta }: { links: unknown; id: string; mode: DataMode; meta?: ReviewMeta | null }) {
  const accepted = acceptedRelations(links, mode, meta).filter(link => link.source === id || link.target === id)
  return <section className="semantic-integration" aria-label="词条审核关系证据"><h3>相关词条与依据</h3>
    {!reviewReady(mode, meta) ? <p className="semantic-warning">当前关系资料暂不可用。</p>
      : accepted.length ? <>{accepted.map(link => <details className="semantic-relation-item" key={relationKey(link)}>
        <summary tabIndex={0}>{SEMANTIC_RELATION_LABELS[link.type]} · {link.source} → {link.target}</summary>
        <RelationEvidencePanel relation={link} />
      </details>)}</> : <p>暂无收录关系。</p>}
  </section>
}
