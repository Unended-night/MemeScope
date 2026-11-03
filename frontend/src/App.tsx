import { Suspense, lazy, useEffect, useState } from 'react'
import { Activity, ArrowDownToLine, ArrowUpRight, BookOpen, ChevronDown, CircleHelp, Database, FlaskConical, GitBranch, Menu, Orbit, SearchCheck, Settings2, X } from 'lucide-react'
import { useApi } from './api'
import type { DataMode, Page, Status } from './types'
import CatalogPage from './Catalog'
import AnalysisPage from './Analysis'
import { DataDialog, SettingsDialog } from './Dialogs'
import { Loading, ModeBadge } from './ui'

const AtlasPage = lazy(() => import('./Atlas'))

const pages: { id: Page; label: string; sub: string; icon: typeof BookOpen }[] = [
  { id: 'catalog', label: '梗词典', sub: 'Meme Library', icon: BookOpen },
  { id: 'atlas', label: '关系图谱', sub: 'Semantic Atlas', icon: Orbit },
  { id: 'analysis', label: '语义识别', sub: 'Meaning Analysis', icon: SearchCheck },
]
const validPage = (value: string) => pages.some(page => page.id === value) ? value as Page : 'catalog'
export default function App() {
  const [page, setPage] = useState<Page>(() => validPage(window.location.hash.replace('#', '')))
  const [mode, setMode] = useState<DataMode>('real')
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
      <div className="workspace-label">本地语义研究 · 研究原型</div>
      <div className="nav-caption">工作台</div>
      <nav aria-label="主导航">{pages.map(({ id, label, sub, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? 'active' : ''}`} onClick={() => navigate(id)} aria-label={`${label} ${sub}`} aria-current={page === id ? 'page' : undefined}><Icon size={17} /><span>{label}</span></button>)}</nav>
      <div className="sidebar-note"><strong>词义 · 语境 · 证据</strong>保留原始资料，逐条核对用法。</div>
      <div className="sidebar-bottom"><button onClick={() => setDialog('data')}><Database size={18} />数据与采集<ArrowDownToLine size={14} /></button><button onClick={() => setDialog('settings')}><Settings2 size={18} />模型设置<ChevronDown size={14} /></button><div className="workspace-person"><div>本地研究工作区<small>LOCAL WORKSPACE</small></div><span className={`connection-dot ${status.error ? 'offline' : ''}`} title={status.error ? 'API 未连接' : 'API 连接状态'} /></div></div>
    </aside>
    <main className="main-shell" id="main-content" tabIndex={-1}>
      <header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" aria-label="打开导航菜单" onClick={() => setMobileOpen(true)}><Menu size={21} /></button><span>MemeScope</span><span className="breadcrumb-slash">/</span><strong>{selectedPage.label}</strong></div><div className="topbar-actions"><span className="api-status"><span className={`tiny-dot ${status.error ? 'offline' : ''}`} />{status.loading ? '连接中' : status.error ? 'API 未连接' : '本地 API 已连接'}</span><button className="icon-button" title="模型与 API 设置" aria-label="模型与 API 设置" onClick={() => setDialog('settings')}><Settings2 size={18} /></button></div></header>
      <div className="page-content"><div className="page-top"><div className="page-top-left"><h1>{page === 'catalog' ? '梗词典' : page === 'atlas' ? '语义关系图谱' : '语境识别'}</h1><p>{page === 'catalog' ? '查询词义与原始资料，按已采集样本查看提及和年度变化。' : page === 'atlas' ? '从已接受的关系出发，对照逐义研读、原文证据与未决边界。' : '区分普通表达、无害用梗与有害使用，让判断回到上下文。'}</p></div><div className="page-top-tools"><div className="mode-switch" role="group" aria-label="统计数据模式"><button className={mode === 'real' ? 'active' : ''} onClick={() => setMode('real')} aria-pressed={mode === 'real'}><Activity size={14} />真实数据</button><button className={mode === 'demo' ? 'active demo' : ''} onClick={() => setMode('demo')} aria-pressed={mode === 'demo'}><FlaskConical size={14} />演示数据</button></div><button className="button secondary small-button" onClick={() => setDialog('data')}><Database size={15} />管理语料<ArrowUpRight size={14} /></button></div></div>
      {mode === 'demo' && <div className="notice demo-notice"><FlaskConical size={17} /><span>当前为后端演示语料，仅用于展示统计流程，不代表真实平台传播或热度。切回真实数据可查看已采集语料。</span></div>}
      {page === 'catalog' && <CatalogPage mode={mode} revision={revision} status={status.data} focusId={focusMeme} clearFocus={() => setFocusMeme(null)} onAtlas={viewAtlas} onAnalyze={analyze} onData={() => setDialog('data')} />}
      {page === 'atlas' && <Suspense fallback={<Loading text="正在加载语义图谱" />}><AtlasPage mode={mode} revision={revision} focusId={focusMeme} onMeme={openMeme} onAnalyze={analyze} onData={() => setDialog('data')} /></Suspense>}
      {page === 'analysis' && <AnalysisPage initialText={analysisInput.text} initialContext={analysisInput.context} onMeme={openMeme} onSettings={() => setDialog('settings')} llmConfigured={Boolean(status.data?.llm_configured)} />}
      <footer className="page-footer"><span>MEMESCOPE <i /> 观察表达，而非推断意图</span><span><ModeBadge mode={mode} /><button className="footer-help" onClick={() => setDialog('data')}><CircleHelp size={13} />数据说明</button></span></footer>
      </div>
    </main>
    {dialog === 'settings' && <SettingsDialog onClose={() => setDialog(null)} onSaved={refreshed} />}
    {dialog === 'data' && <DataDialog onClose={() => setDialog(null)} onChanged={refreshed} />}
  </div>
}
