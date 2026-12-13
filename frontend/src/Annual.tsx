import Select from './Select'
import WorkspaceTabs from './WorkspaceTabs'
import { useEffect, useMemo, useState } from 'react'
import { Download, RefreshCw } from 'lucide-react'
import { api, exportJson, number } from './api'
import { Chart, EmptyState, ErrorState, Loading, chartBase } from './ui'
import type { AnnualItem, AnnualReport, AnnualScope } from './annual-types'
import './annual.css'

type Metric = 'matched_posts' | 'occurrences' | 'per_1000'
type Grain = 'month' | 'day'
const METRICS: Record<Metric, string> = { matched_posts: '含词帖子数', occurrences: '字面出现次数', per_1000: '每千样本帖含词帖数' }
const SCOPES: Record<AnnualScope, string> = { all: '全部年度真实样本', campaign: '仅本任务已观察样本' }

export function useAnnualReport(revision: number, onUpdated?: () => void, scope: AnnualScope = 'all') {
  const [snapshot, setSnapshot] = useState<{ scope: AnnualScope; data: AnnualReport | null; error: string; busy: boolean }>({ scope, data: null, error: '', busy: true })
  useEffect(() => {
    let alive = true
    let timer: number | undefined
    let running = false
    let lastDataRevision: string | null | undefined
    const controller = new AbortController()
    const refresh = async () => {
      setSnapshot(current => ({ scope, data: current.scope === scope ? current.data : null, error: current.scope === scope ? current.error : '', busy: true }))
      try {
        const next = await api<AnnualReport>(`/annual?cohort=${scope}`, { signal: controller.signal })
        if (!alive) return
        if (next.cohort?.scope !== scope) throw new Error('报告样本范围与请求不符，未显示该响应')
        running = next.campaign.status === 'running'
        const changed = next.data_revision === undefined || (next.data_revision !== null && next.data_revision !== lastDataRevision)
        lastDataRevision = next.data_revision
        setSnapshot({ scope, data: next, error: '', busy: true }); if (changed) onUpdated?.()
      } catch (cause) {
        if (alive) setSnapshot(current => ({ ...current, error: cause instanceof Error ? cause.message : '年度样本读取失败' }))
      } finally {
        if (alive) {
          setSnapshot(current => ({ ...current, busy: false }))
          if (running) timer = window.setTimeout(refresh, 15000)
        }
      }
    }
    void refresh()
    return () => { alive = false; controller.abort(); window.clearTimeout(timer) }
  }, [revision, onUpdated, scope])
  // Guard during render too: effects run after paint, so clearing only in the effect can flash the old scope.
  return snapshot.scope === scope ? snapshot : { scope, data: null, error: '', busy: true }
}

export function annualValues(item: AnnualItem, data: AnnualReport, grain: Grain, metric: Metric): (number | null)[] {
  if (grain === 'month') return item.monthly.map(month => month.sample_posts > 0 ? month[metric] : null)
  const counts = metric === 'occurrences' ? item.daily_occurrences : item.daily_posts
  return counts.map((count, i) => {
    const denominator = data.daily_sample_posts[i]
    if (count == null || denominator == null || denominator <= 0) return null
    return metric === 'per_1000' ? Math.round(count / denominator * 1000000) / 1000 : count
  })
}

export default function AnnualPanel({ revision, onMeme, onUpdated, active = true }: { revision: number; onMeme: (id: string) => void; onUpdated?: () => void; active?: boolean }) {
  const [retry, setRetry] = useState(0)
  const [scope, setScope] = useState<AnnualScope>('all')
  const { data, error, busy } = useAnnualReport(revision + retry, onUpdated, scope)
  const [view, setView] = useState<'trend' | 'table'>('trend')
  const [selectedIds, setSelectedIds] = useState<string[]>(['m001', 'm002', 'm003'])
  const [query, setQuery] = useState('')
  const [metric, setMetric] = useState<Metric>('per_1000')
  const [grain, setGrain] = useState<Grain>('month')
  const selected = data?.items.filter(item => selectedIds.includes(item.id)) || []
  const filtered = data?.items.filter(item => `${item.name} ${item.aliases.join(' ')} ${item.current_meaning}`.toLowerCase().includes(query.trim().toLowerCase())) || []
  const option = useMemo(() => ({
    ...chartBase,
    legend: { type: 'scroll', top: 0, textStyle: { color: '#566575', fontSize: 12 } },
    grid: { left: 50, right: 20, top: 45, bottom: 42 },
    xAxis: { type: 'category', data: data ? grain === 'month' ? data.months.map(month => month.month) : data.dates : [], boundaryGap: false, axisLabel: { color: '#566575', fontSize: 12 }, axisLine: { lineStyle: { color: '#d7dfe6' } } },
    yAxis: { type: 'value', min: 0, minInterval: metric === 'per_1000' ? undefined : 1, axisLabel: { color: '#566575', fontSize: 12 }, splitLine: { lineStyle: { color: '#e6ebef' } } },
    series: data ? data.items.filter(item => selectedIds.includes(item.id)).map(item => ({ name: `${item.name} · 原表行${item.provenance.row}`, type: 'line', connectNulls: false, smooth: false, showSymbol: true, symbolSize: grain === 'month' ? 7 : 4, data: annualValues(item, data, grain, metric) })) : [],
  }), [data, selectedIds, metric, grain])
  const toggle = (id: string) => setSelectedIds(current => current.includes(id) ? current.filter(value => value !== id) : current.length < 6 ? [...current, id] : current)
  return <section id="annual-sample" className="panel annual-panel" aria-label="微博年度对比">
    <div className="workspace-heading"><div><h2>微博年度对比</h2><p>2025-10-26 — 2026-10-25 · 按月或按日比较词条出现情况</p></div><button className="button secondary" disabled={busy} onClick={() => setRetry(value => value + 1)}><RefreshCw size={14} className={busy ? 'spin' : ''} />刷新样本</button></div>
    <div className="annual-controls"><label>样本范围<Select aria-label="年度样本范围" value={scope} onChange={event => setScope(event.target.value as AnnualScope)}>{Object.entries(SCOPES).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</Select></label><label>对比指标<Select aria-label="年度对比指标" value={metric} onChange={event => setMetric(event.target.value as Metric)}>{Object.entries(METRICS).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</Select></label><label>时间粒度<Select aria-label="年度时间粒度" value={grain} onChange={event => setGrain(event.target.value as Grain)}><option value="month">按月</option><option value="day">按日</option></Select></label>{data && <button className="button secondary" onClick={() => exportJson(`memescope-weibo-20251026-20261025-${data.cohort.scope}.json`, data)}><Download size={14} />导出当前报告</button>}</div>
    {!data ? error ? <ErrorState message={error} retry={() => setRetry(value => value + 1)} /> : <Loading text="正在读取年度统计" /> : <>
      {error && <div className="notice" role="alert">读取失败，以下保留上次成功快照：{error}</div>}
      {!data.cohort.available && scope === 'campaign' && <div className="notice" role="status">尚未关联采集任务，请选择全部年度样本。</div>}
      <div className="annual-overview"><span>帖子总数<strong>{number(data.summary.sample_posts)}</strong></span><span>有样本的日期<strong>{data.summary.days_with_samples}<small> / {data.days} 天</small></strong></span><span>词条释义<strong>{data.catalog_count}<small> / {data.unique_names} 个名称</small></strong></span><span>数据更新时间<strong className="date-range">{new Date(data.generated_at).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })}</strong></span></div>
      <WorkspaceTabs id="annual-view" label="微博数据视图" value={view} onChange={setView} compact items={[{ value: 'trend', label: '趋势对比' }, { value: 'table', label: '统计明细' }]} />
      <div role="tabpanel" id="annual-view-panel-trend" aria-labelledby="annual-view-trend" hidden={view !== 'trend'}>
        <div className="annual-compare-layout"><div className="compare-picker"><label className="field"><span>选择词条 · 最多6项</span><input aria-label="筛选年度释义" value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索名称、别名、释义…" /></label><div className="annual-selection-meta"><span>已选 {selected.length} 项</span><button className="text-link" onClick={() => setSelectedIds([])}>清空选择</button></div>
          <div className="annual-selector" role="group" aria-label="选择年度对比释义">{filtered.map(item => <button type="button" className="annual-choice" key={item.id} aria-pressed={selectedIds.includes(item.id)} disabled={!selectedIds.includes(item.id) && selectedIds.length >= 6} onClick={() => toggle(item.id)} title={item.current_meaning}><span>{item.name}<small>原表行{item.provenance.row} · {number(item.matched_posts)}帖</small></span><i aria-hidden="true" /></button>)}{!filtered.length && <p>没有匹配释义。</p>}</div>
        </div><div className="compare-chart"><h3>{METRICS[metric]}</h3><p className="annual-note">{SCOPES[scope]} · {grain === 'month' ? '月度变化' : '每日变化'}</p>{selected.length ? active && view === 'trend' && <Chart option={option} height={355} label={`${SCOPES[scope]}：年度多释义${METRICS[metric]}${grain === 'month' ? '月度' : '逐日'}对比`} /> : <EmptyState title="选择要对比的词条" message="从左侧选择1至6项，查看变化曲线。" />}<p className="annual-note">统计已采集帖子中的词形匹配；空缺表示该时段没有样本。</p></div></div>
      </div>
      <div role="tabpanel" id="annual-view-panel-table" aria-labelledby="annual-view-table" hidden={view !== 'table'}><div className="workspace-heading"><h3>年度 / 月度数据表</h3><span className="muted tiny">{filtered.length} 条释义 · {METRICS[metric]}</span></div>
        <div className="annual-table-scroll" role="region" aria-label="150条释义年度月度统计表" tabIndex={0}><table className="annual-table"><thead><tr><th>释义 / 原表行</th><th>年度含词帖</th><th>年度字面次数</th><th>年度每千帖</th>{data.months.map(month => <th key={month.month} title={`${month.start_date} 至 ${month.end_date}，${month.days}天`}>{month.month}<small>{month.days}天</small></th>)}</tr></thead><tbody>
          <tr className="annual-denominator"><th>样本分母 N</th><td>{number(data.summary.sample_posts)}</td><td>按释义统计</td><td>含词帖数 × 1000 ÷ N</td>{data.months.map(month => <td key={month.month}>{number(month.sample_posts)}</td>)}</tr>
          {filtered.map(item => <tr key={item.id}><th><button className="text-link" onClick={() => onMeme(item.id)} title={item.current_meaning}>{item.name}</button><small>原表行{item.provenance.row}</small></th><td>{number(item.matched_posts)}</td><td>{number(item.occurrences)}</td><td>{number(item.per_1000)}</td>{item.monthly.map(month => <td key={month.month}>{number(month[metric])}</td>)}</tr>)}
        </tbody></table></div>

      </div>
    </>}
  </section>
}
