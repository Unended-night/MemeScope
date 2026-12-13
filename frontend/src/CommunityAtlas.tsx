import { useMemo, useState } from 'react'
import { safeUrl, useApi } from './api'
import { ErrorState, Loading } from './ui'
import CommunityCanvas, { communityColor, edgeColor, type GraphEdge } from './CommunityCanvas'
import { adjacent, compareRelations, defaults, filteredGraph, matchingEntry, nestedForms, relationText, type Dataset } from './communityModel'
import Select from './Select'
import './community.css'

type Props = { focusId: string | null; onMeme: (id: string) => void }
const options = (values: string[]) => [...new Set(values)].filter(Boolean).sort((a,b) => a.localeCompare(b, 'zh')).map(v => <option key={v}>{v}</option>)
const support = (e: GraphEdge) => e[2] === '共现' ? `${e[3]} 篇同帖` : e[3] ? `${e[3]} 条目标词命中` : ''

export default function CommunityAtlas(props: Props) {
  const [retry, setRetry] = useState(0)
  const { data, error } = useApi<Dataset>('/community-graph', retry)
  if (error) return <ErrorState message={error} retry={() => setRetry(retry + 1)} />
  return data ? <MapView key={props.focusId} data={data} {...props} /> : <Loading text="正在读取关系图谱" />
}

function MapView({ data, focusId, onMeme }: Props & { data: Dataset }) {
  const byId = useMemo(() => new Map(data.nodes.map(n => [n.id, n])), [data])
  const entries = useMemo(() => new Map(data.records.map(r => [r.id, r])), [data])
  const [filters, setFilters] = useState(defaults)
  const [query, setQuery] = useState('')
  const [miss, setMiss] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const extraCount = [filters.scope, filters.group, filters.source, filters.mechanism, filters.year].filter(Boolean).length
  const [neighbors, setNeighbors] = useState(false)
  const [selected, setSelected] = useState(focusId)
  const [relation, setRelation] = useState<GraphEdge | null>(null)
  const [target, setTarget] = useState({ node: byId.get(focusId || '') })
  const node = byId.get(selected || '')
  const entry = entries.get(selected ?? '')
  const neighborOf = neighbors ? selected : null
  const { nodes, edges, panels } = useMemo(() => filteredGraph(data, filters, neighborOf), [data, filters, neighborOf])
  const related = node ? edges.filter(e => adjacent(e, node.id)).sort(compareRelations) : []
  const select = (id: string | null, center = false) => {
    setSelected(id); setRelation(null); setMiss(false)
    if (center) setTarget({ node: byId.get(id || '') })
  }
  const change = (key: keyof typeof defaults, value: string) => {
    setFilters({ ...filters, [key]: value }); setNeighbors(false); select(null, true)
  }
  const locate = (id: string | null) => {
    setFilters(defaults); setNeighbors(false); select(id, true)
  }
  const search = () => {
    if (!query.trim()) return
    const match = matchingEntry(data, query)
    if (match) locate(match.id)
    else setMiss(true)
  }
  const nesting = (e: GraphEdge) => e[2] === '共现' ? nestedForms(byId.get(e[0])!.name, byId.get(e[1])!.name) : ''
  const supportLabel = (e: GraphEdge) => <small>
    {nesting(e) && <span className="nested-form">词形嵌套</span>}{e[2]} {support(e)}
  </small>
  const nestedNote = relation && nesting(relation)
  const href = relation?.[5] && safeUrl(relation[5])
  const nodeLink = (id: string) => <button className="community-link" onClick={() => select(id, true)}>{byId.get(id)?.name}</button>
  return <section className="community panel" id="community-map">
    <form className="community-bar" onSubmit={e => { e.preventDefault(); search() }}>
      <div><input type="search" list="community-names" aria-label="搜索图谱" placeholder="搜词条、人物或作品" value={query} onChange={e => { setQuery(e.target.value); setMiss(false) }} />
        <datalist id="community-names">{[...data.records, ...data.nodes.filter(n => n.external)].map(n => <option key={n.id} value={`${n.name} · ${n.id}`} />)}</datalist>
        <button className="button primary">定位</button></div>
      <Select aria-label="关系类型" value={filters.kind} onChange={e => change('kind', e.target.value)}><option value="">全部关系</option>{options(Object.keys(edgeColor))}</Select>
      <Select aria-label="社区" value={filters.community} onChange={e => change('community', e.target.value)}><option value="">全部社区</option>{data.panels.map(p => <option key={p.group} value={p.group}>{p.name} · {p.count}</option>)}</Select>
      <Select aria-label="共现下限" disabled={!!filters.kind && filters.kind !== '共现'} value={filters.threshold} onChange={e => change('threshold', e.target.value)}>{[5,15,30,60].map(v => <option key={v} value={v}>共现 ≥ {v} 帖</option>)}</Select>
      <button className="button secondary" type="button" aria-expanded={expanded} aria-controls="community-extra" onClick={() => setExpanded(!expanded)}>{expanded ? '收起筛选' : '更多筛选'}{extraCount > 0 && ` (${extraCount})`}</button>
      <button className="text-link" type="button" onClick={() => { locate(null); setQuery(''); setExpanded(false) }}>重置</button>
    </form>
    {miss && <p role="status">未找到匹配的词条或人物。</p>}
    <div id="community-extra" hidden={!expanded} className="community-bar community-extra">
        <Select aria-label="节点范围" value={filters.scope} onChange={e => change('scope', e.target.value)}><option value="">全部节点</option><option value="risk">负面义项候选及邻居</option><option value="external">补录节点及邻居</option></Select>
        <Select aria-label="成因类别" value={filters.group} onChange={e => change('group', e.target.value)}><option value="">全部成因</option>{options(data.nodes.map(n => n.originalGroup || ''))}</Select>
        <Select aria-label="来源场景" value={filters.source} onChange={e => change('source', e.target.value)}><option value="">全部来源场景</option>{options(data.records.map(r => r.source))}</Select>
        <Select aria-label="传播机制" value={filters.mechanism} onChange={e => change('mechanism', e.target.value)}><option value="">全部传播机制</option>{options(data.records.flatMap(r => r.mechanisms))}</Select>
        <Select aria-label="记录年份" value={filters.year} onChange={e => change('year', e.target.value)}><option value="">全部年份</option><option value="2025">2025 年</option><option value="2026">2026 年</option></Select>
    </div>
    <div className="community-key"><strong aria-live="polite">{nodes.length} 个节点 · {edges.length} 条关系</strong>
      {Object.entries(edgeColor).map(([kind,color]) => <span key={kind}><i style={{ background: color }} />{kind} {edges.filter(e => e[2] === kind).length}</span>)}<span><i className="gold-node" />补录节点</span><span><i className="risk-node" />负面义项候选</span>
    </div>
    <div className={`community-body ${relation || node || entry ? 'inspecting' : ''}`}>
      {nodes.length ? <CommunityCanvas {...{ nodes, edges, panels, target }} selectedNodeId={selected} selectedRelation={relation} onSelectNode={id => select(id)} onSelectRelation={setRelation} /> : <p role="status">没有符合条件的节点，请调整筛选。</p>}
      {(relation || node || entry) && <aside className="community-detail" key={relation ? relation.join('|') : selected}>
        <button className="community-close" aria-label="关闭详情" onClick={() => { setNeighbors(false); select(null, true) }}>×</button>
        {relation ? <>
          {selected && <button className="community-link" onClick={() => select(selected, true)}>返回词条</button>}
          <h2>{nodeLink(relation[0])} · {relation[2]} · {nodeLink(relation[1])}</h2>
          <p>{support(relation)}</p>
          {nestedNote ? <p><span className="nested-form">词形嵌套</span>{nestedNote}</p> : <p>{relationText(relation)}</p>}
          {relation[2] === '共现' && relation[6] != null && <small>标准化共现权重：{relation[6]}</small>}
          {href && <a className="community-link" href={href} target="_blank" rel="noreferrer">查看公开来源 ↗</a>}
        </> : node ? <>
          <h2>{node.name}</h2><small>{node.external ? '补录' : node.id} · {data.panels.find(p => p.group === node.community)?.name}{node.candidate && ' · 负面义项候选'}</small>
          {node.originalGroup && <small>原主导成因：{node.originalGroup}</small>}
          <p>{node.description}</p>{entry && <><p>{entry.cause}</p><small>{entry.source} · {entry.mechanisms.join(' / ')}</small></>}
          {node.nearest && related.some(e => adjacent(e, node.nearest!)) && <p>首选近邻：{nodeLink(node.nearest)}</p>}
          {node.game && <p>{node.game}</p>}
          {!node.external && <button className="community-link" onClick={() => onMeme(node.id)}>查看词条和原句 ↗</button>}
          {node.grouped?.map(g => <details key={g.id}>
            <summary>并列词条 · {g.name} · {g.id}</summary><p>{g.description}</p>
            <button className="community-link" onClick={() => onMeme(g.id)}>查看词条 ↗</button>
          </details>)}
          <button className="button secondary" onClick={() => setNeighbors(!neighbors)}>{neighbors ? '恢复当前范围' : '只看邻居'}</button>
          <h3>直接关系 · {related.length}</h3>
          {related.map(e => <button className="community-row" key={e.join('|')} onClick={() => setRelation(e)}>{byId.get(e[0] === node.id ? e[1] : e[0])?.name}{supportLabel(e)}</button>)}
        </> : entry ? <>
          <h2>{entry.name}</h2><p>{entry.current}</p><p>{entry.cause}</p><small>此词条没有独立节点。</small>
          {data.nodes.filter(n => n.grouped?.some(r => r.id === entry.id)).map(n => <button key={n.id} className="community-link" onClick={() => locate(n.id)}>查看同名合并节点 · {n.name}</button>)}
          <button className="community-link" onClick={() => onMeme(entry.id)}>查看词条和原句 ↗</button>
        </> : null}
      </aside>}
    </div>
    <div className="community-groups" role="group" aria-label="成因社区">
      <strong>成因社区</strong>
      {data.panels.map(p => {
        const active = filters.community === String(p.group)
        return <button key={p.group} aria-label={p.name} aria-pressed={active} onClick={() => change('community', active ? '' : String(p.group))}>
          <i style={{ background: communityColor(p.group) }} />{p.name}<span>{p.count}</span>
        </button>
      })}
    </div>
    {filters.community && <div className="community-members">{nodes.map(n => <button className="community-link" key={n.id} onClick={() => select(n.id, true)}>{n.name}</button>)}</div>}
    <p className="community-sample">主图共现 · 微博、贴吧 · 2025.10.26–2026.10.25 · 79,624 篇主帖</p>
  </section>
}
