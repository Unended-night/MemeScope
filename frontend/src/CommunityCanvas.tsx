import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { relationText } from './communityModel'

export type GraphNode = {
  id: string; name: string; candidate: boolean; external: boolean; description: string; originalGroup?: string
  community: number; x: number; y: number; nearest?: string; game?: string
  grouped?: { id: string; name: string; description: string }[]
}

export type GraphEdge = [string, string, '出处' | '补录' | '语义' | '共现', number, string, string?, number?]
export type GraphPanel = { group: number; name: string; count: number; x: number; y: number; radius: number }
type Hover = { key: string; text: string }
type LabelBounds = { left: number; right: number; top: number; bottom: number }
type Props = {
  nodes: GraphNode[]; edges: GraphEdge[]; panels: GraphPanel[]
  selectedNodeId: string | null; selectedRelation: GraphEdge | null
  target: { node?: GraphNode }
  onSelectNode: (id: string) => void; onSelectRelation: (relation: GraphEdge) => void
}

const colors = ['#a74a54', '#467dac', '#7f5ca4', '#168576', '#a77121', '#637e3b', '#437f8e', '#6a7481', '#b88726', '#5b6490', '#a04e84', '#6c7431']
const fills = ['#faeef0', '#edf5fc', '#f5effb', '#e9f7f2', '#fbf4e6', '#f1f6e9', '#ebf5f7', '#eff2f5', '#fbf4e5', '#eeeffa', '#faedf7', '#f2f4e5']
export const edgeColor: Record<string, string> = { '出处': '#197d66', '语义': '#297dca', '补录': '#b58018', '共现': '#8aa39a' }
const centerX = 829, centerY = 525, baseWidth = 1658, baseHeight = 1050
const edgeSource = (edge: GraphEdge) => String(edge[0])
const edgeTarget = (edge: GraphEdge) => String(edge[1])
const edgeType = (edge: GraphEdge) => String(edge[2])
const edgeWeight = (edge: GraphEdge) => Number(edge[3]) || 0
const distanceToSegment = (px: number, py: number, ax: number, ay: number, bx: number, by: number) => {
  const dx = bx - ax, dy = by - ay
  const length = dx * dx + dy * dy
  const t = length ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / length)) : 0
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy))
}
export function cursorForGraphHit(interactive: boolean) { return interactive ? 'pointer' : 'grab' }
export function isWithinLabelBounds(x: number, y: number, bounds: LabelBounds) {
  return x >= bounds.left && x <= bounds.right && y >= bounds.top && y <= bounds.bottom
}
export function nodeMotion(id: string, time: number) {
  let hash = 0
  for (const char of id) hash = (hash * 31 + char.charCodeAt(0)) | 0
  const phase = (hash >>> 0) / 0xffffffff * Math.PI * 2
  const x = Math.sin(time / 2300 + phase) - Math.sin(phase)
  const drift = Math.sin(time / 3700 + phase * 1.7) - Math.sin(phase * 1.7)
  const y = Math.cos(time / 2900 + phase * 1.3) - Math.cos(phase * 1.3)
  return [x * 4 + drift * 1.5, y * 3.5] as const
}

export default function CommunityCanvas({ nodes, edges, panels, target, selectedNodeId, selectedRelation, onSelectNode, onSelectRelation }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const view = useRef({ width: 0, height: 0, zoom: 1, panX: 0, panY: 0 })
  const drag = useRef<{ x: number; y: number; panX: number; panY: number } | null>(null)
  const hoverKey = useRef('')
  const labelHitBoxes = useRef(new Map<string, LabelBounds>())
  const animationTime = useRef(0)
  const draw = useRef<() => void>(() => {})
  const [hover, setHover] = useState<Hover | null>(null)
  const nodeById = useMemo(() => new Map(nodes.map(node => [node.id, node])), [nodes])

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext('2d')
    if (!canvas || !context) return

    const point = (x: number, y: number) => {
      const { width, height, zoom, panX, panY } = view.current
      const scale = Math.min((width - 32) / baseWidth, (height - 30) / baseHeight) * zoom
      return [width / 2 + panX + (x - centerX) * scale, height / 2 + panY + (y - centerY) * scale, scale] as const
    }
    const pointNode = (node: GraphNode) => {
      const [dx, dy] = nodeMotion(node.id, animationTime.current)
      return point(node.x + dx, node.y + dy)
    }
    const render = () => {
      const { width, height } = view.current
      if (width <= 32 || height <= 30) return
      context.clearRect(0, 0, width, height)
      const adjacent = (edge: GraphEdge, id: string) => edgeSource(edge) === id || edgeTarget(edge) === id
      const other = (edge: GraphEdge, id: string) => edgeSource(edge) === id ? edgeTarget(edge) : edgeSource(edge)
      const active = selectedRelation ? null : selectedNodeId
      const focus = new Set(active ? edges.filter(edge => adjacent(edge, active)).map(edge => other(edge, active)) : [])
      const labelBoxes = new Map<string, LabelBounds>()

      for (const panel of panels) {
        const [x, y, scale] = point(panel.x, panel.y)
        const radius = panel.radius * scale
        context.beginPath(); context.arc(x, y, radius, 0, Math.PI * 2)
        context.fillStyle = fills[panel.group] || '#eff2f5'; context.fill()
        context.strokeStyle = `${colors[panel.group] || '#6a7481'}55`; context.lineWidth = 1; context.stroke()
        context.font = `600 ${Math.max(11, Math.min(19, 26 * scale))}px system-ui`
        context.fillStyle = colors[panel.group] || '#6a7481'; context.textAlign = 'center'; context.textBaseline = 'top'
        context.fillText(`${panel.name}  ·  ${panel.count}`, x, y - (panel.radius - 22) * scale)
      }

      for (const edge of edges) {
        const source = nodeById.get(edgeSource(edge)), target = nodeById.get(edgeTarget(edge))
        if (!source || !target) continue
        const [x1, y1] = pointNode(source), [x2, y2] = pointNode(target)
        const selected = active != null && adjacent(edge, active)
        const selectedByLine = selectedRelation === edge
        const cross = source.community !== target.community
        context.globalAlpha = selected || selectedByLine ? .86 : active || selectedRelation ? .08 : edgeType(edge) === '共现' ? (cross ? .10 : .25) : .60
        context.strokeStyle = edgeColor[edgeType(edge)] || '#8aa39a'
        context.lineWidth = selected || selectedByLine ? 2.4 : edgeType(edge) === '共现' ? Math.min(2.3, .45 + Math.log1p(edgeWeight(edge)) / 7) : 1.6
        context.beginPath(); context.moveTo(x1, y1); context.lineTo(x2, y2); context.stroke()
      }
      context.globalAlpha = 1

      for (const node of nodes) {
        const [x, y, scale] = pointNode(node)
        const selected = selectedRelation ? adjacent(selectedRelation, node.id) : node.id === active
        context.globalAlpha = (active || selectedRelation) && !selected && !focus.has(node.id) ? .35 : 1
        context.beginPath(); context.arc(x, y, selected ? 7 : Math.max(2.5, Math.min(5, 8 * scale)), 0, Math.PI * 2)
        context.fillStyle = node.external ? '#d2a035' : colors[node.community % colors.length]; context.fill()
        if (node.candidate || selected || hoverKey.current === `node:${node.id}`) {
          context.strokeStyle = node.candidate ? '#a92f48' : '#142c25'; context.lineWidth = 2; context.stroke()
        }
        context.font = `${selected ? 600 : 500} ${Math.max(8, Math.min(14, 20 * scale))}px system-ui`
        context.textAlign = 'center'; context.textBaseline = 'alphabetic'
        if (scale < .34 && !selected && !focus.has(node.id)) continue
        let label = node.name
        if (!selected && context.measureText(label).width > 70 * scale) {
          while (label.length > 1 && context.measureText(`${label}…`).width > 70 * scale) label = label.slice(0, -1)
        }
        if (label !== node.name) label += '…'
        const baseline = y + Math.max(11, Math.min(18, 26 * scale)), metrics = context.measureText(label)
        context.fillStyle = '#162d26'; context.fillText(label, x, baseline)
        labelBoxes.set(node.id, { left: x - metrics.width / 2 - 3, right: x + metrics.width / 2 + 3, top: baseline - Math.max(8, Math.min(14, 20 * scale)), bottom: baseline + 3 })
      }
      labelHitBoxes.current = labelBoxes
      context.globalAlpha = 1; context.textAlign = 'start'; context.textBaseline = 'alphabetic'
    }
    draw.current = render
    const resize = () => {
      const rect = canvas.getBoundingClientRect(), ratio = window.devicePixelRatio || 1
      const v = view.current
      const previous = Math.min((v.width - 32) / baseWidth, (v.height - 30) / baseHeight)
      const next = Math.min((rect.width - 32) / baseWidth, (rect.height - 30) / baseHeight)
      if (previous > 0 && next > 0) {
        v.panX *= next / previous
        v.panY *= next / previous
      }
      v.width = rect.width; v.height = rect.height
      canvas.width = Math.round(rect.width * ratio); canvas.height = Math.round(rect.height * ratio)
      context.setTransform(ratio, 0, 0, ratio, 0, 0); render()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(canvas); resize()
    const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
    let frame = 0, lastFrame = 0
    if (!reduceMotion && !selectedNodeId && !selectedRelation) {
      const animate = (time: number) => {
        if (!drag.current && !hoverKey.current && time - lastFrame >= 65) { animationTime.current = time; render(); lastFrame = time }
        frame = window.requestAnimationFrame(animate)
      }
      frame = window.requestAnimationFrame(animate)
    }
    return () => { window.cancelAnimationFrame(frame); observer.disconnect(); draw.current = () => {} }
  }, [edges, nodes, panels, selectedNodeId, selectedRelation, nodeById])

  const hitTest = (x: number, y: number) => {
    const { width, height, zoom, panX, panY } = view.current
    const scale = Math.min((width - 32) / baseWidth, (height - 30) / baseHeight) * zoom
    const point = (px: number, py: number, id?: string) => {
      const [dx, dy] = id ? nodeMotion(id, animationTime.current) : [0, 0]
      return [width / 2 + panX + (px + dx - centerX) * scale, height / 2 + panY + (py + dy - centerY) * scale]
    }
    let nearest: GraphNode | null = null, bestNode = 12
    for (const node of nodes) {
      const [nx, ny] = point(node.x, node.y, node.id), distance = Math.hypot(x - nx, y - ny)
      if (distance < bestNode) { nearest = node; bestNode = distance }
    }
    if (nearest) return { key: `node:${nearest.id}`, node: nearest, edge: null as GraphEdge | null }
    const labeled = nodes.find(node => {
      const bounds = labelHitBoxes.current.get(node.id)
      return bounds && isWithinLabelBounds(x, y, bounds)
    })
    if (labeled) return { key: `node:${labeled.id}`, node: labeled, edge: null as GraphEdge | null }
    let closest: GraphEdge | null = null, bestEdge = 7
    for (const edge of edges) {
      const source = nodeById.get(edgeSource(edge)), target = nodeById.get(edgeTarget(edge))
      if (!source || !target) continue
      const [x1, y1] = point(source.x, source.y, source.id), [x2, y2] = point(target.x, target.y, target.id)
      const distance = distanceToSegment(x, y, x1, y1, x2, y2)
      if (distance < bestEdge) { closest = edge; bestEdge = distance }
    }
    return closest ? { key: `edge:${edgeSource(closest)}:${edgeTarget(closest)}:${edgeType(closest)}`, node: null as GraphNode | null, edge: closest } : null
  }

  const pointerPosition = (event: PointerEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect()
    return [event.clientX - rect.left, event.clientY - rect.top] as const
  }
  const onPointerDown = (event: PointerEvent<HTMLCanvasElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId)
    const [x, y] = pointerPosition(event), current = view.current
    drag.current = { x, y, panX: current.panX, panY: current.panY }
    event.currentTarget.style.cursor = 'grabbing'
  }
  const onPointerMove = (event: PointerEvent<HTMLCanvasElement>) => {
    const [x, y] = pointerPosition(event)
    if (drag.current) {
      view.current.panX = drag.current.panX + x - drag.current.x
      view.current.panY = drag.current.panY + y - drag.current.y
      draw.current()
      return
    }
    const hit = hitTest(x, y)
    event.currentTarget.style.cursor = cursorForGraphHit(Boolean(hit))
    const key = hit?.key || ''
    if (key === hoverKey.current) return
    hoverKey.current = key; draw.current()
    if (!hit) { setHover(null); return }
    let text: string
    if (hit.node) {
      const node = hit.node
      const community = panels.find(p => p.group === node.community)?.name
      text = `${node.name} · ${community}${node.external ? ' · 补录' : ''}\n${node.description}`
    } else {
      const [a, b, kind, count] = hit.edge!
      text = `${nodeById.get(a)?.name} · ${kind} · ${nodeById.get(b)?.name}\n${kind === '共现' ? `${count} 篇帖子同时出现` : relationText(hit.edge!)}`
    }
    setHover({ key, text })
  }
  const onPointerUp = (event: PointerEvent<HTMLCanvasElement>) => {
    const start = drag.current, [x, y] = pointerPosition(event), hit = hitTest(x, y)
    hoverKey.current = ''; setHover(null)
    if (start && Math.hypot(x - start.x, y - start.y) < 5) {
      if (hit?.node) onSelectNode(hit.node.id)
      else if (hit?.edge) onSelectRelation(hit.edge)
    }
    drag.current = null; event.currentTarget.style.cursor = cursorForGraphHit(Boolean(hit))
  }
  const onPointerCancel = (event: PointerEvent<HTMLCanvasElement>) => {
    drag.current = null; hoverKey.current = ''; setHover(null); event.currentTarget.style.cursor = 'grab'
  }
  const zoomAt = (factor: number, offsetX = 0, offsetY = 0) => {
    const current = view.current, oldZoom = current.zoom
    const newZoom = Math.min(8, Math.max(.6, oldZoom * factor))
    current.panX = offsetX + (current.panX - offsetX) * newZoom / oldZoom
    current.panY = offsetY + (current.panY - offsetY) * newZoom / oldZoom
    current.zoom = newZoom; hoverKey.current = ''; setHover(null); draw.current()
  }

  const center = (node?: GraphNode) => {
    const v = view.current
    const panel = panels.length === 1 ? panels[0] : undefined
    const base = Math.min((v.width - 32) / baseWidth, (v.height - 30) / baseHeight)
    const focus = node ?? panel
    v.zoom = node ? Math.min(6, Math.max(2, 1800 / v.width))
      : panel ? Math.min(8, Math.min(v.width - 32, v.height - 30) / (2 * panel.radius * base)) : 1
    v.panX = focus ? (centerX - focus.x) * base * v.zoom : 0
    v.panY = focus ? (centerY - focus.y) * base * v.zoom : 0
    hoverKey.current = ''; setHover(null); draw.current()
  }
  useEffect(() => { center(target.node) }, [target])
  useEffect(() => {
    if (!selectedRelation) return
    const a = nodeById.get(selectedRelation[0]), b = nodeById.get(selectedRelation[1])
    if (!a || !b) return
    const v = view.current
    const base = Math.min((v.width - 32) / baseWidth, (v.height - 30) / baseHeight)
    const scale = Math.min(6 * base, (v.width - 84) / Math.max(1, Math.abs(a.x - b.x)), (v.height - 84) / Math.max(1, Math.abs(a.y - b.y)))
    v.zoom = scale / base
    v.panX = (centerX - (a.x + b.x) / 2) * scale
    v.panY = (centerY - (a.y + b.y) / 2) * scale
    hoverKey.current = ''; setHover(null); draw.current()
  }, [selectedRelation, nodeById])
  useEffect(() => {
    const canvas = canvasRef.current!
    const wheel = (event: WheelEvent) => {
      event.preventDefault()
      const rect = canvas.getBoundingClientRect()
      zoomAt(Math.exp(-event.deltaY * .0014), event.clientX - rect.left - rect.width / 2, event.clientY - rect.top - rect.height / 2)
    }
    canvas.addEventListener('wheel', wheel, { passive: false })
    return () => canvas.removeEventListener('wheel', wheel)
  }, [])

  return <div className="community-viewport">
    <canvas ref={canvasRef} className="community-canvas" aria-label="网络梗成因社区关系图" onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={onPointerCancel} onPointerLeave={event => { if (!drag.current) { event.currentTarget.style.cursor = 'grab'; hoverKey.current = ''; setHover(null); draw.current() } }} />
    <div className="community-zoom">
      <button aria-label="放大" onClick={() => zoomAt(1.4)}>＋</button>
      <button aria-label="缩小" onClick={() => zoomAt(1 / 1.4)}>−</button>
      <button onClick={() => center()}>全景</button>
    </div>
    {hover && <div className="community-tooltip" aria-hidden="true">{hover.text}</div>}
  </div>
}
