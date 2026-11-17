import { Children, isValidElement, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode, type KeyboardEvent } from 'react'
import { Check, ChevronDown, Search } from 'lucide-react'
import './select.css'

interface Props {
  value: string; onChange: (event: { target: { value: string } }) => void; children: ReactNode
  id?: string; className?: string; disabled?: boolean; 'aria-label'?: string
}
interface Option { value: string; label: string; disabled: boolean }
function labelText(node: ReactNode): string {
  return Children.toArray(node).map(child => isValidElement<{ children?: ReactNode }>(child) ? labelText(child.props.children) : String(child)).join('')
}
function collectOptions(children: ReactNode): Option[] {
  return Children.toArray(children).flatMap(child => {
    if (!isValidElement<{ value?: string; disabled?: boolean; children?: ReactNode }>(child)) return []
    if (child.type !== 'option') return collectOptions(child.props.children)
    const label = labelText(child.props.children)
    return [{ value: String(child.props.value ?? label), label, disabled: Boolean(child.props.disabled) }]
  })
}

/** One anchored, keyboard-accessible selector for all application filters. */
export default function Select({ value, onChange, children, id, className = '', disabled, 'aria-label': label }: Props) {
  const uid = useId(), listId = `${uid}-options`
  const root = useRef<HTMLSpanElement>(null), trigger = useRef<HTMLButtonElement>(null), popup = useRef<HTMLDivElement>(null), search = useRef<HTMLInputElement>(null)
  const typed = useRef({ text: '', at: 0 })
  const [open, setOpen] = useState(false), [query, setQuery] = useState(''), [active, setActive] = useState(0)
  const [position, setPosition] = useState({ left: 0, top: 0, width: 0, maxHeight: 320 })
  const options = collectOptions(children), searchable = options.length > 8
  const filtered = options.filter(option => option.label.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
  const selected = options.find(option => option.value === value)
  const close = (restore = false) => { setOpen(false); if (restore) trigger.current?.focus() }
  const choose = (option: Option) => { if (option.disabled) return; onChange({ target: { value: option.value } }); close(true) }
  const show = () => { setQuery(''); const selectedIndex = options.findIndex(option => option.value === value && !option.disabled); setActive(selectedIndex >= 0 ? selectedIndex : options.findIndex(option => !option.disabled)); setOpen(true) }
  useLayoutEffect(() => {
    if (!open || !trigger.current || !popup.current) return
    const place = () => {
      const rect = trigger.current!.getBoundingClientRect()
      const width = Math.min(Math.max(rect.width, searchable ? 260 : 190), window.innerWidth - 24)
      const below = window.innerHeight - rect.bottom - 12
      const height = Math.min(320, (searchable ? 52 : 12) + options.length * 38)
      const above = below < Math.min(160, height) && rect.top > below
      const maxHeight = Math.min(height, Math.max(96, above ? rect.top - 18 : below))
      setPosition({ left: Math.max(12, Math.min(rect.left, window.innerWidth - width - 12)), top: above ? rect.top - maxHeight - 6 : rect.bottom + 6, width, maxHeight })
    }
    const element = popup.current
    place(); element.setAttribute('popover', 'manual'); element.showPopover()
    if (searchable) search.current?.focus()
    const outside = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) close() }
    const scroll = (event: Event) => { if (!popup.current?.contains(event.target as Node)) place() }
    document.addEventListener('pointerdown', outside, true)
    window.addEventListener('resize', place); window.addEventListener('scroll', scroll, true)
    return () => { element.hidePopover(); document.removeEventListener('pointerdown', outside, true); window.removeEventListener('resize', place); window.removeEventListener('scroll', scroll, true) }
  }, [open, searchable, options.length])
  useEffect(() => { if (open) document.getElementById(`${uid}-option-${active}`)?.scrollIntoView({ block: 'nearest' }) }, [active, open, uid])
  useEffect(() => { if (disabled) setOpen(false) }, [disabled])
  const keyboard = (event: KeyboardEvent) => {
    if (event.nativeEvent.isComposing) return
    if (event.key === 'Escape' && open) { event.preventDefault(); event.stopPropagation(); close(true); return }
    if (event.key === 'Tab') { close(event.target === search.current); return }
    if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
      event.preventDefault()
      if (!open) { show(); return }
      const direction = event.key === 'ArrowUp' || event.key === 'End' ? -1 : 1
      let next = event.key === 'Home' ? 0 : event.key === 'End' ? filtered.length - 1 : active + direction
      while (next >= 0 && next < filtered.length && filtered[next].disabled) next += direction
      if (next >= 0 && next < filtered.length) setActive(next)
    } else if (event.key === 'Enter' || (event.key === ' ' && event.target === trigger.current)) {
      event.preventDefault(); if (!open) show(); else if (filtered[active]) choose(filtered[active])
    } else if (event.target === trigger.current && event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault(); event.stopPropagation()
      if (!open) show()
      if (searchable) { setQuery(event.key); setActive(options.filter(option => option.label.toLocaleLowerCase().includes(event.key.toLocaleLowerCase())).findIndex(option => !option.disabled)) }
      else {
        const now = Date.now(), prefix = (now - typed.current.at < 700 ? typed.current.text : '') + event.key.toLocaleLowerCase()
        typed.current = { text: prefix, at: now }
        const index = options.findIndex(option => !option.disabled && option.label.toLocaleLowerCase().startsWith(prefix))
        if (index >= 0) setActive(index)
      }
    }
  }
  return <span ref={root} className={`select-control ${className}`} onKeyDown={keyboard}>
    <button ref={trigger} type="button" id={id} role="combobox" aria-label={label} aria-expanded={open} aria-haspopup="listbox" aria-controls={open ? listId : undefined} aria-activedescendant={open && !searchable && filtered[active] ? `${uid}-option-${active}` : undefined} disabled={disabled} className="select-trigger" onClick={() => open ? close() : show()}><span>{selected?.label || '请选择'}</span><ChevronDown size={15} /></button>
    {open && <div ref={popup} className="select-popover" style={position}>
      {searchable && <div className="select-search"><Search size={15} /><input ref={search} role="combobox" aria-expanded={open} aria-autocomplete="list" aria-label={`搜索${label || '选项'}`} aria-controls={listId} aria-activedescendant={filtered[active] ? `${uid}-option-${active}` : undefined} value={query} onChange={event => { const query = event.target.value; setQuery(query); setActive(options.filter(option => option.label.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())).findIndex(option => !option.disabled)) }} placeholder="输入关键词筛选…" /></div>}
      <div id={listId} role="listbox" aria-label={label || '可选项'} className="select-options">{filtered.map((option, index) => <button type="button" role="option" tabIndex={-1} id={`${uid}-option-${index}`} key={option.value} aria-selected={option.value === value} aria-disabled={option.disabled} className={`select-option ${index === active ? 'highlighted' : ''}`} onMouseMove={() => setActive(index)} onClick={() => choose(option)}><span>{option.label}</span>{option.value === value && <Check size={15} />}</button>)}{!filtered.length && <div className="select-empty">没有匹配的选项</div>}</div>
    </div>}
  </span>
}
