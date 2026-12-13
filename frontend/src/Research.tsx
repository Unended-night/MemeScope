import { useEffect, useMemo, useState } from 'react'
import { useApi } from './api'
import { Chart, COLORS, ErrorState, Loading, chartBase } from './ui'
import Select from './Select'
import WorkspaceTabs from './WorkspaceTabs'
import { nestedForms, type Entry } from './communityModel'
import './research.css'

type Link = { source: string; target: string; weight: number; trend?: number[] }
type Report = {
  nodes: { id: string; name: string; posts: number; group: number }[]
  edges: Link[]
  monthly: { month: string; posts: number; nodes: number; edges: number; normalized: number; jaccard: number | null; low_support: boolean }[]
  curves: { id: string; name: string; values: number[] }[]
  models: { name: string; auc: number; low: number; high: number }[]
}
type EntryActions = { graphIds: Map<string, string>; onLocate: (id: string) => void; onMeme: (id: string) => void }
type CatalogProps = EntryActions & { records: Entry[] }
const tabs = [
  { value: 'features', label: '词条特征' }, { value: 'network', label: '同帖关系' },
  { value: 'monthly', label: '月度网络' }, { value: 'curves', label: '代表词曲线' },
  { value: 'models', label: '成因分类' },
]
const grid = { top: 16, bottom: 10, left: 6, right: 32, containLabel: true }
const months = (data: Report) => ({ type: 'category', data: data.monthly.map(row => row.month) })
const pairKey = (edge: Link) => `${edge.source}:${edge.target}`

export function useResearch() {
  const [retry, setRetry] = useState(0)
  const { data, error } = useApi<Report>('/research', retry)
  return { data, error, retry: () => setRetry(retry + 1) }
}

export default function Research({ report: { data, error, retry }, initialFocus, records, ...actions }: CatalogProps & {
  report: ReturnType<typeof useResearch>; initialFocus: string
}) {
  const [tab, setTab] = useState(initialFocus ? 'network' : tabs[0].value)
  useEffect(() => {
    if (!initialFocus) return
    const section = document.getElementById('community-research')
    section?.focus({ preventScroll: true })
    section?.scrollIntoView({ block: 'start' })
  }, [initialFocus])
  return <section className="panel research" id="community-research" tabIndex={-1} aria-label="研究图表">
    <WorkspaceTabs compact id="research" label="研究图表" items={tabs} value={tab} onChange={setTab} />
    <div role="tabpanel" id={`research-panel-${tab}`} aria-labelledby={`research-${tab}`}>
      {tab === 'features' ? <Features records={records} {...actions} /> : error ? <ErrorState message={error} retry={retry} />
        : !data ? <Loading text="正在读取研究数据" />
        : tab === 'network' ? <Network data={data} initialFocus={initialFocus} {...actions} />
        : tab === 'monthly' ? <Monthly data={data} />
        : tab === 'curves' ? <Curves data={data} {...actions} /> : <Models data={data} />}
    </div>
  </section>
}

function EntryLinks({ id, name, graphIds, onLocate, onMeme, mapLabel = '在主图查看' }: EntryActions & { id: string; name: string; mapLabel?: string }) {
  return <span className="research-links">
    {graphIds.has(id) && <button className="community-link" aria-label={mapLabel === '在主图查看' ? `在主图查看：${name} · ${id}` : `${mapLabel}，在主图查看`} onClick={() => onLocate(id)}>{mapLabel} ↑</button>}
    <button className="community-link" aria-label={`词典查原句：${name} · ${id}`} onClick={() => onMeme(id)}>词典查原句 ↗</button>
  </span>
}

function Network({ data, initialFocus, ...actions }: EntryActions & { data: Report; initialFocus: string }) {
  const [threshold, setThreshold] = useState('10')
  const [focus, setFocus] = useState(initialFocus)
  const [key, setKey] = useState('')
  const [onlyTrend, setOnlyTrend] = useState(false)
  const index = useMemo(() => new Map(data.nodes.map(n => [n.id, n])), [data])
  const nesting = (edge: Link) => nestedForms(index.get(edge.source)!.name, index.get(edge.target)!.name)
  const label = (id: string) => `${index.get(id)!.name} · ${id}`
  const edges = useMemo(() => data.edges.filter(e => e.weight >= Number(threshold) && (!onlyTrend || e.trend)
    && (!focus || e.source === focus || e.target === focus)).sort((a, b) => b.weight - a.weight || pairKey(a).localeCompare(pairKey(b))), [data, focus, threshold, onlyTrend])
  const selected = edges.find(e => pairKey(e) === key) ?? edges[0]
  const nestedNote = selected && nesting(selected)
  const ids = useMemo(() => new Set(edges.flatMap(e => [e.source, e.target])), [edges])
  const focusNode = (id: string) => { setKey(''); setFocus(id) }
  const option = useMemo(() => ({
    ...chartBase, tooltip: { ...chartBase.tooltip, trigger: 'item', formatter: '{b}：{c} 帖' },
    series: [{ type: 'graph', layout: 'circular', circular: { rotateLabel: true }, roam: true, draggable: true,
      left: '18%', right: '18%', top: '18%', bottom: '18%', emphasis: { focus: 'adjacency' },
      label: { show: true, position: 'right', fontSize: 11, color: '#30465a', formatter: (item: { data: { id: string } }) => index.get(item.data.id)?.name },
      data: data.nodes.filter(n => ids.has(n.id)).map(n => ({ id: n.id, name: label(n.id), value: n.posts,
        symbolSize: Math.min(31, 9 + Math.sqrt(n.posts) / 2), itemStyle: { color: COLORS[n.group % COLORS.length] },
        label: { fontWeight: selected && [selected.source, selected.target].includes(n.id) ? 'bold' : 'normal' } })),
      links: edges.map(e => ({ source: e.source, target: e.target, value: e.weight,
        name: `${label(e.source)} × ${label(e.target)}`, lineStyle: {
          color: e === selected ? '#b65427' : '#487d89', width: e === selected ? 4 : Math.sqrt(e.weight) / 5,
          opacity: e === selected ? 1 : Math.min(.55, .08 + e.weight / 500), curveness: .12 } })),
    }],
  }), [data, edges, selected, index, ids])
  return <>
    <h2>哪些词常出现在同一篇帖子里？</h2>
    <p>同帖网络 · 2025.11–2026.09 · 66,730 篇跨平台主帖。取中心性表前 35 个词条，剔除同名记录之间的连线。</p>
    <div className="research-tools">
      <Select aria-label="同帖词条" value={focus} onChange={e => focusNode(e.target.value)}><option value="">全部词条</option>{data.nodes.map(n => <option key={n.id} value={n.id}>{label(n.id)}</option>)}</Select>
      <Select aria-label="同帖数下限" value={threshold} onChange={e => { setThreshold(e.target.value); setKey('') }}>{[10, 30, 60, 100, 200].map(n => <option key={n} value={n}>至少 {n} 帖</option>)}</Select>
      <label><input type="checkbox" checked={onlyTrend} onChange={e => { setOnlyTrend(e.target.checked); setKey('') }} /> 仅看有月度记录的组合</label>
      <button className="community-link" onClick={() => { focusNode(''); setThreshold('10'); setOnlyTrend(false) }}>重置筛选</button>
      <strong aria-live="polite">{ids.size} 个节点 · {edges.length} 对</strong>
    </div>
    {selected ? <div className="research-split">
      <Chart option={option} label="同帖词形共现网络" height={440} onClick={event => {
        if (event.dataType === 'node') focusNode((event.data as {id: string}).id)
        if (event.dataType === 'edge') setKey(pairKey(event.data as Link))
      }} />
      <div className="research-detail">
        <div className="research-pair">{[selected.source, selected.target].map(id => <div key={id}>
          <h3><button className="community-link" onClick={() => focusNode(id)}>{label(id)}</button></h3>
          <EntryLinks id={id} name={index.get(id)!.name} {...actions} />
        </div>)}</div>
        <p>同帖 {selected.weight} 篇 · 两词分别命中 {index.get(selected.source)!.posts}、{index.get(selected.target)!.posts} 篇</p>
        {nestedNote && <p><span className="nested-form">词形嵌套</span>{nestedNote}</p>}
        {selected.trend && <Chart label="该组合逐月同帖数" height={140} option={{ ...chartBase, grid, xAxis: months(data), yAxis: { type: 'value' }, series: [{ type: 'line', name: '同帖数', data: selected.trend }] }} />}
        <div className="research-list" aria-label="词条组合，按同帖数降序">{edges.map(edge => <button key={pairKey(edge)} className="community-row" aria-pressed={edge === selected} onClick={() => setKey(pairKey(edge))}>
          <span>{label(edge.source)} × {label(edge.target)}</span><small>{nesting(edge) && <span className="nested-form">词形嵌套</span>}{edge.weight} 帖</small>
        </button>)}</div>
      </div>
    </div> : <p role="status">没有符合条件的组合，请降低同帖数或重置筛选。</p>}
  </>
}

function Features({ records, ...actions }: CatalogProps) {
  const [dimension, setDimension] = useState<'source' | 'mechanisms' | 'forms' | 'semantic'>('source')
  const [filter, setFilter] = useState('')
  const groups = new Map<string, Entry[]>()
  for (const row of records) {
    const field = row[dimension]
    for (const value of Array.isArray(field) ? field : [field]) {
      if (!groups.has(value)) groups.set(value, [])
      groups.get(value)!.push(row)
    }
  }
  const rows = [...groups].sort((a, b) => b[1].length - a[1].length)
  const matches = groups.get(filter) ?? records
  return <>
    <h2>词条特征分布</h2><p>{records.length} 条目录记录，同名资料分开计数。传播机制和词形可有多个标签。</p>
    <div className="research-tools"><Select aria-label="特征维度" value={dimension} onChange={e => { setDimension(e.target.value as typeof dimension); setFilter('') }}>
      <option value="source">来源场景</option><option value="mechanisms">传播机制</option><option value="forms">词形</option><option value="semantic">语义变化</option>
    </Select><Select aria-label="特征类别" value={filter} onChange={e => setFilter(e.target.value)}><option value="">全部类别</option>{rows.map(([name]) => <option key={name}>{name}</option>)}</Select><strong>{matches.length} 条</strong></div>
    <div className="research-split">
      <Chart label="词条数，点击柱形筛选" height={Math.max(245, rows.length * 30)} onClick={e => setFilter(filter === e.name ? '' : String(e.name))} option={{ ...chartBase, grid,
        xAxis: { type: 'value' }, yAxis: { type: 'category', inverse: true, data: rows.map(([k]) => k), axisLabel: { interval: 0, width: 108, overflow: 'truncate' } },
        series: [{ type: 'bar', name: '词条数', barMaxWidth: 16, label: { show: true, position: 'right' }, data: rows.map(([k, items]) => ({ value: items.length, itemStyle: { color: k === filter ? COLORS[1] : COLORS[0], opacity: !filter || k === filter ? 1 : .4 } })) }] }} />
      <div className="research-list records">{matches.map(row => <details key={row.id}><summary>{row.name} · {row.id}</summary><p>{row.original} → {row.current}</p><p>{row.cause}</p><EntryLinks id={row.id} name={row.name} {...actions} /></details>)}</div>
    </div>
  </>
}

function Monthly({ data }: { data: Report }) {
  const [metric, setMetric] = useState<'edges' | 'normalized' | 'jaccard'>('edges')
  const [month, setMonth] = useState(0)
  const row = data.monthly[month]
  const labels = { edges: '同帖 ≥ 10 篇的组合数', normalized: '每千帖 ≥ 0.8048 的组合数', jaccard: '相邻月组合重合度（同帖 ≥ 5 篇）' }
  return <>
    <h2>月度同帖网络</h2><p>2025.11–2026.09 · 66,730 篇跨平台主帖，按月统计完整网络。相邻月重合度为两月共有组合数除以组合并集数。</p>
    <div className="research-tools"><Select aria-label="网络指标" value={metric} onChange={e => setMetric(e.target.value as typeof metric)}>{Object.entries(labels).map(([key, name]) => <option key={key} value={key}>{name}</option>)}</Select>
      <Select aria-label="查看月份" value={String(month)} onChange={e => setMonth(Number(e.target.value))}>{data.monthly.map((m, i) => <option key={m.month} value={i}>{m.month}</option>)}</Select></div>
    <Chart label={labels[metric]} height={265} onClick={e => setMonth(Number(e.dataIndex))} option={{ ...chartBase, grid, xAxis: months(data), yAxis: { type: 'value' }, series: [{ name: labels[metric], type: 'bar', barMaxWidth: 36, data: data.monthly.map((m, i) => ({ value: m[metric], itemStyle: { color: month === i ? COLORS[1] : '#86a6bc' } })) }] }} />
    <p aria-live="polite">{row.month} · {row.posts.toLocaleString()} 篇主帖 · {row.nodes} 个节点 · {labels[metric]}：{row[metric] ?? '无上月数据'}{row.low_support && ' · 当月样本较少'}</p>
  </>
}

function Curves({ data, ...actions }: EntryActions & { data: Report }) {
  const [id, setId] = useState('')
  const curves = data.curves.filter(c => !id || c.id === id)
  return <>
    <h2>代表词的月度命中率</h2><p>2025.11–2026.09 · 56,328 篇清洗主帖。每月含该词形的帖子数 ÷ 当月主帖数 × 1,000，同帖只计一次。</p>
    <div className="research-tools"><Select aria-label="代表词" value={id} onChange={e => setId(e.target.value)}><option value="">对比全部</option>{data.curves.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></div>
    <Chart label="每千篇主帖的词形命中数" height={310} onClick={e => setId(id ? '' : curves[Number(e.seriesIndex)].id)} option={{ ...chartBase, grid: { ...grid, top: 50 }, legend: { type: 'scroll' }, xAxis: months(data), yAxis: { type: 'value' }, series: curves.map(c => ({ type: 'line', name: c.name, data: c.values, color: COLORS[data.curves.indexOf(c)], emphasis: { focus: 'series' } })) }} />
    <div className="research-tools">{curves.map(c => {
      const peakMonth = data.monthly[c.values.indexOf(Math.max(...c.values))].month
      return <EntryLinks key={c.id} id={c.id} name={c.name} mapLabel={`${c.name} · 峰值 ${peakMonth}`} {...actions} />
    })}</div>
  </>
}

function Models({ data }: { data: Report }) {
  const [index, setIndex] = useState(0)
  const row = data.models[index]
  return <>
    <h2>哪些特征有助于区分贬损污名型词条？</h2>
    <p>150 个词条按规则生成弱标签：贬损污名型 49 条，其他 101 条。逻辑回归重复 20 轮五折交叉验证，AUC 衡量排序能力。</p>
    <div className="research-split">
      <Chart label="四组特征的平均 AUC" height={240} onClick={e => setIndex(Number(e.dataIndex))} option={{ ...chartBase, grid, yAxis: { type: 'value', max: 1 }, xAxis: { type: 'category', data: ['传播时序', '加语境', '17 项', '18 项'] }, series: [{ name: '平均 AUC', type: 'bar', label: { show: true, position: 'top' }, barMaxWidth: 48, data: data.models.map((m, i) => ({ value: Number(m.auc.toFixed(3)), itemStyle: { color: i === index ? COLORS[1] : '#86a6bc' } })) }] }} />
      <div><h3>平均 AUC · {row.auc.toFixed(3)}</h3><p>20 轮 AUC 的 P10–P90：{row.low.toFixed(3)}–{row.high.toFixed(3)}</p>
        {data.models.map((m, i) => <button key={m.name} className="community-row" aria-pressed={i === index} onClick={() => setIndex(i)}>{m.name}<small>{m.auc.toFixed(3)}</small></button>)}
      </div>
    </div>
  </>
}
