import { lazy, Suspense, useRef, useEffect, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { AlertCircle, ArrowUpRight, Check, ChevronRight, LoaderCircle, X } from 'lucide-react'
import type { ChartProps } from './ChartCanvas'
import type { Label } from './types'

const ChartCanvas = lazy(() => import('./ChartCanvas'))
export const LABELS: Record<Label, { title: string; short: string; description: string }> = {
  normal: { title: '普通表达', short: '普通', description: '词语的本义或普通用法。' },
  benign_meme: { title: '无害用梗', short: '无害', description: '玩笑、自嘲等非攻击性网络表达。' },
  harmful: { title: '有害表达', short: '有害', description: '带有粗俗、贬低或攻击性的用法。' },
  uncertain: { title: '语境不足', short: '不确定', description: '需要更多前后文才能判断。' },
}
// Categorical chart colors retain meaning; the application accent is ink blue.
export const COLORS = ['#2b5c80', '#326d68', '#805d18', '#874c39', '#526d43', '#486885', '#78614f', '#626b34']
export const PLATFORMS = { bili: '哔哩哔哩', wb: '微博', xhs: '小红书', dy: '抖音', ks: '快手', tieba: '百度贴吧', zhihu: '知乎' }
export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="state error-state" role="alert"><AlertCircle size={24} /><strong>暂时无法读取数据</strong><p>{message}</p>{retry && <button className="button secondary" onClick={retry}>重新连接</button>}</div>
}
export function EmptyState({ title = '尚无可用数据', message = '导入或采集语料后，这里会显示真实统计。', action }: { title?: string; message?: string; action?: ReactNode }) {
  return <div className="state empty-state"><span className="empty-symbol">◎</span><strong>{title}</strong><p>{message}</p>{action}</div>
}
export function Loading({ text = '正在读取数据' }: { text?: string }) {
  return <div className="state" role="status"><LoaderCircle className="spin" size={25} /><p>{text}</p></div>
}
export function ModeBadge({ mode }: { mode: string }) {
  return <span className={`mode-badge ${mode === 'demo' ? 'demo' : ''}`}><i />{mode === 'demo' ? '演示语料' : '真实语料'}</span>
}
export function LabelBadge({ label }: { label: Label }) { return <span className={`label-badge ${label}`}><i />{LABELS[label]?.title || label}</span> }
export function Chart(props: ChartProps) {
  return <Suspense fallback={<div style={{ height: props.height ?? 200 }} aria-busy="true" />}><ChartCanvas {...props} /></Suspense>
}
export const chartBase = { backgroundColor: 'transparent', color: COLORS, textStyle: { color: '#566575', fontFamily: 'Segoe UI, Microsoft YaHei, sans-serif', fontSize: 12 }, tooltip: { trigger: 'axis', backgroundColor: '#ffffff', borderColor: '#d7dfe6', textStyle: { color: '#263441' }, confine: true } }
export function Modal({ title, subtitle, children, onClose, wide = false, drawer = false }: { title: string; subtitle?: string; children: ReactNode; onClose: () => void; wide?: boolean; drawer?: boolean }) {
  const ref = useRef<HTMLDivElement>(null)
  const close = useRef(onClose); close.current = onClose
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    const oldOverflow = document.body.style.overflow; document.body.style.overflow = 'hidden'
    const root = document.getElementById('root')
    const wasInert = root?.inert ?? false
    if (root) root.inert = true
    const frame = requestAnimationFrame(() => ref.current?.querySelector<HTMLElement>('button, input, textarea, select, [tabindex="0"]')?.focus())
    function keyboard(event: KeyboardEvent) {
      if (event.defaultPrevented || event.isComposing) return
      if (event.key === 'Escape') { event.preventDefault(); close.current() }
      if (event.key !== 'Tab' || !ref.current) return
      const all = [...ref.current.querySelectorAll<HTMLElement>('button, a[href], input, select, textarea, [tabindex="0"]')].filter(el => el.tabIndex >= 0 && !el.matches(':disabled') && el.getClientRects().length > 0)
      const first = all[0], last = all[all.length - 1]
      if (!ref.current.contains(document.activeElement)) { event.preventDefault(); first?.focus() }
      else if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus() }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() }
    }
    document.addEventListener('keydown', keyboard)
    return () => {
      cancelAnimationFrame(frame); document.body.style.overflow = oldOverflow
      document.removeEventListener('keydown', keyboard)
      if (root) root.inert = wasInert
      previous?.focus({ preventScroll: true })
    }
  }, [])
  return createPortal(<div className={`modal-backdrop ${drawer ? 'drawer-backdrop' : ''}`} onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}><div ref={ref} className={`modal ${wide ? 'wide' : ''} ${drawer ? 'drawer' : ''}`} role="dialog" aria-modal="true" aria-labelledby="modal-title"><div className="modal-header"><div><h2 id="modal-title">{title}</h2>{subtitle && <p>{subtitle}</p>}</div><button className="icon-button" onClick={onClose} aria-label="关闭对话框"><X size={20} /></button></div>{children}</div></div>, document.body)
}
export function Success({ children }: { children: ReactNode }) { return <div className="notice success" role="status"><Check size={17} /><span>{children}</span></div> }
export function SectionTitle({ title, action }: { title: string; action?: ReactNode }) { return <div className="section-title"><h2>{title}</h2>{action}</div> }
export function TextLink({ children, onClick, external = false }: { children: ReactNode; onClick: () => void; external?: boolean }) { return <button className="text-link" onClick={onClick}>{children}{external ? <ArrowUpRight size={15} /> : <ChevronRight size={15} />}</button> }
