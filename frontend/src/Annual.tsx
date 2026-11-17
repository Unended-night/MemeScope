import { useEffect, useMemo, useState } from 'react'
import { ArrowUpRight, Download, RefreshCw } from 'lucide-react'
import { api, exportJson, number, safeUrl } from './api'
import { Chart, EmptyState, ErrorState, Loading, ModeBadge, SectionTitle, chartBase } from './ui'
import type { AnnualItem, AnnualReport, AnnualScope } from './annual-types'
import AnnualMonthlyEvidence from './AnnualMonthlyEvidence'
import './annual.css'

type Metric = 'matched_posts' | 'occurrences' | 'per_1000'
type Grain = 'month' | 'day'
const METRICS: Record<Metric, string> = { matched_posts: '含词帖子数', occurrences: '字面出现次数', per_1000: '每千样本帖含词帖数' }
const COVERAGE = { pending: '未检索', partial: '部分', blocked: '受限/中断', visible_end: '可见结束' }
const STATUS: Record<string, string> = { not_started: '未启动', ready: '就绪', running: '采集中', paused: '已暂停', interrupted: '已中断', error: '错误', completed: '任务结束', visible_end: '可见结果结束', capped: '达到边界', needs_verification: '需要验证，采集已暂停', visible_search_exhausted: '可见搜索已结束（非全量）', finished_with_gaps: '本轮结束，仍有覆盖缺口' }

const SCOPES: Record<AnnualScope, string> = { all: '全部年度真实样本', campaign: '仅本任务已观察样本' }
const sampleShare = (share: number | null) => share == null ? '—' : `${(100 * share).toFixed(2)}%`

export function useAnnualReport(revision: number, onUpdated?: () => void, scope: AnnualScope = 'all', onSettled?: () => void) {
  const [snapshot, setSnapshot] = useState<{ scope: AnnualScope; data: AnnualReport | null; error: string; busy: boolean }>({ scope, data: null, error: '', busy: true })
  useEffect(() => {
    let alive = true
    let timer: number | undefined
    let running = false
    let lastDataRevision: string | null | undefined
    const controller = new AbortController()
    const refresh = async () => {
      setSnapshot(current => ({ scope, data: current.scope === scope ? current.data : null, error: current.scope === scope ? current.error : '', busy: true }))
      try {
        const next = await api<AnnualReport>(`/annual?cohort=${scope}`, { signal: controller.signal })
        if (!alive) return
        if (next.cohort?.scope !== scope) throw new Error('报告样本范围与请求不符，未显示该响应')
        running = next.campaign.status === 'running'
        const changed = next.data_revision === undefined || (next.data_revision !== null && next.data_revision !== lastDataRevision)
        lastDataRevision = next.data_revision
        setSnapshot({ scope, data: next, error: '', busy: true }); if (changed) onUpdated?.()
      } catch (cause) {
        if (alive) setSnapshot(current => ({ ...current, error: cause instanceof Error ? cause.message : '年度样本读取失败' }))
      } finally {
        if (alive) { setSnapshot(current => ({ ...current, busy: false })); if (running) timer = window.setTimeout(refresh, 15000); onSettled?.() }
      }
    }
    void refresh()
    return () => { alive = false; controller.abort(); window.clearTimeout(timer) }
  }, [revision, onUpdated, scope, onSettled])
  // Guard during render too: effects run after paint, so clearing only in the effect can flash the old scope.
  return snapshot.scope === scope ? snapshot : { scope, data: null, error: '', busy: true }
}

export function annualValues(item: AnnualItem, data: AnnualReport, grain: Grain, metric: Metric): (number | null)[] {
  if (grain === 'month') return item.monthly.map(month => month.sample_posts > 0 ? month[metric] : null)
  const counts = metric === 'occurrences' ? item.daily_occurrences : item.daily_posts
  return counts.map((count, i) => {
    const denominator = data.daily_sample_posts[i]
    if (count == null || denominator == null || denominator <= 0) return null
    return metric === 'per_1000' ? Math.round(count / denominator * 1000000) / 1000 : count
  })
}

export default function AnnualPanel({ revision, onMeme, onUpdated, onSettled }: { revision: number; onMeme: (id: string) => void; onUpdated?: () => void; onSettled?: () => void }) {
  const [retry, setRetry] = useState(0)
  const [scope, setScope] = useState<AnnualScope>('all')
  const { data, error, busy } = useAnnualReport(revision + retry, onUpdated, scope, onSettled)
  const quality = data?.summary.sampling_quality
  const [selectedIds, setSelectedIds] = useState<string[]>(['m001', 'm002', 'm003'])
  const [query, setQuery] = useState('')
  const [metric, setMetric] = useState<Metric>('per_1000')
  const [grain, setGrain] = useState<Grain>('month')
  const selected = data?.items.filter(item => selectedIds.includes(item.id)) || []
  const filtered = data?.items.filter(item => `${item.name} ${item.aliases.join(' ')} ${item.current_meaning}`.toLowerCase().includes(query.trim().toLowerCase())) || []
  const option = useMemo(() => ({
    ...chartBase,
    legend: { type: 'scroll', top: 0, textStyle: { color: '#566575', fontSize: 12 } },
    grid: { left: 50, right: 20, top: 45, bottom: 42 },
    xAxis: { type: 'category', data: data ? grain === 'month' ? data.months.map(month => month.month) : data.dates : [], boundaryGap: false, axisLabel: { color: '#566575', fontSize: 12 }, axisLine: { lineStyle: { color: '#d7dfe6' } } },
    yAxis: { type: 'value', min: 0, minInterval: metric === 'per_1000' ? undefined : 1, axisLabel: { color: '#566575', fontSize: 12 }, splitLine: { lineStyle: { color: '#e6ebef' } } },
    series: data ? data.items.filter(item => selectedIds.includes(item.id)).map(item => ({ name: `${item.name} · 原表行${item.provenance.row}`, type: 'line', connectNulls: false, smooth: false, showSymbol: true, symbolSize: grain === 'month' ? 7 : 4, data: annualValues(item, data, grain, metric) })) : [],
  }), [data, selectedIds, metric, grain])
  const toggle = (id: string) => setSelectedIds(current => current.includes(id) ? current.filter(value => value !== id) : current.length < 6 ? [...current, id] : current)
  return <section id="annual-sample" className="panel annual-panel" aria-label="微博年度真实样本对比">
    <SectionTitle title="微博年度真实样本对比" action={<ModeBadge mode="real" />} />
    <div className="annual-heading"><p>2025-10-26 — 2026-10-25 · 上海时区 · 完整365日分析窗口，<strong>不等于365日均已采集</strong></p><button className="button secondary small-button" disabled={busy} onClick={() => setRetry(value => value + 1)}><RefreshCw size={13} className={busy ? 'spin' : ''} />刷新样本</button></div>
    <div className="annual-controls annual-scope-controls"><label>年度样本范围<select aria-label="年度样本范围" value={scope} onChange={event => setScope(event.target.value as AnnualScope)}>{Object.entries(SCOPES).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label></div>
    <div className="annual-bias-warning" role="note" aria-label="年度采样偏差警示">
      <strong>仅可比较所选样本，不能估计全微博使用频率。</strong><details><summary>查看采样偏差、来源与覆盖质量</summary><p>采样差异警示：不同来源、检索词、采集时间与覆盖程度会改变样本构成。</p>全部年度样本可能混合本任务与其他真实来源。每千帖归一化和按任务筛选均不能消除搜索偏差，也不能估计微博平台使用频率；仅可比较所选样本内的命中比例，不代表平台总体趋势。按缺口定向补样并非随机抽样，不代表全微博趋势。
      {data && (quality ? <div aria-label="当前范围采样质量">
        <strong>当前范围采样质量 · {SCOPES[scope]}（同一报告快照）</strong>
        <div>缺样日期 {number(quality.days_without_samples)} / {number(data.days)} 天（无已入库样本，不是零微博）；仅有1–5帖日期 {number(quality.days_with_1_to_5_posts)} 天（不含缺样日）。</div>
        <div>{quality.month_slice_ends.length}个月片段末日合计样本 {number(quality.month_slice_end_sample_posts)} 条，占所选范围样本 {sampleShare(quality.month_slice_end_sample_share)}（首尾按部分月片段末日）。</div>
        <div>有字面证据条目 {number(quality.items_with_literal_evidence)} / {number(data.catalog_count)}（词形命中，不等于梗义或检索覆盖）。</div>
        <details><summary>各月片段末日样本条数与占该月片段样本比例</summary><ul aria-label="各月片段末日采样质量">{quality.month_slice_ends.map(day => <li key={day.month}>{day.month} · {day.end_date}：{day.sample_posts == null ? '无已入库样本（未知，不是零微博）' : `${number(day.sample_posts)} 条样本 · 占该月片段 ${sampleShare(day.share_of_month)}`}</li>)}</ul></details>
      </div> : <div>此报告尚未提供采样质量字段；未把缺失统计当作0。</div>)}</details>
    </div>
    {!data ? error ? <ErrorState message={error} retry={() => setRetry(value => value + 1)} /> : <Loading text={`正在读取${SCOPES[scope]}和覆盖状态`} /> : <>
      <div className="annual-refresh" role="status">{data.campaign.status === 'running' ? '采集运行中，每15秒检查更新' : '采集未运行，不自动刷新；需要时点击“刷新样本”'} · {busy ? '正在读取' : '已显示快照'} · 统计快照生成 {new Date(data.generated_at).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })}（上海） · 任务：{STATUS[data.campaign.status] || data.campaign.status}</div>
      {error && <div className="notice" role="alert">读取失败，以下保留上次成功快照：{error}</div>}
      {data.warning && <div className="notice">{data.warning}</div>}
      {!data.cohort.available && <div className="notice" role="status">尚无有效的当前任务 ID。{scope === 'campaign' ? '当前范围无样本，不会回退为全部年度真实样本。' : '仍可查看全部年度真实样本；切换为仅本任务时不会使用其他样本。'}</div>}
      <p className="annual-scope-context">当前统计范围：<strong>{SCOPES[scope]}</strong> · 全部年度真实样本 {number(data.cohort.all_sample_posts)} 帖（本任务已观察 {number(data.cohort.current_campaign_posts)} / 其他真实帖 {number(data.cohort.other_real_posts)}）。覆盖矩阵与主队列请求不随样本范围改变。</p>
      <div className="window-counts annual-counts">
        <div>原表释义 / 唯一名称<strong>{data.catalog_count} / {data.unique_names}</strong></div>
        <div>所选范围去重真实帖子<strong>{number(data.summary.sample_posts)}</strong></div>
        <div>有样本日期 / 分析窗口<strong>{data.summary.days_with_samples} / {data.days}</strong></div>
        <div>本任务已观察 / 其他真实帖<strong>{number(data.summary.current_campaign_posts)} / {number(data.summary.other_real_posts)}</strong></div>
        <div>已检索关键词×月 / 计划<strong>{number(data.summary.requested_keyword_months)} / {number(data.summary.keyword_months)}</strong></div>
        <div>可见结束关键词×月<strong>{number(data.summary.visible_end_keyword_months)}</strong></div>
      </div>
      <p className="annual-note">{data.catalog_count}条释义全部保留，同名分别展示，不把重复释义累计为额外帖子。{data.query_plan_available ? `实际检索计划 ${data.campaign.query_count} 个查询词；查询词数不等于唯一名称数。` : '尚无实际检索计划，覆盖表仅按名称占位。'}旧样本不证明本任务覆盖；可见结束不是平台全量。</p>
      <div className="annual-controls">
        <label>对比指标<select aria-label="年度对比指标" value={metric} onChange={event => setMetric(event.target.value as Metric)}>{Object.entries(METRICS).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
        <label>时间粒度<select aria-label="年度时间粒度" value={grain} onChange={event => setGrain(event.target.value as Grain)}><option value="month">13个自然月切片</option><option value="day">365个上海自然日</option></select></label>
        <label className="annual-search">筛选释义<input aria-label="筛选年度释义" value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索名称、别名、释义…" /></label>
        <button className="button secondary small-button" onClick={() => exportJson(`memescope-weibo-20251026-20261025-${data.cohort.scope}.json`, data)}><Download size={14} />导出当前报告</button>
      </div>
      <div className="annual-selection-meta">选择最多6条释义对比（已选{selected.length}条）<button className="text-link" onClick={() => setSelectedIds([])}>清空选择</button></div>
      <div className="annual-selector" role="group" aria-label="选择年度对比释义">{filtered.map(item => <label key={item.id} title={item.current_meaning}><input type="checkbox" checked={selectedIds.includes(item.id)} disabled={!selectedIds.includes(item.id) && selectedIds.length >= 6} onChange={() => toggle(item.id)} /><span>{item.name}<small>原表行{item.provenance.row} · {number(item.matched_posts)}帖</small></span></label>)}{!filtered.length && <p>没有匹配释义。</p>}</div>
      <div className="annual-chart-header"><strong>{METRICS[metric]} · {SCOPES[scope]}</strong><span>{grain === 'month' ? '首月6天，末月25天' : '365日逐日轴'} · 空缺不连线、不插值</span></div>
      <details className="annual-denominators"><summary>月度样本分母与来源 · 当前范围：{SCOPES[scope]}</summary><ul aria-label="所选范围月度样本分母与来源构成">{data.months.map(month => <li key={month.month}><strong>{month.month} · {month.days}天</strong><span>样本分母 N={number(month.sample_posts)}{!month.sample_posts && '（无有效样本）'}</span><small>本任务已观察 {number(month.current_campaign_posts)} · 其他真实帖 {number(month.other_real_posts)}</small></li>)}</ul></details>
      {selected.length ? <Chart option={option} height={280} label={`${SCOPES[scope]}：年度多释义${METRICS[metric]}${grain === 'month' ? '月度' : '逐日'}对比，未知数据保留空缺`} /> : <EmptyState title="选择要对比的释义" message="上方勾选1至6项，可同时查看其真实样本变化。" />}
      <p className="annual-note">“—”表示该时段没有有效样本分母；0只表示当前样本内未命中，不代表微博零使用。曲线不是历史互动热度，也不计算无覆盖月份增速。已选：{selected.map(item => `${item.name}（行${item.provenance.row}）`).join('、') || '无'}。</p>
      <details className="annual-detail" open><summary>年度 / 月度数据表 · {filtered.length}条释义 · 当前指标：{METRICS[metric]}</summary>
        <div className="annual-table-scroll" role="region" aria-label="150条释义年度月度统计表" tabIndex={0}><table className="annual-table"><thead><tr><th>释义 / 原表行</th><th>年度含词帖</th><th>年度字面次数</th><th>年度每千帖</th>{data.months.map(month => <th key={month.month} title={`${month.start_date} 至 ${month.end_date}，${month.days}天`}>{month.month}<small>{month.days}天</small></th>)}</tr></thead><tbody>
          <tr className="annual-denominator"><th>样本分母 N</th><td>{number(data.summary.sample_posts)}</td><td>不累计释义</td><td>仅样本比例</td>{data.months.map(month => <td key={month.month}>{number(month.sample_posts)}</td>)}</tr>
          {filtered.map(item => <tr key={item.id}><th><button className="text-link" onClick={() => onMeme(item.id)} title={item.current_meaning}>{item.name}</button><small>原表行{item.provenance.row}</small></th><td>{number(item.matched_posts)}</td><td>{number(item.occurrences)}</td><td>{number(item.per_1000)}</td>{item.monthly.map(month => <td key={month.month}>{number(month[metric])}</td>)}</tr>)}
        </tbody></table></div>
      </details>
      <details className="annual-detail"><summary>检索覆盖矩阵 · 关键词 × 13月份（与样本数量分开）</summary><p className="annual-note">未检索 / 部分 / 受限或中断 / 可见结束。只有完整覆盖该月切片的已结束叶子区间并集，才记“可见结束”；拆分父任务不算完成。数字为已取页数，不是帖子数。</p>
        <div className="annual-table-scroll" role="region" aria-label="关键词月份检索覆盖表" tabIndex={0}><table className="annual-table"><thead><tr><th>实际查询词</th>{data.months.map(month => <th key={month.month}>{month.month}</th>)}</tr></thead><tbody>{data.coverage.map(row => <tr key={row.keyword}><th>{row.keyword}<small>{row.meme_ids.length}条释义</small></th>{row.months.map(cell => <td key={cell.month}><span className={`annual-coverage ${cell.status}`}>{COVERAGE[cell.status]}</span><small>{cell.pages}页</small></td>)}</tr>)}</tbody></table></div>
      </details>
      <AnnualMonthlyEvidence items={data.items} months={data.months} scope={scope} />
      <details className="annual-detail"><summary>已选释义的真实例帖与来源</summary><div className="annual-examples">{selected.map(item => <div key={item.id}><h3>{item.name} · 原表行{item.provenance.row}</h3><p className="annual-note">{item.current_meaning}</p>{item.examples.length ? item.examples.map(example => <article className="example-card" key={example.source_id}><div><time>{example.published_date_shanghai}（上海）</time><span className="neutral-tag">{example.current_campaign ? '本任务已观察' : '其他真实样本'}</span></div><p>{example.text}{example.text_truncated && '…（展示节选）'}</p><small>帖子ID {example.source_id} · 实际检索词：{example.query || '未记录'}</small>{safeUrl(example.url) ? <a href={safeUrl(example.url)} target="_blank" rel="noopener noreferrer">打开微博来源<ArrowUpRight size={13} /></a> : <small>无可验证来源链接</small>}</article>) : <p className="annual-note">暂无年度窗内真实例帖，定义仍保留。</p>}</div>)}</div></details>
      <details className="annual-detail"><summary>统计口径与完整性边界</summary><p className="annual-note">{data.methodology}</p><p className="annual-note">主队列请求 {number(data.campaign.request_count)} · 当前任务分片 {number(data.campaign.task_count)} · 时间未知排除 {number(data.summary.excluded.unknown_date || 0)} · 窗外排除 {number(data.summary.excluded.outside_window || 0)}。年度面板仅GET读取，不启动、恢复或排队采集。</p></details>
    </>}
  </section>
}
