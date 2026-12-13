import { useEffect, useRef, useState } from 'react'

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); this.name = 'ApiError' }
}
export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), path.startsWith('/analyze') || path === '/config/test' ? 90000 : 20000)
  const cancel = () => controller.abort()
  options?.signal?.addEventListener('abort', cancel, { once: true })
  if (options?.signal?.aborted) controller.abort()
  try {
    const response = await fetch(`/api${path}`, { ...options, signal: controller.signal, headers: { 'Content-Type': 'application/json', ...options?.headers } })
    const type = response.headers.get('content-type') || ''
    if (!type.includes('application/json')) throw new ApiError(response.ok ? 'API 返回了非 JSON 内容，请检查后端服务与 /api 代理。' : `服务暂时不可用（HTTP ${response.status}）`, response.status)
    const body = await response.json()
    if (!response.ok) {
      const detail = body.detail
      throw new ApiError(typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((d: { msg?: string }) => d.msg || '参数无效').join('；') : `请求失败（HTTP ${response.status}）`, response.status)
    }
    return body as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') throw new ApiError('请求超时或已取消，请稍后重试。', 0)
    throw new ApiError('无法连接后端 API，请确认服务已启动。', 0)
  } finally { window.clearTimeout(timer); options?.signal?.removeEventListener('abort', cancel) }
}
export const post = <T,>(path: string, body: unknown) => api<T>(path, { method: 'POST', body: JSON.stringify(body) })
export function useApi<T>(path: string | null, revision = 0) {
  const [snapshot, setSnapshot] = useState<{ path: string | null; data: T | null; loading: boolean; error: string }>({ path, data: null, loading: Boolean(path), error: '' })
  const refresh = useRef<((nextRevision: number) => void) | null>(null)
  useEffect(() => {
    if (!path) { refresh.current = null; setSnapshot({ path, data: null, loading: false, error: '' }); return }
    let active = true
    let inFlight = false
    let dirty = false
    let latestRevision = revision
    let controller: AbortController | null = null
    const start = () => {
      if (!active) return
      inFlight = true; dirty = false
      controller = new AbortController()
      setSnapshot(current => ({ path, data: current.path === path ? current.data : null, loading: true, error: '' }))
      api<T>(path, { signal: controller.signal })
        .then(data => { if (active) setSnapshot(current => ({ ...current, data })) })
        .catch(cause => { if (active) setSnapshot(current => ({ ...current, error: cause instanceof Error ? cause.message : '数据读取失败' })) })
        .finally(() => {
          if (!active) return
          inFlight = false
          // An aborted HTTP request can leave its sync server worker running.
          // Same-path revisions therefore queue ONE refresh, never a restart.
          if (dirty) start()
          else setSnapshot(current => ({ ...current, loading: false }))
        })
    }
    refresh.current = nextRevision => {
      if (Object.is(nextRevision, latestRevision)) return
      latestRevision = nextRevision
      if (inFlight) dirty = true
      else start()
    }
    start()
    return () => { active = false; refresh.current = null; controller?.abort() }
  }, [path])
  useEffect(() => { refresh.current?.(revision) }, [path, revision])
  // Guard before passive-effect cleanup so old-path data/errors never flash.
  return snapshot.path === path
    ? { data: snapshot.data, loading: snapshot.loading, error: snapshot.error }
    : { data: null, loading: Boolean(path), error: '' }
}
export const number = (value: number | null | undefined) => value == null ? '—' : new Intl.NumberFormat('zh-CN').format(value)
export function exportJson(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' }))
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = name; anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export const safeUrl = (value: string) => { try { const url = new URL(value); return ['https:', 'http:'].includes(url.protocol) && url.hostname ? url.href : undefined } catch { return undefined } }
