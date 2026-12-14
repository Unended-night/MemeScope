import { useEffect, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowUpRight, FileText, LoaderCircle, RotateCcw, ScanText, ShieldCheck, TriangleAlert } from 'lucide-react'
import { api, exportJson } from './api'
import type { Analysis, Match } from './types'
import { LABELS, LabelBadge } from './ui'
import './analysis.css'

interface Props { initialText: string; initialContext?: string; onMeme: (id: string) => void; onSettings: () => void; llmConfigured?: boolean }
interface Entry { text: string; context: string; result: Analysis }
const limit = 3000

export default function AnalysisPage({ initialText, initialContext = '', onMeme, onSettings, llmConfigured }: Props) {
  const [text, setText] = useState(initialText)
  const [context, setContext] = useState(initialContext)
  const [showContext, setShowContext] = useState(Boolean(initialContext))
  const [entry, setEntry] = useState<Entry | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const textarea = useRef<HTMLTextAreaElement>(null)
  const resultsHeading = useRef<HTMLHeadingElement>(null)
  const request = useRef<AbortController | null>(null)
  const result = entry?.result
  const input = text.trim(), background = showContext ? context.trim() : ''
  const textLength = Array.from(text).length, contextLength = Array.from(context).length
  const tooLong = textLength > limit || (showContext && contextLength > limit)
  const invalid = !input || tooLong || !llmConfigured

  function clearOutput() {
    setEntry(null); setError('')
  }
  function replaceInput(sentence: string, background = '') {
    setText(sentence); setContext(background); setShowContext(Boolean(background)); clearOutput()
  }
  useEffect(() => {
    replaceInput(initialText, initialContext)
    setBusy(false)
    return () => {
      request.current?.abort()
      request.current = null
    }
  }, [initialText, initialContext])
  useEffect(() => { if (entry) resultsHeading.current?.focus() }, [entry])

  async function run() {
    if (request.current || busy || invalid) return
    const controller = new AbortController()
    request.current = controller
    clearOutput(); setBusy(true)
    try {
      const response = await api<Analysis>('/analyze', {
        method: 'POST', body: JSON.stringify({ text: input, context: background || undefined }), signal: controller.signal,
      })
      if (request.current !== controller) return
      if (response.engine !== 'llm') throw new Error('未收到模型分析结果，请检查模型设置。')
      setEntry({ text: input, context: background, result: response })
    } catch (cause) {
      if (request.current === controller) setError(cause instanceof Error ? cause.message : '分析未成功，请稍后重试。')
    } finally {
      if (request.current === controller) { request.current = null; setBusy(false) }
    }
  }

  return <div className="sentence-workspace">
    <section className="analysis-workbench panel">
      <div className="sentence-heading">
        <label htmlFor="analysis-text">输入原句</label>
        <span className={textLength > limit ? 'over-limit' : ''}>{textLength} / {limit}</span>
        {(text || context) && <button className="icon-button" aria-label="清空分析文本" title="清空原句和上下文" disabled={busy} onClick={() => { replaceInput(''); textarea.current?.focus() }}><RotateCcw size={15} /></button>}
      </div>
      <div className="analysis-input-wrap">
        <textarea id="analysis-text" ref={textarea} disabled={busy} value={text} aria-invalid={textLength > limit}
          onChange={event => { setText(event.target.value); if (context) setShowContext(false); clearOutput() }}
          placeholder="输入一句话，看看其中的梗是什么意思。"
          onKeyDown={event => {
            if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && !event.nativeEvent?.isComposing && !event.repeat) {
              event.preventDefault(); void run()
            }
          }} />
      </div>
      <div className="context-toggle">
        <button className="text-link" disabled={busy} onClick={() => { setShowContext(!showContext); clearOutput() }} aria-expanded={showContext}>
          <FileText size={15} />{showContext ? '收起上下文' : context ? '查看上下文并附加' : '补充上下文'}
        </button>
        {context && !showContext && <span className="context-draft">已保留 {contextLength} 字，本次不发送</span>}
      </div>
      {showContext && <div className="field context-field">
        <div className="context-heading"><label htmlFor="analysis-context">上下文</label><span className={contextLength > limit ? 'over-limit' : ''}>{contextLength} / {limit}</span></div>
        <textarea id="analysis-context" disabled={busy} value={context} aria-invalid={contextLength > limit} onChange={event => { setContext(event.target.value); clearOutput() }} placeholder="例如，谁在对谁说话？前一句是什么？" rows={3} />
      </div>}
      {tooLong && <div className="notice warning-notice" role="alert">原句和上下文各限 {limit} 字。超长内容已保留，请编辑后再提交。</div>}
      <div className="analysis-controls">
        {llmConfigured === false && <button className="text-link" onClick={onSettings}>请先配置模型服务</button>}
        {llmConfigured && <p className="sentence-privacy"><ShieldCheck size={15} /><span>原句{background && '、上下文'}和候选词义将发送至模型服务。</span></p>}
        <button className="button primary analyze-button" title="Ctrl + Enter" disabled={busy || invalid} onClick={() => void run()}>{busy ? <><LoaderCircle size={17} className="spin" />正在分析…</> : <><ScanText size={17} />识别句子含义</>}</button>
      </div>
      {error && <div className="notice error-notice" role="alert"><TriangleAlert size={18} /><span>{error}</span></div>}
      {entry && result && <div key={result.request_id} className="analysis-results" aria-live="polite">
        <div className="results-heading"><h3 tabIndex={-1} ref={resultsHeading}>分析结果</h3><button className="button secondary small-button" onClick={() => exportJson(`memescope-analysis-${result.request_id}.json`, { text: entry.text, context: entry.context, ...result })}><ArrowDownToLine size={14} />导出结果</button></div>
        <div className={`overall-result ${result.overall_label}`}><div><LabelBadge label={result.overall_label} /></div><p>{result.summary}</p></div>
        {result.warning && <div className="notice warning-notice"><TriangleAlert size={16} /><span>{result.warning}</span></div>}
        {result.matches.length > 0 && <>
          <div className="highlighted-sentence"><p><Highlight text={entry.text} matches={result.matches} /></p></div>
          <div className="match-list">{result.matches.map((match, index) => <div className={`match-card ${match.label}`} key={`${match.meme_id}-${index}`}>
            <div className="match-top"><button onClick={() => onMeme(match.meme_id)}>{match.term}<ArrowUpRight size={14} /></button><LabelBadge label={match.label} /></div>
            <p>{match.meaning}</p>
            <div className="match-reason"><span>判断依据</span><p>{match.reason}</p></div>
            {match.evidence.length > 0 && <div className="match-evidence">{match.evidence.map((evidence, i) => <span key={i}>“{evidence}”</span>)}</div>}
          </div>)}</div>
        </>}
      </div>}
    </section>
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
