import { useMemo, useState } from 'react'
import { Download, RefreshCw } from 'lucide-react'
import { exportJson, number, useApi } from './api'
import { Chart, EmptyState, ErrorState, Loading, chartBase } from './ui'
import Select from './Select'
import WorkspaceTabs from './WorkspaceTabs'
import { WordExamples, sameEvidenceScope, type Summary } from './CorpusEvidence'

interface TrendReport extends Summary { months: { month: string; days: number; summary: Summary['summary']; items: Summary['items'] }[] }
type Metric = 'matched_records' | 'occurrences' | 'per1000'
const METRICS = { matched_records: '含词记录数', occurrences: '词形出现次数', per1000: '每千条记录含词数' }
export function monthlyValue(item: Summary['items'][number] | undefined, denominator: number, metric: Metric) {
  if (!denominator || !item || item.matched_records == null) return null
  return metric === 'per1000' ? Math.round(item.matched_records / denominator * 1000000) / 1000 : item[metric]
}
export default function TiebaAnnual({ onMeme, onAnalyze }: { onMeme: (id: string) => void; onAnalyze: (text: string, context?: string) => void }) {
  const [role, setRole] = useState('all'), [retry, setRetry] = useState(0), [metric, setMetric] = useState<Metric>('matched_records')
  const [view, setView] = useState<'trend' | 'table'>('trend'), [selected, setSelected] = useState(['m001', 'm002', 'm003']), [query, setQuery] = useState('')
  const [example, setExample] = useState<{ id: string; month: string } | null>(null)
  const read = useApi<TrendReport>(`/evidence/trends?platform=tieba&role=${role}`, retry)
  const data = sameEvidenceScope(read.data, { platform: 'tieba', role: role as Summary['filters']['role'], month: 'all' }) ? read.data : null
  const filtered = data?.items.filter(item => `${item.name} ${item.meme_id}`.includes(query.trim())) || []
  const chosen = data?.items.filter(item => selected.includes(item.meme_id)) || []
  const option = useMemo(() => ({ ...chartBase, legend: { top: 0, type: 'scroll' }, grid: { left: 58, right: 20, top: 45, bottom: 32 }, xAxis: { type: 'category', data: data?.months.map(month => month.month), boundaryGap: false }, yAxis: { type: 'value', min: 0, splitLine: { lineStyle: { color: '#e6ebef' } } }, series: chosen.map(item => ({ name: `${item.name} · ${item.meme_id}`, type: 'line', connectNulls: false, symbolSize: 6, data: data?.months.map(month => monthlyValue(month.items.find(entry => entry.meme_id === item.meme_id), month.summary.denominator_records, metric)) })) }), [data, selected, metric])
  const exampleMonth = data?.months.find(month => month.month === example?.month)
  const summary: Summary | null = data && exampleMonth ? { ...data, filters: { ...data.filters, month: exampleMonth.month }, summary: exampleMonth.summary, items: exampleMonth.items } : null
  return <section className="annual-panel panel" aria-label="贴吧年度对比" aria-busy={read.loading}>
    <div className="workspace-heading"><div><h2>贴吧年度对比</h2><p>按月比较词条在主帖、楼层和回复中的出现情况。</p></div><button className="button secondary" disabled={read.loading} onClick={() => setRetry(n => n + 1)}><RefreshCw size={14} />刷新数据</button></div>
    <div className="annual-controls"><label>记录类型<Select aria-label="贴吧年度记录类型" value={role} onChange={event => { setRole(event.target.value); setExample(null) }}><option value="all">主帖与全部回复</option><option value="post">主帖</option><option value="floor">楼层与评论</option><option value="preview">预览回复</option></Select></label><label>对比指标<Select aria-label="贴吧年度对比指标" value={metric} onChange={event => setMetric(event.target.value as Metric)}>{Object.entries(METRICS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select></label>{data && <button className="button secondary" disabled={read.loading || Boolean(read.error)} onClick={() => exportJson('memescope-tieba-monthly.json', data)}><Download size={14} />导出报告</button>}</div>
    {read.error ? <ErrorState message={read.error} retry={() => setRetry(n => n + 1)} /> : !data ? <Loading text="正在读取贴吧月度统计" /> : <>
      {read.loading && <p role="status" className="annual-note">正在更新统计…</p>}
      <div className="annual-overview"><span>记录总数<strong>{number(data.summary.denominator_records)}</strong></span><span>含词记录<strong>{number(data.summary.literal_records)}</strong></span><span>词形出现次数<strong>{number(data.summary.literal_occurrences)}</strong></span><span>统计时间<strong className="date-range">{data.window.start} — {data.window.end}</strong></span></div>
      <label className="field tieba-search"><span>搜索词条</span><input aria-label="筛选贴吧年度词条" placeholder="搜索名称或ID…" value={query} onChange={event => setQuery(event.target.value)} /></label>
      <WorkspaceTabs id="tieba-view" label="贴吧数据视图" value={view} onChange={setView} compact items={[{ value: 'trend', label: '趋势对比' }, { value: 'table', label: '月度明细与原句' }]} />
      <div role="tabpanel" id="tieba-view-panel-trend" aria-labelledby="tieba-view-trend" hidden={view !== 'trend'}>
        <div className="annual-compare-layout"><div className="compare-picker"><div className="annual-selection-meta"><span>已选 {selected.length} / 6 项</span><button className="text-link" onClick={() => setSelected([])}>清空选择</button></div><div className="annual-selector">{!filtered.length && <p className="annual-note">没有匹配词条。</p>}{filtered.map(item => <label key={item.meme_id}><input type="checkbox" checked={selected.includes(item.meme_id)} disabled={!selected.includes(item.meme_id) && selected.length >= 6} onChange={() => setSelected(ids => ids.includes(item.meme_id) ? ids.filter(id => id !== item.meme_id) : ids.length < 6 ? [...ids, item.meme_id] : ids)} /><span>{item.name}<small>{item.meme_id} · {number(item.matched_records)}条</small></span></label>)}</div></div><div className="compare-chart"><h3>{METRICS[metric]}</h3>{chosen.length ? view === 'trend' && <Chart option={option} height={355} label="贴吧词条月度趋势" /> : <EmptyState title="选择要对比的词条" message="从左侧选择1至6项，查看变化曲线。" />}<p className="annual-note">统计已保存语料中的词形匹配；“—”表示该月没有样本。</p></div></div>
      </div>
      <div role="tabpanel" id="tieba-view-panel-table" aria-labelledby="tieba-view-table" hidden={view !== 'table'}>
        <div className="workspace-heading"><h3>月度数据表 · {METRICS[metric]}</h3><span className="muted tiny">点击月份中的数值查看原句</span></div>
        <div className="annual-table-scroll" role="region" aria-label="贴吧月度统计表" tabIndex={0}><table className="annual-table"><thead><tr><th>词条</th><th>全年含词记录</th>{data.months.map(month => <th key={month.month}>{month.month}<small>{month.days}天</small></th>)}</tr></thead><tbody><tr><th>记录总数</th><td>{number(data.summary.denominator_records)}</td>{data.months.map(month => <td key={month.month}>{number(month.summary.denominator_records)}</td>)}</tr>{filtered.map(item => <tr key={item.meme_id}><th><button className="text-link" onClick={() => onMeme(item.meme_id)}>{item.name}</button><small>{item.meme_id}</small></th><td>{number(item.matched_records)}</td>{data.months.map(month => <td key={month.month}><button className="text-link" aria-label={`查看${item.name} ${month.month}贴吧原句`} onClick={() => setExample({ id: item.meme_id, month: month.month })}>{number(monthlyValue(month.items.find(entry => entry.meme_id === item.meme_id), month.summary.denominator_records, metric))}</button></td>)}</tr>)}</tbody></table></div>
        {!filtered.length && <p className="annual-note">没有匹配词条，请调整搜索条件。</p>}
        {example && summary && <WordExamples key={`${data.snapshot_id}-${role}-${example.id}-${example.month}`} id={example.id} summary={summary} onAnalyze={onAnalyze} />}
      </div>
    </>}
  </section>
}
