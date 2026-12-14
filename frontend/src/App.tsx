import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { BookOpen, GitBranch, Menu, Orbit, SearchCheck, Settings2, X } from 'lucide-react'
import { useApi } from './api'
import type { Config } from './types'
import { home, parseRoute, routeHash, type Route } from './navigation'
import CatalogPage, { MemeDrawer } from './Catalog'
import AnalysisPage from './Analysis'
import { SettingsDialog } from './Dialogs'
import { Loading } from './ui'

const AtlasPage = lazy(() => import('./CommunityAtlas'))
const pages = [
  { id: 'catalog', label: '数据分析', icon: BookOpen },
  { id: 'atlas', label: '图谱与研究', icon: Orbit },
  { id: 'analysis', label: '语境分析', icon: SearchCheck },
] as const
const titles = { library: '词条浏览', annual: '年度对比', evidence: '原句检索', annotations: '数据标注' }
const emptyInput = { text: '', context: '' }

export default function App() {
  const [route, setRoute] = useState(() => parseRoute(location.hash))
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [revision, setRevision] = useState(0)
  const [mobileOpen, setMobileOpen] = useState(false)
  const menu = useRef<HTMLButtonElement>(null)
  const sidebar = useRef<HTMLElement>(null)
  const main = useRef<HTMLElement>(null)
  const [input, setInput] = useState(emptyInput)
  // Only an opaque pointer goes into browser history, never imported text.
  const inputSequence = useRef(Date.now())
  const inputs = useRef(new Map<number, typeof emptyInput>())
  const config = useApi<Config>(route.page === 'analysis' ? '/config' : null, revision)
  const title = pages.find(item => item.id === route.page)!.label
  useEffect(() => {
    document.title = `${route.page === 'catalog' ? titles[route.section] : title} · MemeScope`
  }, [route.section, route.page, title])
  useEffect(() => {
    const restore = () => {
      const next = parseRoute(location.hash)
      setRoute(next); setMobileOpen(false); setSettingsOpen(false)
      setInput(inputs.current.get(history.state?.inputId) ?? emptyInput)
    }
    window.addEventListener('popstate', restore); window.addEventListener('hashchange', restore)
    return () => { window.removeEventListener('popstate', restore); window.removeEventListener('hashchange', restore) }
  }, [])
  useEffect(() => {
    if (!mobileOpen) return
    const media = matchMedia('(max-width:760px)')
    const close = () => setMobileOpen(false)
    const keyboard = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { close(); requestAnimationFrame(() => menu.current?.focus()); return }
      if (event.key !== 'Tab') return
      const links = sidebar.current!.querySelectorAll<HTMLElement>('a,button')
      const first = links[0], last = links[links.length - 1]
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
    }
    const old = document.body.style.overflow
    document.body.style.overflow = 'hidden'; main.current!.inert = true
    sidebar.current?.querySelector<HTMLElement>('[aria-current]')?.focus()
    media.addEventListener('change', close); document.addEventListener('keydown', keyboard)
    return () => {
      document.body.style.overflow = old
      if (main.current) main.current.inert = false
      media.removeEventListener('change', close); document.removeEventListener('keydown', keyboard)
    }
  }, [mobileOpen])

  function navigate(next: Route, sentence = emptyInput) {
    const hash = routeHash(next)
    setMobileOpen(false)
    if (sentence !== emptyInput || hash !== location.hash) {
      const inputId = sentence === emptyInput ? undefined : ++inputSequence.current
      if (inputId) {
        const recent = inputs.current
        if (recent.size >= 10) recent.delete(recent.keys().next().value!)
        recent.set(inputId, sentence)
      }
      history.pushState({ inputId }, '', hash)
      setRoute(next); setInput(sentence)
    }
    window.scrollTo(0, 0)
    if (route.page !== next.page || mobileOpen || route.word) requestAnimationFrame(() => main.current?.focus({ preventScroll: true }))
  }
  function selectWord(word: string | null) {
    if (!word && history.state?.drawer) { history.back(); return }
    const next = { ...route, word }
    const state = { ...history.state, drawer: route.word ? Boolean(history.state?.drawer) : true }
    if (route.word) history.replaceState(state, '', routeHash(next))
    else history.pushState(state, '', routeHash(next))
    setRoute(next)
  }
  const viewAtlas = (id?: string) => navigate({ ...home, page: 'atlas', node: id ?? null })
  const analyze = (text: string, context = '') => navigate({ ...home, page: 'analysis' }, { text, context })
  function openSettings() {
    if (!mobileOpen) { setSettingsOpen(true); return }
    setMobileOpen(false)
    requestAnimationFrame(() => { menu.current?.focus(); setSettingsOpen(true) })
  }
  const closeMenu = () => { setMobileOpen(false); requestAnimationFrame(() => menu.current?.focus()) }
  return <div className="app-shell">
    <a className="skip-link" href="#main-content" onClick={event => { event.preventDefault(); main.current?.focus() }}>跳至主内容</a>
    {mobileOpen && <button className="sidebar-overlay" tabIndex={-1} aria-label="关闭导航" onClick={closeMenu} />}
    <aside ref={sidebar} id="sidebar" className={`sidebar ${mobileOpen ? 'open' : ''}`}>
      <a className="brand" href="#catalog" onClick={event => { event.preventDefault(); navigate(home) }} aria-label="MemeScope 首页"><span className="brand-symbol"><GitBranch size={23} /></span><span>Meme<span className="brand-light">Scope</span><small>梗语义观测站</small></span></a>
      <button className="icon-button mobile-close" aria-label="关闭菜单" onClick={closeMenu}><X size={19} /></button>
      <div className="nav-caption">工作台</div>
      <nav aria-label="主导航">{pages.map(({ id, label, icon: Icon }) => <button key={id} className={`nav-item ${route.page === id ? 'active' : ''}`} onClick={() => navigate({ ...home, page: id })} aria-current={route.page === id ? 'page' : undefined}><Icon size={18} /><span>{label}</span></button>)}</nav>
      <div className="sidebar-bottom"><button onClick={openSettings}><Settings2 size={18} />模型设置</button></div>
    </aside>
    <main className="main-shell" ref={main} id="main-content" tabIndex={-1}>
      <div className={`page-content page-${route.page}`}>
        <header className="workspace-header">
          <button ref={menu} className="icon-button mobile-menu" aria-label="打开导航菜单" aria-controls="sidebar" aria-expanded={mobileOpen} onClick={() => setMobileOpen(true)}><Menu size={21} /></button>
          <h1>{title}</h1>
          {config.error && <span className="api-status" role="status">模型配置读取失败 <button className="text-link" onClick={() => setRevision(n => n + 1)}>重试</button></span>}
        </header>
        {route.page === 'catalog' && <CatalogPage mode="real" revision={revision} route={route} onNavigate={navigate} onWord={selectWord} onAtlas={viewAtlas} onAnalyze={analyze} />}
        {route.page === 'atlas' && <Suspense fallback={<Loading text="正在加载关系图谱" />}><AtlasPage focusId={route.node} onMeme={selectWord} /></Suspense>}
        {route.page === 'analysis' && <AnalysisPage initialText={input.text} initialContext={input.context} onMeme={selectWord} onSettings={() => setSettingsOpen(true)} llmConfigured={config.loading || config.error ? undefined : config.data?.configured} />}
      </div>
    </main>
    {route.page !== 'catalog' && route.word && <MemeDrawer id={route.word} mode="real" revision={revision} onClose={() => selectWord(null)} onAtlas={viewAtlas} onAnalyze={analyze} />}
    {settingsOpen && <SettingsDialog onClose={() => setSettingsOpen(false)} onSaved={() => setRevision(n => n + 1)} />}
  </div>
}
