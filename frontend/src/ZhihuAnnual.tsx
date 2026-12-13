import { useMemo, useState } from 'react'
import { useApi, number } from './api'
import Select from './Select'
import WorkspaceTabs from './WorkspaceTabs'
import { Chart, EmptyState, ErrorState, Loading, chartBase } from './ui'
import './annual.css'

type Metric = 'matched_records' | 'occurrences' | 'per_1000'
interface MonthRow { month: string; start_date: string; end_date: string; days: number; sample_posts: number; matched_records: number | null; occurrences: number | null }
interface MonthlyItem { month: string; sample_posts: number; matched_records: number | null; occurrences: number | null; per_1000: number | null }
interface Item { meme_id: string; name: string; matched_records: number; occurrences: number; per_1000: number | null; monthly: MonthlyItem[] }
interface Report { start_date: string; end_date: string; generated_at: string; methodology: string; summary: { sample_posts: number; days_with_samples: number; matched_records: number; occurrences: number; catalog_count: number }; months: MonthRow[]; items: Item[] }
const METRICS: Record<Metric, string> = { matched_records: '含词记录数', occurrences: '词形出现次数', per_1000: '每千条记录含词数' }

export default function ZhihuAnnual() {
  const [retry, setRetry] = useState(0)
  const [view, setView] = useState<'trend' | 'table'>('trend')
  const [metric, setMetric] = useState<Metric>('matched_records')
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState(['m001', 'm002', 'm003'])
  const { data, error, loading } = useApi<Report>('/annual/zhihu', retry)
  const items = data?.items.filter(item => `${item.name} ${item.meme_id}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())) || []
  const chosen = data?.items.filter(item => selected.includes(item.meme_id)) || []
  const series = useMemo(() => ({ ...chartBase, legend: { top: 0, type: 'scroll' }, grid: { left: 58, right: 20, top: 45, bottom: 42 }, xAxis: { type: 'category', data: data?.months.map(month => month.month), boundaryGap: false }, yAxis: { type: 'value', min: 0, splitLine: { lineStyle: { color: '#e6ebef' } } }, series: chosen.map(item => ({ name: `${item.name} · ${item.meme_id}`, type: 'line', connectNulls: false, symbolSize: 6, data: item.monthly.map(month => month[metric]) })) }), [data, chosen, metric])
  return <section className="annual-panel panel" aria-label="知乎年度对比" aria-busy={loading}>
    <div className="workspace-heading"><div><h2>知乎年度对比</h2><p>{data ? `${data.start_date} — ${data.end_date} · 按月比较回答与文章中的词条出现情况` : '按月比较知乎回答与文章中的词条出现情况'}</p></div><button className="button secondary" disabled={loading} onClick={() => setRetry(n => n + 1)}>刷新数据</button></div>
    {error && <ErrorState message={error} retry={() => setRetry(n => n + 1)} />}{loading && !data && <Loading text="正在读取知乎年度统计" />}{data && <>
      <div className="annual-overview"><span>回答与文章<strong>{number(data.summary.sample_posts)}</strong></span><span>有样本的日期<strong>{data.summary.days_with_samples}<small> / 365 天</small></strong></span><span>含词记录<strong>{number(data.summary.matched_records)}</strong></span><span>词形出现次数<strong>{number(data.summary.occurrences)}</strong></span></div>
      <div className="annual-controls"><label>对比指标<Select aria-label="知乎年度对比指标" value={metric} onChange={event => setMetric(event.target.value as Metric)}>{Object.entries(METRICS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select></label></div>
      <WorkspaceTabs id="zhihu-view" label="知乎数据视图" value={view} onChange={setView} compact items={[{ value: 'trend', label: '趋势对比' }, { value: 'table', label: '统计明细' }]} />
      <div role="tabpanel" id="zhihu-view-panel-trend" aria-labelledby="zhihu-view-trend" hidden={view !== 'trend'}>
        <div className="annual-compare-layout"><div className="compare-picker"><label className="field"><span>搜索词条</span><input aria-label="筛选知乎年度词条" value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索名称或ID…" /></label><div className="annual-selection-meta"><span>已选 {selected.length} / 6 项</span><button className="text-link" onClick={() => setSelected([])}>清空选择</button></div><div className="annual-selector" role="group" aria-label="选择知乎年度对比词条">{items.map(item => <button type="button" className="annual-choice" key={item.meme_id} aria-pressed={selected.includes(item.meme_id)} disabled={!selected.includes(item.meme_id) && selected.length >= 6} onClick={() => setSelected(ids => ids.includes(item.meme_id) ? ids.filter(id => id !== item.meme_id) : ids.length < 6 ? [...ids, item.meme_id] : ids)}><span>{item.name}<small>{item.meme_id} · {number(item.matched_records)}条</small></span><i aria-hidden="true" /></button>)}</div></div><div className="compare-chart"><h3>{METRICS[metric]}</h3>{chosen.length ? <Chart option={series} height={355} label="知乎词条月度趋势" /> : <EmptyState title="选择要对比的词条" message="从左侧选择1至6项，查看变化曲线。" />}<p className="annual-note">统计正式系统词形匹配索引；每千条记录指标以当月知乎回答与文章数为分母。</p></div></div>
      </div>
      <div role="tabpanel" id="zhihu-view-panel-table" aria-labelledby="zhihu-view-table" hidden={view !== 'table'}>
        <div className="workspace-heading"><h3>知乎月度数据表 · {METRICS[metric]}</h3><span className="muted tiny">统计范围 {items.length} 条词条</span></div>
        <div className="annual-table-scroll" role="region" aria-label="知乎词条月度统计表" tabIndex={0}><table className="annual-table"><thead><tr><th>词条</th><th>年度含词记录</th><th>年度词形次数</th>{data.months.map(month => <th key={month.month} title={`${month.start_date} 至 ${month.end_date}`}>{month.month}<small>{month.days}天</small></th>)}</tr></thead><tbody><tr className="annual-denominator"><th>样本分母 N</th><td>{number(data.summary.sample_posts)}</td><td>—</td>{data.months.map(month => <td key={month.month}>{number(month.sample_posts)}</td>)}</tr>{items.map(item => <tr key={item.meme_id}><th>{item.name}<small>{item.meme_id}</small></th><td>{number(item.matched_records)}</td><td>{number(item.occurrences)}</td>{item.monthly.map(month => <td key={month.month}>{number(month[metric])}</td>)}</tr>)}</tbody></table></div>
      </div>
      <p className="annual-note">{data.methodology}</p>
    </>}</section>
}
