import Select from './Select'
import WorkspaceTabs from './WorkspaceTabs'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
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
      setSnapshot(current => ({ scope, data: current.scope === scope ? current.data : null, error: '', busy: true }))
      try {
        const next = await api<AnnualReport>(`/annual?cohort=${scope}`, { signal: controller.signal })
        if (!alive) return
        if (next.cohort?.scope !== scope) throw new Error('报告样本范围与请求不符，未显示该响应')
        if ((next.platform && next.platform !== 'wb') || (next.data_mode && next.data_mode !== 'real')) throw new Error('报告平台或数据类型与请求不符')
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
  // Effects run after paint. Never show the previous scope under a new label.
  return snapshot.scope === scope ? snapshot : { scope, data: null, error: '', busy: true }
}

export function annualValues(item: AnnualItem, data: AnnualReport, grain: Grain, metric: Metric): (number | null)[] {
  if (grain === 'month') {
    const monthly = new Map(item.monthly.map(month => [month.month, month]))
    return data.months.map(month => {
      const entry = monthly.get(month.month)
      return (month.sample_posts ?? 0) > 0 && entry && entry.sample_posts > 0 ? entry[metric] : null
    })
  }
  const counts = metric === 'occurrences' ? item.daily_occurrences : item.daily_posts
  return counts.map((count, i) => {
    const denominator = data.daily_sample_posts[i]
    if (count == null || denominator == null || denominator <= 0) return null
    return metric === 'per_1000' ? Math.round(count / denominator * 1000000) / 1000 : count
  })
}

// Chart and table consume the same month-aligned values for the active metric.
interface Row {
  id: string; name: string; ref: string; meaning?: string; aliases?: string[]
  matches: number | null; annual: number | null; monthly: (number | null)[]
  daily?: () => (number | null)[]
}
interface Comparison {
  rows: Row[]; total: number; dates?: string[]
  months: { month: string; days: number; sample_posts: number | null; start_date?: string; end_date?: string }[]
  overview: ReactNode; download: () => void
}
interface WorkspaceProps {
  platform: '微博' | '贴吧' | '知乎'; description: string; data: Comparison | null
  busy: boolean; error: string; refresh: () => void; controls: ReactNode
  metric: string; normalized: boolean; scope: string; note: string
  onMeme?: (id: string) => void; active?: boolean
}

export function AnnualWorkspace({ platform, description, data, busy, error, refresh, controls, metric, normalized, scope, note, onMeme, active = true }: WorkspaceProps) {
  const [view, setView] = useState<'trend' | 'table'>('trend')
  const [grain, setGrain] = useState<Grain>('month')
  const [query, setQuery] = useState('')
  const [selectedIds, setSelectedIds] = useState<string[] | null>(null)
  const wb = platform === '微博'
  const id = wb ? 'annual-view' : platform === '贴吧' ? 'tieba-view' : 'zhihu-view'
  const tableLabel = wb ? `${data?.rows.length}条释义年度月度统计表` : platform === '贴吧' ? '贴吧月度统计表' : '知乎词条月度统计表'
  const rows = data?.rows ?? []
  const search = query.trim().toLowerCase()
  const filtered = search ? rows.filter(row => [row.name, row.id, row.ref, row.meaning, ...(row.aliases ?? [])].some(value => value?.toLowerCase().includes(search))) : rows
  const selected = useMemo(() => selectedIds === null ? rows.slice(0, 3) : rows.filter(row => selectedIds.includes(row.id)), [rows, selectedIds])
  const ids = selected.map(row => row.id)
  const toggle = (key: string) => {
    if (ids.includes(key)) setSelectedIds(ids.filter(value => value !== key))
    else if (ids.length < 6) setSelectedIds([...ids, key])
  }
  const daily = grain === 'day' && wb
  const option = useMemo(() => ({
    ...chartBase,
    legend: { type: 'scroll', top: 0, textStyle: { color: '#566575', fontSize: 12, width: 130, overflow: 'truncate' } },
    grid: { left: 6, right: 24, top: 48, bottom: 10, containLabel: true },
    xAxis: { type: 'category', data: daily ? data?.dates : data?.months.map(month => month.month), boundaryGap: false, axisLabel: { hideOverlap: true, color: '#566575', fontSize: 12 }, axisLine: { lineStyle: { color: '#d7dfe6' } } },
    yAxis: { type: 'value', min: 0, minInterval: normalized ? undefined : 1, splitLine: { lineStyle: { color: '#e6ebef' } } },
    series: selected.map(row => ({ name: `${row.name} · ${row.ref}`, type: 'line', connectNulls: false, smooth: false, showSymbol: true, symbolSize: daily ? 4 : 7, data: daily ? row.daily?.() : row.monthly })),
  }), [data, selected, daily, normalized])
  const chartLabel = wb ? `${scope}：年度多释义${metric}${daily ? '逐日' : '月度'}对比` : `${platform}词条月度趋势`
  const noMatches = <p className="annual-note" role="status">{search ? '没有匹配词条，请调整筛选。' : '暂无可选词条。'}</p>
  return <section id={wb ? 'annual-sample' : undefined} className="panel annual-panel" aria-label={`${platform}年度对比`} aria-busy={busy}>
    <div className="workspace-heading">
      <div><h2>{platform}年度对比</h2><p>{description}</p></div>
      <button className="button secondary" disabled={busy} onClick={refresh}><RefreshCw size={14} className={busy ? 'spin' : ''} />{wb ? '刷新样本' : '刷新数据'}</button>
    </div>
    <div className="annual-controls">
      {controls}
      {wb && view === 'trend' && <label>时间粒度<Select aria-label="年度时间粒度" value={grain} onChange={event => setGrain(event.target.value as Grain)}><option value="month">按月</option><option value="day">按日</option></Select></label>}
      {data && <button className="button secondary" disabled={busy || Boolean(error)} onClick={data.download}><Download size={14} />{wb ? '导出当前报告' : '导出报告'}</button>}
    </div>
    {!data ? error ? <ErrorState message={error} retry={refresh} /> : <Loading text={`正在读取${platform}年度统计`} /> : <>
      {error ? <div className="notice" role="alert">读取失败，以下保留上次成功快照：{error}</div> : busy && <p role="status" className="annual-note">正在更新统计…</p>}
      {data.overview}
      <WorkspaceTabs id={id} label={`${platform}数据视图`} value={view} onChange={setView} compact items={[{ value: 'trend', label: '趋势对比' }, { value: 'table', label: '统计明细' }]} />
      <div className="annual-filter">
        <input type="search" aria-label={wb ? '筛选年度释义' : `筛选${platform}年度词条`} placeholder={wb ? '搜索名称、ID、别名或释义…' : '搜索名称或 ID…'} value={query} onChange={event => setQuery(event.target.value)} />
        {query && <button type="button" className="text-link" onClick={() => setQuery('')}>清除筛选</button>}
        <span aria-live="polite">{filtered.length} / {rows.length} 条释义</span>
      </div>
      <div role="tabpanel" id={`${id}-panel-trend`} aria-labelledby={`${id}-trend`} hidden={view !== 'trend'}>
        {view === 'trend' && <div className="annual-compare-layout">
          <div className="compare-picker">
            <div className="annual-selection-meta"><span aria-live="polite">已选 {ids.length} / 6 项</span><button className="text-link" disabled={!ids.length} onClick={() => setSelectedIds([])}>清空选择</button></div>
            <div className="annual-selector" role="group" aria-label={platform === '知乎' ? '选择知乎年度对比词条' : '选择年度对比释义'}>
              {!filtered.length && noMatches}
              {filtered.map(row => <button type="button" className="annual-choice" key={row.id} aria-pressed={ids.includes(row.id)} disabled={!ids.includes(row.id) && ids.length >= 6} onClick={() => toggle(row.id)} title={row.meaning}>
                <span>{row.name}<small>{row.ref} · {number(data.total > 0 ? row.matches : null)}{wb ? '帖' : '条'}</small></span><i aria-hidden="true" />
              </button>)}
            </div>
          </div>
          <div className="compare-chart">
            <h3>{metric}</h3><p className="annual-note">{scope} · {daily ? '每日变化' : '月度变化'}</p>
            {!data.total ? <EmptyState title="当前范围暂无样本" message="暂无可比较的数据，可调整范围或稍后刷新。" />
              : !rows.length ? <EmptyState title="暂无可选词条" message="请稍后刷新年度报告。" />
              : !ids.length ? <EmptyState title="选择要对比的词条" message="选择 1 至 6 项，查看变化曲线。" />
              : !option.series.some(series => series.data?.some(value => value != null)) ? <EmptyState title="暂无可用统计" message="所选词条在该时段没有可用统计。" />
              : active && <Chart option={option} height={355} label={chartLabel} />}
          </div>
        </div>}
      </div>
      <div role="tabpanel" id={`${id}-panel-table`} aria-labelledby={`${id}-table`} hidden={view !== 'table'}>
        {view === 'table' && <>
          <div className="workspace-heading"><h3>年度 / 月度数据表 · {metric}</h3></div>
          {!data.total && <p role="status" className="annual-note">当前范围暂无样本。</p>}
          {!filtered.length && noMatches}
          <div className="annual-table-scroll" role="region" aria-label={tableLabel} tabIndex={0}>
            <table className="annual-table"><thead><tr><th scope="col">{wb ? '释义 / 原表行' : '词条 / ID'}</th><th scope="col">年度</th>
              {data.months.map(month => <th scope="col" key={month.month} title={month.start_date && `${month.start_date} 至 ${month.end_date}`}>{month.month}<small>{month.days}天</small></th>)}
            </tr></thead><tbody>
              <tr className="annual-denominator"><th scope="row">样本分母 N</th><td>{number(data.total)}</td>{data.months.map(month => <td key={month.month}>{number(month.sample_posts)}</td>)}</tr>
              {filtered.map(row => <tr key={row.id}>
                <th scope="row">{onMeme ? <button className="text-link" onClick={() => onMeme(row.id)} title={row.meaning}>{row.name}</button> : row.name}<small>{row.ref}</small></th>
                <td>{number(data.total > 0 ? row.annual : null)}</td>{data.months.map((month, i) => <td key={month.month}>{number(data.total > 0 ? row.monthly[i] : null)}</td>)}
              </tr>)}
            </tbody></table>
          </div>
        </>}
      </div>
      <p className="annual-note">{note}缺样时段留空或显示“—”，0 表示有样本但未匹配。</p>
    </>}
  </section>
}

export default function AnnualPanel({ revision, onMeme, onUpdated, active = true }: { revision: number; onMeme: (id: string) => void; onUpdated?: () => void; active?: boolean }) {
  const [retry, setRetry] = useState(0)
  const [scope, setScope] = useState<AnnualScope>('all')
  const { data: snapshot, error: readError, busy } = useAnnualReport(revision + retry, onUpdated, scope)
  const data = snapshot?.platform === 'wb' && snapshot.data_mode === 'real' && snapshot.summary && Array.isArray(snapshot.items) && Array.isArray(snapshot.months) ? snapshot : null
  const error = readError || (snapshot && !data ? '微博报告内容不完整，请重新读取。' : '')
  const [metric, setMetric] = useState<Metric>('per_1000')
  const comparison = useMemo(() => data && ({
    months: data.months, dates: data.dates, total: data.summary.sample_posts,
    rows: data.items.map(item => ({
      id: item.id, name: item.name, ref: `原表行${item.provenance.row}`, meaning: item.current_meaning, aliases: item.aliases,
      matches: item.matched_posts, annual: item[metric], monthly: annualValues(item, data, 'month', metric), daily: () => annualValues(item, data, 'day', metric),
    })),
    download: () => exportJson(`memescope-weibo-${data.start_date.replaceAll('-', '')}-${data.end_date.replaceAll('-', '')}-${data.cohort.scope}.json`, data),
    overview: <>
      {!data.cohort.available && scope === 'campaign' ? <div className="notice" role="status">尚未关联采集任务，请选择全部年度样本。</div> : data.warning && <div className="notice" role="status">{data.warning}</div>}
      <div className="annual-overview">
        <span>帖子总数<strong>{number(data.summary.sample_posts)}</strong></span>
        <span>有样本的日期<strong>{data.summary.days_with_samples}<small> / {data.days} 天</small></strong></span>
        <span>含词帖子<strong>{number(data.summary.sample_posts ? data.summary.matched_posts : null)}</strong></span>
        <span>字面出现次数<strong>{number(data.summary.sample_posts ? data.summary.occurrences : null)}</strong></span>
      </div>
    </>,
  }), [data, scope, metric])
  return <AnnualWorkspace platform="微博" description={`${data ? `${data.start_date} — ${data.end_date} · ` : ''}按月或按日比较词条出现情况`}
    data={comparison} error={error} busy={busy} refresh={() => setRetry(value => value + 1)} active={active} onMeme={onMeme}
    scope={SCOPES[scope]} metric={METRICS[metric]} normalized={metric === 'per_1000'} note="按源帖子去重，统计已采集帖子的词形匹配。"
    controls={<>
      <label>样本范围<Select aria-label="年度样本范围" value={scope} onChange={event => setScope(event.target.value as AnnualScope)}>{Object.entries(SCOPES).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</Select></label>
      <label>对比指标<Select aria-label="年度对比指标" value={metric} onChange={event => setMetric(event.target.value as Metric)}>{Object.entries(METRICS).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</Select></label>
    </>} />
}
