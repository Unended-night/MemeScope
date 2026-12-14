import { useMemo, useState } from 'react'
import { exportJson, useApi, number } from './api'
import Select from './Select'
import { AnnualWorkspace } from './Annual'

type Metric = 'matched_records' | 'occurrences' | 'per_1000'
interface MonthRow { month: string; start_date: string; end_date: string; days: number; sample_posts: number }
interface MonthlyItem { month: string; sample_posts: number; matched_records: number | null; occurrences: number | null; per_1000: number | null }
interface Item { meme_id: string; name: string; matched_records: number; occurrences: number; per_1000: number | null; monthly: MonthlyItem[] }
interface Report {
  platform: string; data_mode: string; start_date: string; end_date: string
  summary: { sample_posts: number; days_with_samples: number; matched_records: number; occurrences: number; catalog_count: number }
  months: MonthRow[]; items: Item[]
}
const METRICS: Record<Metric, string> = { matched_records: '含词记录数', occurrences: '词形出现次数', per_1000: '每千条记录中的含词记录数' }

export default function ZhihuAnnual({ onMeme }: { onMeme?: (id: string) => void } = {}) {
  const [retry, setRetry] = useState(0)
  const [metric, setMetric] = useState<Metric>('matched_records')
  const read = useApi<Report>('/annual/zhihu', retry)
  const snapshot = read.data
  const data = snapshot?.platform === 'zhihu' && snapshot.data_mode === 'real' && snapshot.summary && Array.isArray(snapshot.items) && Array.isArray(snapshot.months) ? snapshot : null
  const comparison = useMemo(() => {
    if (!data) return null
    const { sample_posts: total, days_with_samples, matched_records, occurrences } = data.summary
    return {
      total, months: data.months,
      rows: data.items.map(item => {
        const monthly = new Map(item.monthly.map(entry => [entry.month, entry]))
        return {
          id: item.meme_id, name: item.name, ref: item.meme_id, matches: item.matched_records, annual: item[metric],
          monthly: data.months.map(month => {
            const entry = monthly.get(month.month)
            return month.sample_posts > 0 && entry && entry.sample_posts > 0 ? entry[metric] : null
          }),
        }
      }),
      download: () => exportJson('memescope-zhihu-monthly.json', data),
      overview: <div className="annual-overview">
        <span>回答与文章<strong>{number(total)}</strong></span>
        <span>有样本的日期<strong>{days_with_samples}<small> / {data.months.reduce((days, month) => days + month.days, 0)} 天</small></strong></span>
        <span>含词记录<strong>{number(total ? matched_records : null)}</strong></span>
        <span>词形出现次数<strong>{number(total ? occurrences : null)}</strong></span>
      </div>,
    }
  }, [data, metric])
  return <AnnualWorkspace platform="知乎" description={`${data ? `${data.start_date} — ${data.end_date} · ` : ''}按月比较回答与文章中的词条出现情况`}
    data={comparison} busy={read.loading} error={read.error || (!read.loading && !data ? '知乎报告平台或数据类型与请求不符，请重新读取。' : '')}
    refresh={() => setRetry(n => n + 1)} onMeme={onMeme} scope="回答与文章" metric={METRICS[metric]} normalized={metric === 'per_1000'}
    note="回答与文章按月去重，统计词形匹配。"
    controls={<label>对比指标<Select aria-label="知乎年度对比指标" value={metric} onChange={event => setMetric(event.target.value as Metric)}>{Object.entries(METRICS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</Select></label>} />
}
