import WorkspaceTabs from './WorkspaceTabs'
import TiebaAnnual from './TiebaAnnual'
import './catalog-workspace.css'
import Select from './Select'
import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowRight, ArrowUpRight, BookOpen, ChevronLeft, ChevronRight, Clock3, Database, Filter, Flame, GitBranch, Hash, Layers3, MessageSquare, Search, Sparkles, TrendingUp } from 'lucide-react'
import AnnualPanel from './Annual'
import { useCatalogReads } from './useCatalogReads'
import type { DataMode, Meme, MemeDetail, Status } from './types'
import { exportJson, number, safeUrl, useApi } from './api'
import { Chart, COLORS, EmptyState, ErrorState, Loading, Modal, SectionTitle, TextLink, chartBase } from './ui'
import { EmbeddedWordReview, ReviewedRelations, reviewReady } from './SemanticReviewIntegration'
import { WORD_INTRODUCTIONS } from './word-introductions'
import { CorpusEvidencePanel, CorpusWordEvidence } from './CorpusEvidence'

interface Props { mode: DataMode; revision: number; status: Status | null; focusId: string | null; clearFocus: () => void; onAtlas: (id?: string) => void; onAnalyze: (text: string, context?: string) => void; onData: () => void }
export default function CatalogPage({ mode, revision, status, focusId, clearFocus, onAtlas, onAnalyze, onData }: Props) {
  const [section, setSection] = useState<'library' | 'annual' | 'evidence'>('library')
  const [platform, setPlatform] = useState<'wb' | 'tieba'>('wb')
  const [showNotes, setShowNotes] = useState(false)
  const [query, setQuery] = useState(''); const [debounced, setDebounced] = useState('')
  const searchInput = useRef<HTMLInputElement>(null)
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => { if (event.key === '/' && !(event.target instanceof HTMLElement && (['INPUT', 'TEXTAREA', 'SELECT'].includes(event.target.tagName) || event.target.isContentEditable)) && !document.querySelector('[role="dialog"]')) { event.preventDefault(); searchInput.current?.focus() } }
    window.addEventListener('keydown', shortcut); return () => window.removeEventListener('keydown', shortcut)
  }, [])
  const [category, setCategory] = useState(''); const [sort, setSort] = useState('heat')
  const [page, setPage] = useState(1); const [selected, setSelected] = useState<string | null>(null)
  useEffect(() => { const timeout = setTimeout(() => setDebounced(query), 220); return () => clearTimeout(timeout) }, [query])
  useEffect(() => setPage(1), [debounced, category, sort, mode])
  useEffect(() => { if (focusId) { setSelected(focusId); clearFocus() } }, [focusId, clearFocus])
  const [retries, setRetries] = useState(0)
  const { catalog, overview, waitingForAnnual, onAnnualUpdated, onAnnualSettled } = useCatalogReads(mode, revision + retries, debounced, category, sort)
  const data = catalog.data
  const pageItems = data?.items.slice((page - 1) * 12, page * 12) || []
  const hasStats = Boolean(overview.data && (overview.data.total_posts || overview.data.total_comments))
  const trendOption = useMemo(() => ({ ...chartBase, grid: { left: 8, right: 14, top: 18, bottom: 8, containLabel: true }, xAxis: { type: 'category', data: overview.data?.series.map(item => item.date.slice(5)) || [], boundaryGap: false, axisLine: { lineStyle: { color: '#d7dfe6' } }, axisTick: { show: false }, axisLabel: { color: '#566575', fontSize: 12 } }, yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#e6ebef', type: 'dashed' } }, axisLabel: { color: '#566575', fontSize: 12 } }, series: [{ name: '词形出现次数', type: 'line', smooth: .35, showSymbol: false, data: overview.data?.series.map(item => item.count) || [], lineStyle: { color: '#245b85', width: 3 }, itemStyle: { color: '#245b85' }, areaStyle: { color: '#245b8510' } }] }), [overview.data])
  const stats = [{ icon: BookOpen, label: '收录梗词条', value: status?.catalog_count, unit: '词条', hint: '原始词表 · 按释义分别收录', color: 'blue' }, { icon: MessageSquare, label: '词形出现次数', value: overview.data?.total_mentions, unit: '次', hint: '帖子与评论中的词形匹配', color: 'cyan' }, { icon: Layers3, label: '帖子总数', value: overview.data?.total_posts, unit: '篇', hint: mode === 'real' ? '当前各平台主帖、作品、回答与文章' : '演示帖子语料', color: 'amber' }, { icon: Hash, label: '评论与回复', value: overview.data?.total_comments, unit: '条', hint: '当前库中的评论与回复', color: 'pink' }]
  return <div className="catalog-workspace">
    {waitingForAnnual && <div role="status" className="notice">正在加载语料统计…</div>}
    <div className="stat-grid">{stats.map(({ icon: Icon, label, value, unit, hint, color }) => <div className={`stat-card ${color}`} key={label}><div className="stat-top"><span>{label}</span><span className="stat-icon"><Icon size={18} /></span></div><div className="stat-value">{number(value)}<small>{unit}</small></div><div className="stat-hint"><span className="tiny-dot" />{hint}</div></div>)}</div>
    <WorkspaceTabs id="catalog-section" label="梗词典功能" value={section} onChange={setSection} items={[{ value: 'library', label: '词条浏览', description: '查词义与相关资料' }, { value: 'annual', label: '年度对比', description: '微博与贴吧的时间变化' }, { value: 'evidence', label: '原句检索', description: '查上下文、共现与标注' }]} />
    <div role="tabpanel" id="catalog-section-panel-library" aria-labelledby="catalog-section-library" hidden={section !== 'library'}>
    <div className="catalog-layout"><section className="library-panel"><SectionTitle title="词条浏览" action={<button className="text-link" onClick={() => setShowNotes(value => !value)}>词表与统计说明</button>} />
      <div className="catalog-toolbar"><label className="search-field"><Search size={17} /><input ref={searchInput} value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索梗名称、别名或语义…" aria-label="搜索梗词条" /><kbd>/</kbd></label><label className="select-field"><Filter size={14} /><Select value={category} onChange={event => setCategory(event.target.value)} aria-label="梗类别"><option value="">全部类别</option>{data?.categories.map(item => <option value={item} key={item}>{item}</option>)}</Select></label><Select className="sort-select" value={sort} onChange={event => setSort(event.target.value)} aria-label="词条排序"><option value="heat">含词记录数排序</option><option value="frequency">词形次数排序</option><option value="name">名称排序</option></Select></div>
      <div className="catalog-meta"><span>共 <b>{number(data?.total)}</b> 个词条{query && <> · “{query}” 的搜索结果</>}</span></div>
      {data && (catalog.loading || catalog.error) && <div className="notice" role={catalog.error ? 'alert' : 'status'}>{catalog.error ? <>更新失败，保留上次成功统计：{catalog.error} <TextLink onClick={() => setRetries(value => value + 1)}>重新读取</TextLink></> : '正在更新统计，保留当前词条与图表。'}</div>}
      {catalog.loading && !data ? <div className="skeleton-grid" aria-label="词条加载中">{Array.from({ length: 6 }, (_, i) => <div className="skeleton-card" key={i}><i /><i /><i /></div>)}</div> : catalog.error && !data ? <ErrorState message={catalog.error} retry={() => setRetries(value => value + 1)} /> : !data?.items.length ? <EmptyState title="没有找到匹配的梗" message="试试其他名称、别名，或切换分类筛选。" action={<button className="button secondary" onClick={() => { setQuery(''); setCategory('') }}>清除筛选</button>} /> : <>
        <div className="meme-grid">{pageItems.map((meme, index) => <MemeCard key={meme.id} meme={meme} color={COLORS[index % COLORS.length]} onClick={() => setSelected(meme.id)} />)}</div>
        <div className="pagination"><span>显示 {(page - 1) * 12 + 1}–{Math.min(page * 12, data.items.length)} / {data.items.length}</span><div><button className="icon-button" disabled={page === 1} onClick={() => setPage(page - 1)} aria-label="上一页"><ChevronLeft size={17} /></button>{Array.from({ length: Math.ceil(data.items.length / 12) }, (_, i) => i + 1).filter(n => n === 1 || n === Math.ceil(data.items.length / 12) || Math.abs(n - page) <= 1).map((n, i, all) => <span key={n}>{i > 0 && n - all[i - 1] > 1 && <span className="page-ellipsis">…</span>}<button className={`page-number ${page === n ? 'active' : ''}`} onClick={() => setPage(n)} aria-label={`第 ${n} 页`} aria-current={page === n ? 'page' : undefined}>{n}</button></span>)}<button className="icon-button" disabled={page >= Math.ceil(data.items.length / 12)} onClick={() => setPage(page + 1)} aria-label="下一页"><ChevronRight size={17} /></button></div></div>
      </>}
      {showNotes && <div className="workspace-info"><h3>词表与统计说明</h3><p>原始词表包含150条定义、139个名称，同名词条按释义分别保留。出现次数按已采集正文中的词形位置去重计算，具体用义可在原句中核查。未采集的统计显示为“—”。</p><SourceNotes notes={data?.notes} /></div>}
    </section><aside className="insights-column">
      <div className="panel trend-panel"><SectionTitle title="词形出现趋势" action={<TrendingUp size={18} className="accent-text" />} /><div className="chart-caption"><span>词形出现次数</span></div>{overview.loading && !overview.data ? <Loading /> : overview.error && !overview.data ? <div className="compact-error">{overview.error}</div> : overview.data?.series.length ? <><Chart option={trendOption} height={168} label="当前数据集每日词形出现趋势" /><div className="chart-dates">{overview.data.coverage_start || '—'}<span>至</span>{overview.data.coverage_end || '—'}</div></> : <EmptyState title="等待第一批语料" message="真实采集后生成时间趋势，暂无曲线。" action={<TextLink onClick={onData}>导入或开始采集</TextLink>} />}</div>
      <div className="panel ranking-panel"><SectionTitle title="词形出现排行" action={<Flame size={18} className="amber-text" />} />{waitingForAnnual ? <Loading text="正在加载提及排行" /> : hasStats && overview.data?.top.some(item => item.count > 0) ? <div className="ranking-list">{overview.data.top.filter(item => item.count > 0).slice(0, 5).map((item, index) => <button key={item.id} onClick={() => setSelected(item.id)}><span className={`rank rank-${index}`}>{String(index + 1).padStart(2, '0')}</span><span>{item.name}<span className="rank-bar"><i style={{ width: `${item.count / Math.max(overview.data!.top[0].count, 1) * 100}%` }} /></span></span><strong>{number(item.count)}<small>次</small></strong></button>)}</div> : <div className="waiting-ranking"><span className="tiny-dot" />暂无可排名的提及数据<p>导入后的真实命中将出现在这里</p></div>}<div className="panel-footnote">统计口径：当前数据集词形匹配</div></div>
      <button className="atlas-promo" onClick={() => onAtlas()}><span className="promo-link"><GitBranch size={17} />查看关系图谱<ArrowUpRight size={17} /></span></button>
    </aside></div>
    </div>
    <div role="tabpanel" id="catalog-section-panel-annual" aria-labelledby="catalog-section-annual" hidden={section !== 'annual'}>
      <WorkspaceTabs id="annual-platform" label="年度对比平台" value={platform} onChange={setPlatform} compact items={[{ value: 'wb', label: '微博' }, { value: 'tieba', label: '贴吧' }]} />
      <div role="tabpanel" id="annual-platform-panel-wb" aria-labelledby="annual-platform-wb" hidden={platform !== 'wb'}>{mode === 'real' && <AnnualPanel active={section === 'annual' && platform === 'wb'} revision={revision} onMeme={setSelected} onUpdated={onAnnualUpdated} onSettled={onAnnualSettled} />}</div>
      <div role="tabpanel" id="annual-platform-panel-tieba" aria-labelledby="annual-platform-tieba" hidden={platform !== 'tieba'}>{section === 'annual' && platform === 'tieba' && <TiebaAnnual onMeme={setSelected} onAnalyze={onAnalyze} />}</div>
    </div>
    <div role="tabpanel" id="catalog-section-panel-evidence" aria-labelledby="catalog-section-evidence" hidden={section !== 'evidence'}>{section === 'evidence' && <CorpusEvidencePanel mode={mode} onAnalyze={onAnalyze} />}</div>
    {selected && <MemeDrawer id={selected} enabled={!waitingForAnnual} mode={mode} revision={revision} onClose={() => setSelected(null)} onAtlas={id => { setSelected(null); onAtlas(id) }} onAnalyze={(text, context) => { setSelected(null); onAnalyze(text, context) }} />}
  </div>
}
function catalogSourceUrl(value: string) { const href = safeUrl(value); if (!href) return undefined; const url = new URL(href); return !url.username && !url.password ? href : undefined }
function normalizeNotes(notes?: string[] | string) { return Array.isArray(notes) ? notes : notes ? [notes] : [] }
function SourceNotes({ notes }: { notes?: string[] | string }) {
  const entries = normalizeNotes(notes)
  return entries.length ? <div className="notice source-notes"><Database size={16} /><div><strong>词表整理说明</strong><ul>{entries.map((note, index) => <li key={index}>{note}</li>)}</ul></div></div> : null
}
function MemeCard({ meme, color, onClick }: { meme: Meme; color: string; onClick: () => void }) {
  return <button className="meme-card" onClick={onClick} style={{ '--card-color': color } as React.CSSProperties}><div className="meme-card-top"><span className="category-tag"><i />{meme.category || '未分类'}</span><ArrowUpRight size={16} /></div><h3>{meme.name}</h3><p>{WORD_INTRODUCTIONS[meme.id] || meme.current_meaning || meme.original_meaning || '词义待补充'}</p><div className="meme-card-bottom"><span><MessageSquare size={13} />词形出现 {number(meme.stats.mentions)} 次</span>{meme.stats.trend_pct != null && <span className={meme.stats.trend_pct >= 0 ? 'positive' : 'negative'}>{meme.stats.trend_pct >= 0 ? '+' : ''}{meme.stats.trend_pct.toFixed(1)}%</span>}</div></button>
}
export function MemeDrawer({ id, mode, revision, enabled = true, onClose, onAtlas, onAnalyze }: { id: string; mode: DataMode; revision: number; enabled?: boolean; onClose: () => void; onAtlas: (id: string) => void; onAnalyze: (text: string, context?: string) => void }) {
  const [tab, setTab] = useState<'review' | 'examples' | 'original' | 'stats'>('review')
  const [retry, setRetry] = useState(0)
  const detail = useApi<MemeDetail>(enabled ? `/memes/${encodeURIComponent(id)}?data_mode=${mode}` : null, revision + retry)
  const data = enabled && detail.data?.meme?.id === id ? detail.data : null
  const meme = data?.meme
  return <Modal title={meme?.name || '词条详情'} subtitle="词义、用法与原句" onClose={onClose} drawer>
    <div className="modal-body detail-body">{!enabled ? <><Loading /><p className="tiny muted">正在加载词条资料…</p></> : detail.loading ? <Loading /> : detail.error ? <ErrorState message={detail.error} retry={() => setRetry(value => value + 1)} /> : !meme ? <EmptyState title="未找到此词条" message="请关闭详情后重新选择词条。" /> : <>
      <div className="detail-badges"><span className="category-tag"><i />{meme.category}</span></div>
      <WorkspaceTabs id="word-detail" label="词条详情内容" value={tab} onChange={setTab} compact items={[{ value: 'review', label: '词义与用法' }, { value: 'examples', label: '原句与上下文' }, { value: 'original', label: '词表资料' }, { value: 'stats', label: '语料统计' }]} />
      <div role="tabpanel" id="word-detail-panel-review" aria-labelledby="word-detail-review" hidden={tab !== 'review'}>
      <EmbeddedWordReview id={id} mode={mode} review={data?.review} meta={data?.review_meta} />
      <ReviewedRelations id={id} mode={mode} links={data?.relations} meta={data?.review_meta} />
      </div>
      <div role="tabpanel" id="word-detail-panel-examples" aria-labelledby="word-detail-examples" hidden={tab !== 'examples'}>{tab === 'examples' && <CorpusWordEvidence id={id} mode={mode} onAnalyze={onAnalyze} />}</div>
      <section role="tabpanel" id="word-detail-panel-original" aria-labelledby="word-detail-original" hidden={tab !== 'original'} className="semantic-original"><div className="semantic-original-content">
        <p>以下为原始工作表中保存的词条资料。</p>
        {meme.period && <p><Clock3 size={12} />原表年代：{meme.period}</p>}
        {meme.aliases.length > 0 && <div className="alias-row">原表别名 {meme.aliases.map(alias => <span className="neutral-tag" key={alias}>{alias}</span>)}</div>}
        <h3><BookOpen size={17} />原表原始含义</h3><p>{meme.original_meaning || '源词表未提供原始含义。'}</p>
        <h3><Sparkles size={17} />原表当前网络含义</h3><p>{meme.current_meaning || '源词表未提供当前含义。'}</p>
        <h3>原表表达机制</h3><p>{meme.mechanism || '未标注'}</p>
        <h3>原表使用边界</h3><p>{meme.risk_note || '未提供。'}</p>
        <div className="provenance"><Database size={16} /><div><strong>原表来源</strong><p>{meme.provenance.file} · {meme.provenance.sheet} · 第 {meme.provenance.row} 行</p><small>{meme.source_status}</small></div></div>
        {reviewReady(mode, data?.review_meta) && data?.review?.id === id && Boolean(data.review.proposed_corrections?.length) && <details className="word-corrections"><summary tabIndex={0}>词表整理建议</summary><p>以下为自动整理的修订建议，原表未改动。</p>{data.review.proposed_corrections?.map((item, index) => <article key={`${item.field}-${index}`}><h3>{item.field}</h3><p>{item.proposal}</p>{item.reason && <p className="muted">{item.reason}</p>}</article>)}</details>}
        <SourceNotes notes={[...normalizeNotes(meme.notes), ...normalizeNotes(data?.notes)]} />
      </div></section>
      <section role="tabpanel" id="word-detail-panel-stats" aria-labelledby="word-detail-stats" hidden={tab !== 'stats'} className="semantic-original"><div className="semantic-original-content">
        <p>当前语料中的词形匹配与互动统计。</p>
        <div className="detail-stat-row"><div><strong>{number(meme.stats.mentions)}</strong><span>词形出现次数</span></div><div><strong>{number(meme.stats.heat_score)}</strong><span>含词记录相对指数</span></div><div><strong>{number(meme.stats.interactions)}</strong><span>当前库互动</span></div></div>
        <div className="detail-section"><SectionTitle title="当前库字面命中样例" action={<span className="tiny muted">{data?.examples.length || 0} 条样例</span>} />{data?.examples.length ? data.examples.slice(0, 12).map((example, index) => <div className="example-card" key={index}><div><span className="neutral-tag">{example.platform}</span><time>{example.published_at?.slice(0, 10)}</time></div><p>{example.text}</p>{example.context && <small>{example.context}</small>}<div className="example-actions"><TextLink onClick={() => onAnalyze(example.text, example.context || '')}>分析此句</TextLink>{catalogSourceUrl(example.url) && <a href={catalogSourceUrl(example.url)} target="_blank" rel="noopener noreferrer">查看来源<ArrowUpRight size={13} /></a>}</div></div>) : <div className="small-empty">暂无语料样例。</div>}</div>
      </div></section>
      <div className="detail-actions"><button className="button primary" onClick={() => onAtlas(id)}><GitBranch size={16} />探索词条关系<ArrowRight size={15} /></button><button className="button secondary" onClick={() => onAnalyze(meme.name)}>分析词条用义</button><button className="icon-button" aria-label="导出词条 JSON" onClick={() => exportJson(`memescope-${id}.json`, data)}><ArrowDownToLine size={18} /></button></div>
    </>}</div>
  </Modal>
}
