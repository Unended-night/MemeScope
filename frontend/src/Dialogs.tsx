import Select from './Select'
import { useEffect, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowRight, Check, CircleStop, Clipboard, Database, ExternalLink, FileJson, FileUp, KeyRound, LoaderCircle, Play, RefreshCw, Settings2, ShieldCheck, Terminal, TriangleAlert } from 'lucide-react'
import { api, number, post, useApi } from './api'
import type { Config, CrawlerPlan, CrawlerStatus, ImportResult, Job, Platform, Status, WindowBatchResult, WindowPlan, WindowReport } from './types'
import { ErrorState, Loading, Modal, PLATFORMS, Success } from './ui'

const serviceAddress = (value: string) => value.trim().replace(/\/+$/, '')
function validServiceAddress(value: string) {
  if (!/^https?:\/\//i.test(value) || /[\s\\?#]/.test(value)) return false
  try {
    const url = new URL(value)
    return Boolean(url.hostname && !url.username && !url.password)
  } catch { return false }
}

export function SettingsDialog({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [retry, setRetry] = useState(0); const config = useApi<Config>('/config', retry)
  const [baseUrl, setBaseUrl] = useState(''); const [model, setModel] = useState(''); const [key, setKey] = useState('')
  const [savedConfig, setSavedConfig] = useState<Config | null>(null)
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<{ model: string; elapsed_ms: number; summary: string } | null>(null)
  const [saving, setSaving] = useState(false); const [error, setError] = useState(''); const [success, setSuccess] = useState(false)
  const active = useRef(true), inFlight = useRef(false)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  useEffect(() => { if (config.data) { setBaseUrl(config.data.base_url); setModel(config.data.model); setSavedConfig(config.data) } }, [config.data])
  const address = baseUrl.trim()
  const invalidAddress = Boolean(address && !validServiceAddress(address))
  const addressChanged = Boolean(savedConfig?.has_key && serviceAddress(savedConfig.base_url) !== serviceAddress(address))
  const reuseKey = Boolean(savedConfig?.has_key && !addressChanged)
  const busy = testing || saving
  const canSave = !busy && !config.loading && !config.error && Boolean(savedConfig && address && !invalidAddress && model.trim() && (!addressChanged || key.trim()))
  const canTest = canSave && Boolean(key.trim() || reuseKey)
  const payload = { base_url: address, model: model.trim(), ...(key.trim() ? { api_key: key.trim() } : {}) }
  const resetFeedback = () => { setSuccess(false); setTestResult(null); setError('') }
  const testConnection = async () => {
    if (!canTest || inFlight.current) return
    inFlight.current = true; setTesting(true); resetFeedback()
    try {
      const response = await post<{ model: string; elapsed_ms: number; summary: string }>('/config/test', payload)
      if (active.current) setTestResult(response)
    } catch (cause) { if (active.current) setError(cause instanceof Error ? cause.message : '连接测试失败') }
    finally { inFlight.current = false; if (active.current) setTesting(false) }
  }
  const save = async () => {
    if (!canSave || inFlight.current) return
    inFlight.current = true; setSaving(true); resetFeedback()
    try {
      const response = await post<Config>('/config', payload)
      if (active.current) {
        setBaseUrl(response.base_url); setModel(response.model); setKey(''); setSavedConfig(response); setSuccess(true); onSaved()
      }
    } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '保存失败') }
    finally { inFlight.current = false; if (active.current) setSaving(false) }
  }
  return <Modal title="模型与 API 设置" subtitle="配置用于语境分析的模型服务。" onClose={() => { if (!inFlight.current || testing) onClose() }}>
    <div className="modal-body model-settings-body">{config.loading ? <Loading /> : config.error || !config.data ? <ErrorState message={config.error || '未读取到配置，请重新连接。'} retry={() => setRetry(retry + 1)} /> : <>
      <form className="model-settings" onSubmit={event => { event.preventDefault(); void save() }}>
        <label className="field"><span>服务地址 <small>BASE URL</small></span>
          <input type="url" required disabled={busy} value={baseUrl} aria-invalid={invalidAddress} onChange={event => {
            const next = event.target.value
            if (serviceAddress(next) !== serviceAddress(baseUrl)) setKey('')
            setBaseUrl(next); resetFeedback()
          }} placeholder="https://ark.cn-beijing.volces.com/api/v3/responses" autoComplete="url" spellCheck={false} />
          <p className={invalidAddress ? 'invalid-address' : ''}>{invalidAddress ? '请填写 HTTP(S) 地址，不含用户信息、查询参数或片段。' : '填写火山方舟 Responses API 地址。'}</p>
        </label>
        <label className="field"><span>模型名称 <small>MODEL</small></span><input required disabled={busy} value={model} onChange={event => { setModel(event.target.value); resetFeedback() }} placeholder="模型 ID 或推理接入点 ID" autoComplete="off" spellCheck={false} /></label>
        <label className="field"><span><KeyRound size={14} />API 密钥 <small>{addressChanged ? '地址已更改，请重新填写' : reuseKey ? '已保存 · 留空保持不变' : 'API KEY'}</small></span><input type="password" disabled={busy} required={addressChanged} value={key} onChange={event => { setKey(event.target.value); resetFeedback() }} placeholder={reuseKey ? '••••••••' : '输入 API 密钥'} autoComplete="new-password" /></label>
        <p className="config-hint"><ShieldCheck size={15} /><span>{!reuseKey && !key.trim() ? addressChanged ? '新地址不能沿用已保存的密钥。' : '未填写密钥时只能保存地址和模型，无法测试或调用模型。' : '测试连接会向上方服务发送固定例句，不会保存配置。'}</span></p>
        {success && <Success>{savedConfig?.configured ? '配置已保存。' : '已保存地址和模型，仍需填写 API 密钥。'}</Success>}
        {testResult && <div className="config-test-result" role="status"><strong>调用成功 · {testResult.model} · {(testResult.elapsed_ms / 1000).toFixed(2)} 秒</strong><p>固定例句：伞兵部队正在进行跳伞训练。</p><p>{testResult.summary}</p></div>}
        {error && <div className="notice error-notice" role="alert"><TriangleAlert size={17} /><span>{error}</span></div>}
        <div className="modal-footer">
          <button type="button" className="button secondary" disabled={saving} onClick={onClose}>关闭</button>
          <button type="button" className="button secondary" disabled={!canTest} onClick={() => void testConnection()}>{testing ? '测试中…' : '测试连接'}</button>
          <button type="submit" className="button primary" disabled={!canSave}>{saving ? <LoaderCircle size={16} className="spin" /> : <Check size={16} />}{saving ? '保存中…' : '保存配置'}</button>
        </div>
      </form>
    </>}</div>
  </Modal>
}
const terminalStates = new Set(['completed', 'succeeded', 'success', 'failed', 'stopped', 'cancelled', 'canceled', 'timeout', 'finished', 'error', 'login_ready', 'risk_stopped', 'interrupted', 'transport_interrupted'])
const stateNames: Record<string, string> = { pending: '等待启动', queued: '排队中', starting: '启动中', running: '正在采集', waiting_login: '等待微博登录', login_ready: '微博登录已就绪', risk_stopped: '风控已停止 / 暂停', interrupted: '任务已中断', transport_interrupted: '网络中断 · 待复核', stopping: '正在停止', completed: '采集完成', succeeded: '采集完成', success: '采集完成', failed: '采集失败', stopped: '已停止', cancelled: '已取消', canceled: '已取消', timeout: '已超时', finished: '已结束', error: '发生错误' }
const planStateNames = { pending: '待采集', covered: '已有试采样本', review: '需人工核查' }
const jobStateName = (job: Job) => job.collection_mode === 'window' && terminalStates.has(job.status) && ['completed', 'succeeded', 'success'].includes(job.status) ? '本批次已结束' : job.purpose === 'login' && job.status === 'running' ? '正在登录微博' : stateNames[job.status] || job.status
export function DataDialog({ onClose, onChanged }: { onClose: () => void; onChanged: () => void }) {
  const [tab, setTab] = useState<'import' | 'crawler' | 'window'>('import')
  const [refresh, setRefresh] = useState(0)
  const status = useApi<Status>('/status', refresh)
  const crawler = useApi<CrawlerStatus>('/crawler/status', refresh)
  const [platform, setPlatform] = useState<Platform>('wb')
  const plan = useApi<CrawlerPlan>(tab === 'crawler' && platform === 'wb' ? '/crawler/plan?limit=30&platform=wb' : null, refresh)
  const [format, setFormat] = useState<'json' | 'jsonl' | 'csv'>('json')
  const [content, setContent] = useState(''); const [filename, setFilename] = useState('')
  const [keywords, setKeywords] = useState(''); const [maxNotes, setMaxNotes] = useState(1)
  const [riskAcknowledged, setRiskAcknowledged] = useState(false)
  const keywordInvalid = /[,，\r\n]/.test(keywords)
  const maxPosts = platform === 'wb' ? 3 : 30
  const [busy, setBusy] = useState(false); const [error, setError] = useState('')
  const [result, setResult] = useState<ImportResult | null>(null)
  const [job, setJob] = useState<Job | null>(null); const [pollRound, setPollRound] = useState(0)
  const [pollError, setPollError] = useState(''); const [polling, setPolling] = useState(false); const [attempts, setAttempts] = useState(0)
  const active = useRef(true); const notified = useRef(new Set<string>()); const fileInput = useRef<HTMLInputElement>(null)
  const onChangedRef = useRef(onChanged); onChangedRef.current = onChanged
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  useEffect(() => {
    if (crawler.data?.jobs?.length && !job) {
      const jobs = crawler.data.jobs
      const running = jobs.find(item => item.collection_mode !== 'window' && !terminalStates.has(item.status))
      if (running) setJob(running)
    }
  }, [crawler.data, job])
  const jobId = job?.id; const jobTerminal = job ? terminalStates.has(job.status) : true
  useEffect(() => {
    if (!jobId || jobTerminal) { setPolling(false); return }
    let canceled = false; let timer = 0; let count = 0
    const controller = new AbortController(); setPolling(true); setAttempts(0); setPollError('')
    const tick = async () => {
      count += 1; if (!canceled) setAttempts(count)
      try {
        const response = await api<Job>(`/crawler/jobs/${encodeURIComponent(jobId)}`, { signal: controller.signal })
        if (canceled) return
        setJob(response); setPollError('')
        if (terminalStates.has(response.status)) {
          setPolling(false)
          if (!notified.current.has(response.id)) { notified.current.add(response.id); onChangedRef.current(); setRefresh(value => value + 1) }
          return
        }
      } catch (err) { if (canceled) return; setPollError(err instanceof Error ? err.message : '任务读取失败') }
      if (count >= 24) { if (!canceled) setPolling(false); return }
      timer = window.setTimeout(() => void tick(), Math.min(10000, 1500 * 1.45 ** Math.min(count, 8)))
    }
    timer = window.setTimeout(() => void tick(), 1000)
    return () => { canceled = true; window.clearTimeout(timer); controller.abort() }
  }, [jobId, jobTerminal, pollRound])
  const importData = async () => {
    setBusy(true); setError(''); setResult(null)
    try { const response = await post<ImportResult>('/import', { platform, content, format }); if (active.current) { setResult(response); onChanged(); setRefresh(value => value + 1) } } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '导入失败') } finally { if (active.current) setBusy(false) }
  }
  const loadFile = async (file?: File) => {
    if (!file) return
    if (file.size > 10 * 1024 * 1024) { setError('单次上传限制 10 MB，请拆分后再导入。'); return }
    try { const text = await file.text(); if (active.current) { setContent(text); setFilename(file.name); setError(''); setResult(null); const extension = file.name.split('.').pop()?.toLowerCase(); if (extension === 'csv' || extension === 'jsonl' || extension === 'json') setFormat(extension) } } catch { if (active.current) setError('无法读取文件，请检查编码，推荐 UTF-8。') }
  }
  const jobActive = Boolean(job && !terminalStates.has(job.status))
  const login = async () => {
    if (busy || jobActive || platform !== 'wb') return
    setBusy(true); setError(''); setPollError('')
    try { const response = await post<{ job: Job }>('/crawler/login', { platform: 'wb' }); if (active.current) { setJob(response.job); setPollRound(value => value + 1); setRefresh(value => value + 1) } } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '登录启动失败') } finally { if (active.current) setBusy(false) }
  }
  const start = async () => {
    if (busy || jobActive || platform !== 'wb') return
    if (!riskAcknowledged) { setError('请先明确确认自动采集的账号风险。'); return }
    if (!keywords.trim() || keywordInvalid) { setError('每次只能填写一个关键词，不可使用逗号或换行批量提交。'); return }
    setBusy(true); setError(''); setPollError('')
    try { const response = await post<{ job: Job }>('/crawler/start', { platform: 'wb', keywords: keywords.trim(), max_notes: Math.min(3, Math.max(1, Math.trunc(maxNotes) || 1)), risk_acknowledged: riskAcknowledged }); if (active.current) { setJob(response.job); setPollRound(value => value + 1); setRefresh(value => value + 1) } } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '启动失败') } finally { if (active.current) setBusy(false) }
  }
  const stop = async () => {
    if (!job) return
    setBusy(true); setError('')
    try { await post(`/crawler/jobs/${encodeURIComponent(job.id)}/stop`, {}); const updated = await api<Job>(`/crawler/jobs/${encodeURIComponent(job.id)}`); if (active.current) { setJob(updated); setPollRound(value => value + 1); setRefresh(value => value + 1) } } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '停止失败') } finally { if (active.current) setBusy(false) }
  }
  return <Modal title="连接你的研究语料" subtitle="导入已有内容，或启动真实采集。所有统计均基于后端实际数据。" onClose={onClose} wide>
    <div className="modal-tabs" role="tablist" aria-label="数据管理方式"><button role="tab" aria-selected={tab === 'import'} className={tab === 'import' ? 'active' : ''} onClick={() => { setTab('import'); setError('') }}><FileUp size={17} />内容导入</button><button role="tab" aria-selected={tab === 'crawler'} className={tab === 'crawler' ? 'active' : ''} onClick={() => { setTab('crawler'); setError('') }}><Database size={17} />真实数据采集</button><button role="tab" aria-selected={tab === 'window'} className={tab === 'window' ? 'active' : ''} onClick={() => { setTab('window'); setError('') }}><Clipboard size={17} />时间窗频次测试</button><button className="icon-button" onClick={() => setRefresh(value => value + 1)} aria-label="刷新数据状态"><RefreshCw size={16} /></button></div>
    <div className="modal-body"><div className="data-overview"><div><Database size={17} /><span>真实帖子<strong>{number(status.data?.real_posts)}</strong></span></div><div><Clipboard size={17} /><span>真实评论<strong>{number(status.data?.real_comments)}</strong></span></div><div><FileJson size={17} /><span>梗词目录<strong>{number(status.data?.catalog_count)}</strong></span></div></div>
      {status.error && <div className="notice error-notice" role="alert">{status.error}</div>}
      {tab !== 'window' && <div className="platform-picker"><span className="field-caption">语料来源</span><div>{(Object.entries(PLATFORMS) as [Platform, string][]).map(([id, name]) => <button key={id} className={platform === id ? 'active' : ''} onClick={() => { setPlatform(id); if (id === 'wb') setMaxNotes(value => Math.min(3, value)); setRiskAcknowledged(false) }} aria-pressed={platform === id}>{name}{tab === 'crawler' && id !== 'wb' ? '（本轮不可采集）' : ''}</button>)}</div></div>}
      {tab === 'window' ? <WindowFrequencyPanel onChanged={() => { onChangedRef.current(); setRefresh(value => value + 1) }} revision={refresh} otherJobActive={jobActive || Boolean(crawler.data?.jobs?.some(item => !terminalStates.has(item.status)))} /> : tab === 'import' ? <div role="tabpanel"><div className="upload-zone" onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); void loadFile(event.dataTransfer.files[0]) }}><span className="upload-icon"><FileUp size={26} /></span><h3>{filename || '把语料文件放到这里'}</h3><p>JSON、JSONL 或 CSV · UTF-8 编码 · 最大 10 MB</p><button className="button secondary small-button" onClick={() => fileInput.current?.click()}>选择本地文件<ArrowDownToLine size={14} /></button><input ref={fileInput} type="file" accept=".json,.jsonl,.csv,.txt" className="sr-only" onChange={event => void loadFile(event.target.files?.[0])} /></div>
        <div className="import-content-header"><label htmlFor="import-content"><Clipboard size={14} />或直接粘贴内容</label><Select value={format} onChange={event => setFormat(event.target.value as typeof format)} aria-label="内容格式"><option value="json">JSON</option><option value="jsonl">JSONL</option><option value="csv">CSV</option></Select></div>
        <textarea id="import-content" className="code-textarea" rows={6} value={content} onChange={event => { setContent(event.target.value); setResult(null) }} spellCheck={false} placeholder={format === 'csv' ? 'text,url,published_at\n"一条真实帖子内容","https://example.com/post","2026-10-01"' : format === 'jsonl' ? '{"text":"一条真实帖子内容","url":"https://example.com/post"}\n{"text":"另一条真实帖子内容"}' : '[\n  {"text": "一条真实帖子内容", "published_at": "2026-10-01", "url": "https://example.com/post"}\n]'} />
        <div className="notice"><ShieldCheck size={16} /><span>仅上传文件文本，不向后端传递任意本地路径。请确保有权使用语料；示例占位内容不会自动导入。</span></div>
        {result && <ImportSummary result={result} />}
        <div className="modal-footer"><span className="tiny muted">{number(content.length)} 字符 · 导入后更新真实统计</span><button className="button primary" disabled={busy || !content.trim()} onClick={() => void importData()}>{busy ? <LoaderCircle className="spin" size={16} /> : <FileUp size={16} />}{busy ? '正在导入…' : '导入内容'}<ArrowRight size={15} /></button></div>
      </div> : <div role="tabpanel"><div className={`crawler-status ${crawler.data?.ready ? 'ready' : ''}`}><span className="status-icon"><Terminal size={23} /></span><div><strong>{crawler.loading ? '正在检查采集环境' : crawler.data?.ready ? '采集环境已就绪' : crawler.data?.installed ? '已检测到采集器，等待就绪' : '尚未检测到可用采集器'}</strong><p>{crawler.error || crawler.data?.message || '服务端将检查官方采集器环境。'}</p></div><span className={`connection-dot ${!crawler.data?.ready ? 'offline' : ''}`} /></div>
        <div className="notice warning-notice"><TriangleAlert size={17} /><span>本轮仅开放微博采集，其他平台暂不可采集。建议先试 1 条帖子、每条最多 3 条评论；触发验证码、限流或风控时停止 / 暂停，不自动重试。</span></div>
        {platform === 'wb' ? <>
          <section className="job-panel crawler-plan" aria-label="前 30 行微博采集计划"><div className="job-header"><strong><Clipboard size={16} />前 30 行微博采集计划</strong><button className="text-link" onClick={() => setRefresh(value => value + 1)}><RefreshCw size={13} />刷新计划</button></div><p>请选择关键词手动填入，标记为需核查的词请先查看原因。</p>
            {plan.loading ? <Loading /> : plan.error ? <ErrorState message={plan.error} retry={() => setRefresh(value => value + 1)} /> : plan.data ? <><p className="tiny muted">来源行数 {number(plan.data.source_count)} · 去重关键词 {number(plan.data.unique_keywords)} · 保留帖子上限 {number(plan.data.limits.max_posts)} · 每帖评论上限 {number(plan.data.limits.max_comments)} · 请求间隔 {number(plan.data.limits.request_interval_seconds)} 秒 · 任务间隔至少 {number(plan.data.limits.min_job_gap_seconds)} 秒</p>{plan.data.warning && <div className="notice warning-notice"><TriangleAlert size={16} /><span>{plan.data.warning}</span></div>}<ul>{plan.data.items.map((item, index) => <li key={`${item.keyword}-${index}`}><strong>{item.keyword}</strong> · 来源行 {item.source_rows.join('、') || '—'} · {planStateNames[item.status]}<p className="tiny muted">{item.reason}</p>{item.status !== 'covered' && <button className="button secondary small-button" disabled={busy || jobActive} onClick={() => { setKeywords(item.keyword); setError('') }}>填入关键词</button>}</li>)}</ul>{!plan.data.items.length && <p>当前计划没有可展示的关键词。</p>}</> : null}
          </section>
          <div className="crawler-start-row"><span className="tiny muted">请在独立浏览器中登录微博。登录后确认账号风险，再手动开始采集。</span><button className="button secondary" disabled={busy || jobActive} onClick={() => void login()}><KeyRound size={16} />登录微博</button></div>
        </> : <div className="notice"><CircleStop size={17} /><span>{PLATFORMS[platform]} 本轮暂不可采集；可继续导入已有语料。</span></div>}
        <div className="crawler-fields"><label className="field"><span>搜索关键词（单个）</span><input value={keywords} onChange={event => setKeywords(event.target.value)} maxLength={300} placeholder="填写一个要采集的关键词，不使用逗号" aria-invalid={keywordInvalid} /><p>{keywordInvalid ? '每次只能填写一个关键词，不可使用逗号或换行批量提交。' : '填入后请核对关键词，再手动启动任务。'}</p></label><label className="field"><span>保留帖子上限</span><input type="number" min={1} max={maxPosts} step={1} value={maxNotes} onChange={event => setMaxNotes(Math.min(maxPosts, Math.max(1, Math.trunc(Number(event.target.value)) || 1)))} /><p>{platform === 'wb' ? '微博上限 3 条，建议先保留 1 条帖子、每条最多 3 条评论。' : '其他平台保留 1–30 条设置，但本轮不可采集。'}一次 API 分页可能返回更多帖子，但未选中的帖子不会额外请求评论。</p></label></div>
        <label className="notice warning-notice"><input type="checkbox" checked={riskAcknowledged} onChange={event => setRiskAcknowledged(event.target.checked)} /><span>自动采集可能触发验证码、限流或账号处罚。</span></label>
        <div className="crawler-start-row"><span className="tiny muted">每次采集一个关键词，完成后刷新统计。</span><button className="button primary" disabled={busy || platform !== 'wb' || !riskAcknowledged || !keywords.trim() || keywordInvalid || jobActive} onClick={() => void start()}>{busy ? <LoaderCircle className="spin" size={16} /> : <Play size={16} />}开始真实采集</button></div>
        {crawler.data?.jobs?.length ? <label className="field job-selection"><span>查看任务</span><Select value={job?.id || ''} onChange={event => { const selected = crawler.data?.jobs?.find(item => item.id === event.target.value); if (selected) { setJob(selected); setPollRound(value => value + 1) } }}><option value="">选择一个已有任务</option>{crawler.data.jobs.map(item => <option key={item.id} value={item.id}>{item.id.slice(0, 8)} · {item.purpose === 'login' ? '登录' : '采集'} · {jobStateName(item)} · {item.keywords}</option>)}</Select></label> : null}
        {job && <div className="job-panel"><div className="job-header"><strong><Terminal size={16} />{job.purpose === 'login' ? '登录任务 · ' : '采集任务 · '}{jobStateName(job)}</strong><span>{job.id.slice(0, 12)}</span>{!terminalStates.has(job.status) && <button className="button secondary small-button" disabled={busy} onClick={() => void stop()}><CircleStop size={14} />停止 / 暂停任务</button>}</div><p>{job.message}</p>{job.status === 'login_ready' && <div className="notice"><ShieldCheck size={16} /><span>登录任务已结束，未执行搜索或采集。请核对风险并手动启动单个关键词。</span></div>}{job.status === 'risk_stopped' && <div className="notice warning-notice"><CircleStop size={16} /><span>因验证码、限流或其他风控信号已停止 / 暂停；不会自动重试或继续采集。请先检查日志与账号状态，不要反复启动。</span></div>}{job.status === 'interrupted' && <div className="notice warning-notice"><CircleStop size={16} /><span>任务已中断，自动刷新已停止；不会自动重启，请核对服务端状态。</span></div>}<pre className="job-log" aria-label={job.purpose === 'login' ? '微博登录任务日志' : '采集任务日志'}>{job.log?.length ? job.log.slice(-70).join('\n') : '等待采集器输出日志…'}</pre><div className="job-poll-state"><span>{polling ? `有限退避刷新中 · 第 ${attempts}/24 次` : terminalStates.has(job.status) ? '任务已结束，自动刷新已停止' : '自动刷新已达上限，任务状态以服务端为准'}</span><button className="text-link" onClick={() => { setPollRound(value => value + 1); void api<Job>(`/crawler/jobs/${encodeURIComponent(job.id)}`).then(value => { if (active.current) setJob(value) }).catch(err => { if (active.current) setPollError(err.message) }) }}><RefreshCw size={13} />{!polling && !terminalStates.has(job.status) ? '继续刷新' : '刷新状态'}</button></div>{pollError && <div className="notice error-notice">{pollError}</div>}{job.import_result && <ImportSummary result={job.import_result} />}</div>}
        {!job && <div className="crawler-empty"><Settings2 size={18} /><span>只有点击“登录微博”或“开始真实采集”才会创建相应任务；计划与确认框不会创建任务。</span><a href="https://github.com/NanmiCoder/MediaCrawler" target="_blank" rel="noopener noreferrer">官方采集器<ExternalLink size={12} /></a></div>}
      </div>}
      {error && <div className="notice error-notice" role="alert"><TriangleAlert size={17} />{error}</div>}
    </div>
  </Modal>
}
const WINDOW_TIME_ZONE = 'Asia/Shanghai'
export function windowDefaultDates(now = new Date()) {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: WINDOW_TIME_ZONE, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now)
  const part = (name: string) => parts.find(item => item.type === name)?.value || ''
  const today = `${part('year')}-${part('month')}-${part('day')}`
  const day = new Date(`${today}T00:00:00Z`)
  const end = new Date(day.getTime() - 86400000).toISOString().slice(0, 10)
  const start = new Date(day.getTime() - 30 * 86400000).toISOString().slice(0, 10)
  return { start, end }
}
export function validWindowDates(start: string, end: string, latest = windowDefaultDates().end) {
  const valid = (value: string) => /^\d{4}-\d{2}-\d{2}$/.test(value) && !value.startsWith('0000-') && Number.isFinite(Date.parse(`${value}T00:00:00Z`)) && new Date(`${value}T00:00:00Z`).toISOString().slice(0, 10) === value
  return valid(start) && valid(end) && start <= end && end <= latest && (Date.parse(`${end}T00:00:00Z`) - Date.parse(`${start}T00:00:00Z`)) / 86400000 < 366
}
const campaignStateNames: Record<WindowReport['status'], string> = { ready: '待手动启动批次', running: '本批次运行中', budget_paused: '本批预算用尽 · 可续页', visible_results_ended: '可见结果列表已结束', review: '需人工核查', risk_stopped: '风控已停止 · 不自动重试', transport_interrupted: '网络中断 · 待复核' }
const windowQueryStateNames: Record<string, string> = { pending: '未检索', in_progress: '已检索部分页', visible_end: '可见结果已结束', repeat_stopped: '遇到重复页，已停止', unusable_response: '响应不可用 · 需核查', request_unconfirmed: '请求未确认 · 不重试' }
const unknownNumber = (value: number | null | undefined) => value == null ? '—/未知' : number(value)

export function WindowFrequencyPanel({ onChanged, revision = 0, otherJobActive = false }: { onChanged: () => void; revision?: number; otherJobActive?: boolean }) {
  const defaults = windowDefaultDates()
  const [startDate, setStartDate] = useState(defaults.start); const [endDate, setEndDate] = useState(defaults.end)
  const [riskAcknowledged, setRiskAcknowledged] = useState(false); const [refresh, setRefresh] = useState(0)
  const [selectedId, setSelectedId] = useState(''); const [campaign, setCampaign] = useState<WindowReport | null>(null)
  const [job, setJob] = useState<Job | null>(null); const [busy, setBusy] = useState(false); const [error, setError] = useState('')
  const [polling, setPolling] = useState(false); const [attempts, setAttempts] = useState(0); const [pollRound, setPollRound] = useState(0); const [pollError, setPollError] = useState('')
  const [reportWatching, setReportWatching] = useState(false); const [reportChecks, setReportChecks] = useState(0); const [reportWatchError, setReportWatchError] = useState('')
  const reportRequestVersion = useRef(0); const reportSeedVersion = useRef(0)
  const active = useRef(true); const inFlight = useRef(false); const notified = useRef(new Set<string>())
  const onChangedRef = useRef(onChanged); onChangedRef.current = onChanged
  const datesValid = validWindowDates(startDate, endDate, defaults.end)
  const planPath = datesValid ? `/crawler/window-plan?limit=30&start_date=${startDate}&end_date=${endDate}` : null
  const plan = useApi<WindowPlan>(planPath, refresh + revision)
  const list = useApi<{ campaigns: WindowReport[] }>('/crawler/windows', refresh + revision)
  const report = useApi<WindowReport>(selectedId ? `/crawler/windows/${encodeURIComponent(selectedId)}` : null, refresh + revision)
  const latestJobId = campaign?.jobs?.[campaign.jobs.length - 1]
  const jobRead = useApi<Job>(latestJobId ? `/crawler/jobs/${encodeURIComponent(latestJobId)}` : null, refresh + revision)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  useEffect(() => { if (!selectedId && list.data?.campaigns.length) setSelectedId((list.data.campaigns.find(item => item.status === 'running') || list.data.campaigns[0]).id) }, [list.data, selectedId])
  useEffect(() => { reportSeedVersion.current = ++reportRequestVersion.current }, [selectedId, refresh, revision])
  useEffect(() => { if (report.data?.id === selectedId && reportSeedVersion.current === reportRequestVersion.current) setCampaign(report.data) }, [report.data, selectedId])
  useEffect(() => { if (jobRead.data?.id === latestJobId) setJob(jobRead.data) }, [jobRead.data, latestJobId])
  const jobId = job?.id; const jobTerminal = job ? terminalStates.has(job.status) : true
  const jobActive = Boolean(job && !jobTerminal)
  useEffect(() => {
    if (!jobId || jobTerminal || !selectedId) { setPolling(false); return }
    let canceled = false; let timer = 0; let count = 0
    const controller = new AbortController(); setPolling(true); setAttempts(0); setPollError('')
    const tick = async () => {
      count += 1; if (!canceled) setAttempts(count)
      try {
        const nextJob = await api<Job>(`/crawler/jobs/${encodeURIComponent(jobId)}`, { signal: controller.signal })
        if (canceled) return
        setPollError(''); setJob(nextJob)
        if (terminalStates.has(nextJob.status)) {
          setPolling(false)
          if (!notified.current.has(nextJob.id)) { notified.current.add(nextJob.id); onChangedRef.current(); setRefresh(value => value + 1) }
          return
        }
      } catch (err) { if (canceled) return; setPollError(err instanceof Error ? err.message : '批次状态读取失败') }
      if (count >= 24) { if (!canceled) setPolling(false); return }
      timer = window.setTimeout(() => void tick(), Math.min(10000, 1500 * 1.45 ** Math.min(count, 8)))
    }
    timer = window.setTimeout(() => void tick(), 1000)
    return () => { canceled = true; window.clearTimeout(timer); controller.abort() }
  }, [jobId, jobTerminal, selectedId, pollRound])
  useEffect(() => {
    if (!selectedId) { setReportWatching(false); return }
    let canceled = false; let timer = 0; let deadlineTimer = 0; let count = 0
    const controller = new AbortController()
    setReportWatching(true); setReportChecks(0); setReportWatchError('')
    const finish = () => { canceled = true; window.clearTimeout(timer); window.clearTimeout(deadlineTimer); controller.abort(); setReportWatching(false) }
    const tick = async () => {
      if (canceled) return
      count += 1; setReportChecks(count)
      const version = ++reportRequestVersion.current
      try {
        const next = await api<WindowReport>(`/crawler/windows/${encodeURIComponent(selectedId)}`, { signal: controller.signal })
        if (canceled) return
        if (version === reportRequestVersion.current && next.id === selectedId) { setCampaign(next); setReportWatchError('') }
      } catch (err) { if (!canceled && version === reportRequestVersion.current) setReportWatchError(err instanceof Error ? err.message : '时间窗报告读取失败') }
      if (canceled) return
      if (count >= 720) { finish(); return }
      timer = window.setTimeout(() => void tick(), 15000)
    }
    timer = window.setTimeout(() => void tick(), 15000)
    deadlineTimer = window.setTimeout(finish, 3 * 60 * 60 * 1000)
    return () => { canceled = true; window.clearTimeout(timer); window.clearTimeout(deadlineTimer); controller.abort() }
  }, [selectedId])
  const matchingPlan = Boolean(plan.data && plan.data.start_date === startDate && plan.data.end_date === endDate && plan.data.source_count > 0 && plan.data.query_count > 0)
  const blocked = busy || inFlight.current || otherJobActive || jobActive || campaign?.status === 'running' || Boolean(list.data?.campaigns.some(item => item.id === campaign?.id ? campaign.status === 'running' : item.status === 'running'))
  const resumeReadBlocked = report.loading || Boolean(report.error) || jobRead.loading || Boolean(jobRead.error) || list.loading || Boolean(list.error)
  const canResume = Boolean(campaign && ['ready', 'budget_paused'].includes(campaign.status))
  const createBatch = async () => {
    if (blocked || inFlight.current) return
    if (!riskAcknowledged || !datesValid || !matchingPlan || plan.loading || plan.error || list.loading || list.error) { setError('请先确认账号风险、有效的完整日日期与预览计划。'); return }
    inFlight.current = true; setBusy(true); setError(''); setPollError('')
    try {
      const response = await post<WindowBatchResult>('/crawler/windows', { limit: 30, start_date: startDate, end_date: endDate, risk_acknowledged: true })
      if (active.current) { setSelectedId(response.campaign.id); setCampaign(response.campaign); setJob(response.job); setRiskAcknowledged(false); setPollRound(value => value + 1); onChangedRef.current() }
    } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '创建批次失败') } finally { inFlight.current = false; if (active.current) setBusy(false) }
  }
  const resumeBatch = async () => {
    if (blocked || inFlight.current) return
    if (!riskAcknowledged || !datesValid || resumeReadBlocked || !canResume || !campaign || campaign.id !== selectedId || !validWindowDates(campaign.start_date, campaign.end_date, defaults.end)) { setError('请确认风险与日期，并选择可手动继续的时间窗。'); return }
    inFlight.current = true; setBusy(true); setError(''); setPollError('')
    try {
      const response = await post<WindowBatchResult>(`/crawler/windows/${encodeURIComponent(campaign.id)}/resume`, { risk_acknowledged: true })
      if (active.current) { reportRequestVersion.current += 1; setCampaign(response.campaign); setJob(response.job); setRiskAcknowledged(false); setPollRound(value => value + 1); onChangedRef.current() }
    } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '继续批次失败') } finally { inFlight.current = false; if (active.current) setBusy(false) }
  }
  const stopBatch = async () => {
    if (!jobActive || !job || busy || inFlight.current) return
    inFlight.current = true; setBusy(true); setError('')
    try { await post(`/crawler/jobs/${encodeURIComponent(job.id)}/stop`, {}); if (active.current) { setRefresh(value => value + 1); setPollRound(value => value + 1) } } catch (err) { if (active.current) setError(err instanceof Error ? err.message : '停止失败') } finally { inFlight.current = false; if (active.current) setBusy(false) }
  }
  const refreshOnly = () => { setRefresh(value => value + 1); setPollRound(value => value + 1) }
  return <section className="window-frequency" role="tabpanel" aria-label="时间窗频次测试">
    <div className="job-header"><strong><Clipboard size={16} />时间窗频次测试 · 仅微博</strong><button className="text-link" onClick={refreshOnly}><RefreshCw size={13} />刷新预览与报告（仅 GET）</button></div>
    <p>按原始梗词目录前 30 行生成主词去重查询；默认最近 30 个完整日（{WINDOW_TIME_ZONE}），不含今天。直接搜索主词，按客户端解析的发表日期筛选帖子。</p>
    <div className="notice warning-notice"><TriangleAlert size={17} /><span>每次手动启动一个批次，最多 12 次采集 API 请求，请求间隔至少 15 秒。任务间隔至少 60 秒，每日最多 30 个任务，与试采共享限制。</span></div>
    <div className="crawler-fields window-dates"><label className="field"><span>开始日期（含）</span><input type="date" aria-label="时间窗开始日期" value={startDate} max={endDate || defaults.end} onChange={event => { setStartDate(event.target.value); setRiskAcknowledged(false); setError('') }} /></label><label className="field"><span>结束日期（含，不含今天）</span><input type="date" aria-label="时间窗结束日期" value={endDate} min={startDate} max={defaults.end} onChange={event => { setEndDate(event.target.value); setRiskAcknowledged(false); setError('') }} /></label></div>
    {!datesValid && <div className="notice error-notice" role="alert">请选择有效日期：开始不晚于结束，结束不晚于 {defaults.end}（{WINDOW_TIME_ZONE} 的昨日），最多 366 个完整日。日期无效时不读取计划，也不能启动或继续。</div>}
    <section className="job-panel window-plan" aria-label="时间窗纯预览计划"><h3>原始前 30 行 · 纯预览</h3>
      {plan.loading ? <Loading /> : plan.error ? <ErrorState message={plan.error} retry={refreshOnly} /> : plan.data ? <>
        <p className="tiny muted">{plan.data.start_date} — {plan.data.end_date} · {plan.data.time_zone} · 来源行数 {number(plan.data.source_count)} · 主词查询数 {number(plan.data.query_count)}</p>
        {plan.data.warning && <div className="notice warning-notice"><TriangleAlert size={16} /><span>{plan.data.warning}</span></div>}
        <div className="window-table-scroll" tabIndex={0} role="region" aria-label="主词预览表，可横向滚动"><table className="window-table"><thead><tr><th scope="col">字面主词</th><th scope="col">原始来源行</th><th scope="col">本轮未搜索的别名</th></tr></thead><tbody>{plan.data.queries.map((query, index) => <tr key={`${query.keyword}-${index}`}><th scope="row">{query.keyword}</th><td>{query.source_rows.join('、') || '—/未知'}</td><td>{query.aliases_omitted.length ? `别名未搜索：${query.aliases_omitted.join('、')}` : '无额外别名'}</td></tr>)}</tbody></table></div>
      </> : <p>有效日期后才可读取纯预览。预览、刷新及勾选风险确认都不会创建或继续任务。</p>}
    </section>
    <label className="notice warning-notice window-consent"><input type="checkbox" aria-label="确认时间窗采集账号风险" checked={riskAcknowledged} onChange={event => setRiskAcknowledged(event.target.checked)} /><span>我确认自动采集可能触发验证码、限流或账号处罚；仅授权此次手动点击的一个批次。</span></label>
    <div className="crawler-start-row"><span className="tiny muted">本批次保存帖子及互动快照，评论正文另行采集。</span><button className="button primary" disabled={blocked || !riskAcknowledged || !datesValid || !matchingPlan || plan.loading || Boolean(plan.error) || list.loading || Boolean(list.error)} onClick={() => void createBatch()}>{busy ? <LoaderCircle className="spin" size={16} /> : <Play size={16} />}创建并启动一个批次</button></div>
    {list.error && <ErrorState message={list.error} retry={refreshOnly} />}
    <label className="field job-selection"><span>查看已有时间窗（仅 GET）</span><Select aria-label="选择已有时间窗" value={selectedId} disabled={busy || jobActive} onChange={event => { if (event.target.value === selectedId) return; setSelectedId(event.target.value); setCampaign(null); setJob(null); setRiskAcknowledged(false); setError('') }}><option value="">选择时间窗</option>{list.data?.campaigns.map(item => <option key={item.id} value={item.id}>{item.start_date} — {item.end_date} · {campaignStateNames[campaign?.id === item.id ? campaign.status : item.status]} · {item.id.slice(0, 8)}</option>)}</Select></label>
    {selectedId && <div className="job-poll-state" role="status"><span>{reportWatching ? `所选时间窗报告：每 15 秒仅 GET 刷新 · ${reportChecks}/720 次 · 最多 3 小时` : '所选时间窗持续 GET 刷新已达上限，可手动读取最新报告'}</span></div>}
    {reportWatchError && <div className="notice error-notice" role="alert">{reportWatchError}</div>}
    {report.error && <ErrorState message={report.error} retry={refreshOnly} />}{report.loading && !campaign && <Loading />}
    {campaign && campaign.id === selectedId && <section className="job-panel window-report" aria-label="时间窗采集报告">
      <div className="job-header"><strong>{campaignStateNames[campaign.status]}</strong><span>{campaign.id.slice(0, 12)}</span></div>
      <p>{campaign.start_date} — {campaign.end_date} · {campaign.first_round_complete ? '首轮检索结束，每个主词均已检索至少一页。' : '首轮主词检索尚未结束。'}</p>
      {campaign.warning && <div className="notice warning-notice"><TriangleAlert size={16} /><span>{campaign.warning}</span></div>}
      {campaign.last_job_message && <div className="notice warning-notice" role="status"><TriangleAlert size={16} /><span>{campaign.last_job_message}</span></div>}
      <div className="window-counts"><div>已检索主词<strong>{number(campaign.queried_count)} / {number(campaign.query_count)}</strong></div><div>已观察窗口内帖子<strong>{campaign.queried_count === 0 && campaign.observed_posts === 0 ? ['review', 'risk_stopped', 'transport_interrupted'].includes(campaign.status) ? '未获取有效窗口样本' : '未检索' : unknownNumber(campaign.observed_posts)}</strong></div><div>已导入观察帖子<strong>{number(campaign.imported_observed_posts)}</strong></div><div>未导入观察帖子<strong>{number(campaign.unimported_observed_posts)}</strong></div><div>已核验搜索页<strong>{number(campaign.search_pages)}</strong></div>{campaign.returned_candidate_posts != null && <div>实际返回去重候选<strong>{number(campaign.returned_candidate_posts)}</strong></div>}{campaign.outside_window_candidates_by_query != null && <div>窗口外候选（逐词合计）<strong>{number(campaign.outside_window_candidates_by_query)}</strong></div>}{campaign.visible_queries_ended != null && <div>可见列表已结束主词<strong>{number(campaign.visible_queries_ended)} / {number(campaign.query_count)}</strong></div>}{campaign.unconfirmed_pages != null && <div>请求未确认页<strong>{number(campaign.unconfirmed_pages)}</strong></div>}</div>
      <p className="tiny muted">已核验搜索页按已确认提交的页面计数。返回的候选帖按源 ID 去重，再按发表日期筛选窗口内帖子。</p>
      {campaign.status === 'transport_interrupted' && <div className="notice warning-notice" role="status"><TriangleAlert size={16} /><span>网络中断与账号风控不同，当前待人工复核；本页不自动复核、不重试、不排队。只有后端完成人工复核并转为可继续状态后，才能另行手动启动一个批次。</span></div>}
      <div className="window-table-scroll" tabIndex={0} role="region" aria-label="逐主词覆盖表，可横向滚动"><table className="window-table"><thead><tr><th scope="col">字面主词／遗漏别名</th><th scope="col">覆盖状态</th><th scope="col">已核验页／下一页</th><th scope="col">窗口内已观察</th><th scope="col">窗口外</th><th scope="col">日期未知</th></tr></thead><tbody>{campaign.queries.map((query, index) => <tr key={`${query.keyword}-${index}`}><th scope="row">{query.keyword}{query.aliases_omitted.length > 0 && <small>别名未搜索：{query.aliases_omitted.join('、')}</small>}</th><td>{windowQueryStateNames[query.status] || '未知状态'}</td><td>{number(query.pages_scanned)} / {number(query.next_page)}</td><td>{query.status === 'request_unconfirmed' && query.observed_posts === 0 ? '未确认/无有效窗口样本' : query.status === 'pending' && query.pages_scanned === 0 && query.observed_posts === 0 ? '未检索' : unknownNumber(query.observed_posts)}</td><td>{unknownNumber(query.outside_window)}</td><td>{unknownNumber(query.unknown_dates)}</td></tr>)}</tbody></table></div>
      {campaign.queries.some(query => query.earliest_seen_at !== undefined || query.latest_seen_at !== undefined || query.date_examples !== undefined || query.dated_candidates_recorded !== undefined || query.candidate_ids_without_date_diagnostics !== undefined) && <section aria-label="候选日期核验诊断">
        <h3>候选日期核验 · API 原始 UTC 日期</h3>
        <p className="tiny muted">日期来自 API 返回的发表时间。每个主词最多展示 4 个样例，缺失的日期显示为未知。</p>
        <div className="window-table-scroll" tabIndex={0} role="region" aria-label="候选日期诊断表，可横向滚动"><table className="window-table"><thead><tr><th scope="col">主词</th><th scope="col">最早已记录日期（UTC）</th><th scope="col">最晚已记录日期（UTC）</th><th scope="col">已记录可解析日期候选</th><th scope="col">未留存日期诊断候选</th><th scope="col">真实日期样例</th></tr></thead><tbody>{campaign.queries.map((query, index) => <tr key={`dates-${query.keyword}-${index}`}><th scope="row">{query.keyword}</th><td>{query.earliest_seen_at || '—/未知'}</td><td>{query.latest_seen_at || '—/未知'}</td><td>{unknownNumber(query.dated_candidates_recorded)}</td><td>{unknownNumber(query.candidate_ids_without_date_diagnostics)}</td><td>{query.date_examples?.length ? query.date_examples.slice(0, 4).map((example, exampleIndex) => <p key={`${example.source_id}-${exampleIndex}`}>帖子 ID：{example.source_id}<br />{example.published_at}<br />{example.relation === 'before_window' ? '早于时间窗' : example.relation === 'after_window' ? '晚于时间窗' : example.relation === 'in_window' ? '位于时间窗内' : '日期关系未知'}</p>) : '—/未知（未留存日期样例）'}</td></tr>)}</tbody></table></div>
      </section>}
      {Boolean(campaign.transport_reviews?.length) && <section aria-label="既有人工网络复核记录">
        <h3>既有人工网络复核记录 · 仅查看</h3><p className="tiny muted">显示后端保存的最近 10 条复核记录。刷新不会复核、重发或启动任务。</p>
        <div className="window-table-scroll" tabIndex={0} role="region" aria-label="人工复核记录表，可横向滚动"><table className="window-table"><thead><tr><th scope="col">主词索引</th><th scope="col">页码</th><th scope="col">传输错误类型</th><th scope="col">人工复核日期（UTC）</th><th scope="col">原请求结果</th></tr></thead><tbody>{campaign.transport_reviews?.slice(-10).map((review, index) => <tr key={`${review.job_id}-${review.page}-${index}`}><td>{review.index + 1}</td><td>{review.page}</td><td>{review.error_class}</td><td>{review.reviewed_at}</td><td>{review.prior_request_outcome === 'unconfirmed_no_response' ? '未确认／未收到响应' : review.prior_request_outcome}</td></tr>)}</tbody></table></div>
      </section>}
      <h3>样本词形频次</h3><p>样本分母：{unknownNumber(campaign.statistics.sample_denominator_posts)} 篇已导入、日期有效的去重观察帖子。</p>
      <div className="window-table-scroll" tabIndex={0} role="region" aria-label="样本词形频次表，可横向滚动"><table className="window-table"><thead><tr><th scope="col">主词</th><th scope="col">含词形帖子数</th><th scope="col">词形出现次数</th><th scope="col">每千样本帖含词帖数</th></tr></thead><tbody>{campaign.statistics.per_term.map((term, index) => <tr key={`${term.keyword}-${index}`}><th scope="row">{term.keyword}</th><td>{unknownNumber(term.records_with_wordform)}</td><td>{unknownNumber(term.wordform_occurrences)}</td><td>{unknownNumber(term.sample_per_1000)}</td></tr>)}</tbody></table></div>
      <p className="tiny muted">{campaign.statistics.methodology}</p>
      <div className="crawler-start-row"><span className="tiny muted">继续采集前请重新勾选风险确认，再手动启动一个批次。风控停止、需核查或可见结果结束时不自动重试。</span><button className="button secondary" disabled={blocked || !riskAcknowledged || !datesValid || resumeReadBlocked || !canResume || !validWindowDates(campaign.start_date, campaign.end_date, defaults.end)} onClick={() => void resumeBatch()}><Play size={16} />手动继续一个批次</button></div>
    </section>}
    {jobRead.error && <div className="notice error-notice" role="alert">{jobRead.error}</div>}
    {job && <section className="job-panel" aria-label="时间窗单批次任务"><div className="job-header"><strong><Terminal size={16} />时间窗批次 · {jobStateName(job)}</strong>{jobActive && <button className="button secondary small-button" disabled={busy} onClick={() => void stopBatch()}><CircleStop size={14} />停止 / 暂停本批次</button>}</div><p>{job.message}</p><pre className="job-log" aria-label="时间窗批次日志">{job.log?.length ? job.log.slice(-70).join('\n') : '暂无批次日志'}</pre><div className="job-poll-state"><span>{polling ? `有限退避 GET 刷新中 · 第 ${attempts}/24 次` : jobTerminal ? '本批次已结束，自动刷新已停止；时间窗报告单独刷新' : '自动 GET 刷新已达上限，状态以服务端为准'}</span><button className="text-link" onClick={refreshOnly}><RefreshCw size={13} />刷新批次状态（仅 GET）</button></div>{pollError && <div className="notice error-notice" role="alert">{pollError}</div>}</section>}
    {error && <div className="notice error-notice" role="alert"><TriangleAlert size={17} />{error}</div>}
  </section>
}

function ImportSummary({ result }: { result: ImportResult }) {
  return <div className="import-result"><Success>后端导入已完成，以下为实际处理结果。</Success><div><span>帖子<strong>{number(result.imported_posts)}</strong></span><span>评论<strong>{number(result.imported_comments)}</strong></span><span>命中记录<strong>{number(result.matched_records)}</strong></span><span>跳过<strong>{number(result.skipped)}</strong></span></div>{result.warnings?.length > 0 && <ul>{result.warnings.map((item, index) => <li key={index}>{item}</li>)}</ul>}</div>
}
