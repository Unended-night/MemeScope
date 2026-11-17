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

export function ReviewStatus({ mode, meta, methodology }: { mode: DataMode; meta?: ReviewMeta | null; methodology?: string }) {
  const ready = reviewReady(mode, meta)
  const label = mode !== 'real' || meta?.status === 'real_only' ? '演示模式不提供真实冻结语料研读，也不生成模拟关系。'
    : meta?.status === 'invalid' ? '研读资料未通过一致性校验，关系已关闭。'
      : ready ? '资料已装载；收录关系仅限各条注明的主张。'
        : meta?.status === 'unavailable' ? '研读待发布 / 尚未装载，不回退到旧自动关系。'
          : '研读状态未知或当前服务尚未发布此合同；不展示旧关系。'
  const snapshot = ready ? meta?.source_snapshot : null
  return <section className="semantic-status" aria-label="资料发布状态">
    <p role={ready ? 'note' : 'status'}>{label}</p>
    {!ready && mode === 'real' && meta?.message && <p>{meta.message}</p>}
    <details><summary tabIndex={0}>资料范围与来源</summary>
    {ready && meta?.message && <p>{meta.message}</p>}
    {methodology && <p>{methodology}</p>}
    <p>词形命中不等于梗义频率；原分类仅配色，图距仅布局，边权只用于布局，不表示关系强度。</p>
    {snapshot ? <><p>冻结窗口：{snapshot.start_date} — {snapshot.end_date}（{snapshot.time_zone}）；样本 {number(snapshot.sample_posts)} 帖。</p>
      <p>节点字面命中帖数来自此冻结样本，不是消歧语义频率、热度或实时统计；本轮研读未训练实时识别模型。</p>
      {snapshot.source_bundle_sha256 && <details><summary tabIndex={0}>冻结来源包校验标识</summary><p>SHA256：<code>{snapshot.source_bundle_sha256}</code></p></details>}
    </> : <p>冻结窗口与样本来源尚未提供；不借用当前库统计补齐。</p>}</details>
  </section>
}
export function validWordReview(review: WordReview | null | undefined, id: string): review is WordReview {
  return Boolean(review && review.id === id && nonempty(review.reading_summary) && Array.isArray(review.senses) && review.senses.length && review.senses.every(sense => sense && nonempty(sense.key) && nonempty(sense.meaning))
    && ['saved_context_support', 'catalog_only', 'unresolved', 'external_evidence_support'].includes(review.support_status || '')
    && [review.boundary_notes, review.proposed_corrections, review.evidence_reviews, review.external_evidence].every(items => items == null || Array.isArray(items)))
}
export function EmbeddedWordReview({ id, mode, review, meta, compact = false }: { id: string; mode: DataMode; review?: WordReview | null; meta?: ReviewMeta | null; compact?: boolean }) {
  return <div className="semantic-integration">
    <ReviewStatus mode={mode} meta={meta} />
    {reviewReady(mode, meta) && (validWordReview(review, id) ? <WordReviewPanel review={review} compact={compact} />
      : <p className="semantic-warning" role="status">此词条研读缺失、格式异常或词条ID不匹配，未展示为已完成研读。原资料仍可查看。</p>)}
  </div>
}
export function LoadedWordReview({ id, mode, revision }: { id: string; mode: DataMode; revision: number }) {
  const [retry, setRetry] = useState(0)
  // The existing useApi guards path identity before effects, aborts old paths and discards late results.
  const result = useApi<WordReviewResponse>(mode === 'real' ? `/semantic-review/${encodeURIComponent(id)}?data_mode=real` : null, revision + retry)
  if (mode !== 'real') return <ReviewStatus mode={mode} />
  if (result.loading) return <Loading text="正在读取此词条的完整研读与逐源证据" />
  if (result.error) return <ErrorState message={`此词条完整研读未能读取（可能尚未发布或词条未知）：${result.error}`} retry={() => setRetry(value => value + 1)} />
  return <EmbeddedWordReview id={id} mode={mode} review={result.data?.review} meta={result.data?.review_meta} />
}
export function ReviewedRelations({ links, id, mode, meta }: { links: unknown; id: string; mode: DataMode; meta?: ReviewMeta | null }) {
  const accepted = acceptedRelations(links, mode, meta).filter(link => link.source === id || link.target === id)
  return <section className="semantic-integration" aria-label="词条审核关系证据"><h3>相关词条与依据</h3>
    {!reviewReady(mode, meta) ? <p className="semantic-warning">当前未开放真实审核关系，不展示旧类别邻接或共现边。</p>
      : accepted.length ? <><p>资料同词形边与语义/语用边分开解释；数量和排序不表示强度。</p>{accepted.map(link => <details className="semantic-relation-item" key={relationKey(link)}>
        <summary tabIndex={0}>{SEMANTIC_RELATION_LABELS[link.type]} · {link.source} → {link.target}：{link.claim}</summary>
        <RelationEvidencePanel relation={link} />
      </details>)}</> : <p>此词条暂无已接受关系；可以是孤立节点，不补连线，也不表示词语没有意义。</p>}
  </section>
}
