import WorkspaceTabs from './WorkspaceTabs'
import Select from './Select'
import { useState } from 'react'
import { ArrowUpRight } from 'lucide-react'
import { exportJson, number, safeUrl, useApi } from './api'
import type { DataMode } from './types'
import './corpus-evidence.css'

type Count = number | null
type Platform = 'tieba' | 'wb' | 'all'
type Role = 'all' | 'post' | 'floor' | 'preview'
interface Filters { platform: Platform; role: Role; month: string }
interface Quality { title_only?: boolean | number; body_incomplete?: boolean | number; context_missing?: boolean | number; context_truncated?: boolean | number; unknown_role?: boolean | number; metrics_missing?: string[] }
interface EvidenceItem { meme_id: string; name: string; matched_records: Count; occurrences: Count; posts: Count; floors: Count; previews: Count; with_context: Count; title_only: Count; quality: Quality }
interface Envelope { snapshot_id: string; built_at: string; source_read_started_at: string; source_read_finished_at: string; filters: Filters; window: { start: string; end: string; timezone: string; months: { month: string; days: number }[] }; warnings: string[] }
export interface Summary extends Envelope { summary: { sample_status: 'sampled' | 'no_sample'; denominator_records: number; literal_records: Count; literal_occurrences: Count; record_definition_pairs: Count; nonzero_definitions: Count; quality: Quality }; items: EvidenceItem[] }
interface Hit { meme_id: string; term: string; start: number; end: number }
interface EvidenceRecord { record_id: string; platform: string; role: string; url?: string; published_day: string; text: string; context: string; hits: Hit[] }
interface Examples extends Envelope { meme_id: string; name: string; matched_records: Count; sample_status: 'sampled' | 'no_sample'; selection_method: string; examples: EvidenceRecord[] }
interface Pair { left_id: string; right_id: string; shared_records: Count; supporting_threads: Count; same_form_overlap: boolean }
interface Pairs extends Envelope { sample_status: 'sampled' | 'no_sample'; items: Pair[]; pair_summary?: Pair; examples: EvidenceRecord[] }
const DEFAULT: Filters = { platform: 'tieba', role: 'all', month: 'all' }
const ROLES: Record<string, string> = { all: '全部类型', post: '主帖', floor: '楼层与评论', preview: '预览回复', unknown: '角色未知' }
const PLATFORMS: Record<string, string> = { tieba: '贴吧', wb: '微博', all: '贴吧 + 微博' }
export const evidenceNumber = (value: Count | undefined) => value === null || value === undefined ? '—' : number(value)
export function evidenceSourceUrl(value: string) {
  const href = safeUrl(value)
  if (!href) return undefined
  const url = new URL(href)
  return url.username || url.password ? undefined : href
}
export function evidenceQuery(filters: Filters, extra: Record<string, string> = {}) { return new URLSearchParams({ ...filters, ...extra }).toString() }
export function sameEvidenceScope(data: Envelope | null, filters: Filters, snapshotId?: string) { return Boolean(data?.filters && data.filters.platform === filters.platform && data.filters.role === filters.role && data.filters.month === filters.month && (!snapshotId || data.snapshot_id === snapshotId)) }
export function evidenceSegments(text: string, hits: Hit[]) {
  const chars = Array.from(text); const output: { text: string; hit: boolean }[] = []; let offset = 0
  const valid = hits.filter(h => Number.isInteger(h.start) && Number.isInteger(h.end) && h.start >= 0 && h.end > h.start && h.end <= chars.length && chars.slice(h.start, h.end).join('') === h.term).sort((a, b) => a.start - b.start || b.end - a.end)
  for (const hit of valid) { if (hit.start < offset) continue; output.push({ text: chars.slice(offset, hit.start).join(''), hit: false }, { text: hit.term, hit: true }); offset = hit.end }
  output.push({ text: chars.slice(offset).join(''), hit: false }); return output
}
function FrozenNote({ data }: { data: Envelope }) { return <p className="ce-note">统计范围：{data.window.start} — {data.window.end}（上海时间）</p> }
function ReadState({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) { return loading ? <p className="ce-note" role="status">正在读取原句资料…</p> : error ? <div className="ce-error" role="alert">
<p>{error}</p>
<button className="button secondary small-button" onClick={retry}>重试读取</button>
</div> : null }
function FilterControls({ filters, months, change }: { filters: Filters; months: { month: string; days: number }[]; change: (next: Filters) => void }) { return <div className="ce-filters">
<label>平台<Select aria-label="原句平台" value={filters.platform} onChange={e => change({ ...filters, platform: e.target.value as Platform })}>{Object.entries(PLATFORMS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select>
</label>
<label>记录类型<Select aria-label="原句记录类型" value={filters.role} onChange={e => change({ ...filters, role: e.target.value as Role })}>{(['all', 'post', 'floor', 'preview'] as const).map(value => <option key={value} value={value}>{ROLES[value]}</option>)}</Select>
</label>
<label>发表月份<Select aria-label="原句发表月份" value={filters.month} onChange={e => change({ ...filters, month: e.target.value })}>
<option value="all">全部月份</option>{months.length === 0 && filters.month !== 'all' && <option value={filters.month}>{filters.month}</option>}{months.map(month => <option key={month.month} value={month.month}>{month.month} · {month.days}天</option>)}</Select>
</label>
</div> }
function OriginalRecord({ record, onAnalyze }: { record: EvidenceRecord; onAnalyze?: (text: string, context?: string) => void }) {
  const url = evidenceSourceUrl(record.url || '')
  return <article className="ce-record">
<div className="ce-source">
<strong>{PLATFORMS[record.platform] || record.platform} · {ROLES[record.role] || ROLES.unknown}</strong>
<span>{record.published_day}</span>
</div>
<div className="ce-body" tabIndex={0} aria-label="保存原句全文">{evidenceSegments(record.text, record.hits).map((part, i) => part.hit ? <mark key={i}>{part.text}</mark> : part.text)}</div>
{record.context?.trim() && <details className="ce-context"><summary tabIndex={0}>查看上下文</summary><pre>{record.context}</pre></details>}
<div className="ce-actions">{url && <a href={url} target="_blank" rel="noopener noreferrer">查看来源<ArrowUpRight size={13} /></a>}{onAnalyze && <button className="text-link" onClick={() => onAnalyze(record.text, record.context)}>分析这句话</button>}</div>
</article>
}
export function WordExamples({ id, summary, onAnalyze, reload }: { reload?: () => void; id: string; summary: Summary; onAnalyze?: (text: string, context?: string) => void }) {
  const [retry, setRetry] = useState(0); const filters = summary.filters
  const read = useApi<Examples>(`/evidence/examples?${evidenceQuery(filters, { meme_id: id, snapshot_id: summary.snapshot_id, limit: '6' })}`, retry)
  const data = sameEvidenceScope(read.data, filters, summary.snapshot_id) && read.data?.meme_id === id && Array.isArray(read.data.examples) ? read.data : null
  return <section className="ce-examples" aria-label="词条候选原句">
<ReadState loading={read.loading} error={read.error || (!data ? '原句与所选词条或统计范围不一致。' : '')} retry={reload ?? (() => setRetry(n => n + 1))} />{data && !read.error && !read.loading && <>
<h4>{data.name} <code>{id}</code> · 含词原句 {evidenceNumber(data.matched_records)} 条</h4>
{data.examples.length ? data.examples.map(record => <OriginalRecord key={record.record_id} record={record} onAnalyze={onAnalyze} />) : <p className="ce-note">{data.sample_status === 'no_sample' ? '当前筛选没有保存样本。' : '当前筛选没有该词的原句。'}</p>}</>}</section>
}
export function CorpusEvidencePanel({ mode, onAnalyze }: { mode: DataMode; onAnalyze: (text: string, context?: string) => void }) { return mode === 'real' ? <EvidenceBrowser onAnalyze={onAnalyze} /> : null }
function EvidenceBrowser({ onAnalyze, fixedId }: { onAnalyze: (text: string, context?: string) => void; fixedId?: string }) {
  const [view, setView] = useState<'records' | 'pairs'>('records'); const [filters, setFilters] = useState<Filters>(DEFAULT); const [retry, setRetry] = useState(0); const [query, setQuery] = useState(''); const [selected, setSelected] = useState<string | null>(fixedId || null)
  const read = useApi<Summary>(`/evidence?${evidenceQuery(filters)}`, retry)
  const reload = () => setRetry(n => n + 1)
  const data = sameEvidenceScope(read.data, filters) && Array.isArray(read.data?.items) && read.data?.summary && read.data.snapshot_id && Array.isArray(read.data.window?.months) ? read.data : null
  const search = query.trim().toLowerCase()
  const items = data?.items.filter(item => !search || `${item.meme_id} ${item.name}`.toLowerCase().includes(search)).sort((a, b) => (b.matched_records ?? -1) - (a.matched_records ?? -1) || a.meme_id.localeCompare(b.meme_id)) || []
  return <section className={`ce-browser ${fixedId ? '' : 'panel'}`} aria-label={fixedId ? '词条原句' : '原句检索'}>
<div className="ce-content">
<FilterControls filters={filters} months={data?.window.months || []} change={next => { setFilters(next); if (!fixedId) setSelected(null) }} />
<ReadState loading={read.loading} error={read.error || (!data ? '无法确认当前筛选范围，请重新读取。' : '')} retry={reload} />{data && !read.loading && !read.error && <>
{!fixedId && <dl className="ce-summary">
<div>
<dt>语料记录</dt>
<dd>{number(data.summary.denominator_records)}</dd>
</div>
<div>
<dt>含词记录</dt>
<dd>{evidenceNumber(data.summary.literal_records)}</dd>
</div>
<div>
<dt>词形出现次数</dt>
<dd>{evidenceNumber(data.summary.literal_occurrences)}</dd>
</div>
<div>
<dt>匹配词条</dt>
<dd>{evidenceNumber(data.summary.nonzero_definitions)} / {data.items.length}</dd>
</div>
</dl>}
{!fixedId && <WorkspaceTabs id="evidence-view" label="原句检索功能" value={view} onChange={setView} compact items={[{ value: 'records', label: '词条与原句' }, { value: 'pairs', label: '同文共现' }]} />}
{!fixedId && <div role="tabpanel" id="evidence-view-panel-records" aria-labelledby="evidence-view-records" hidden={view !== 'records'}>
<label className="ce-search">搜索词条<input type="search" value={query} onChange={event => { setQuery(event.target.value); setSelected(null) }} placeholder="例如：m001、人机" />
</label>
<div className="ce-table-wrap" tabIndex={0} role="region" aria-label="词条原句统计">
<table>
<caption>当前范围的词条 · {items.length} / {data.items.length}{data.summary.sample_status === 'no_sample' && ' · — 表示没有样本，0表示样本内未匹配'}</caption>
<thead>
<tr>
<th scope="col">词条</th>
<th scope="col">含词记录</th>
<th scope="col">主帖</th>
<th scope="col">楼层</th>
<th scope="col">预览</th>
<th scope="col">有上下文</th>
</tr>
</thead>
<tbody>{items.map(item => <tr key={item.meme_id}>
<th scope="row">
<button className="text-link" aria-pressed={selected === item.meme_id} onClick={() => { setSelected(item.meme_id); focusExamples('ce-selected') }} aria-label={`查看${item.name}（${item.meme_id}）候选原句`}>
<code>{item.meme_id}</code> {item.name}</button>
</th>
<td>{evidenceNumber(item.matched_records)}</td>
<td>{evidenceNumber(item.posts)}</td>
<td>{evidenceNumber(item.floors)}</td>
<td>{evidenceNumber(item.previews)}</td>
<td>{evidenceNumber(item.with_context)}</td>
</tr>)}</tbody>
</table>
</div>{!items.length && <p className="ce-note">没有匹配的词条，请调整搜索条件。</p>}
{selected && <div id="ce-selected" tabIndex={-1}><button className="text-link ce-return" onClick={() => document.querySelector<HTMLElement>('.ce-table-wrap [aria-pressed=true]')?.focus()}>返回词条列表</button><WordExamples key={`${data.snapshot_id}-${selected}-${evidenceQuery(filters)}`} id={selected} summary={data} reload={reload} onAnalyze={onAnalyze} /></div>}
</div>}
{fixedId && <WordExamples key={`${data.snapshot_id}-${fixedId}-${evidenceQuery(filters)}`} id={fixedId} summary={data} reload={reload} onAnalyze={onAnalyze} />}
{!fixedId && <div role="tabpanel" id="evidence-view-panel-pairs" aria-labelledby="evidence-view-pairs" hidden={view !== 'pairs'}>{view === 'pairs' && <CooccurrenceQueue reload={reload} key={`${data.snapshot_id}-${evidenceQuery(filters)}`} summary={data} onAnalyze={onAnalyze} />}</div>}
</>}</div>
</section>
}

export function CorpusWordEvidence({ id, mode, onAnalyze }: { id: string; mode: DataMode; onAnalyze: (text: string, context?: string) => void }) { return mode === 'real' ? <EvidenceBrowser key={id} fixedId={id} onAnalyze={onAnalyze} /> : null }
function focusExamples(id: string) {
  if (typeof document === 'undefined') return
  requestAnimationFrame(() => {
    const target = document.getElementById(id)
    target?.focus({ preventScroll: true }); target?.scrollIntoView({ block: 'start' })
  })
}
function CooccurrenceQueue({ summary, onAnalyze, reload }: { summary: Summary; onAnalyze: (text: string, context?: string) => void; reload: () => void }) {
  const [pair, setPair] = useState<Pair | null>(null)
  const filters = summary.filters
  const listRead = useApi<Omit<Pairs, 'examples' | 'pair_summary'>>(`/evidence/cooccurrence?${evidenceQuery(filters, { snapshot_id: summary.snapshot_id, limit: '20' })}`)
  const list = sameEvidenceScope(listRead.data, filters, summary.snapshot_id) && Array.isArray(listRead.data?.items) ? listRead.data : null
  const pairRead = useApi<Pairs>(pair ? `/evidence/cooccurrence?${evidenceQuery(filters, { snapshot_id: summary.snapshot_id, left_id: pair.left_id, right_id: pair.right_id, limit: '6' })}` : null)
  const detail = sameEvidenceScope(pairRead.data, filters, summary.snapshot_id) && pairRead.data?.pair_summary?.left_id === pair?.left_id && pairRead.data?.pair_summary?.right_id === pair?.right_id && Array.isArray(pairRead.data?.examples) ? pairRead.data : null
  const names = new Map(summary.items.map(item => [item.meme_id, item.name]))
  return <section className="ce-pair"><h3>同文共现</h3>
    <p className="ce-note">查看在同一正文中出现的词条组合。按讨论串和记录数排序，点击一组查看原句。</p>
    <ReadState loading={listRead.loading} error={listRead.error || (!list ? '共现数据与筛选范围不一致。' : '')} retry={reload} />
    {list && !listRead.loading && !listRead.error && <>
      <button className="button secondary small-button" onClick={() => exportJson(`memescope-cooccurrence-${summary.snapshot_id}.json`, list)}>导出统计候选清单</button>
      {list.items.length ? <ol className="ce-pair-list">{list.items.map(item => <li key={`${item.left_id}-${item.right_id}`}>
<button className="text-link" aria-pressed={pair?.left_id === item.left_id && pair?.right_id === item.right_id} onClick={() => { setPair(item); focusExamples('ce-pair-selected') }}>{item.left_id} {names.get(item.left_id)} · {item.right_id} {names.get(item.right_id)}</button>
<span>{evidenceNumber(item.shared_records)} 条正文 · {evidenceNumber(item.supporting_threads)} 个讨论串{item.same_form_overlap && ' · 含同形重叠'}</span>
</li>)}</ol> : <p className="ce-note">{list.sample_status === 'no_sample' ? '当前筛选没有保存样本。' : '当前范围暂无共现记录。'}</p>}
    </>}
    {pair && <div id="ce-pair-selected" tabIndex={-1}>
    <button className="text-link ce-return" onClick={() => document.querySelector<HTMLElement>('.ce-pair-list [aria-pressed=true]')?.focus()}>返回组合列表</button>
    <ReadState loading={pairRead.loading} error={pairRead.error || (!detail ? '原句与所选组合不一致。' : '')} retry={reload} />
    {detail && !pairRead.loading && !pairRead.error && <>
<h4>{names.get(pair.left_id)} · {names.get(pair.right_id)} 的同文原句</h4>
<p className="ce-note">结合以下原句核查两个词条的具体用义。</p>{detail.examples.length ? detail.examples.map(record => <OriginalRecord key={record.record_id} record={record} onAnalyze={onAnalyze} />) : <p className="ce-note">暂无可展示的同文原句。</p>}</>}
    </div>}
  </section>
}
export function CorpusRelationCandidates({ leftId, rightId }: { leftId: string; rightId: string }) {
  const [open, setOpen] = useState(false); const [retry, setRetry] = useState(0)
  const summaryRead = useApi<Summary>(open ? `/evidence?${evidenceQuery(DEFAULT)}` : null, retry)
  const summary = sameEvidenceScope(summaryRead.data, DEFAULT) ? summaryRead.data : null
  const pairRead = useApi<Pairs>(open && summary ? `/evidence/cooccurrence?${evidenceQuery(DEFAULT, { left_id: leftId, right_id: rightId, snapshot_id: summary.snapshot_id, limit: '6' })}` : null, retry)
  const [left, right] = [leftId, rightId].sort()
  const pair = pairRead.data?.pair_summary
  const data = summary && sameEvidenceScope(pairRead.data, DEFAULT, summary.snapshot_id)
    && pair?.left_id === left && pair?.right_id === right && Array.isArray(pairRead.data?.examples) ? pairRead.data : null
  return <details className="ce-pair" onToggle={event => setOpen(event.currentTarget.open)}>
<summary tabIndex={0}>查看贴吧同文共现</summary>
<ReadState loading={summaryRead.loading || pairRead.loading} error={summaryRead.error || pairRead.error || (open && !data ? '共现记录与所选词条不一致。' : '')} retry={() => setRetry(n => n + 1)} />{data && !summaryRead.error && !pairRead.error && !summaryRead.loading && !pairRead.loading && <>
<FrozenNote data={data} />
<p>同一正文候选 {evidenceNumber(data.pair_summary?.shared_records)} 条；涉及讨论串 {evidenceNumber(data.pair_summary?.supporting_threads)} 个。</p>
{Boolean(data.pair_summary?.same_form_overlap) && <p className="ce-note">包含同词形或同位置重叠。</p>}{data.examples.length ? data.examples.map(record => <OriginalRecord key={record.record_id} record={record} />) : <p className="ce-note">暂无同文原句。</p>}</>}</details>
}
