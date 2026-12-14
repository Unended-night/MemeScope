import Select from './Select'
import { useEffect, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowUpRight, Bot, CheckCheck, FileText, History, LoaderCircle, RotateCcw, ScanText, ShieldCheck, TriangleAlert } from 'lucide-react'
import { api, exportJson } from './api'
import type { Analysis, Match } from './types'
import { LABELS, LabelBadge } from './ui'
import AnalysisComparison, { type Comparison } from './AnalysisComparison'
import './comparison.css'

interface Props { initialText: string; initialContext?: string; onMeme: (id: string) => void; onSettings: () => void; llmConfigured: boolean }
interface Entry { text: string; context: string; result: Analysis; time: string }
const samples = [
  { title: '本义场景', text: '我出生于2001年，出生地在安徽。' },
  { title: '自嘲场景', text: '我今天又当牛马了，下班只想休息。' },
  { title: '贬损场景', text: '你就是个伞兵，没脑子还乱喷。' },
  { title: '语境对照', text: '对面是人机吗？', context: '这是游戏训练局，对手由电脑控制。' },
  { title: '引用场景', text: '不要用“神金”来骂别人。' },
]
const limit = 3000

export default function AnalysisPage({ initialText, initialContext = '', onMeme, onSettings, llmConfigured }: Props) {
  const [text, setText] = useState(initialText)
  const [context, setContext] = useState(initialContext)
  const [showContext, setShowContext] = useState(Boolean(initialContext))
  const [engine, setEngine] = useState<'auto' | 'llm' | 'rules'>('auto')
  const [useReviewedExamples, setUseReviewedExamples] = useState(false)
  const [comparison, setComparison] = useState<Comparison | null>(null)
  const [entry, setEntry] = useState<Entry | null>(null)
  const [history, setHistory] = useState<Entry[]>([])
  const [pending, setPending] = useState<'analysis' | 'comparison' | null>(null)
  const [error, setError] = useState('')
  const textarea = useRef<HTMLTextAreaElement>(null)
  const resultsHeading = useRef<HTMLHeadingElement>(null)
  const request = useRef<AbortController | null>(null)
  const result = entry?.result
  const busy = pending !== null
  const canUseModel = llmConfigured === true && engine !== 'rules'
  const modelBlocked = engine === 'llm' && !canUseModel
  const input = text.trim(), background = showContext ? context.trim() : ''
  const textLength = Array.from(text).length, contextLength = Array.from(context).length
  const tooLong = textLength > limit || (showContext && contextLength > limit)
  const invalid = !input || tooLong || modelBlocked

  function clearOutput() {
    setEntry(null); setComparison(null); setError(''); setUseReviewedExamples(false)
  }
  function replaceInput(sentence: string, background = '') {
    setText(sentence); setContext(background); setShowContext(Boolean(background)); clearOutput()
  }
  useEffect(() => {
    replaceInput(initialText, initialContext)
    setPending(null)
    return () => {
      request.current?.abort()
      request.current = null
    }
  }, [initialText, initialContext])
  useEffect(() => { setUseReviewedExamples(false) }, [llmConfigured])
  useEffect(() => { if (entry) resultsHeading.current?.focus() }, [entry])

  async function run(kind: 'analysis' | 'comparison') {
    if (request.current || busy || invalid) return
    const comparing = kind === 'comparison'
    if (comparing && (!canUseModel || !background)) return
    // Auto can call the model server-side. Pin it to rules until confirmed.
    const body = comparing ? { text: input, context: background } : {
      text: input, context: background || undefined, mode: canUseModel ? engine : 'rules',
      ...(useReviewedExamples && canUseModel ? { use_reviewed_examples: true } : {}),
    }
    const controller = new AbortController()
    request.current = controller
    clearOutput(); setPending(kind)
    const options = { method: 'POST', body: JSON.stringify(body), signal: controller.signal }
    try {
      if (comparing) {
        const response = await api<Comparison>('/analyze/compare', options)
        if (request.current !== controller) return
        if (response.text !== input || response.context !== background) throw new Error('对比结果与提交内容不一致，请重新运行。')
        setComparison(response)
      } else {
        const response = await api<Analysis>('/analyze', options)
        if (request.current !== controller) return
        const next = { text: input, context: background, result: response, time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }
        setEntry(next)
        setHistory(previous => [next, ...previous].slice(0, 5))
      }
    } catch (cause) {
      if (request.current === controller) setError(`${comparing ? '对比' : '分析'}未成功：${cause instanceof Error ? cause.message : '请稍后重试。'}`)
    } finally {
      if (request.current === controller) { request.current = null; setPending(null) }
    }
  }

  return <div className="sentence-workspace">
    <section className="analysis-workbench panel">
      <aside className="analysis-guide" aria-label="语境分析说明">
        <strong>语境分析可以提供什么</strong>
        <p>输入一句想理解的话，并按需补充上下文，查看整体判断、命中表达及其词义、判断依据和原句证据。语境可能改变判断，结果用于辅助理解。</p>
        <details className="analysis-guide-example">
          <summary>查看输出示例</summary>
          <div>
            <strong>原句与整体判断</strong>
            <p>“我今天又当牛马了，下班只想休息。”</p>
            <LabelBadge label="benign_meme" />
            <p>摘要：规则预览：普通网络梗义。</p>
            <strong>命中表达 · 牛马</strong>
            <p>词义：常自嘲工作辛苦、被压榨；对别人使用也可能贬低其地位、能力或人格。</p>
            <p>判断依据：说话者用“牛马”自称，调侃自己的辛劳。</p>
            <p>原句片段：“我今天又当牛马了，下班只想休息”</p>
            <small>仅作输出格式示例；具体判断以实际语境和所选引擎为准。</small>
          </div>
        </details>
      </aside>
      <div className="sentence-heading">
        <label htmlFor="analysis-text">输入原句</label>
        <span className={textLength > limit ? 'over-limit' : ''}>{textLength} / {limit}</span>
        {(text || context) && <button className="icon-button" aria-label="清空分析文本" title="清空原句和上下文" disabled={busy} onClick={() => { replaceInput(''); textarea.current?.focus() }}><RotateCcw size={15} /></button>}
      </div>
      <div className="analysis-input-wrap">
        <textarea id="analysis-text" ref={textarea} disabled={busy} value={text} aria-invalid={textLength > limit}
          onChange={event => { setText(event.target.value); if (context) setShowContext(false); clearOutput() }}
          placeholder="例如：我今天又当牛马了，下班只想休息。"
          onKeyDown={event => {
            if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && !event.nativeEvent?.isComposing && !event.repeat) {
              event.preventDefault(); void run('analysis')
            }
          }} />
      </div>
      <div className="context-toggle">
        <button className="text-link" disabled={busy} onClick={() => { setShowContext(!showContext); clearOutput() }} aria-expanded={showContext}>
          <FileText size={15} />{showContext ? '收起上下文' : context ? '查看上下文并附加' : '补充上下文'}
        </button>
        {context && !showContext && <span className="context-draft">已保留 {contextLength} 字，本次不发送</span>}
        {!entry && !comparison && <div className="sentence-samples">示例{samples.map(sample => <button key={sample.title} title={sample.text} disabled={busy} onClick={() => { replaceInput(sample.text, sample.context); textarea.current?.focus() }}>{sample.title}</button>)}</div>}
      </div>
      {showContext && <div className="field context-field">
        <div className="context-heading"><label htmlFor="analysis-context">背景、对话前后文或说话对象</label><span className={contextLength > limit ? 'over-limit' : ''}>{contextLength} / {limit}</span></div>
        <textarea id="analysis-context" disabled={busy} value={context} aria-invalid={contextLength > limit} onChange={event => { setContext(event.target.value); clearOutput() }} placeholder="例如：谁在对谁说话？前一句是什么？是在引用别人的话吗？" rows={3} />
      </div>}
      {tooLong && <div className="notice warning-notice" role="alert">原句和上下文各限 {limit} 字。超长内容已保留，请编辑后再提交。</div>}
      {canUseModel && <label className="ce-review-optin"><input type="checkbox" checked={useReviewedExamples} disabled={busy} onChange={event => { clearOutput(); setUseReviewedExamples(event.target.checked) }} />附上参考片段（最多向模型发送 3 条原文及释义）· 仅限本次识别</label>}
      <div className="analysis-controls">
        <Select value={engine} disabled={busy} onChange={event => { setEngine(event.target.value as typeof engine); clearOutput() }} aria-label="分析引擎"><option value="auto">自动选择</option><option value="llm">模型分析</option><option value="rules">规则匹配</option></Select>
        {modelBlocked && <button className="text-link" onClick={onSettings}>配置模型</button>}
        {canUseModel && background && <button className="button secondary" disabled={busy || invalid} onClick={() => void run('comparison')}>{pending === 'comparison' ? '正在对比…' : '运行同句对比'}</button>}
        <button className="button primary analyze-button" title="Ctrl + Enter" disabled={busy || invalid} onClick={() => void run('analysis')}>{pending === 'analysis' ? <><LoaderCircle size={17} className="spin" />正在分析…</> : <><ScanText size={17} />识别句子含义</>}</button>
      </div>
      <p className="sentence-privacy" role="status"><ShieldCheck size={15} /><span>{canUseModel ? <>调用模型时，原句、上下文和候选词义会发送至配置的服务。{background && '同句对比会调用两次模型，不附参考片段。'}</> : modelBlocked ? '模型配置尚未确认，请检查配置或改用规则匹配。' : '本次仅用规则匹配，不调用模型。'}</span></p>
      {error && <div className="notice error-notice" role="alert"><TriangleAlert size={18} /><span>{error}</span></div>}
      {busy && <p className="analysis-loading" role="status">{pending === 'comparison' ? '正在比较规则、仅原句和加入上下文的结果…' : '正在分析…'}</p>}
      {comparison && <AnalysisComparison comparison={comparison} />}
      {entry && result && <div key={result.request_id} className="analysis-results" aria-live="polite">
        <div className="results-heading"><h3 tabIndex={-1} ref={resultsHeading}><CheckCheck size={19} />语义分析结果</h3><span className={`engine-badge ${result.engine === 'rules' ? 'rules' : ''}`}><Bot size={13} />{result.engine === 'llm' ? `模型 · ${result.model || '已配置模型'}` : '规则匹配'}</span></div>
        <div className={`overall-result ${result.overall_label}`}><div><span className="result-label">本句用法</span><LabelBadge label={result.overall_label} /></div><p>{result.summary}</p></div>
        {result.warning && <div className="notice warning-notice"><TriangleAlert size={16} /><span>{result.warning}</span></div>}
        <div className="highlighted-sentence"><span className="result-label">原句与命中词</span><p><Highlight text={entry.text} matches={result.matches} /></p></div>
        <div className="match-header"><strong>表达线索 <span>{result.matches.length}</span></strong><span>{entry.context ? '结合原句与上下文' : '仅基于原句'}</span></div>
        {result.matches.length ? <div className="match-list">{result.matches.map((match, index) => <div className={`match-card ${match.label}`} key={`${match.meme_id}-${index}`}>
          <div className="match-top"><button onClick={() => onMeme(match.meme_id)}>{match.term}<ArrowUpRight size={14} /></button><LabelBadge label={match.label} /></div>
          <p>{match.meaning}</p>
          <div className="match-reason"><span>判断依据</span><p>{match.reason}</p></div>
          {match.evidence.length > 0 && <div className="match-evidence">{match.evidence.map((evidence, i) => <span key={i}>“{evidence}”</span>)}</div>}
        </div>)}</div> : <div className="small-empty">暂无匹配词条。</div>}
        {result.reviewed_examples && <details className="ce-review-results">
          <summary tabIndex={0}>本次参考资料 · {result.reviewed_examples.examples.length} 条</summary>
          {result.reviewed_examples.examples.length ? result.reviewed_examples.examples.map(reference => <div key={reference.reference_id}>
            <button className="text-link" onClick={() => onMeme(reference.meme_id)}>{reference.meme_id} · 来源 {reference.source_id}</button>
            <blockquote>{reference.text}</blockquote><p>片段说明：{reference.reading}</p><p>判断依据：{reference.reason}</p>
            {reference.context && <details><summary tabIndex={0}>参考片段的上下文</summary><blockquote>{reference.context}</blockquote></details>}
          </div>) : <p>暂无适用的参考片段。</p>}
          <p>{result.reviewed_examples.methodology}</p>
        </details>}
        <div className="result-bottom"><button className="button secondary small-button" onClick={() => exportJson(`memescope-analysis-${result.request_id}.json`, { text: entry.text, context: entry.context, ...result })}><ArrowDownToLine size={14} />导出结果</button></div>
      </div>}
    </section>
    {history.length > 0 && <section className="panel history-panel">
      <div className="section-title"><h2><History size={16} />本次记录</h2><button className="text-link" onClick={() => setHistory([])}>清空记录</button></div>
      <div className="history-list">{history.map(item => <button disabled={busy} aria-current={entry === item ? 'true' : undefined} key={item.result.request_id} onClick={() => {
        replaceInput(item.text, item.context)
        if (entry === item) resultsHeading.current?.focus()
        setEntry(item)
      }}>
        <span><LabelBadge label={item.result.overall_label} /><span>{item.result.engine === 'llm' ? '模型' : '规则'} · {item.context ? '含上下文' : '仅原句'}</span><time>{item.time}</time></span>
        <p>{item.text}</p>{item.context && <p>上下文：{item.context}</p>}
      </button>)}</div>
    </section>}
  </div>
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
