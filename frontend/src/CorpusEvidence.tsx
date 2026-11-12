import { useState } from 'react'
import { ArrowDownToLine, ArrowUpRight, RefreshCw } from 'lucide-react'
import { api, exportJson, number, safeUrl, useApi } from './api'
import type { DataMode } from './types'
import './corpus-evidence.css'

type Count = number | null
type Platform = 'tieba' | 'wb' | 'all'
type Role = 'all' | 'post' | 'floor' | 'preview'
interface Filters { platform: Platform; role: Role; month: string }
interface Quality { title_only?: boolean | number; body_incomplete?: boolean | number; context_missing?: boolean | number; context_truncated?: boolean | number; unknown_role?: boolean | number; metrics_missing?: string[] }
interface EvidenceItem { meme_id: string; name: string; matched_records: Count; occurrences: Count; posts: Count; floors: Count; previews: Count; with_context: Count; title_only: Count; quality: Quality }
interface Envelope { snapshot_id: string; built_at: string; source_read_started_at: string; source_read_finished_at: string; filters: Filters; window: { start: string; end: string; timezone: string; months: { month: string; days: number }[] }; warnings: string[] }
interface Summary extends Envelope { summary: { sample_status: 'sampled' | 'no_sample'; denominator_records: number; literal_records: Count; literal_occurrences: Count; record_definition_pairs: Count; nonzero_definitions: Count; quality: Quality }; items: EvidenceItem[] }
interface Hit { meme_id: string; term: string; start: number; end: number }
interface SourceContext { kind?: string; source_id?: string; published_date_shanghai?: string | null; within_annual_window?: boolean; receipt_sha256?: string }
interface EvidenceRecord { record_id: string; source_id: string; thread_key: string; platform: string; role: string; url?: string; published_day: string; collected_at?: string; text: string; context: string; hits: Hit[]; text_sha256: string; context_sha256: string | null; record_sha256: string; quality: Quality; context_sources: SourceContext[]; receipt_sha256s: string[]; metrics: Record<string, number | null> }
interface Examples extends Envelope { meme_id: string; name: string; matched_records: Count; sample_status: 'sampled' | 'no_sample'; selection_method: string; examples: EvidenceRecord[] }
interface Pair { left_id: string; right_id: string; shared_records: Count; supporting_threads: Count; same_form_overlap: Count }
interface Pairs extends Envelope { sample_status: 'sampled' | 'no_sample'; items: Pair[]; pair_summary?: Pair; examples: EvidenceRecord[] }
interface PilotStatus { snapshot_id: string; candidate_count: number; selected_definition_count: number; eligible_reference_count: number; human_gold_count: number; evaluation_status: string; zero_candidates: string[] }
const DEFAULT: Filters = { platform: 'tieba', role: 'all', month: 'all' }
const ROLES: Record<string, string> = { all: '全部类型', post: '主帖', floor: '楼层 / 非预览评论', preview: '预览回复', unknown: '角色未核实' }
const PLATFORMS: Record<string, string> = { tieba: '贴吧', wb: '微博', all: '贴吧 + 微博' }
export const evidenceNumber = (value: Count | undefined) => value === null || value === undefined ? '—' : number(value)
export function evidenceSourceUrl(value: string) {
  const href = safeUrl(value)
  if (!href) return undefined
  const url = new URL(href)
  return url.username || url.password ? undefined : href
}
export function evidenceQuery(filters: Filters, extra: Record<string, string> = {}) { return new URLSearchParams({ ...filters, ...extra }).toString() }
export function sameEvidenceScope(data: Envelope | null, filters: Filters, snapshotId?: string) { return Boolean(data && data.filters.platform === filters.platform && data.filters.role === filters.role && data.filters.month === filters.month && (!snapshotId || data.snapshot_id === snapshotId)) }
export function evidenceSegments(text: string, hits: Hit[]) {
  const chars = Array.from(text); const output: { text: string; hit: boolean }[] = []; let offset = 0
  const valid = hits.filter(h => Number.isInteger(h.start) && Number.isInteger(h.end) && h.start >= 0 && h.end > h.start && h.end <= chars.length && chars.slice(h.start, h.end).join('') === h.term).sort((a, b) => a.start - b.start || b.end - a.end)
  for (const hit of valid) { if (hit.start < offset) continue; output.push({ text: chars.slice(offset, hit.start).join(''), hit: false }, { text: hit.term, hit: true }); offset = hit.end }
  output.push({ text: chars.slice(offset).join(''), hit: false }); return output
}
function FrozenNote({ data }: { data: Envelope }) { return <p className="ce-note">冻结范围 {data.window.start} — {data.window.end}（上海）；快照 <code>{data.snapshot_id}</code>。源读取结束：{data.source_read_finished_at}。这是已保存样本，不是平台总体。</p> }
function ReadState({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) { return loading ? <p className="ce-note" role="status">正在读取已冻结证据…</p> : error ? <div className="ce-error" role="alert">
<p>{error}</p>
<p>未就绪时不扫描原库、不生成替代统计。</p>
<button className="button secondary small-button" onClick={retry}>重试读取</button>
</div> : null }
function FilterControls({ filters, months, change }: { filters: Filters; months: { month: string; days: number }[]; change: (next: Filters) => void }) { return <div className="ce-filters">
<label>平台<select value={filters.platform} onChange={e => change({ ...filters, platform: e.target.value as Platform })}>{Object.entries(PLATFORMS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
</label>
<label>记录类型<select value={filters.role} onChange={e => change({ ...filters, role: e.target.value as Role })}>{(['all', 'post', 'floor', 'preview'] as const).map(value => <option key={value} value={value}>{ROLES[value]}</option>)}</select>
</label>
<label>发表月份<select value={filters.month} onChange={e => change({ ...filters, month: e.target.value })}>
<option value="all">完整年度范围</option>{months.length === 0 && filters.month !== 'all' && <option value={filters.month}>{filters.month}</option>}{months.map(month => <option key={month.month} value={month.month}>{month.month} · {month.days}天</option>)}</select>
</label>
</div> }
function OriginalRecord({ record, onAnalyze }: { record: EvidenceRecord; onAnalyze?: (text: string, context?: string) => void }) {
  const url = evidenceSourceUrl(record.url || ''); const quality = record.quality
  const notices = [quality.title_only && '仅保存标题', quality.body_incomplete && '正文不完整', quality.context_missing && '缺少保存上下文', quality.context_truncated && '上下文已在采集时截断', quality.unknown_role && '回复角色未核实'].filter(Boolean)
  return <article className="ce-record">
<div className="ce-source">
<strong>{PLATFORMS[record.platform] || record.platform} · {ROLES[record.role] || '角色未核实'}</strong>
<span>{record.published_day}（上海）</span>
</div>
<p className="ce-note">源ID <code>{record.source_id}</code>{notices.length > 0 && `；${notices.join('；')}`}。纯文本存档不保证媒体、表情或回复树完整。</p>
<div className="ce-body" tabIndex={0} aria-label="保存原句全文">{evidenceSegments(record.text, record.hits).map((part, i) => part.hit ? <mark key={i}>{part.text}</mark> : part.text)}</div>{record.context ? <details className="ce-context">
<summary tabIndex={0}>已保存上下文（不是本条字面命中）</summary>
<pre tabIndex={0}>{record.context}</pre>{record.context_sources.map((source, i) => <p className="ce-note" key={i}>上下文源 {source.source_id || '未提供'} · {source.published_date_shanghai || '日期未知'}{source.within_annual_window === false ? ' · 年度范围外' : source.within_annual_window === undefined ? ' · 年度归属未知' : ''}</p>)}</details> : <p className="ce-note">本条没有保存上下文，不补造对话。</p>}<div className="ce-actions">{url && <a href={url} target="_blank" rel="noopener noreferrer">打开原来源<ArrowUpRight size={13} />
</a>}{onAnalyze && <button className="text-link" onClick={() => onAnalyze(record.text, record.context)}>带入原句与上下文识别</button>}</div>
<details className="ce-integrity">
<summary tabIndex={0}>来源与完整性核对信息</summary>
<dl>
<dt>记录ID</dt>
<dd>
<code>{record.record_id}</code>
</dd>
<dt>讨论串键</dt>
<dd>
<code>{record.thread_key}</code>
</dd>
<dt>正文 SHA256</dt>
<dd>
<code>{record.text_sha256}</code>
</dd>
<dt>上下文 SHA256</dt>
<dd>
<code>{record.context_sha256 || '无保存上下文'}</code>
</dd>
<dt>记录 SHA256</dt>
<dd>
<code>{record.record_sha256}</code>
</dd>
<dt>回执 SHA256（不同于正文）</dt>
<dd>{record.receipt_sha256s.length ? record.receipt_sha256s.map(sha => <code key={sha}>{sha}</code>) : '没有保存回执哈希，不补造'}</dd>
<dt>保存互动指标</dt>
<dd>{Object.entries(record.metrics).map(([key, value]) => <span key={key}>{key}：{evidenceNumber(value)}；</span>)}（— 为未知，不是0）</dd>
</dl>
</details>
</article>
}
function WordExamples({ id, summary, onAnalyze }: { id: string; summary: Summary; onAnalyze?: (text: string, context?: string) => void }) {
  const [retry, setRetry] = useState(0); const filters = summary.filters
  const read = useApi<Examples>(`/evidence/examples?${evidenceQuery(filters, { meme_id: id, snapshot_id: summary.snapshot_id, limit: '6' })}`, retry)
  const data = sameEvidenceScope(read.data, filters, summary.snapshot_id) && read.data?.meme_id === id ? read.data : null
  return <section className="ce-examples" aria-label="词条候选原句">
<ReadState loading={read.loading} error={read.error} retry={() => setRetry(n => n + 1)} />{data && !read.error && <>
<h4>{data.name} <code>{id}</code> · 字面候选 {evidenceNumber(data.matched_records)} 条</h4>
<p className="ce-note">以下最多6条只作原文展示，不是代表性抽样、人工金标或已确认烂梗用法。引用、讨论不等于作者在攻击。</p>{data.examples.length ? data.examples.map(record => <OriginalRecord key={record.record_id} record={record} onAnalyze={onAnalyze} />) : <p className="ce-note">{data.sample_status === 'no_sample' ? '当前筛选没有保存样本，不能据此断言不存在。' : '当前筛选未保存本词的有效字面候选；不补造例句。'}</p>}</>}</section>
}
function PilotPanel({ snapshotId }: { snapshotId: string }) {
  const [open, setOpen] = useState(false); const [retry, setRetry] = useState(0)
  const read = useApi<PilotStatus>(open ? `/evidence/pilot?snapshot_id=${encodeURIComponent(snapshotId)}` : null, retry)
  const [downloadError, setDownloadError] = useState('')
  const download = async () => { setDownloadError(''); try { const data = await api<unknown>(`/evidence/review-template?snapshot_id=${encodeURIComponent(snapshotId)}`); exportJson(`memescope-review-${snapshotId}.json`, data) } catch (error) { setDownloadError(error instanceof Error ? error.message : '标注模板未能读取。') } }
  return <details className="ce-pilot" onToggle={event => setOpen(event.currentTarget.open)}>
<summary tabIndex={0}>候选标注与评测准备</summary>
<ReadState loading={read.loading} error={read.error} retry={() => setRetry(n => n + 1)} />{read.data?.snapshot_id === snapshotId && !read.error && <>
<p>已准备 {number(read.data.candidate_count)} 条待核候选，覆盖 {number(read.data.selected_definition_count)} 个原定义；可核验的旧AI研读参考 {number(read.data.eligible_reference_count)} 条。</p>
<p className="ce-note">人工金标 {number(read.data.human_gold_count)} 条。没有独立人类金标时，准确率、F1等评测指标保持空值；AI研读不能冒充金标。线程和近重复按组划分，参考组不进入测试。</p>
<button className="button secondary small-button" onClick={() => void download()}>
<ArrowDownToLine size={14} />导出待审标注模板</button>{downloadError && <p className="ce-error" role="alert">{downloadError}</p>}</>}</details>
}
export function CorpusEvidencePanel({ mode, onAnalyze }: { mode: DataMode; onAnalyze: (text: string, context?: string) => void }) { return mode === 'real' ? <EvidenceBrowser onAnalyze={onAnalyze} /> : null }
function EvidenceBrowser({ onAnalyze, fixedId }: { onAnalyze: (text: string, context?: string) => void; fixedId?: string }) {
  const [open, setOpen] = useState(false); const [filters, setFilters] = useState<Filters>(DEFAULT); const [retry, setRetry] = useState(0); const [query, setQuery] = useState(''); const [selected, setSelected] = useState<string | null>(fixedId || null)
  const read = useApi<Summary>(open ? `/evidence?${evidenceQuery(filters)}` : null, retry)
  const data = sameEvidenceScope(read.data, filters) ? read.data : null
  const items = data?.items.filter(item => !query || `${item.meme_id} ${item.name}`.toLocaleLowerCase().includes(query.toLocaleLowerCase())).sort((a, b) => (b.matched_records ?? -1) - (a.matched_records ?? -1) || a.meme_id.localeCompare(b.meme_id)) || []
  return <details className={`ce-browser ${fixedId ? '' : 'panel'}`} onToggle={event => setOpen(event.currentTarget.open)}>
<summary tabIndex={0}>
<strong>{fixedId ? '分平台候选原句与完整性' : '分平台语料与原句证据'}</strong>
<span>字面候选 · 点击读取冻结快照</span>
</summary>
<div className="ce-content">
<p className="ce-note">区分主帖、楼层和不完整预览；保留150个原定义及同名条目。不会启动采集、扫描当前原库或自动提交模型。</p>
<FilterControls filters={filters} months={data?.window.months || []} change={next => { setFilters(next); if (!fixedId) setSelected(null) }} />
<div className="ce-actions">
<button className="button secondary small-button" onClick={() => setRetry(n => n + 1)}>
<RefreshCw size={13} />重新读取快照</button>{data && !read.loading && !read.error && !fixedId && <button className="button secondary small-button" onClick={() => exportJson(`memescope-evidence-${data.snapshot_id}.json`, data)}>
<ArrowDownToLine size={13} />导出当前150条统计</button>}</div>
<ReadState loading={read.loading} error={read.error} retry={() => setRetry(n => n + 1)} />{data && !read.loading && !read.error && <>
<FrozenNote data={data} />
<dl className="ce-summary">
<div>
<dt>保存记录（分母）</dt>
<dd>{number(data.summary.denominator_records)}</dd>
</div>
<div>
<dt>字面候选记录</dt>
<dd>{evidenceNumber(data.summary.literal_records)}</dd>
</div>
<div>
<dt>去重字面位置</dt>
<dd>{evidenceNumber(data.summary.literal_occurrences)}</dd>
</div>
<div>
<dt>非零原定义</dt>
<dd>{evidenceNumber(data.summary.nonzero_definitions)} / 150</dd>
</div>
</dl>
<p className="ce-note">分母含未命中的上下文记录；各定义候选可重叠，不能相加当语料总量。未知角色仅计入全部类型。首尾月份不是完整自然月。{data.summary.sample_status === 'no_sample' && '当前筛选没有保存样本，— 不是0。'}</p>{!fixedId && <>
<label className="ce-search">查找原ID或词形<input value={query} onChange={event => setQuery(event.target.value)} placeholder="例如：m001、人机" />
</label>
<div className="ce-table-wrap" tabIndex={0} aria-label="150原定义字面候选表">
<table>
<caption>当前范围的原定义 · {items.length} / 150</caption>
<thead>
<tr>
<th scope="col">原定义 / 词形</th>
<th scope="col">候选记录</th>
<th scope="col">主帖</th>
<th scope="col">楼层</th>
<th scope="col">预览</th>
<th scope="col">有上下文</th>
</tr>
</thead>
<tbody>{items.map(item => <tr key={item.meme_id}>
<th scope="row">
<button className="text-link" onClick={() => setSelected(item.meme_id)} aria-label={`查看${item.name}（${item.meme_id}）候选原句`}>
<code>{item.meme_id}</code> {item.name}</button>
</th>
<td>{evidenceNumber(item.matched_records)}</td>
<td>{evidenceNumber(item.posts)}</td>
<td>{evidenceNumber(item.floors)}</td>
<td>{evidenceNumber(item.previews)}</td>
<td>{evidenceNumber(item.with_context)}</td>
</tr>)}</tbody>
</table>
</div>{!items.length && <p className="ce-note">没有匹配的原ID或词形，统计不受此搜索影响。</p>}</>}{selected && <WordExamples key={`${data.snapshot_id}-${selected}-${evidenceQuery(filters)}`} id={selected} summary={data} onAnalyze={onAnalyze} />}{!fixedId && <><CooccurrenceQueue key={`${data.snapshot_id}-${evidenceQuery(filters)}`} summary={data} onAnalyze={onAnalyze} /><PilotPanel key={data.snapshot_id} snapshotId={data.snapshot_id} /></>}</>}</div>
</details>
}
export function CorpusWordEvidence({ id, mode, onAnalyze }: { id: string; mode: DataMode; onAnalyze: (text: string, context?: string) => void }) { return mode === 'real' ? <EvidenceBrowser key={id} fixedId={id} onAnalyze={onAnalyze} /> : null }
function CooccurrenceQueue({ summary, onAnalyze }: { summary: Summary; onAnalyze: (text: string, context?: string) => void }) {
  const [open, setOpen] = useState(false)
  const [retry, setRetry] = useState(0)
  const [pair, setPair] = useState<Pair | null>(null)
  const filters = summary.filters
  const listRead = useApi<Omit<Pairs, 'examples' | 'pair_summary'>>(open ? `/evidence/cooccurrence?${evidenceQuery(filters, { snapshot_id: summary.snapshot_id, limit: '20' })}` : null, retry)
  const list = sameEvidenceScope(listRead.data, filters, summary.snapshot_id) ? listRead.data : null
  const pairRead = useApi<Pairs>(open && pair ? `/evidence/cooccurrence?${evidenceQuery(filters, { snapshot_id: summary.snapshot_id, left_id: pair.left_id, right_id: pair.right_id, limit: '6' })}` : null, retry)
  const detail = sameEvidenceScope(pairRead.data, filters, summary.snapshot_id) && pairRead.data?.pair_summary?.left_id === pair?.left_id && pairRead.data?.pair_summary?.right_id === pair?.right_id ? pairRead.data : null
  const names = new Map(summary.items.map(item => [item.meme_id, item.name]))
  return <details className="ce-pair" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary tabIndex={0}>同文共现待复核候选（不新增审核关系）</summary>
    <p className="ce-note">按不同讨论串、共现记录数排列的最多20组统计候选；同形重叠、引用和普通义均需另行核对。现有20条审核关系不因频次而升级或增加。</p>
    <ReadState loading={listRead.loading} error={listRead.error} retry={() => setRetry(n => n + 1)} />
    {list && !listRead.loading && !listRead.error && <>
      <button className="button secondary small-button" onClick={() => exportJson(`memescope-cooccurrence-${summary.snapshot_id}.json`, list)}>导出统计候选清单</button>
      {list.items.length ? <ol className="ce-pair-list">{list.items.map(item => <li key={`${item.left_id}-${item.right_id}`}>
<button className="text-link" aria-pressed={pair?.left_id === item.left_id && pair?.right_id === item.right_id} onClick={() => setPair(item)}>{item.left_id} {names.get(item.left_id)} · {item.right_id} {names.get(item.right_id)}</button>
<span> · {evidenceNumber(item.shared_records)} 条正文 / {evidenceNumber(item.supporting_threads)} 个讨论串；同形重叠 {evidenceNumber(item.same_form_overlap)} 条</span>
</li>)}</ol> : <p className="ce-note">{list.sample_status === 'no_sample' ? '当前筛选没有保存样本，不能解释为无关系。' : '当前保存正文没有可列出的共现候选；不证明语义上不存在联系。'}</p>}
    </>}
    <ReadState loading={pairRead.loading} error={pairRead.error} retry={() => setRetry(n => n + 1)} />
    {detail && !pairRead.loading && !pairRead.error && <>
<h4>{pair?.left_id} · {pair?.right_id} 的同文原句</h4>
<p className="ce-note">仅用于逐句复核义项、引用对象和反例，不是已接受的关系证据。</p>{detail.examples.length ? detail.examples.map(record => <OriginalRecord key={record.record_id} record={record} onAnalyze={onAnalyze} />) : <p className="ce-note">没有可展示的同文原句，不补造证据。</p>}</>}
  </details>
}
export function CorpusRelationCandidates({ leftId, rightId }: { leftId: string; rightId: string }) {
  const [open, setOpen] = useState(false); const [retry, setRetry] = useState(0)
  const summaryRead = useApi<Summary>(open ? `/evidence?${evidenceQuery(DEFAULT)}` : null, retry); const summary = summaryRead.data
  const pairRead = useApi<Pairs>(open && summary ? `/evidence/cooccurrence?${evidenceQuery(DEFAULT, { left_id: leftId, right_id: rightId, snapshot_id: summary.snapshot_id, limit: '6' })}` : null, retry)
  const data = sameEvidenceScope(pairRead.data, DEFAULT, summary?.snapshot_id) ? pairRead.data : null
  return <details className="ce-pair" onToggle={event => setOpen(event.currentTarget.open)}>
<summary tabIndex={0}>另读贴吧统计共现（不改变已接受关系）</summary>
<ReadState loading={summaryRead.loading || pairRead.loading} error={summaryRead.error || pairRead.error} retry={() => setRetry(n => n + 1)} />{data && !summaryRead.error && !pairRead.error && !summaryRead.loading && !pairRead.loading && <>
<FrozenNote data={data} />
<p>同一正文候选 {evidenceNumber(data.pair_summary?.shared_records)} 条；涉及讨论串 {evidenceNumber(data.pair_summary?.supporting_threads)} 个。</p>
<p className="ce-note">{data.pair_summary?.same_form_overlap && '包含同词形 / 同位置重叠，不能算独立双词共用证据。'}共现只是统计候选，不证明同义、起源或因果；零共现不反驳既有语义关系，不向图中自动加边。</p>{data.examples.length ? data.examples.map(record => <OriginalRecord key={record.record_id} record={record} />) : <p className="ce-note">没有可展示的同正文共现原句，不补造双端证据。</p>}</>}</details>
}
