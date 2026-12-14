import { LabelBadge } from './ui'
import type { Analysis } from './types'

export interface Comparison {
  text: string; context: string; model: string; notice: string;
  columns: { id: string; title: string; status: 'ok' | 'error'; elapsed_ms: number; error?: string; result?: Analysis }[]
}
export default function AnalysisComparison({ comparison }: { comparison: Comparison }) {
  return <section className="comparison-panel" aria-label="同句对比结果" aria-live="polite">
    <div className="comparison-heading"><h3>同一句，三种分析方式</h3><span>模型：{comparison.model}</span></div>
    <dl className="comparison-input">
      <dt>原句</dt><dd>{comparison.text}</dd>
      <dt>上下文</dt><dd>{comparison.context}</dd>
    </dl>
    {comparison.columns.length ? <div className="comparison-grid">{comparison.columns.map(column => {
      const result = column.status === 'ok' ? column.result : null
      return <article className={`comparison-column ${result ? 'ok' : 'error'}`} key={column.id}>
        <div className="comparison-meta"><h4>{column.title}</h4><span>{(column.elapsed_ms / 1000).toFixed(2)} 秒</span></div>
        {result ? <>
          <LabelBadge label={result.overall_label} />
          <p>{result.summary}</p>
          {result.warning && <p className="comparison-warning">{result.warning}</p>}
          {result.matches.length ? result.matches.map(match => <div className="comparison-match" key={`${match.meme_id}-${match.start}`}>
            <div><strong>{match.term}</strong><LabelBadge label={match.label} /></div>
            <p>{match.meaning}</p><p className="muted">{match.reason}</p>
            {match.evidence.length > 0 && <blockquote>{match.evidence.join(' / ')}</blockquote>}
          </div>) : <p className="muted">暂无匹配词条。</p>}
        </> : <p role="alert">{column.error || '此组未返回结果'}</p>}
      </article>
    })}</div> : <p className="notice error-notice" role="alert">未收到对比结果，请重新运行。</p>}
    {comparison.notice && <p className="comparison-feedback">{comparison.notice}</p>}
  </section>
}
