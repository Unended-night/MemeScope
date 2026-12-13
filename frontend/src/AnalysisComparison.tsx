import { LabelBadge } from './ui'
import type { Analysis } from './types'

export interface Comparison {
  text: string; context: string; model: string; notice: string;
  columns: { id: string; title: string; status: 'ok' | 'error'; elapsed_ms: number; error?: string; result?: Analysis }[]
}
export default function AnalysisComparison({ comparison }: { comparison: Comparison }) {
  return <section className="comparison-panel" aria-label="同句对比结果" aria-live="polite">
    <div className="comparison-heading"><h3>同一句，三种分析方式</h3><span className="tiny muted">模型：{comparison.model}</span></div>
    <div className="comparison-input"><strong>原句</strong> {comparison.text}<br /><strong>上下文</strong> {comparison.context}</div>
    <div className="comparison-grid">{comparison.columns.map(column => <article className={`comparison-column ${column.status}`} key={column.id}>
      <h4>{column.title}</h4><p className="comparison-meta">{(column.elapsed_ms / 1000).toFixed(2)} 秒</p>
      {column.result ? <><LabelBadge label={column.result.overall_label} /><p>{column.result.summary}</p>{column.result.matches.map(match => <div key={`${match.meme_id}-${match.start}`}><strong>{match.term}</strong> <LabelBadge label={match.label} /><p>{match.meaning}</p><p className="muted">{match.reason}</p>{match.evidence.length > 0 && <blockquote>{match.evidence.join(' / ')}</blockquote>}</div>)}</> : <p role="alert">{column.error || '此组未返回结果'}</p>}
    </article>)}</div><p className="comparison-feedback">{comparison.notice}</p>
  </section>
}
