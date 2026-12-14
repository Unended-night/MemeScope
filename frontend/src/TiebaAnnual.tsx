import { useMemo, useState } from 'react'
import { exportJson, number, useApi } from './api'
import { AnnualWorkspace } from './Annual'
import Select from './Select'
import { sameEvidenceScope, type Summary } from './CorpusEvidence'

interface TrendReport extends Summary {
  months: { month: string; days: number; summary: Summary['summary']; items: Summary['items'] }[]
}
type Metric = 'matched_records' | 'occurrences' | 'per1000'
const METRICS = { matched_records: '含词记录数', occurrences: '词形出现次数', per1000: '每千条记录中的含词记录数' }
const ROLES = { all: '全部类型', post: '主帖', floor: '楼层与评论', preview: '预览回复' }

export function monthlyValue(item: Summary['items'][number] | undefined, denominator: number, metric: Metric) {
  if (!(denominator > 0) || !item || item.matched_records == null) return null
  return metric === 'per1000' ? Math.round(item.matched_records / denominator * 1000000) / 1000 : item[metric]
}

export default function TiebaAnnual({ onMeme }: { onMeme: (id: string) => void }) {
  const [role, setRole] = useState<keyof typeof ROLES>('all')
  const [retry, setRetry] = useState(0)
  const [metric, setMetric] = useState<Metric>('matched_records')
  const read = useApi<TrendReport>(`/evidence/trends?platform=tieba&role=${role}`, retry)
  const snapshot = read.data
  const data = snapshot?.filters && sameEvidenceScope(snapshot, { platform: 'tieba', role, month: 'all' }) && snapshot.summary && snapshot.window && Array.isArray(snapshot.items) && Array.isArray(snapshot.months) ? snapshot : null
  const comparison = useMemo(() => {
    if (!data) return null
    const { denominator_records: total, literal_records, literal_occurrences } = data.summary
    const months = data.months.map(month => ({ ...month, sample_posts: month.summary.denominator_records, byId: new Map(month.items.map(item => [item.meme_id, item])) }))
    return {
      total, months,
      rows: data.items.map(item => ({
        id: item.meme_id, name: item.name, ref: item.meme_id, matches: item.matched_records,
        annual: monthlyValue(item, total, metric),
        monthly: months.map(month => monthlyValue(month.byId.get(item.meme_id), month.sample_posts, metric)),
      })),
      download: () => exportJson(`memescope-tieba-monthly-${role}.json`, data),
      overview: <div className="annual-overview">
        <span>记录总数<strong>{number(total)}</strong></span>
        <span>有样本的月份<strong>{months.filter(month => month.sample_posts > 0).length}<small> / {months.length} 个月</small></strong></span>
        <span>含词记录<strong>{number(total ? literal_records : null)}</strong></span>
        <span>词形出现次数<strong>{number(total ? literal_occurrences : null)}</strong></span>
      </div>,
    }
  }, [data, metric, role])
  return <AnnualWorkspace platform="贴吧" description={`${data ? `${data.window.start} — ${data.window.end} · ` : ''}按月比较主帖、楼层和回复中的词条出现情况`}
    data={comparison} busy={read.loading} error={read.error || (!read.loading && !data ? '贴吧报告与所选范围不符，请重新读取。' : '')}
    refresh={() => setRetry(n => n + 1)} onMeme={onMeme} scope={ROLES[role]} metric={METRICS[metric]} normalized={metric === 'per1000'}
    note="按所选类型的去重记录统计词形匹配。" controls={<>
      <label>记录类型<Select aria-label="贴吧年度记录类型" value={role} onChange={event => setRole(event.target.value as keyof typeof ROLES)}>{Object.entries(ROLES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select></label>
      <label>对比指标<Select aria-label="贴吧年度对比指标" value={metric} onChange={event => setMetric(event.target.value as Metric)}>{Object.entries(METRICS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select></label>
    </>} />
}
