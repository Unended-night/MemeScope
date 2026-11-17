import { useRef } from 'react'

export default function WorkspaceTabs<T extends string>({ label, value, items, onChange, id, compact = false }: {
  label: string; value: T; items: { value: T; label: string; description?: string }[]; onChange: (value: T) => void; id: string; compact?: boolean
}) {
  const root = useRef<HTMLDivElement>(null)
  return <div ref={root} className={`workspace-tabs ${compact ? 'compact' : ''}`} role="tablist" aria-label={label} onKeyDown={event => {
    const index = items.findIndex(item => item.value === value)
    const next = event.key === 'ArrowRight' ? (index + 1) % items.length : event.key === 'ArrowLeft' ? (index + items.length - 1) % items.length : event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1 : -1
    if (next < 0) return
    event.preventDefault(); onChange(items[next].value); root.current?.querySelectorAll<HTMLButtonElement>('[role=tab]')[next]?.focus()
  }}>{items.map(item => <button key={item.value} type="button" role="tab" id={`${id}-${item.value}`} aria-controls={`${id}-panel-${item.value}`} aria-selected={value === item.value} tabIndex={value === item.value ? 0 : -1} onClick={() => onChange(item.value)}><span>{item.label}</span>{item.description && <small>{item.description}</small>}</button>)}</div>
}
