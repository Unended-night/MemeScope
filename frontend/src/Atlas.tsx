import { Component, Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState, type ErrorInfo, type ReactNode } from 'react'
import { ArrowUpRight, Box, Focus, GitBranch, Maximize2, Network, Pause, Play, Search, X, ZoomIn, ZoomOut } from 'lucide-react'
import * as THREE from 'three'
import type { ForceGraphMethods } from 'react-force-graph-3d'
import type { EChartsCoreOption } from 'echarts/core'
import { number, useApi } from './api'
import type { DataMode, GraphData, GraphNode, Link } from './types'
import { Chart, COLORS, EmptyState, ErrorState, Loading, Modal, ModeBadge, RELATIONS, TextLink } from './ui'
import { RelationEvidencePanel, WordReviewPanel } from './SemanticReview'
import { acceptedRelation, endpointId, filteredReviewGraph, literalPosts, LoadedWordReview, relationKey, ReviewStatus, reviewReady, validWordReview, visibleNeighbors } from './SemanticReviewIntegration'

const ForceGraph3D = lazy(() => import('react-force-graph-3d')) as unknown as typeof import('react-force-graph-3d').default
export type VisualNode = GraphNode & { x?: number; y?: number; z?: number }
export type VisualLink = Omit<Link, 'source' | 'target'> & { source: string | VisualNode; target: string | VisualNode }
interface Props { mode: DataMode; revision: number; focusId: string | null; onMeme: (id: string) => void; onAnalyze: (text: string) => void; onData: () => void }
function supportsWebGL() {
  try { const canvas = document.createElement('canvas'); const gl = canvas.getContext('webgl2') || canvas.getContext('webgl'); if (!gl) return false; gl.getExtension('WEBGL_lose_context')?.loseContext(); return true } catch { return false }
}
class GraphBoundary extends Component<{ children: ReactNode; fallback: ReactNode; onFailure: () => void }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch(_error: Error, _info: ErrorInfo) { this.props.onFailure() }
  render() { return this.state.failed ? this.props.fallback : this.props.children }
}
function makeNode(node: VisualNode, color: string, selected: boolean, showLabel: boolean, height: number, fov = 50) {
  const group = new THREE.Group(), radius = selected ? 7.2 : 3.3 + Math.min(3.3, Math.sqrt(literalPosts(node) || 0) * .165)
  group.add(new THREE.Mesh(new THREE.SphereGeometry(radius, 18, 14), new THREE.MeshPhongMaterial({ color, emissive: color, emissiveIntensity: .08, shininess: 16 })))
  if (!showLabel) return group
  const canvas = document.createElement('canvas'); canvas.width = 512; canvas.height = 80
  const context = canvas.getContext('2d')!
  context.font = '500 32px "Microsoft YaHei", sans-serif'; context.textAlign = 'center'; context.textBaseline = 'middle'; context.fillStyle = selected ? '#194566' : '#40515e'; context.fillText(node.name, 256, 40, 500)
  const texture = new THREE.CanvasTexture(canvas); texture.colorSpace = THREE.SRGBColorSpace
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false, sizeAttenuation: false, toneMapped: false }))
  // A 32px glyph occupies 32/80 of the texture: keep the visible text at 13 screen pixels.
  const labelHeight = (13 * 80 / 32) * 2 * Math.tan(fov * Math.PI / 360) / height
  sprite.scale.set(labelHeight * 512 / 80, labelHeight, 1); sprite.position.y = -radius - 9; group.add(sprite)
  return group
}
export default function AtlasPage({ mode, revision, focusId, onMeme, onAnalyze }: Props) {
  const [retry, setRetry] = useState(0)
  const graph = useApi<GraphData>(`/graph?data_mode=${mode}`, revision + retry)
  const [webGL] = useState(supportsWebGL), [view, setView] = useState<'3d' | '2d'>(webGL ? '3d' : '2d'), [failed, setFailed] = useState(false)
  const [category, setCategory] = useState(''), [query, setQuery] = useState(''), [selectedId, setSelectedId] = useState<string | null>(focusId)
  const [relationTypes, setRelationTypes] = useState<string[]>(Object.keys(RELATIONS)), [rotating, setRotating] = useState(false)
  const [hoveredName, setHoveredName] = useState('')
  const [dialog, setDialog] = useState<{ kind: 'word'; id: string } | { kind: 'relation'; key: string } | null>(null)
  const container = useRef<HTMLDivElement>(null), fg = useRef<ForceGraphMethods<VisualNode, VisualLink>>()
  const [size, setSize] = useState({ width: 800, height: 560 })
  useEffect(() => { if (focusId) setSelectedId(focusId) }, [focusId])
  useEffect(() => { if (!container.current) return; const observer = new ResizeObserver(entries => { const rect = entries[0].contentRect; setSize({ width: Math.max(100, rect.width), height: Math.max(300, rect.height) }) }); observer.observe(container.current); return () => observer.disconnect() }, [])
  useEffect(() => { if (fg.current) { const controls = fg.current.controls() as unknown as { autoRotate: boolean; autoRotateSpeed: number }; controls.autoRotate = rotating; controls.autoRotateSpeed = .45 } }, [rotating, view])
  const meta = graph.data?.data_mode === mode ? graph.data.review_meta : undefined
  const ready = reviewReady(mode, meta)
  const all = useMemo(() => filteredReviewGraph(graph.data, mode), [graph.data, mode])
  const filtered = useMemo(() => filteredReviewGraph(graph.data, mode, category, query, relationTypes), [graph.data, mode, category, query, relationTypes])
  // ForceGraph owns only these copies. The source response and canonical lists stay untouched.
  const visual = useMemo(() => ({ nodes: filtered.nodes.map(node => ({ ...node })) as VisualNode[], links: filtered.links.map(link => ({ ...link })) as VisualLink[] }), [filtered])
  const categories = useMemo(() => [...new Set(all.nodes.map(node => node.category))], [all])
  const colorFor = useCallback((node: GraphNode) => COLORS[Math.max(0, categories.indexOf(node.category)) % COLORS.length], [categories])
  const renderNode = useCallback((node: VisualNode) => makeNode(node, colorFor(node), node.id === selectedId, node.id === selectedId || filtered.nodes.length <= 30, size.height, (fg.current?.camera() as THREE.PerspectiveCamera | undefined)?.fov), [colorFor, selectedId, filtered.nodes.length, size.height])
  const selected = all.nodes.find(node => node.id === selectedId)
  const neighbors = useMemo(() => visibleNeighbors(filtered.nodes, filtered.links, selectedId), [filtered, selectedId])
  const activeRelation = dialog?.kind === 'relation' ? filtered.links.find(link => relationKey(link) === dialog.key) : undefined
  const selectNode = useCallback((node: VisualNode) => {
    setSelectedId(node.id)
    if (view === '3d' && fg.current && node.x != null) {
      const ratio = 1 + 110 / (Math.hypot(node.x || .1, node.y || .1, node.z || .1) || 1)
      fg.current.cameraPosition({ x: (node.x || .1) * ratio, y: (node.y || .1) * ratio, z: (node.z || .1) * ratio }, { x: node.x || 0, y: node.y || 0, z: node.z || 0 }, 700)
    }
  }, [view])
  const openRelation = useCallback((value: unknown) => {
    const link = acceptedRelation(value)
    if (link && filtered.links.some(item => relationKey(item) === relationKey(link))) setDialog({ kind: 'relation', key: relationKey(link) })
  }, [filtered.links])
  const graphOption = useMemo<EChartsCoreOption>(() => ({
    backgroundColor: 'transparent',
    // Canvas rich-text, static messages only: no source text or evidence is interpolated into HTML.
    tooltip: { trigger: 'item', renderMode: 'richText', confine: true, backgroundColor: '#ffffff', borderColor: '#d7dfe6', textStyle: { color: '#263441' }, formatter: (value: unknown) => (value as { dataType?: string }).dataType === 'edge' ? '已接受记录：点击查看具体主张与逐边证据' : '节点大小为冻结年度字面命中帖数，不是消歧语义频率；点击查看研读' },
    series: [{ type: 'graph', layout: 'force', roam: true, draggable: true,
      data: filtered.nodes.map(node => ({ id: node.id, name: node.name, value: literalPosts(node), symbolSize: node.id === selectedId ? 28 : 12 + Math.min(14, Math.sqrt(literalPosts(node) || 0)), itemStyle: { color: colorFor(node), borderColor: node.id === selectedId ? '#fff' : colorFor(node), borderWidth: node.id === selectedId ? 2 : 0 }, label: { show: true, color: '#40515e', fontSize: 12, position: 'bottom' } })),
      links: filtered.links.map(link => ({ source: link.source, target: link.target, reviewKey: relationKey(link), lineStyle: { color: RELATIONS[link.type].color, width: 1.5, opacity: .55 } })),
      force: { repulsion: 150, gravity: .06, edgeLength: [36, 100] }, emphasis: { focus: 'adjacency', lineStyle: { width: 3, opacity: .9 } },
    }],
  }), [filtered, selectedId, colorFor])
  const chartClick = useCallback((value: Record<string, unknown>) => {
    const data = value.data as { id?: string; reviewKey?: string } | undefined
    if (value.dataType === 'node' && data?.id && filtered.nodes.some(node => node.id === data.id)) setSelectedId(data.id)
    if (value.dataType === 'edge' && data?.reviewKey) { const link = filtered.links.find(item => relationKey(item) === data.reviewKey); if (link) openRelation(link) }
  }, [filtered, openRelation])
  const fallback = <Chart option={graphOption} height={size.height} label="二维审核图谱，可点击边看证据；节点选择框与关系列表提供键盘替代" onClick={chartClick} />
  const structural = all.links.filter(link => link.type === 'duplicate_entry').length
  const connected = new Set(all.links.flatMap(link => [link.source, link.target]))
  return <div className="semantic-atlas">
    <div className="atlas-topline"><div className="semantic-counts"><span>{filtered.nodes.length} / {all.nodes.length} 个原词表节点</span><span>{filtered.links.length} 条当前筛选关系</span></div><ModeBadge mode={mode} /></div>
    <ReviewStatus mode={mode} meta={meta} />
    {ready && <div className="semantic-counts"><span>全部已接受：{all.links.length}</span><span>同词形资料：{structural}</span><span>语义/语用：{all.links.length - structural}</span><span>无已接受边节点：{all.nodes.length - connected.size}</span><span>待核：{number(meta?.relation_decisions?.pending)}；候选：{number(meta?.relation_decisions?.candidate)}</span></div>}
    <div className="atlas-layout"><section className="graph-panel" aria-label="审核关系图谱">
      <div className="graph-toolbar"><div className="view-toggle"><button className={view === '3d' ? 'active' : ''} disabled={!webGL || failed} onClick={() => setView('3d')} aria-pressed={view === '3d'}><Box size={14} />3D 图谱</button><button className={view === '2d' ? 'active' : ''} onClick={() => setView('2d')} aria-pressed={view === '2d'}><Network size={14} />2D 视图</button></div><label className="graph-search"><Search size={15} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="名称、ID或研读摘要…" aria-label="图谱搜索" /></label><select value={category} onChange={event => setCategory(event.target.value)} aria-label="图谱原分类筛选"><option value="">全部原分类</option>{categories.map(item => <option key={item}>{item}</option>)}</select></div>
      <div className="graph-stage" onPointerLeave={() => setHoveredName('')}><div className="graph-grid" aria-hidden="true" /><div className="graph-render-surface" ref={container}>
        {graph.loading ? <Loading text="正在读取原词表节点与研读发布状态" /> : graph.error ? <ErrorState message={graph.error} retry={() => setRetry(value => value + 1)} /> : !filtered.nodes.length ? <EmptyState title="当前筛选没有节点" message="请调整搜索或原分类；零次词与孤立词不会被自动删除。" />
          : view === '3d' && !failed ? <GraphBoundary fallback={fallback} onFailure={() => { setFailed(true); setView('2d') }}><Suspense fallback={<Loading text="正在启动3D渲染" />}><ForceGraph3D<VisualNode, VisualLink> ref={fg} width={size.width} height={size.height} graphData={visual} backgroundColor="#ffffff" showNavInfo={false} nodeLabel="" linkLabel="" nodeThreeObject={renderNode} onNodeHover={node => setHoveredName(node ? `${node.name} · ${node.id}` : '')} linkColor={link => RELATIONS[link.type].color} linkWidth={0} linkOpacity={.7} onNodeClick={selectNode} onLinkClick={openRelation} onBackgroundClick={() => setSelectedId(null)} warmupTicks={70} cooldownTicks={110} onEngineStop={() => { if (!fg.current) return; fg.current.renderer().setPixelRatio(Math.min(window.devicePixelRatio, 2)); const controls = fg.current.controls() as unknown as { autoRotate: boolean; autoRotateSpeed: number }; controls.autoRotate = rotating; controls.autoRotateSpeed = .45 }} /></Suspense></GraphBoundary> : fallback}</div>
        {(!webGL || failed) && <div className="webgl-note">WebGL 不可用，使用可交互2D视图及键盘列表。</div>}
        {view === '3d' && hoveredName && <div className="graph-node-tooltip">{hoveredName}</div>}
        {view === '3d' && <div className="graph-controls"><button className="icon-button" aria-label="放大图谱" onClick={() => { const p = fg.current?.camera().position; if (p) fg.current?.cameraPosition({ x: p.x * .78, y: p.y * .78, z: p.z * .78 }, undefined, 300) }}><ZoomIn size={17} /></button><button className="icon-button" aria-label="缩小图谱" onClick={() => { const p = fg.current?.camera().position; if (p) fg.current?.cameraPosition({ x: p.x * 1.28, y: p.y * 1.28, z: p.z * 1.28 }, undefined, 300) }}><ZoomOut size={17} /></button><button className="icon-button" aria-label="适应全部节点" onClick={() => fg.current?.zoomToFit(650, 50)}><Maximize2 size={16} /></button><button className="icon-button" aria-label={rotating ? '停止自动旋转' : '自动旋转图谱'} aria-pressed={rotating} onClick={() => setRotating(value => !value)}>{rotating ? <Pause size={16} /> : <Play size={16} />}</button></div>}
      </div>
      <p className="graph-interaction-hint">{view === '3d' ? '拖动旋转' : '拖动平移'} · 滚轮缩放 · 悬停查看名称；也可通过下方选择框查找词条。3D 名称在选中或小范围筛选时展开。</p>
      <fieldset className="graph-legend"><legend>审核关系类型筛选（不改变节点）</legend>{Object.entries(RELATIONS).map(([type, relation]) => <label key={type}><input type="checkbox" checked={relationTypes.includes(type)} onChange={event => setRelationTypes(old => event.target.checked ? [...old, type] : old.filter(item => item !== type))} /><i style={{ background: relation.color }} />{relation.title}</label>)}</fieldset>
      <div className="graph-access"><Focus size={14} /><label htmlFor="review-node-selection">键盘选择原词条</label><select id="review-node-selection" value={filtered.nodes.some(node => node.id === selectedId) ? selectedId! : ''} onChange={event => setSelectedId(event.target.value || null)}><option value="">选择节点（含孤立/零次词）</option>{filtered.nodes.map(node => <option key={node.id} value={node.id}>{node.name} · {node.id}</option>)}</select></div>
    </section><aside className="selected-panel panel" aria-label="所选词条研读">
      {selected ? <><div className="semantic-node-heading"><h2>{selected.name}</h2><button className="icon-button" aria-label="关闭节点面板" onClick={() => setSelectedId(null)}><X size={18} /></button></div><p className="semantic-node-count">冻结年度字面命中帖数：{number(literalPosts(selected))}（未消歧，不是热度）</p>
        {ready && validWordReview(selected.review, selected.id) ? <WordReviewPanel review={selected.review} compact /> : <p className="semantic-warning">{mode === 'demo' ? '演示模式不提供真实研读。' : '节点研读摘要未发布或未提供，原资料仍保留。'}</p>}
        <div className="semantic-node-actions"><button className="button primary" onClick={() => setDialog({ kind: 'word', id: selected.id })}>完整逐义研读与证据</button><button className="button secondary" onClick={() => onMeme(selected.id)}>词典原资料与研读<ArrowUpRight size={15} /></button></div>
        <details className="semantic-original"><summary tabIndex={0}>待审原资料（保持原文，未由建议覆盖）</summary><div className="semantic-original-content"><h3>原表原始含义</h3><p>{selected.original_meaning || '原表未提供'}</p><h3>原表当前含义</h3><p>{selected.current_meaning || '原表未提供'}</p><p>这是原表陈述，不是研读已核实的结论。</p></div></details>
        <h3>当前筛选下的邻接关系（{neighbors.length}）</h3><ul className="semantic-neighbors">{neighbors.map(({ link, node }) => <li key={relationKey(link)}><button onClick={() => setSelectedId(node.id)}>研读 {node.name}（{node.id}）</button><p>{RELATIONS[link.type].title}：{link.claim}</p><button onClick={() => openRelation(link)}>查看这条关系的证据</button></li>)}</ul>
        {!neighbors.length && <p className="small-empty">当前筛选下没有已接受关系；不据此补边或判定词义不存在。</p>}
        <TextLink onClick={() => onAnalyze(selected.name)}>使用原规则识别器（未由本轮研读训练）</TextLink>
      </> : <EmptyState title="选择任意原词条" message="使用图上节点或键盘选择框查看摘要与完整研读；孤立词、零次词同样保留。" />}
    </aside></div>
    <details className="semantic-list-panel" open><summary tabIndex={0}>当前筛选关系列表（{filtered.links.length} 条，支持键盘查看证据）</summary><p>列表及邻接面板与图上筛选一致；保留审核记录顺序，不按布局权重排名。</p>
      {filtered.links.length ? <ul className="semantic-relation-list" tabIndex={0} aria-label="当前筛选已接受关系">{filtered.links.map(link => <li key={relationKey(link)}><button onClick={() => openRelation(link)}>{RELATIONS[link.type].title} · {filtered.nodes.find(node => node.id === link.source)?.name || link.source} → {filtered.nodes.find(node => node.id === link.target)?.name || link.target}：{link.claim} — 查看逐边证据</button></li>)}</ul> : <p>{ready ? '当前筛选没有已接受边；可调整类型或词条筛选。' : '研读未开放；此处不会回退展示旧边。'}</p>}
    </details>
    {ready && graph.data?.methodology && <div className="atlas-methodology"><GitBranch size={16} /><span>{graph.data.methodology}</span></div>}
    {dialog?.kind === 'word' && <Modal title={`${all.nodes.find(node => node.id === dialog.id)?.name || dialog.id} · 完整研读`} subtitle="AI逐义研读与逐源证据；原资料另列。" onClose={() => setDialog(null)} wide><div className="modal-body"><LoadedWordReview id={dialog.id} mode={mode} revision={revision} /></div></Modal>}
    {activeRelation && <Modal title="逐边主张与证据" subtitle="只展示当前筛选内已接受的审核记录，不以权重解释强度。" onClose={() => setDialog(null)} wide><div className="modal-body"><RelationEvidencePanel relation={{ ...activeRelation, source: endpointId(activeRelation.source)!, target: endpointId(activeRelation.target)! }} /></div></Modal>}
  </div>
}
