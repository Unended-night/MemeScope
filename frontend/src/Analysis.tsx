import Select from './Select'
import { useEffect, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowRight, ArrowUpRight, Bot, CheckCheck, CircleHelp, CornerDownLeft, FileText, History, LoaderCircle, MessageSquareText, RotateCcw, ScanText, ShieldCheck, TriangleAlert } from 'lucide-react'
import { exportJson, post } from './api'
import type { Analysis, Label, Match } from './types'
import { EmptyState, LABELS, LabelBadge, SectionTitle, TextLink } from './ui'
interface Props { initialText: string; initialContext?: string; onMeme: (id: string) => void; onSettings: () => void; llmConfigured: boolean }
const samples = [
  { title: '本义场景', text: '我出生于2001年，出生地在安徽。' },
  { title: '自嘲场景', text: '我今天又当牛马了，下班只想休息。' },
  { title: '贬损场景 · 输入示例', text: '你就是个伞兵，没脑子还乱喷。' },
]
export default function AnalysisPage({ initialText, initialContext = '', onMeme, onSettings, llmConfigured }: Props) {
  const [text, setText] = useState(initialText)
  const [context, setContext] = useState(initialContext)
  const [engine, setEngine] = useState<'auto' | 'llm' | 'rules'>('auto')
  const [useReviewedExamples, setUseReviewedExamples] = useState(false)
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
  useEffect(() => { setText(initialText); setContext(initialContext); setShowContext(Boolean(initialContext)); setResult(null); setError('') }, [initialText, initialContext])
  const analyze = async () => {
    if (busy || !text.trim()) return
    if (text.length > 3000 || context.length > 3000) { setError('正文或上下文超过3000字符，请确认并编辑后再提交；系统未自动截断。'); return }
    setBusy(true); setError(''); setResult(null)
    const input = text.trim()
    try {
      const response = await post<Analysis>('/analyze', { text: input, context: context.trim() || undefined, mode: engine, ...(useReviewedExamples && llmConfigured && engine !== 'rules' ? { use_reviewed_examples: true } : {}) })
      if (!active.current) return
      setSubmitted(input); setSubmittedContext(context.trim()); setResult(response)
      setHistory(previous => [{ text: input, context: context.trim(), result: response, time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }, ...previous].slice(0, 5))
    } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '分析失败，请重试。') } finally { if (active.current) setBusy(false) }
  }
  return <>
    <div className="analysis-layout"><section className="analysis-workbench panel"><SectionTitle title="输入原句与上下文" action={<span className="analysis-status"><i />{llmConfigured ? 'LLM 已配置' : '规则引擎可用'}</span>} />
      <p className="workbench-desc">先保留原句，再按需要补充说话对象、前后文或引用关系。</p>
      <div className="text-input-header"><label htmlFor="analysis-text"><MessageSquareText size={15} />待分析文本</label><span>{text.length} / 3000</span></div>
      <div className={`analysis-input-wrap ${busy ? 'analyzing' : ''}`}><textarea id="analysis-text" ref={textarea} maxLength={3000} value={text} onChange={event => { setText(event.target.value); setError('') }} placeholder="例如：我今天又当牛马了，下班只想休息。" onKeyDown={event => { if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') { event.preventDefault(); void analyze() } }} /><div className="input-bottom"><span><ScanText size={13} />保留原句，更容易理解语境</span><button className="icon-button" aria-label="清空分析文本" disabled={busy} onClick={() => { setText(''); setContext(''); setResult(null); setError(''); textarea.current?.focus() }}><RotateCcw size={14} /></button></div></div>
      <div className="context-toggle"><button className="text-link" onClick={() => setShowContext(!showContext)} aria-expanded={showContext}><FileText size={14} />{showContext ? '收起' : '补充'}上下文<span className="muted">（可选）</span></button><span className="tiny muted">上下文能减少不确定判断</span></div>
      {initialContext && context === initialContext && text === initialText && <p className="tiny muted">已带入所选样例的已保存上下文，请核对后再提交；尚未自动调用模型。</p>}
      {(text.length > 3000 || context.length > 3000) && <div className="notice warning-notice" role="alert">来源正文或上下文超过3000字符，已完整保留；请手动编辑到限制以内，不会自动截断或提交。</div>}
      {showContext && <label className="field context-field"><span>背景、对话前后文或说话对象</span><textarea value={context} maxLength={3000} onChange={event => setContext(event.target.value)} placeholder="例如：朋友间的玩笑、对陌生人的评论、是否在引用他人的话……" rows={3} /></label>}
      <label className="ce-review-optin"><input type="checkbox" checked={useReviewedExamples} disabled={busy || !llmConfigured || engine === 'rules'} onChange={event => setUseReviewedExamples(event.target.checked)} /><span><strong>启用已保存参考（可选）</strong><br />{engine === 'rules' ? '当前规则模式不携带参考。' : !llmConfigured ? '配置LLM API后可启用。' : '最多附带3条来源校验一致的已保存片段；待标注与测试候选不作参考。启用后，参考原文也会发送至你配置的API服务；参考不作为金标。'}</span></label>
      <div className="analysis-controls"><label className="engine-select"><Bot size={16} /><Select value={engine} onChange={event => setEngine(event.target.value as typeof engine)} aria-label="分析引擎"><option value="auto">自动 · 优先 LLM</option><option value="llm">仅 LLM 语义识别</option><option value="rules">规则示例 · 非 LLM</option></Select></label><button className="button primary analyze-button" disabled={busy || !text.trim() || text.length > 3000 || context.length > 3000} onClick={() => void analyze()}>{busy ? <LoaderCircle size={17} className="spin" /> : <ScanText size={17} />}{busy ? '正在理解语境…' : '识别句子含义'}<ArrowRight size={17} /></button></div>
      <div className="keyboard-hint"><span><ShieldCheck size={12} />文本提交至当前后端；LLM 模式会由后端转发至已配置服务。</span><span><kbd>Ctrl</kbd> + <kbd>↵</kbd></span></div>
      {error && <div className="notice error-notice" role="alert"><TriangleAlert size={18} /><div><strong>分析未成功</strong><p>{error}</p><span>这不是模型判断结果，未生成任何替代结论。</span></div></div>}
      {!result && !busy && <div className="example-inputs"><span className="example-caption">试填示例 · 仅为输入，不是分析结果</span><div>{samples.map(sample => <button key={sample.title} onClick={() => { setText(sample.text); setContext(''); setShowContext(false); setResult(null); setError(''); textarea.current?.focus() }}><span>{sample.title}</span><p>{sample.text}</p><CornerDownLeft size={14} /></button>)}</div></div>}
      {busy && <div className="analysis-loading" role="status"><div className="scanning-orb"><ScanText size={30} /></div><h3>正在分析原句与上下文</h3><p>正在请求后端分析；结果将注明实际使用的引擎。</p><div className="loading-line"><i /></div></div>}
      {result && <div className="analysis-results" aria-live="polite"><div className="results-heading"><h3><CheckCheck size={19} />语义分析结果</h3><span className={`engine-badge ${result.engine === 'rules' ? 'rules' : ''}`}><Bot size={13} />{result.engine === 'llm' ? `LLM · ${result.model || '已配置模型'}` : '规则示例 · 非 LLM'}</span></div>
        {result.warning && <div className="notice warning-notice"><TriangleAlert size={17} /><span>{result.warning}</span></div>}
        {result.reviewed_examples && <details className="ce-review-results"><summary tabIndex={0}>本次参考资料 · {result.reviewed_examples.examples.length} 条</summary><p>快照 <code>{result.reviewed_examples.snapshot_id}</code>。参考限于已保存的冻结片段，不是当前句子的金标；判断仍以当前原句及上下文为依据。</p>{result.reviewed_examples.examples.length ? result.reviewed_examples.examples.map(reference => <div key={reference.reference_id}><button className="text-link" onClick={() => onMeme(reference.meme_id)}>{reference.meme_id} · 来源 {reference.source_id}</button><blockquote>{reference.text}</blockquote><p>片段说明：{reference.reading}</p><p>判断依据：{reference.reason}</p>{reference.context && <details><summary tabIndex={0}>旧参考保存上下文（不是当前输入）</summary><blockquote>{reference.context}</blockquote></details>}</div>) : <p>当前输入没有可使用的旧参考，未补造例句。</p>}<p>{result.reviewed_examples.methodology}</p></details>}
        {result.engine === 'rules' && <div className="rule-disclaimer">当前为保守规则示例，不等于大模型语义理解，不推断真实意图。<button onClick={onSettings}>配置 LLM<ArrowUpRight size={12} /></button></div>}
        <div className={`overall-result ${result.overall_label}`}><div><span className="result-label">本句用法</span><LabelBadge label={result.overall_label} /></div><p>{result.summary}</p></div>
        <div className="highlighted-sentence"><span className="result-label">原句与命中词</span><p><Highlight text={submitted} matches={result.matches} /></p></div>
        <div className="match-header"><strong>表达线索 <span>{result.matches.length}</span></strong><span>基于当前句子的可观察用法</span></div>
        {result.matches.length ? <div className="match-list">{result.matches.map((match, index) => <div className={`match-card ${match.label}`} key={`${match.meme_id}-${index}`}><div className="match-top"><button onClick={() => onMeme(match.meme_id)}>{match.term}<ArrowUpRight size={14} /></button><LabelBadge label={match.label} /></div><p>{match.meaning}</p><div className="match-reason"><span>判断依据</span><p>{match.reason}</p></div>{match.evidence.length > 0 && <div className="match-evidence">{match.evidence.map((evidence, i) => <span key={i}>“{evidence}”</span>)}</div>}<TextLink onClick={() => onMeme(match.meme_id)}>查看梗定义与使用边界</TextLink></div>)}</div> : <div className="small-empty">后端未返回匹配词条。整体结论仍以返回的语义说明为准。</div>}
        <div className="result-bottom"><span>请求编号 {result.request_id}</span><button className="button secondary small-button" onClick={() => exportJson(`memescope-analysis-${result.request_id}.json`, { text: submitted, context: submittedContext, ...result })}><ArrowDownToLine size={14} />导出结果</button></div>
      </div>}
    </section><aside className="analysis-side"><div className="panel label-guide"><SectionTitle title="判断表达，不给人贴标签" action={<CircleHelp size={17} className="muted" />} /><p className="guide-intro">网络梗 ≠ 有害表达。真正的区别在于：这句话如何被使用。</p>{(Object.entries(LABELS) as [Label, typeof LABELS[Label]][]).map(([label, value]) => <div className={`guide-item ${label}`} key={label}><span className="guide-dot" /><div><strong>{value.title}<small>{label}</small></strong><p>{value.description}</p></div></div>)}<div className="guide-footnote"><ShieldCheck size={15} />仅判断可观察的语言使用，不替代专业审核。</div></div>
      <div className="context-tip"><h3>什么上下文有帮助？</h3><p>“人才”可能是称赞，也可能是讽刺。说话对象、前后文和引语关系，比词语本身更重要。</p><button className="text-link" onClick={() => { setShowContext(true); document.getElementById('analysis-text')?.focus() }}>补充你的语境<ArrowUpRight size={15} /></button></div>
      <div className="panel history-panel"><SectionTitle title="本次会话记录" action={<History size={16} className="muted" />} />{history.length ? <div className="history-list">{history.map((item, index) => <button key={`${item.result.request_id}-${index}`} onClick={() => { setText(item.text); setContext(item.context); setSubmitted(item.text); setSubmittedContext(item.context); setResult(item.result); setError('') }}><span><LabelBadge label={item.result.overall_label} /><time>{item.time}</time></span><p>{item.text}</p></button>)}</div> : <EmptyState title="还没有分析记录" message="成功分析后保留最近 5 条，仅在当前页面会话中。" />}</div>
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
