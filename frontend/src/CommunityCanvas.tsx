import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { adjacent, relationText } from './communityModel'

export type GraphNode = {
  id: string; name: string; candidate: boolean; external: boolean; description: string; originalGroup?: string
  community: number; x: number; y: number; nearest?: string; game?: string
  grouped?: { id: string; name: string; description: string }[]
}

export type GraphEdge = [string, string, '出处' | '补录' | '语义' | '共现', number, string, string?, number?]
export type GraphPanel = { group: number; name: string; count: number; x: number; y: number; radius: number }
type LabelBounds = { left: number; right: number; top: number; bottom: number }
type Point = { x: number; y: number; radius: number; node: GraphNode; label?: LabelBounds }
type Segment = { a: Point; b: Point; edge: GraphEdge }
type Hit = GraphNode | GraphEdge | null
type Props = {
  nodes: GraphNode[]; edges: GraphEdge[]; panels: GraphPanel[]
  selectedNodeId: string | null; selectedRelation: GraphEdge | null
  overviewId: number
  onSelectNode: (id: string) => void; onSelectRelation: (relation: GraphEdge) => void
  onOverview: () => void
}

const colors = ['#995165', '#396eab', '#7260a1', '#217b80', '#95642c', '#537743', '#407b99', '#5d6e84', '#a17838', '#526096', '#91527d', '#5b734a']
export const communityColor = (group: number) => colors[group] || '#5d6e84'
export const edgeColor: Record<string, string> = { '出处': '#187e79', '语义': '#2563ae', '补录': '#a8751d', '共现': '#738da9' }
export function cursorForGraphHit(interactive: boolean) { return interactive ? 'pointer' : 'grab' }
export function isWithinLabelBounds(x: number, y: number, bounds: LabelBounds) {
  return x >= bounds.left && x <= bounds.right && y >= bounds.top && y <= bounds.bottom
}

function hitTest(points: Point[], segments: Segment[], x: number, y: number, touch: boolean): Hit {
  let nearest: Hit = null, bestNode = touch ? 16 : 9
  for (const point of points) {
    if (point.label && isWithinLabelBounds(x, y, point.label)) return point.node
    const distance = Math.hypot(x - point.x, y - point.y)
    if (distance < bestNode) { nearest = point.node; bestNode = distance }
  }
  if (nearest) return nearest
  let bestEdge = touch ? 7 : 3.5
  for (const {a,b,edge} of segments) {
    const dx = b.x - a.x, dy = b.y - a.y
    const length = dx * dx + dy * dy
    if (!length) continue
    const t = Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / length))
    const distance = Math.hypot(x - a.x - t * dx, y - a.y - t * dy)
    if (distance < bestEdge) { nearest = edge; bestEdge = distance }
  }
  return nearest
}

// Fit the visible graph only on first display or an explicit overview request.
function frame(items: {x: number; y: number; radius?: number}[], width: number, height: number, padding: number) {
  const left = Math.min(...items.map(p => p.x - (p.radius ?? 0)))
  const right = Math.max(...items.map(p => p.x + (p.radius ?? 0)))
  const top = Math.min(...items.map(p => p.y - (p.radius ?? 0)))
  const bottom = Math.max(...items.map(p => p.y + (p.radius ?? 0)))
  const scale = Math.min((width - padding) / Math.max(1, right - left), (height - padding) / Math.max(1, bottom - top), 4)
  return { x: (left + right) / 2, y: (top + bottom) / 2, scale: Math.max(.01, scale) }
}

export default function CommunityCanvas({ nodes, edges, panels, overviewId, selectedNodeId, selectedRelation, onSelectNode, onSelectRelation, onOverview }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const fitted = useRef<{ id: number; width: number; height: number } | null>(null)
  const manual = useRef(false)
  const [detailLeft, setDetailLeft] = useState(false)
  const camera = useRef({ x: 0, y: 0, scale: 1 })
  const scene = useRef<{ points: Point[]; segments: Segment[] }>({ points: [], segments: [] })
  const drag = useRef<{ id: number; x: number; y: number; start: typeof camera.current; moved: boolean; hit: Hit } | null>(null)
  const draw = useRef(() => {})
  const [hover, setHover] = useState<Hit>(null)
  const [lowerTooltip, setLowerTooltip] = useState(false)
  const highlight = useRef<Hit>(null)
  const nodeById = useMemo(() => new Map(nodes.map(node => [node.id, node])), [nodes])
  const degree = useMemo(() => {
    const counts = new Map<string, number>()
    for (const [a, b] of edges) {
      counts.set(a, (counts.get(a) ?? 0) + 1)
      if (b !== a) counts.set(b, (counts.get(b) ?? 0) + 1)
    }
    return counts
  }, [edges])
  const setHighlight = (hit: Hit) => {
    if (highlight.current === hit) return
    highlight.current = hit; setHover(hit); draw.current()
  }

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext('2d')
    if (!canvas || !context) return
    const selected = new Set<string>(selectedRelation ? [selectedRelation[0],selectedRelation[1]] : selectedNodeId ? [selectedNodeId] : [])
    const neighbors = new Set<string>()
    if (!selectedRelation && selectedNodeId) {
      for (const e of edges) if (adjacent(e, selectedNodeId)) { neighbors.add(e[0]); neighbors.add(e[1]) }
    }
    let width: number, height: number
    const render = () => {
      if (width < 32 || height < 32) return
      const view = camera.current, { scale } = view
      const project = (p: {x: number; y: number}) => ({ x: width / 2 + (p.x - view.x) * scale, y: height / 2 + (p.y - view.y) * scale })
      // A fixed log scale keeps hubs legible and lets the same node shrink as links disappear.
      const base = Math.max(2.4, Math.min(4.5, 7 * scale))
      const points: Point[] = nodes.map(node => ({node, ...project(node),
        radius: base * (1 + .25 * Math.log1p(degree.get(node.id) ?? 0))}))
      const positions = new Map(points.map(p => [p.node.id, p]))
      const anchors = points.filter(p => selected.has(p.node.id))
      const left = anchors.some(p => p.x > width * .7) && !anchors.some(p => p.x < width * .3)
      setDetailLeft(left)
      const segments: Segment[] = []
      const hit = highlight.current
      const active = hit && !Array.isArray(hit) ? hit.id : selectedRelation ? null : selectedNodeId
      context.clearRect(0, 0, width, height)
      for (const panel of panels) {
        const {x,y} = project(panel), color = communityColor(panel.group)
        context.beginPath(); context.arc(x, y, panel.radius * scale, 0, Math.PI * 2)
        context.fillStyle = `${color}10`; context.fill()
        context.strokeStyle = `${color}42`; context.lineWidth = 1; context.stroke()
      }
      for (const edge of edges) {
        const a = positions.get(edge[0]), b = positions.get(edge[1])
        if (!a || !b) continue
        segments.push({a,b,edge})
        const emphasized = edge === hit || edge === selectedRelation || (active && adjacent(edge, active))
        const cross = a.node.community !== b.node.community
        context.globalAlpha = emphasized ? .94 : active || selectedRelation ? .09 : edge[2] === '共现' ? (cross ? .09 : .21) : .52
        context.strokeStyle = edgeColor[edge[2]]
        context.lineWidth = emphasized ? 2.4 : edge[2] === '共现' ? Math.min(2.3, .45 + Math.log1p(edge[3]) / 7) : 1.6
        context.beginPath(); context.moveTo(a.x, a.y); context.lineTo(b.x, b.y); context.stroke()
      }
      context.globalAlpha = 1
      context.textAlign = 'center'; context.textBaseline = 'middle'; context.lineJoin = 'round'
      const occupied = points.map(({x,y,radius:r}) => ({left:x-r-1, right:x+r+1, top:y-r-1, bottom:y+r+1}))
      const free = (box: LabelBounds) => !occupied.some(b => box.left < b.right && box.right > b.left && box.top < b.bottom && box.bottom > b.top)
      for (const panel of panels) {
        const {x,y} = project(panel)
        if (scale < .3) continue
        const top = y - panel.radius * scale + 4
        const size = Math.min(17, Math.max(12, 23 * scale))
        context.font = `600 ${size}px system-ui`
        const half = context.measureText(panel.name).width / 2 + 4
        occupied.push({ left: x - half, right: x + half, top: top - size, bottom: top + size })
        context.strokeStyle = '#ffffff'; context.lineWidth = 5; context.strokeText(panel.name, x, top)
        context.fillStyle = communityColor(panel.group); context.fillText(panel.name, x, top)
      }
      for (const { node, x, y, radius } of points) {
        const main = selected.has(node.id) || hit === node
        context.globalAlpha = selected.size && !main && !neighbors.has(node.id) ? .42 : 1
        context.beginPath(); context.arc(x, y, radius, 0, Math.PI * 2)
        context.fillStyle = node.external ? '#c28b24' : communityColor(node.community); context.fill()
        context.strokeStyle = node.candidate ? '#aa2b46' : main ? '#203649' : '#fff'
        context.lineWidth = node.candidate || main ? 2 : 1; context.stroke()
      }
      context.globalAlpha = 1
      // Only a selection, never a hover, may change label positions/hit areas.
      points.sort((a,b) => Number(selected.has(b.node.id)) - Number(selected.has(a.node.id)) || b.radius - a.radius)
      for (const point of points) {
        const { node, x, y } = point, main = selected.has(node.id)
        if (!main && (scale < .38 || (selected.size && !neighbors.has(node.id)))) continue
        if (x < 0 || x > width || y < 0 || y > height) continue
        const size = main ? 14 : Math.min(14, Math.max(12, 17 * scale))
        context.font = `${main ? 600 : 400} ${size}px system-ui`
        const half = context.measureText(node.name).width / 2 + 3
        const cx = Math.max(half, Math.min(width - half, x))
        const choices = [1,-1].map(side => {
          const cy = y + side * (size / 2 + point.radius + 5)
          return {left:cx-half, right:cx+half, top:cy-size/2-2, bottom:cy+size/2+2}
        }).filter(box => box.top > 0 && box.bottom < height)
        const box = choices.find(free) ?? (main ? choices[0] : undefined)
        if (!box) continue
        const baseline = (box.top + box.bottom) / 2
        context.lineWidth = 3; context.strokeStyle = '#ffffffe6'; context.strokeText(node.name, cx, baseline)
        context.fillStyle = '#203649'; context.fillText(node.name, cx, baseline)
        occupied.push(box); point.label = box
      }
      scene.current = {points,segments}
    }
    draw.current = render
    const resize = () => {
      const rect = canvas.getBoundingClientRect(), ratio = window.devicePixelRatio || 1
      width = rect.width; height = rect.height
      canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio)
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
      const last = fitted.current
      const reset = !last || last.id !== overviewId
      const resized = last && (last.width !== width || last.height !== height)
      if (width >= 32 && height >= 32 && (reset || (resized && !manual.current))) {
        camera.current = frame(panels.length ? panels : nodes, width, height, 36)
        fitted.current = { id: overviewId, width, height }
        manual.current = false
      }
      drag.current = null; highlight.current = null; setHover(null); canvas.style.cursor = 'grab'; render()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(canvas); resize()
    return () => { observer.disconnect(); draw.current = () => {} }
  }, [edges, nodes, panels, selectedNodeId, selectedRelation, overviewId, degree])

  const pointerPosition = (event: PointerEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect()
    return [event.clientX - rect.left, event.clientY - rect.top] as const
  }
  const onPointerDown = (event: PointerEvent<HTMLCanvasElement>) => {
    if (!event.isPrimary || event.button !== 0) return
    event.currentTarget.setPointerCapture(event.pointerId)
    const [x, y] = pointerPosition(event)
    const {points,segments} = scene.current
    const hit = hitTest(points,segments,x,y,event.pointerType === 'touch')
    drag.current = {id:event.pointerId, x, y, start:camera.current, moved:false, hit}
    event.currentTarget.style.cursor = 'grabbing'
  }
  const onPointerMove = (event: PointerEvent<HTMLCanvasElement>) => {
    if (!event.isPrimary) return
    const [x, y] = pointerPosition(event), gesture = drag.current
    if (gesture) {
      if (gesture.id !== event.pointerId) return
      const dx = x - gesture.x, dy = y - gesture.y
      if (!gesture.moved && Math.hypot(dx,dy) < 5) return
      gesture.moved = true
      setHighlight(null)
      if (event.pointerType === 'touch' && Math.abs(dy) > Math.abs(dx)) return
      const start = gesture.start
      manual.current = true
      camera.current = {x:start.x-dx/start.scale, y:start.y-dy/start.scale, scale:start.scale}
      draw.current()
      return
    }
    if (event.pointerType === 'touch') return
    const {points,segments} = scene.current
    const hit = hitTest(points,segments,x,y,false)
    event.currentTarget.style.cursor = cursorForGraphHit(Boolean(hit))
    if (hit) setLowerTooltip(y < event.currentTarget.getBoundingClientRect().height / 2)
    setHighlight(hit)
  }
  const onPointerCancel = (event: PointerEvent<HTMLCanvasElement>) => {
    if (drag.current && drag.current.id !== event.pointerId) return
    drag.current = null; setHighlight(null); event.currentTarget.style.cursor = 'grab'
  }
  const onPointerUp = (event: PointerEvent<HTMLCanvasElement>) => {
    const start = drag.current
    if (!start || start.id !== event.pointerId) return
    const [x,y] = pointerPosition(event)
    onPointerCancel(event)
    if (!start.hit || start.moved || Math.hypot(x - start.x, y - start.y) >= 5) return
    if (Array.isArray(start.hit)) onSelectRelation(start.hit)
    else onSelectNode(start.hit.id)
  }
  const zoomAt = (factor: number, offsetX = 0, offsetY = 0) => {
    const view = camera.current
    const scale = Math.min(8, Math.max(.08, view.scale * factor))
    const delta = 1 / view.scale - 1 / scale
    manual.current = true
    camera.current = { x:view.x+offsetX*delta, y:view.y+offsetY*delta, scale }
    setHighlight(null); draw.current()
  }
  useEffect(() => {
    const canvas = canvasRef.current!
    const wheel = (event: WheelEvent) => {
      if (event.ctrlKey || event.metaKey) return
      event.preventDefault()
      const rect = canvas.getBoundingClientRect()
      zoomAt(Math.exp(-event.deltaY * .0014), event.clientX - rect.left - rect.width / 2, event.clientY - rect.top - rect.height / 2)
    }
    canvas.addEventListener('wheel', wheel, { passive: false })
    return () => canvas.removeEventListener('wheel', wheel)
  }, [])

  const keyboard = (event: KeyboardEvent<HTMLCanvasElement>) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return
    const hit = highlight.current
    const current = nodes.findIndex(n => n === hit || ((!hit || Array.isArray(hit)) && n.id === selectedNodeId))
    switch (event.key) {
      case 'ArrowRight': case 'ArrowDown': case 'ArrowLeft': case 'ArrowUp': {
        const next = event.key === 'ArrowRight' || event.key === 'ArrowDown'
        const index = current < 0 ? (next ? 0 : nodes.length-1) : (current + (next ? 1 : -1) + nodes.length) % nodes.length
        const node = nodes[index]
        const point = scene.current.points.find(p => p.node === node)
        const rect = event.currentTarget.getBoundingClientRect()
        setLowerTooltip(Boolean(point && point.y < rect.height / 2))
        setHighlight(node); break
      }
      case 'Enter': case ' ': onSelectNode(nodes[Math.max(current,0)].id); break
      case '+': case '=': zoomAt(1.4); break
      case '-': zoomAt(1/1.4); break
      case 'Escape': setHighlight(null); return
      case 'Home': onOverview(); break
      default: return
    }
    event.preventDefault()
  }
  const tooltip = !hover ? '' : Array.isArray(hover)
    ? `${nodeById.get(hover[0])?.name} · ${hover[2]} · ${nodeById.get(hover[1])?.name}\n${hover[2] === '共现' ? `${hover[3]} 篇帖子同时出现` : relationText(hover)}`
    : `${hover.name} · ${degree.get(hover.id) ?? 0} 条关系 · ${panels.find(p => p.group === hover.community)?.name}${hover.external ? ' · 补录' : ''}\n${hover.description}`
  return <div className={`community-viewport${detailLeft ? ' detail-left' : ''}`}>
    <canvas ref={canvasRef} className="community-canvas" tabIndex={0} aria-label="网络梗成因社区关系图" aria-describedby="community-help"
      onKeyDown={keyboard} onBlur={() => setHighlight(null)} onPointerDown={onPointerDown} onPointerMove={onPointerMove}
      onPointerUp={onPointerUp} onPointerCancel={onPointerCancel} onLostPointerCapture={onPointerCancel}
      onPointerLeave={event => { if (!drag.current) onPointerCancel(event) }} />
    <div className="community-zoom">
      <span id="community-help">方向键选点，回车查看</span>
      <button aria-label="放大" onClick={() => zoomAt(1.4)}>＋</button>
      <button aria-label="缩小" onClick={() => zoomAt(1 / 1.4)}>−</button>
      <button onClick={onOverview}>全景</button>
    </div>
    <div className={`community-tooltip${lowerTooltip ? ' lower' : ''}`} role="status">{tooltip}</div>
  </div>
}
