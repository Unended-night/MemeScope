import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight } from 'lucide-react'
import { api, number, safeUrl } from './api'
import type { AnnualItem, AnnualMonth, AnnualMonthlyExamples, AnnualScope } from './annual-types'
import './annual-evidence.css'

const SCOPES: Record<AnnualScope, string> = { all: '全部年度真实样本', campaign: '仅本任务已观察样本' }
const identity = (scope: AnnualScope, memeId: string, month: string) => JSON.stringify([scope, memeId, month])
type Snapshot = { key: string; data: AnnualMonthlyExamples | null; error: string; busy: boolean }

export function checkMonthlyEvidence(next: AnnualMonthlyExamples, scope: AnnualScope, memeId: string, month: string) {
  if (next?.cohort?.scope !== scope || next.meme_id !== memeId || next.month !== month || next.data_mode !== 'real' || next.platform !== 'wb' || next.time_zone !== 'Asia/Shanghai') {
    throw new Error('月份例帖的释义、月份、样本范围或数据类型与请求不符，未显示该响应')
  }
  if (next.limit !== 10 || !Array.isArray(next.examples) || next.examples.length > 10) throw new Error('月份例帖返回数量不符合最多10条的约定，未显示该响应')
}

export default function AnnualMonthlyEvidence({ items, months, scope }: { items: AnnualItem[]; months: AnnualMonth[]; scope: AnnualScope }) {
  const [memeId, setMemeId] = useState(items[0]?.id || '')
  const [month, setMonth] = useState(months[0]?.month || '')
  const key = identity(scope, memeId, month)
  const [snapshot, setSnapshot] = useState<Snapshot>({ key, data: null, error: '', busy: false })
  const generation = useRef(0)
  const controller = useRef<AbortController | null>(null)
  const mounted = useRef(false)
  // Only selection identity invalidates evidence. The parent report polls and
  // replaces items/months objects, but that must never trigger evidence reads.
  useEffect(() => {
    mounted.current = true
    generation.current++
    controller.current?.abort()
    setSnapshot({ key, data: null, error: '', busy: false })
    return () => { mounted.current = false; generation.current++; controller.current?.abort() }
  }, [key])
  const current = snapshot.key === key ? snapshot : { key, data: null, error: '', busy: false }
  const selected = items.find(item => item.id === memeId)
  const selectedMonth = months.find(value => value.month === month)
  async function load() {
    if (!selected || !selectedMonth) return
    controller.current?.abort()
    const request = new AbortController()
    controller.current = request
    const attempt = ++generation.current
    const active = () => mounted.current && generation.current === attempt && !request.signal.aborted
    setSnapshot(previous => ({ key, data: previous.key === key ? previous.data : null, error: '', busy: true }))
    try {
      const params = new URLSearchParams({ meme_id: memeId, month, cohort: scope })
      const next = await api<AnnualMonthlyExamples>(`/annual/examples?${params}`, { signal: request.signal })
      if (!active()) return
      checkMonthlyEvidence(next, scope, memeId, month)
      if (next.name !== selected.name || next.start_date !== selectedMonth.start_date || next.end_date !== selectedMonth.end_date || (next.source_row !== null && next.source_row !== selected.provenance.row)) throw new Error('月份例帖释义、原表行或日期边界与所选条件不符，未显示该响应')
      setSnapshot({ key, data: next, error: '', busy: false })
    } catch (cause) {
      if (active()) setSnapshot(previous => ({ key, data: previous.key === key ? previous.data : null, error: cause instanceof Error ? cause.message : '月份例帖读取失败', busy: false }))
    }
  }
  const result = current.data
  return <section className="annual-monthly-evidence" aria-label="指定月份真实例帖核查">
    <h3>指定月份真实例帖核查</h3>
    <p className="annual-note">独立读取提示：采集持续进行，本面板每次点击会读取新的独立快照，可能与主图数量不同，不是同一原子快照。切换选择不会自动请求，也不会改动主报告或其导出。</p>
    <div className="annual-controls annual-evidence-controls">
      <label>月度核查释义<select aria-label="月度核查释义" value={memeId} onChange={event => setMemeId(event.target.value)}>{items.map(item => <option key={item.id} value={item.id}>{item.name} · 原表行{item.provenance.row} · {item.id}</option>)}</select></label>
      <label>月度核查月份<select aria-label="月度核查月份" value={month} onChange={event => setMonth(event.target.value)}>{months.map(value => <option key={value.month} value={value.month}>{value.month}（{value.start_date} 至 {value.end_date}）</option>)}</select></label>
      <button className="button secondary small-button" onClick={() => void load()} disabled={current.busy || !selected || !selectedMonth}>读取该月例帖</button>
    </div>
    <p className="annual-note">核查条件：{selected?.name || '未选择释义'} · 原表行{selected?.provenance.row ?? '未知'} · {memeId || '—'} · {month || '—'} · {SCOPES[scope]}。按正文词形核查，不按检索词元数据补计。</p>
    <div role="region" aria-label="指定月份例帖读取结果" aria-busy={current.busy}>
      <p role="status" className="annual-note">{current.busy ? '正在读取该月独立快照…' : result ? `已读取 ${new Date(result.generated_at).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })}（上海）` : '尚未读取；请点击“读取该月例帖”。'}</p>
      {current.error && <p className="notice" role="alert">读取失败：{current.error}{result && '；以下保留同一释义、月份和范围的上次成功快照，并非本次结果。'}</p>}
      {current.busy && result && <p className="annual-note">等待新结果期间保留同一选择的上次成功快照。</p>}
      {result && <>
        <p className="annual-note">结果条件：{result.name} · {result.meme_id} · 原表行{result.source_row ?? '未知'} · {result.start_date} 至 {result.end_date}（上海） · {SCOPES[result.cohort.scope]}</p>
        {result.warning && <p className="notice" role="note">{result.warning}</p>}
        {!result.cohort.available && <p className="notice">当前任务标识不可核实；本任务范围不以全部样本替代。</p>}
        <dl className="annual-evidence-counts">
          <div><dt>该月所选范围样本分母 N</dt><dd>{number(result.sample_posts)}</dd></div>
          <div><dt>该月含词帖子数</dt><dd>{number(result.matched_posts)}</dd></div>
          <div><dt>该月字面出现次数</dt><dd>{number(result.occurrences)}</dd></div>
          <div><dt>该月每千样本帖含词帖数</dt><dd>{number(result.per_1000)}</dd></div>
          <div><dt>该月本任务 / 其他真实帖</dt><dd>{number(result.current_campaign_posts)} / {number(result.other_real_posts)}</dd></div>
        </dl>
        <p className="annual-note">该次读取的全年度来源构成：全部 {number(result.cohort.all_sample_posts)} / 本任务 {number(result.cohort.current_campaign_posts)} / 其他 {number(result.cohort.other_real_posts)} 帖（不是该月分母）。</p>
        {result.sample_posts === 0 ? <p className="notice">该月所选范围没有有效样本；“—”表示频率未知，不是微博零使用。</p> : result.matched_posts === 0 ? <p className="notice">该月有有效样本，但当前样本内未命中此词形（0）；不代表微博中不存在该词。</p> : null}
        <p className="annual-note">展示 {result.examples.length} / 最多10条，按上海发表日、源ID降序；不是全部命中，也不是具有代表性的随机样本。字面命中不等于目标梗义。来源链接未进行在线可用性核验。</p>
        {result.examples.length > 0 && <div className="annual-evidence-list" role="region" aria-label="该月真实例帖列表" tabIndex={0}>{result.examples.map(example => <article className="example-card" key={example.source_id}>
          <div><time>{example.published_date_shanghai}（上海）</time><span className="neutral-tag">{example.current_campaign ? '本任务已观察' : '其他真实样本'}</span></div>
          <p>{example.text}{example.text_truncated && '…（展示节选）'}</p>
          <small>帖子ID {example.source_id} · 实际检索词：{example.query || '未记录'} · 发表精度：{example.published_precision || '未记录'}</small>
          <small>采集正文状态：{example.body_truncated === true ? '已识别为截断，保存的可见正文可能不完整' : example.body_truncated === false ? '未识别为截断，不保证媒体或被转发原文齐全' : '未知，不能推断全文完整'}。展示状态：{example.text_truncated ? '界面节选，最多700字符' : '未作展示节选'}。</small>
          {safeUrl(example.url) ? <a href={safeUrl(example.url)} target="_blank" rel="noopener noreferrer">打开微博来源<ArrowUpRight size={13} /></a> : <small>无可验证来源链接</small>}
        </article>)}</div>}
        <p className="annual-note">{result.methodology}</p>
      </>}
    </div>
  </section>
}
