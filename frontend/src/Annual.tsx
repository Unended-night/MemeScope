import Select from './Select'
import WorkspaceTabs from './WorkspaceTabs'
import { useEffect, useMemo, useState } from 'react'
import { ArrowUpRight, Download, RefreshCw } from 'lucide-react'
import { api, exportJson, number, safeUrl } from './api'
import { Chart, EmptyState, ErrorState, Loading, chartBase } from './ui'
import type { AnnualItem, AnnualReport, AnnualScope } from './annual-types'
import AnnualMonthlyEvidence from './AnnualMonthlyEvidence'
import './annual.css'

type Metric = 'matched_posts' | 'occurrences' | 'per_1000'
type Grain = 'month' | 'day'
const METRICS: Record<Metric, string> = { matched_posts: '含词帖子数', occurrences: '字面出现次数', per_1000: '每千样本帖含词帖数' }
const COVERAGE = { pending: '未检索', partial: '部分', blocked: '受限/中断', visible_end: '可见结束' }
const STATUS: Record<string, string> = { not_started: '未启动', ready: '就绪', running: '采集中', paused: '已暂停', interrupted: '已中断', error: '错误', completed: '任务结束', visible_end: '可见结果结束', capped: '达到边界', needs_verification: '需要验证，采集已暂停', visible_search_exhausted: '可见搜索已结束（非全量）', finished_with_gaps: '本轮结束，仍有覆盖缺口' }

const SCOPES: Record<AnnualScope, string> = { all: '全部年度真实样本', campaign: '仅本任务已观察样本' }
const sampleShare = (share: number | null) => share == null ? '—' : `${(100 * share).toFixed(2)}%`

export function useAnnualReport(revision: number, onUpdated?: () => void, scope: AnnualScope = 'all', onSettled?: () => void) {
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
        if (alive) { setSnapshot(current => ({ ...current, busy: false })); if (running) timer = window.setTimeout(refresh, 15000); onSettled?.() }
      }
    }
    void refresh()
    return () => { alive = false; controller.abort(); window.clearTimeout(timer) }
  }, [revision, onUpdated, scope, onSettled])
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

export default function AnnualPanel({ revision, onMeme, onUpdated, onSettled, active = true }: { revision: number; onMeme: (id: string) => void; onUpdated?: () => void; onSettled?: () => void; active?: boolean }) {
  const [retry, setRetry] = useState(0)
  const [scope, setScope] = useState<AnnualScope>('all')
  const { data, error, busy } = useAnnualReport(revision + retry, onUpdated, scope, onSettled)
  const quality = data?.summary.sampling_quality
  const [view, setView] = useState<'trend' | 'table' | 'examples' | 'coverage' | 'info'>('trend')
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
      <WorkspaceTabs id="annual-view" label="微博数据视图" value={view} onChange={setView} compact items={[{ value: 'trend', label: '趋势对比' }, { value: 'table', label: '统计明细' }, { value: 'examples', label: '原句核查' }, { value: 'coverage', label: '采集覆盖' }, { value: 'info', label: '数据说明' }]} />
      <div role="tabpanel" id="annual-view-panel-trend" aria-labelledby="annual-view-trend" hidden={view !== 'trend'}>
        <div className="annual-compare-layout"><div className="compare-picker"><label className="field"><span>选择词条 · 最多6项</span><input aria-label="筛选年度释义" value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索名称、别名、释义…" /></label><div className="annual-selection-meta"><span>已选 {selected.length} 项</span><button className="text-link" onClick={() => setSelectedIds([])}>清空选择</button></div>
          <div className="annual-selector" role="group" aria-label="选择年度对比释义">{filtered.map(item => <label key={item.id} title={item.current_meaning}><input type="checkbox" checked={selectedIds.includes(item.id)} disabled={!selectedIds.includes(item.id) && selectedIds.length >= 6} onChange={() => toggle(item.id)} /><span>{item.name}<small>原表行{item.provenance.row} · {number(item.matched_posts)}帖</small></span></label>)}{!filtered.length && <p>没有匹配释义。</p>}</div>
        </div><div className="compare-chart"><h3>{METRICS[metric]}</h3><p className="annual-note">{SCOPES[scope]} · {grain === 'month' ? '月度变化' : '每日变化'}</p>{selected.length ? active && view === 'trend' && <Chart option={option} height={355} label={`${SCOPES[scope]}：年度多释义${METRICS[metric]}${grain === 'month' ? '月度' : '逐日'}对比`} /> : <EmptyState title="选择要对比的词条" message="从左侧选择1至6项，查看变化曲线。" />}<p className="annual-note">统计已采集帖子中的词形匹配；空缺表示该时段没有样本。</p></div></div>
      </div>
      <div role="tabpanel" id="annual-view-panel-table" aria-labelledby="annual-view-table" hidden={view !== 'table'}><div className="workspace-heading"><h3>年度 / 月度数据表</h3><span className="muted tiny">{filtered.length} 条释义 · {METRICS[metric]}</span></div>
        <div className="annual-table-scroll" role="region" aria-label="150条释义年度月度统计表" tabIndex={0}><table className="annual-table"><thead><tr><th>释义 / 原表行</th><th>年度含词帖</th><th>年度字面次数</th><th>年度每千帖</th>{data.months.map(month => <th key={month.month} title={`${month.start_date} 至 ${month.end_date}，${month.days}天`}>{month.month}<small>{month.days}天</small></th>)}</tr></thead><tbody>
          <tr className="annual-denominator"><th>样本分母 N</th><td>{number(data.summary.sample_posts)}</td><td>不累计释义</td><td>仅样本比例</td>{data.months.map(month => <td key={month.month}>{number(month.sample_posts)}</td>)}</tr>
          {filtered.map(item => <tr key={item.id}><th><button className="text-link" onClick={() => onMeme(item.id)} title={item.current_meaning}>{item.name}</button><small>原表行{item.provenance.row}</small></th><td>{number(item.matched_posts)}</td><td>{number(item.occurrences)}</td><td>{number(item.per_1000)}</td>{item.monthly.map(month => <td key={month.month}>{number(month[metric])}</td>)}</tr>)}
        </tbody></table></div>

      </div>
      <div role="tabpanel" id="annual-view-panel-examples" aria-labelledby="annual-view-examples" hidden={view !== 'examples'}>
        <AnnualMonthlyEvidence items={data.items} months={data.months} scope={scope} />
        <h3 className="section-heading">已选词条的年度例帖</h3>
<div className="annual-examples">{selected.map(item => <div key={item.id}><h3>{item.name} · 原表行{item.provenance.row}</h3><p className="annual-note">{item.current_meaning}</p>{item.examples.length ? item.examples.map(example => <article className="example-card" key={example.source_id}><div><time>{example.published_date_shanghai}（上海）</time><span className="neutral-tag">{example.current_campaign ? '本任务已观察' : '其他真实样本'}</span></div><p>{example.text}{example.text_truncated && '…（展示节选）'}</p><small>帖子ID {example.source_id} · 实际检索词：{example.query || '未记录'}</small>{safeUrl(example.url) ? <a href={safeUrl(example.url)} target="_blank" rel="noopener noreferrer">打开微博来源<ArrowUpRight size={13} /></a> : <small>无可验证来源链接</small>}</article>) : <p className="annual-note">暂无年度窗内真实例帖，定义仍保留。</p>}</div>)}</div>
      </div>
      <div role="tabpanel" id="annual-view-panel-coverage" aria-labelledby="annual-view-coverage" hidden={view !== 'coverage'}><div className="workspace-heading"><div><h3>检索覆盖矩阵</h3><p>按关键词与月份查看检索状态，单元格显示已读取页数。</p></div><span className="neutral-tag">{STATUS[data.campaign.status] || data.campaign.status}</span></div><div className="annual-overview"><span>已检索关键词×月<strong>{number(data.summary.requested_keyword_months)}<small> / {number(data.summary.keyword_months)}</small></strong></span><span>已读至可见结果末尾<strong>{number(data.summary.visible_end_keyword_months)}</strong></span><span>主队列请求<strong>{number(data.campaign.request_count)}</strong></span><span>查询词<strong>{number(data.campaign.query_count)}</strong></span></div>
        <div className="annual-table-scroll" role="region" aria-label="关键词月份检索覆盖表" tabIndex={0}><table className="annual-table"><thead><tr><th>实际查询词</th>{data.months.map(month => <th key={month.month}>{month.month}</th>)}</tr></thead><tbody>{data.coverage.map(row => <tr key={row.keyword}><th>{row.keyword}<small>{row.meme_ids.length}条释义</small></th>{row.months.map(cell => <td key={cell.month}><span className={`annual-coverage ${cell.status}`}>{COVERAGE[cell.status]}</span><small>{cell.pages}页</small></td>)}</tr>)}</tbody></table></div>

      </div>
      <div role="tabpanel" id="annual-view-panel-info" aria-labelledby="annual-view-info" hidden={view !== 'info'} className="workspace-info">
        <h3>统计口径</h3><p>以所选范围内的已采集帖子为分母，按正文词形统计含词帖子与出现次数。同名词条的不同释义分别保留，帖子总数按原文去重。每千帖指标用于比较样本内的出现比例，样本来自关键词检索。</p><p>“—”表示该时段缺少样本，0表示有样本但未命中词形。梗的具体用义可通过原句与上下文核查。</p>
        <h3>样本来源</h3><p>全部年度样本 {number(data.cohort.all_sample_posts)} 帖 · 本次采集 {number(data.cohort.current_campaign_posts)} 帖 · 其他来源 {number(data.cohort.other_real_posts)} 帖。</p>
        <div className="annual-denominators"><ul aria-label="所选范围月度样本分母与来源构成">{data.months.map(month => <li key={month.month}><strong>{month.month} · {month.days}天</strong><span>样本分母 N={number(month.sample_posts)}</span><small>本次采集 {number(month.current_campaign_posts)} · 其他来源 {number(month.other_real_posts)}</small></li>)}</ul></div>
        <section aria-label="当前范围采样质量"><h3>采样分布</h3>{quality ? <><p>{SCOPES[scope]} · 缺样日期 {number(quality.days_without_samples)} 天 · 有1–5帖的日期 {number(quality.days_with_1_to_5_posts)} 天 · 有词形匹配的词条 {number(quality.items_with_literal_evidence)} / {data.catalog_count}。</p><p>月末样本合计 {number(quality.month_slice_end_sample_posts)} 条，占比 {sampleShare(quality.month_slice_end_sample_share)}。</p><ul aria-label="各月片段末日采样质量">{quality.month_slice_ends.map(day => <li key={day.month}>{day.month} · {day.end_date}：{number(day.sample_posts)} 条，占当月 {sampleShare(day.share_of_month)}</li>)}</ul></> : <p>此报告暂无采样分布统计。</p>}</section>
        <h3>处理记录</h3><p>时间未知 {number(data.summary.excluded.unknown_date || 0)} 条 · 统计日期外 {number(data.summary.excluded.outside_window || 0)} 条 · 当前任务分片 {number(data.campaign.task_count)} 个。</p>{data.warning && <p>{data.warning}</p>}
        <p className="annual-refresh" role="status">{data.campaign.status === 'running' ? '采集中，每15秒更新' : '按需刷新'} · {busy ? '正在读取' : '数据已就绪'} · {STATUS[data.campaign.status] || data.campaign.status}</p>
      </div>
    </>}
  </section>
}
