import { Suspense, lazy, useEffect, useState } from 'react'
import { BookOpen, GitBranch, Menu, Orbit, SearchCheck, Settings2, X } from 'lucide-react'
import { useApi } from './api'
import type { Page, Config } from './types'
import AnnotationPage from './AnnotationPage'
import CatalogPage from './Catalog'
import AnalysisPage from './Analysis'
import { SettingsDialog } from './Dialogs'
import { Loading } from './ui'

const AtlasPage = lazy(() => import('./CommunityAtlas'))

const pages: { id: Page; label: string; sub: string; icon: typeof BookOpen }[] = [
  { id: 'catalog', label: '查询', sub: 'Library', icon: BookOpen },
  { id: 'atlas', label: '图谱与研究', sub: 'Research', icon: Orbit },
  { id: 'analysis', label: '语境分析', sub: 'Meaning Analysis', icon: SearchCheck },
]
const validPage = (value: string) => value === 'annotations' || pages.some(page => page.id === value) ? value as Page : 'catalog'
export default function App() {
  const [page, setPage] = useState<Page>(() => validPage(window.location.hash.replace('#', '')))
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [revision, setRevision] = useState(0)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [focusMeme, setFocusMeme] = useState<string | null>(null)
  const [catalogTarget, setCatalogTarget] = useState<{ id: string; examples: boolean } | null>(null)
  const [analysisInput, setAnalysisInput] = useState({ text: '', context: '' })
  const config = useApi<Config>(page === 'analysis' ? '/config' : null, revision)
  useEffect(() => { const fn = () => setPage(validPage(window.location.hash.replace('#', ''))); window.addEventListener('hashchange', fn); return () => window.removeEventListener('hashchange', fn) }, [])
  const navigate = (next: Page) => { setPage(next); window.location.hash = next; setMobileOpen(false); window.scrollTo({ top: 0, behavior: 'smooth' }) }
  const openMeme = (id: string, examples = false) => { setCatalogTarget({ id, examples }); navigate('catalog') }
  const viewAtlas = (id?: string) => { setFocusMeme(id || null); navigate('atlas') }
  const analyze = (text: string, context = '') => { setAnalysisInput({ text, context }); navigate('analysis') }
  const refreshed = () => setRevision(value => value + 1)
  const section = page === 'annotations' ? 'catalog' : page
  const selectedPage = pages.find(item => item.id === section)!
  return <div className="app-shell">
    <a className="skip-link" href="#main-content" onClick={event => { event.preventDefault(); document.getElementById('main-content')?.focus() }}>跳至主内容</a>
    {mobileOpen && <button className="sidebar-overlay" aria-label="关闭导航" onClick={() => setMobileOpen(false)} />}
    <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
      <a className="brand" href="#catalog" onClick={() => navigate('catalog')} aria-label="MemeScope 首页"><span className="brand-symbol"><GitBranch size={23} /></span><span>Meme<span className="brand-light">Scope</span><small>梗语义观测站</small></span></a>
      <button className="icon-button mobile-close" aria-label="关闭菜单" onClick={() => setMobileOpen(false)}><X size={19} /></button>
      <div className="nav-caption">工作台</div>
      <nav aria-label="主导航">{pages.map(({ id, label, sub, icon: Icon }) => <button key={id} className={`nav-item ${section === id ? 'active' : ''}`} onClick={() => navigate(id)} aria-label={`${label} ${sub}`} aria-current={section === id ? 'page' : undefined}><Icon size={17} /><span>{label}</span></button>)}</nav>
      <div className="sidebar-bottom"><button onClick={() => setSettingsOpen(true)}><Settings2 size={18} />模型设置</button></div>
    </aside>
    <main className="main-shell" id="main-content" tabIndex={-1}>
      <header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" aria-label="打开导航菜单" onClick={() => setMobileOpen(true)}><Menu size={21} /></button><span>MemeScope</span><span className="breadcrumb-slash">/</span><strong>{selectedPage.label}</strong></div><div className="topbar-actions">{config.error && <span className="api-status" role="status"><span className="tiny-dot offline" />服务连接失败</span>}</div></header>
      <div className="page-content"><div className="page-top"><div className="page-top-left"><h1>{section === 'catalog' ? (page === 'catalog' ? '梗词典' : '标注结果') : selectedPage.label}</h1><p>{page === 'annotations' ? '查看已有语义与恶意倾向标记的分布。' : page === 'catalog' ? '查找词义、原句和语料中的时间变化。' : page === 'atlas' ? '查看网络梗的出处、形成方式和同帖共现。' : '结合原句和上下文，查看词语在句中的用法。'}</p></div></div>
      {section === 'catalog' && <div className="query-switch" role="group" aria-label="查询内容">
        <button aria-pressed={page === 'catalog'} onClick={() => navigate('catalog')}>梗词典</button>
        <button aria-pressed={page === 'annotations'} onClick={() => navigate('annotations')}>标注结果</button>
      </div>}
      {page === 'catalog' && <CatalogPage mode="real" revision={revision} focusId={catalogTarget?.id ?? null} focusExamples={catalogTarget?.examples} clearFocus={() => setCatalogTarget(null)} onAtlas={viewAtlas} onAnalyze={analyze} />}
      {page === 'atlas' && <Suspense fallback={<Loading text="正在加载关系图谱" />}><AtlasPage focusId={focusMeme} onMeme={openMeme} /></Suspense>}
      {page === 'annotations' && <AnnotationPage revision={revision} />}
      {page === 'analysis' && <AnalysisPage initialText={analysisInput.text} initialContext={analysisInput.context} onMeme={openMeme} onSettings={() => setSettingsOpen(true)} llmConfigured={Boolean(config.data?.configured)} />}
      <footer className="page-footer"><span>MEMESCOPE</span></footer>
      </div>
    </main>
    {settingsOpen && <SettingsDialog onClose={() => setSettingsOpen(false)} onSaved={refreshed} />}
  </div>
}
