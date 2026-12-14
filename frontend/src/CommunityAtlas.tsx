import { useEffect, useMemo, useRef, useState } from 'react'
import { Search } from 'lucide-react'
import { safeUrl, useApi } from './api'
import { ErrorState, Loading } from './ui'
import CommunityCanvas, { communityColor, edgeColor, type GraphEdge, type GraphNode } from './CommunityCanvas'
import { adjacent, compareRelations, defaults, filteredGraph, matchingEntries, nestedForms, relationText, type Dataset } from './communityModel'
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
  const [suggesting, setSuggesting] = useState(false)
  const [active, setActive] = useState(0)
  const suggestions = useMemo(() => matchingEntries(data, query), [data, query])
  const showSuggestions = suggesting && Boolean(query.trim())
  const results = useRef<HTMLUListElement>(null)
  useEffect(() => {
    if (showSuggestions) results.current?.children[active]?.scrollIntoView({ block: 'nearest' })
  }, [showSuggestions, active, query])
  const [expanded, setExpanded] = useState(false)
  const extraCount = [filters.scope, filters.group, filters.source, filters.mechanism, filters.year].filter(Boolean).length
  const [neighbors, setNeighbors] = useState(false)
  const [selected, setSelected] = useState(focusId)
  const [relation, setRelation] = useState<GraphEdge | null>(null)
  const detail = useRef<HTMLElement>(null)
  const map = useRef<HTMLDivElement>(null)
  const [target, setTarget] = useState<{node?: GraphNode}>({ node: byId.get(focusId || '') })
  useEffect(() => {
    const aside = detail.current
    if (!aside) return
    aside.focus({ preventScroll: true })
    aside.scrollIntoView({ block: 'nearest' })
  }, [selected, relation])
  const node = byId.get(selected || '')
  const entry = entries.get(selected ?? '')
  const neighborOf = neighbors ? selected : null
  const { nodes, edges, panels } = useMemo(() => filteredGraph(data, filters, neighborOf), [data, filters, neighborOf])
  const related = node ? edges.filter(e => adjacent(e, node.id)).sort(compareRelations) : []
  const select = (id: string | null) => {
    setSelected(id); setRelation(null); setSuggesting(false); setNeighbors(false)
    setTarget({ node: byId.get(id || '') })
  }
  const overview = () => {
    select(null)
    map.current?.querySelector('canvas')?.focus()
  }
  const change = (key: keyof typeof defaults, value: string) => {
    setFilters({ ...filters, [key]: value }); select(null)
  }
  const locate = (id: string) => {
    if (!nodes.some(n => n.id === id)) setFilters(defaults)
    select(id)
  }
  const reset = () => { setFilters(defaults); select(null); setQuery(''); setExpanded(false) }
  const years = [...new Set(data.records.flatMap(r => r.years))].sort((a,b) => b-a)
  const search = (index: number) => {
    const match = suggestions[index]
    if (!match) { setSuggesting(true); return }
    const duplicate = data.records.some(r => r.name === match.name && r.id !== match.id)
    setQuery(duplicate ? `${match.name} · ${match.id}` : match.name)
    setActive(0)
    locate(match.id)
  }
  const nesting = (e: GraphEdge) => e[2] === '共现' ? nestedForms(byId.get(e[0])!.name, byId.get(e[1])!.name) : ''
  const supportLabel = (e: GraphEdge) => <small>
    {nesting(e) && <span className="nested-form">词形嵌套</span>}{e[2]} {support(e)}
  </small>
  const nestedNote = relation && nesting(relation)
  const href = relation?.[5] && safeUrl(relation[5])
  const nodeLink = (id: string) => <button className="community-link" onClick={() => select(id)}>{byId.get(id)?.name}</button>
  return <section className="community panel" id="community-map">
    <form className="community-bar" onSubmit={event => { event.preventDefault(); search(active) }}>
      <div className="atlas-search" onBlur={event => {
        if (!event.currentTarget.contains(event.relatedTarget)) setSuggesting(false)
      }}>
        <div className="atlas-search-field">
          <Search size={16} aria-hidden="true" />
          <input type="search" role="combobox" autoComplete="off" aria-label="搜索图谱" aria-autocomplete="list"
            aria-expanded={showSuggestions} aria-controls={showSuggestions ? 'atlas-results' : undefined}
            aria-activedescendant={showSuggestions && suggestions[active] ? `atlas-hit-${active}` : undefined}
            placeholder="搜索词条、人物、作品或编号" value={query}
            onFocus={() => setSuggesting(true)} onClick={() => setSuggesting(true)}
            onChange={event => { setQuery(event.target.value); setActive(0); setSuggesting(true) }}
            onKeyDown={event => {
              if (event.nativeEvent.isComposing || event.keyCode === 229) return
              if (event.key === 'Escape' && showSuggestions) {
                event.preventDefault(); setSuggesting(false); setActive(0); return
              }
              if (!suggestions.length || !['ArrowDown', 'ArrowUp'].includes(event.key)) return
              event.preventDefault()
              const step = event.key === 'ArrowDown' ? 1 : -1
              setActive(showSuggestions ? (active + step + suggestions.length) % suggestions.length : step === 1 ? 0 : suggestions.length - 1)
              setSuggesting(true)
            }} />
          {showSuggestions && <div className="atlas-suggestions">
            <ul id="atlas-results" ref={results} role="listbox" aria-label="图谱搜索结果">
              {suggestions.map((item, index) => {
                const node = byId.get(item.id)
                const group = node && data.panels.find(p => p.group === node.community)
                return <li key={item.id} id={`atlas-hit-${index}`} role="option" aria-selected={index === active}
                  onPointerDown={event => event.preventDefault()} onClick={() => search(index)}>
                  <i style={{ background: group ? communityColor(group.group) : undefined }} />
                  <span>{item.name}</span>
                  <small>{node?.external ? '补录节点' : group?.name ?? (data.nodes.some(n => n.grouped?.some(g => g.id === item.id)) ? '并列词条' : '词表词条')}</small>
                  <code>{item.id}</code>
                </li>
              })}
            </ul>
            {!suggestions.length && <p role="status">没有匹配结果，试试其他名称或编号。</p>}
          </div>}
        </div>
        <button className="button primary" disabled={!query.trim()}>定位</button>
      </div>
      <Select aria-label="关系类型" value={filters.kind} onChange={e => change('kind', e.target.value)}><option value="">全部关系</option>{options(Object.keys(edgeColor))}</Select>
      <Select aria-label="社区" value={filters.community} onChange={e => change('community', e.target.value)}><option value="">全部社区</option>{data.panels.map(p => <option key={p.group} value={p.group}>{p.name} · {p.count}</option>)}</Select>
      <Select aria-label="共现下限" disabled={!!filters.kind && filters.kind !== '共现'} value={filters.threshold} onChange={e => change('threshold', e.target.value)}>{[5,15,30,60].map(v => <option key={v} value={v}>共现 ≥ {v} 帖</option>)}</Select>
      <button className="button secondary" type="button" aria-expanded={expanded} aria-controls="community-extra" onClick={() => setExpanded(!expanded)}>{expanded ? '收起筛选' : '更多筛选'}{extraCount > 0 && ` (${extraCount})`}</button>
      <button className="text-link" type="button" onClick={reset}>重置</button>
    </form>
    <div id="community-extra" hidden={!expanded} className="community-bar community-extra">
        <Select aria-label="节点范围" value={filters.scope} onChange={e => change('scope', e.target.value)}><option value="">全部节点</option><option value="risk">负面义项候选及邻居</option><option value="external">补录节点及邻居</option></Select>
        <Select aria-label="成因类别" value={filters.group} onChange={e => change('group', e.target.value)}><option value="">全部成因</option>{options(data.nodes.map(n => n.originalGroup || ''))}</Select>
        <Select aria-label="来源场景" value={filters.source} onChange={e => change('source', e.target.value)}><option value="">全部来源场景</option>{options(data.records.map(r => r.source))}</Select>
        <Select aria-label="传播机制" value={filters.mechanism} onChange={e => change('mechanism', e.target.value)}><option value="">全部传播机制</option>{options(data.records.flatMap(r => r.mechanisms))}</Select>
        <Select aria-label="记录年份" value={filters.year} onChange={e => change('year', e.target.value)}><option value="">全部年份</option>{years.map(year => <option key={year} value={year}>{year} 年</option>)}</Select>
    </div>
    <div className="community-key"><strong aria-live="polite">{nodes.length} 个节点 · {edges.length} 条关系</strong>
      {Object.entries(edgeColor).map(([kind,color]) => <span key={kind}><i style={{ background: color }} />{kind} {edges.filter(e => e[2] === kind).length}</span>)}<span><i className="gold-node" />补录节点</span><span><i className="risk-node" />负面义项候选</span>
    </div>
    {nodes.length > 0 && !edges.length && <p className="community-notice" role="status">当前范围内没有关系，可查看单个节点或调整筛选。</p>}
    <div ref={map} className={`community-body ${relation || node || entry ? 'inspecting' : ''}`} onKeyDown={event => {
      if (!event.defaultPrevented && event.key === 'Escape' && (relation || node || entry)) { event.preventDefault(); overview() }
    }}>
      {nodes.length ? <CommunityCanvas {...{ nodes, edges, panels, target }} selectedNodeId={selected} selectedRelation={relation} onSelectNode={select} onSelectRelation={setRelation} onOverview={overview} /> : <div className="community-empty" role="status">
        {data.nodes.length ? <><p>没有符合条件的节点或关系，请调整筛选。</p><button className="button secondary" onClick={reset}>清除筛选</button></> : <p>暂无可展示的图谱节点。</p>}
      </div>}
      {(relation || node || entry) && <aside ref={detail} tabIndex={-1} aria-label={relation ? '关系详情' : '节点详情'} className="community-detail" key={relation ? relation.join('|') : selected}>
        <button className="community-close" aria-label="关闭详情" onClick={overview}>×</button>
        {relation ? <>
          {selected && <button className="community-link" onClick={() => select(selected)}>返回词条</button>}
          <h2>{nodeLink(relation[0])} · {relation[2]} · {nodeLink(relation[1])}</h2>
          {support(relation) && <p>{support(relation)}</p>}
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
          {related.length > 0 && <button className="button secondary" aria-pressed={neighbors} onClick={() => { setNeighbors(!neighbors); setTarget({}) }}>{neighbors ? '恢复当前范围' : '只看邻居'}</button>}
          <h3>直接关系 · {related.length}</h3>
          {!related.length && <p>该节点在当前筛选下没有直接关系。</p>}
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
    {filters.community && nodes.length > 0 && <div className="community-members">{nodes.map(n => <button className="community-link" key={n.id} onClick={() => select(n.id)}>{n.name}</button>)}</div>}
    <p className="community-sample">主图共现 · 微博、贴吧 · 2025.10.26–2026.10.25 · 79,624 篇主帖</p>
  </section>
}
