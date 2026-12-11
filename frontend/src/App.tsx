import { Suspense, lazy, useEffect, useState } from 'react'
import { BookOpen, CircleHelp, Database, GitBranch, Menu, Orbit, SearchCheck, Settings2, X } from 'lucide-react'
import { useApi } from './api'
import type { Page, Status } from './types'
import AnnotationPage from './AnnotationPage'
import CatalogPage from './Catalog'
import AnalysisPage from './Analysis'
import { DataDialog, SettingsDialog } from './Dialogs'
import { Loading } from './ui'

const AtlasPage = lazy(() => import('./Atlas'))

const pages: { id: Page; label: string; sub: string; icon: typeof BookOpen }[] = [
  { id: 'catalog', label: '梗词典', sub: 'Meme Library', icon: BookOpen },
  { id: 'atlas', label: '关系图谱', sub: 'Semantic Atlas', icon: Orbit },
  { id: 'annotations', label: '标注结果', sub: 'Annotations', icon: Database },
  { id: 'analysis', label: '语境分析', sub: 'Meaning Analysis', icon: SearchCheck },
]
const validPage = (value: string) => pages.some(page => page.id === value) ? value as Page : 'catalog'
export default function App() {
  const [page, setPage] = useState<Page>(() => validPage(window.location.hash.replace('#', '')))
  const [dialog, setDialog] = useState<'settings' | 'data' | null>(null)
  const [revision, setRevision] = useState(0)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [focusMeme, setFocusMeme] = useState<string | null>(null)
  const [analysisInput, setAnalysisInput] = useState({ text: '', context: '' })
  const status = useApi<Status>('/status', revision)
  useEffect(() => { const fn = () => setPage(validPage(window.location.hash.replace('#', ''))); window.addEventListener('hashchange', fn); return () => window.removeEventListener('hashchange', fn) }, [])
  const navigate = (next: Page) => { setPage(next); window.location.hash = next; setMobileOpen(false); window.scrollTo({ top: 0, behavior: 'smooth' }) }
  const openMeme = (id: string) => { setFocusMeme(id); navigate('catalog') }
  const viewAtlas = (id?: string) => { setFocusMeme(id || null); navigate('atlas') }
  const analyze = (text: string, context = '') => { setAnalysisInput({ text, context }); navigate('analysis') }
  const refreshed = () => setRevision(value => value + 1)
  const selectedPage = pages.find(item => item.id === page)!
  return <div className="app-shell">
    <a className="skip-link" href="#main-content" onClick={event => { event.preventDefault(); document.getElementById('main-content')?.focus() }}>跳至主内容</a>
    {mobileOpen && <button className="sidebar-overlay" aria-label="关闭导航" onClick={() => setMobileOpen(false)} />}
    <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
      <a className="brand" href="#catalog" onClick={() => navigate('catalog')} aria-label="MemeScope 首页"><span className="brand-symbol"><GitBranch size={23} /></span><span>Meme<span className="brand-light">Scope</span><small>梗语义观测站</small></span></a>
      <button className="icon-button mobile-close" aria-label="关闭菜单" onClick={() => setMobileOpen(false)}><X size={19} /></button>
      <div className="nav-caption">工作台</div>
      <nav aria-label="主导航">{pages.map(({ id, label, sub, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? 'active' : ''}`} onClick={() => navigate(id)} aria-label={`${label} ${sub}`} aria-current={page === id ? 'page' : undefined}><Icon size={17} /><span>{label}</span></button>)}</nav>
      <div className="sidebar-bottom"><button onClick={() => setDialog('data')}><Database size={18} />数据与采集</button><button onClick={() => setDialog('settings')}><Settings2 size={18} />模型设置</button></div>
    </aside>
    <main className="main-shell" id="main-content" tabIndex={-1}>
      <header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" aria-label="打开导航菜单" onClick={() => setMobileOpen(true)}><Menu size={21} /></button><span>MemeScope</span><span className="breadcrumb-slash">/</span><strong>{selectedPage.label}</strong></div><div className="topbar-actions">{status.error && <span className="api-status" role="status"><span className="tiny-dot offline" />服务连接失败</span>}</div></header>
      <div className="page-content"><div className="page-top"><div className="page-top-left"><h1>{page === 'annotations' ? '标注结果' : page === 'catalog' ? '梗词典' : page === 'atlas' ? '关系图谱' : '语境分析'}</h1><p>{page === 'annotations' ? '查看已有语义与恶意倾向标记的分布。' : page === 'catalog' ? '查找词义、原句和语料中的时间变化。' : page === 'atlas' ? '查看词条之间的联系和来源资料。' : '结合原句和上下文，查看词语在句中的用法。'}</p></div></div>
      {page === 'catalog' && <CatalogPage mode="real" revision={revision} status={status.data} focusId={focusMeme} clearFocus={() => setFocusMeme(null)} onAtlas={viewAtlas} onAnalyze={analyze} onData={() => setDialog('data')} />}
      {page === 'atlas' && <Suspense fallback={<Loading text="正在加载语义图谱" />}><AtlasPage mode="real" revision={revision} focusId={focusMeme} onMeme={openMeme} onAnalyze={analyze} onData={() => setDialog('data')} /></Suspense>}
      {page === 'annotations' && <AnnotationPage revision={revision} />}
      {page === 'analysis' && <AnalysisPage initialText={analysisInput.text} initialContext={analysisInput.context} onMeme={openMeme} onSettings={() => setDialog('settings')} llmConfigured={Boolean(status.data?.llm_configured)} />}
      <footer className="page-footer"><span>MEMESCOPE</span><span><button className="footer-help" onClick={() => setDialog('data')}><CircleHelp size={13} />数据说明</button></span></footer>
      </div>
    </main>
    {dialog === 'settings' && <SettingsDialog onClose={() => setDialog(null)} onSaved={refreshed} />}
    {dialog === 'data' && <DataDialog onClose={() => setDialog(null)} onChanged={refreshed} />}
  </div>
}
