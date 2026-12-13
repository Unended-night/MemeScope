import Select from './Select'
import { useEffect, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowRight, ArrowUpRight, Bot, CheckCheck, CornerDownLeft, FileText, History, LoaderCircle, MessageSquareText, RotateCcw, ScanText, ShieldCheck, TriangleAlert } from 'lucide-react'
import { exportJson, post } from './api'
import type { Analysis, Label, Match } from './types'
import { LABELS, LabelBadge, SectionTitle, TextLink } from './ui'
import AnalysisComparison, { type Comparison } from './AnalysisComparison'
import './comparison.css'
interface Props { initialText: string; initialContext?: string; onMeme: (id: string) => void; onSettings: () => void; llmConfigured: boolean }
const samples = [
  { title: '本义场景', text: '我出生于2001年，出生地在安徽。' },
  { title: '自嘲场景', text: '我今天又当牛马了，下班只想休息。' },
  { title: '贬损场景', text: '你就是个伞兵，没脑子还乱喷。' },
  { title: '语境对照', text: '对面是人机吗？', context: '这是游戏训练局，对手由电脑控制。' },
  { title: '引用场景', text: '不要用“神金”来骂别人。' },
]
export default function AnalysisPage({ initialText, initialContext = '', onMeme, onSettings, llmConfigured }: Props) {
  const [text, setText] = useState(initialText)
  const [context, setContext] = useState(initialContext)
  const [engine, setEngine] = useState<'auto' | 'llm' | 'rules'>('auto')
  const [useReviewedExamples, setUseReviewedExamples] = useState(false)
  const [comparison, setComparison] = useState<Comparison | null>(null)
  const [comparisonBusy, setComparisonBusy] = useState(false)
  const [comparisonError, setComparisonError] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<Analysis | null>(null)
  const [submitted, setSubmitted] = useState('')
  const [submittedContext, setSubmittedContext] = useState('')
  const [history, setHistory] = useState<{ text: string; context: string; result: Analysis; time: string }[]>([])
  const [showContext, setShowContext] = useState(Boolean(initialContext))
  const textarea = useRef<HTMLTextAreaElement>(null)
  const active = useRef(true)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  useEffect(() => { setText(initialText); setContext(initialContext); setShowContext(Boolean(initialContext)); setResult(null); setError(''); setComparison(null); setComparisonError('') }, [initialText, initialContext])
  const resetOutput = () => { setResult(null); setComparison(null); setComparisonError(''); setError('') }
  const compare = async () => {
    if (busy || comparisonBusy || !llmConfigured || !text.trim() || !context.trim() || text.length > 3000 || context.length > 3000) return
    resetOutput(); setComparisonBusy(true)
    const input = text.trim(), background = context.trim()
    try {
      const response = await post<Comparison>('/analyze/compare', { text: input, context: background })
      if (active.current) setComparison(response)
    } catch (cause) { if (active.current) setComparisonError(cause instanceof Error ? cause.message : '对比未成功') }
    finally { if (active.current) setComparisonBusy(false) }
  }
  const analyze = async () => {
    if (busy || comparisonBusy || !text.trim()) return
    if (text.length > 3000 || context.length > 3000) { setError('正文或上下文超过3000字符，请编辑后再提交。'); return }
    resetOutput(); setBusy(true)
    const input = text.trim()
    try {
      const response = await post<Analysis>('/analyze', { text: input, context: context.trim() || undefined, mode: engine, ...(useReviewedExamples && llmConfigured && engine !== 'rules' ? { use_reviewed_examples: true } : {}) })
      if (!active.current) return
      setSubmitted(input); setSubmittedContext(context.trim()); setResult(response)
      setHistory(previous => [{ text: input, context: context.trim(), result: response, time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }, ...previous].slice(0, 5))
    } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '分析失败，请重试。') } finally { if (active.current) setBusy(false) }
  }
  return <>
    <div className="analysis-layout"><section className="analysis-workbench panel"><SectionTitle title="输入原句" action={<button className="analysis-api-action" onClick={onSettings}>{llmConfigured ? 'API 已配置 · 设置' : '配置模型 API'}</button>} />
      <div className="text-input-header"><label htmlFor="analysis-text"><MessageSquareText size={15} />待分析文本</label><span>{text.length} / 3000</span></div>
      <div className={`analysis-input-wrap ${busy ? 'analyzing' : ''}`}><textarea id="analysis-text" ref={textarea} maxLength={3000} disabled={busy || comparisonBusy} value={text} onChange={event => { setText(event.target.value); resetOutput() }} placeholder="例如：我今天又当牛马了，下班只想休息。" onKeyDown={event => { if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') { event.preventDefault(); void analyze() } }} /><div className="input-bottom"><button className="icon-button" aria-label="清空分析文本" disabled={busy || comparisonBusy} onClick={() => { setText(''); setContext(''); resetOutput(); textarea.current?.focus() }}><RotateCcw size={14} /></button></div></div>
      <div className="context-toggle"><button className="text-link" onClick={() => setShowContext(!showContext)} aria-expanded={showContext}><FileText size={14} />{showContext ? '收起' : '补充'}上下文<span className="muted">（可选）</span></button></div>
      {initialContext && context === initialContext && text === initialText && <p className="tiny muted">已带入所选原句的上下文。</p>}
      {(text.length > 3000 || context.length > 3000) && <div className="notice warning-notice" role="alert">来源正文或上下文超过3000字符，已完整保留；请手动编辑到限制以内。</div>}
      {showContext && <label className="field context-field"><span>背景、对话前后文或说话对象</span><textarea disabled={busy || comparisonBusy} value={context} maxLength={3000} onChange={event => { setContext(event.target.value); resetOutput() }} placeholder="例如：谁在对谁说话？前一句是什么？是在引用别人的话吗？" rows={3} /></label>}
      <details className="analysis-options"><summary tabIndex={0}>分析选项</summary><label className="ce-review-optin"><input type="checkbox" checked={useReviewedExamples} disabled={busy || comparisonBusy || !llmConfigured || engine === 'rules'} onChange={event => setUseReviewedExamples(event.target.checked)} /><span><strong>使用已保存的参考片段</strong><br />{engine === 'rules' ? '规则模式不使用参考片段。' : !llmConfigured ? '配置模型服务后可启用。' : '仅用于单次分析，最多将 3 条参考原文及释义一并发送至配置的模型服务。'}</span></label></details>
      <div className="analysis-controls"><label className="engine-select"><Bot size={16} /><Select value={engine} disabled={busy || comparisonBusy} onChange={event => setEngine(event.target.value as typeof engine)} aria-label="分析引擎"><option value="auto">自动选择</option><option value="llm">模型分析</option><option value="rules">规则匹配</option></Select></label><button className="button primary analyze-button" disabled={busy || comparisonBusy || !text.trim() || text.length > 3000 || context.length > 3000} onClick={() => void analyze()}>{busy ? <LoaderCircle size={17} className="spin" /> : <ScanText size={17} />}{busy ? '正在分析…' : '识别句子含义'}<ArrowRight size={17} /></button></div>
      <div className="analysis-comparison-action"><span>{!llmConfigured ? '配置 API 后可比较规则与模型结果。' : !context.trim() ? '补充上下文后，可比较模型前后的判断。' : '同一模型调用两次，分别分析原句和带上下文的原句。'}</span><button className="button secondary" disabled={busy || comparisonBusy || !llmConfigured || !text.trim() || !context.trim() || text.length > 3000 || context.length > 3000} onClick={() => void compare()}>{comparisonBusy ? '正在对比…' : '运行同句对比'}</button></div>
      {comparisonError && <p className="notice error-notice" role="alert">{comparisonError}</p>}
      {comparisonBusy && <p role="status">正在比较规则、仅原句和加入上下文的结果…</p>}
      {comparison && <AnalysisComparison comparison={comparison} />}
      <div className="keyboard-hint"><span><ShieldCheck size={12} />调用模型时，原句、上下文和候选词义会发送至配置的服务。</span><span><kbd>Ctrl</kbd> + <kbd>↵</kbd></span></div>
      {error && <div className="notice error-notice" role="alert"><TriangleAlert size={18} /><div><strong>分析未成功</strong><p>{error}</p></div></div>}
      {!result && !busy && !comparisonBusy && !comparison && <div className="example-inputs"><span className="example-caption">试填示例</span><div>{samples.map(sample => <button key={sample.title} onClick={() => { setText(sample.text); setContext(sample.context || ''); setShowContext(Boolean(sample.context)); resetOutput(); textarea.current?.focus() }}><span>{sample.title}</span><p>{sample.text}</p><CornerDownLeft size={14} /></button>)}</div></div>}
      {busy && <p className="analysis-loading" role="status">正在分析…</p>}
      {result && <div className="analysis-results" aria-live="polite"><div className="results-heading"><h3><CheckCheck size={19} />语义分析结果</h3><span className={`engine-badge ${result.engine === 'rules' ? 'rules' : ''}`}><Bot size={13} />{result.engine === 'llm' ? `模型 · ${result.model || '已配置模型'}` : '规则匹配'}</span></div>
        {result.reviewed_examples && <details className="ce-review-results"><summary tabIndex={0}>本次参考资料 · {result.reviewed_examples.examples.length} 条</summary><p>快照 <code>{result.reviewed_examples.snapshot_id}</code>。</p>{result.reviewed_examples.examples.length ? result.reviewed_examples.examples.map(reference => <div key={reference.reference_id}><button className="text-link" onClick={() => onMeme(reference.meme_id)}>{reference.meme_id} · 来源 {reference.source_id}</button><blockquote>{reference.text}</blockquote><p>片段说明：{reference.reading}</p><p>判断依据：{reference.reason}</p>{reference.context && <details><summary tabIndex={0}>参考片段的上下文</summary><blockquote>{reference.context}</blockquote></details>}</div>) : <p>暂无适用的参考片段。</p>}<p>{result.reviewed_examples.methodology}</p></details>}
        {result.engine === 'rules' && !llmConfigured && <div className="rule-disclaimer"><button onClick={onSettings}>配置模型<ArrowUpRight size={12} /></button></div>}
        <div className={`overall-result ${result.overall_label}`}><div><span className="result-label">本句用法</span><LabelBadge label={result.overall_label} /></div><p>{result.summary}</p></div>
        <div className="highlighted-sentence"><span className="result-label">原句与命中词</span><p><Highlight text={submitted} matches={result.matches} /></p></div>
        <div className="match-header"><strong>表达线索 <span>{result.matches.length}</span></strong><span>{submittedContext ? '结合原句与上下文' : '基于当前句子的可观察用法'}</span></div>
        {result.matches.length ? <div className="match-list">{result.matches.map((match, index) => <div className={`match-card ${match.label}`} key={`${match.meme_id}-${index}`}><div className="match-top"><button onClick={() => onMeme(match.meme_id)}>{match.term}<ArrowUpRight size={14} /></button><LabelBadge label={match.label} /></div><p>{match.meaning}</p><div className="match-reason"><span>判断依据</span><p>{match.reason}</p></div>{match.evidence.length > 0 && <div className="match-evidence">{match.evidence.map((evidence, i) => <span key={i}>“{evidence}”</span>)}</div>}<TextLink onClick={() => onMeme(match.meme_id)}>查看梗定义与使用边界</TextLink></div>)}</div> : <div className="small-empty">暂无匹配词条。</div>}
        <div className="result-bottom"><span>请求编号 {result.request_id}</span><button className="button secondary small-button" onClick={() => exportJson(`memescope-analysis-${result.request_id}.json`, { text: submitted, context: submittedContext, ...result })}><ArrowDownToLine size={14} />导出结果</button></div>
      </div>}
    </section><aside className="analysis-side"><div className="panel label-guide"><SectionTitle title="用法分类" />{(Object.entries(LABELS) as [Label, typeof LABELS[Label]][]).map(([label, value]) => <div className={`guide-item ${label}`} key={label}><span className="guide-dot" /><div><strong>{value.title}</strong><p>{value.description}</p></div></div>)}</div>
      {history.length > 0 && <div className="panel history-panel"><SectionTitle title="本次记录" action={<History size={16} className="muted" />} /><div className="history-list">{history.map((item, index) => <button disabled={busy || comparisonBusy} key={`${item.result.request_id}-${index}`} onClick={() => { resetOutput(); setText(item.text); setContext(item.context); setShowContext(Boolean(item.context)); setSubmitted(item.text); setSubmittedContext(item.context); setResult(item.result); setError('') }}><span><LabelBadge label={item.result.overall_label} /><time>{item.time}</time></span><p>{item.text}</p></button>)}</div></div>}
    </aside></div>
  </>
}
function Highlight({ text, matches }: { text: string; matches: Match[] }) {
  const chars = Array.from(text)
  const sorted = [...matches].filter(match => match.start >= 0 && match.end > match.start && match.end <= chars.length).sort((a, b) => a.start - b.start)
  const output: React.ReactNode[] = []; let position = 0
  for (const match of sorted) {
    if (match.start < position) continue
    output.push(chars.slice(position, match.start).join(''))
    output.push(<mark key={`${match.start}-${match.end}`} className={match.label} title={LABELS[match.label]?.title}>{chars.slice(match.start, match.end).join('')}</mark>)
    position = match.end
  }
  output.push(chars.slice(position).join(''))
  return <>{output}</>
}
