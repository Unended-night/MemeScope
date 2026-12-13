import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import ts from 'typescript'

const require = createRequire(import.meta.url)
const source = await fs.readFile(new URL('../src/api.ts', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText.replace("from 'react'", `from '${pathToFileURL(require.resolve('react')).href}'`)
const { api, post, ApiError, number, safeUrl } = await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)
globalThis.window = { setTimeout, clearTimeout }

const jsonResponse = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })

test('same-origin API keeps actual null statistics unchanged', async () => {
  globalThis.fetch = async (url, options) => { assert.equal(url, '/api/memes?data_mode=real'); assert.ok(options.signal); return jsonResponse({ heat_score: null, mentions: 0 }) }
  assert.deepEqual(await api('/memes?data_mode=real'), { heat_score: null, mentions: 0 })
  assert.equal(number(null), '—'); assert.equal(number(0), '0')
})

test('POST sends JSON contract body and does not fabricate missing results', async () => {
  globalThis.fetch = async (url, options) => { assert.equal(url, '/api/analyze'); assert.equal(options.method, 'POST'); assert.deepEqual(JSON.parse(options.body), { text: '一句话', mode: 'llm' }); return jsonResponse({ engine: 'llm', overall_label: 'uncertain' }) }
  assert.equal((await post('/analyze', { text: '一句话', mode: 'llm' })).overall_label, 'uncertain')
})

test('HTTP crawler failures retain server detail and status', async () => {
  globalThis.fetch = async () => jsonResponse({ detail: '采集器未登录' }, 409)
  await assert.rejects(() => post('/crawler/start', {}), error => error instanceof ApiError && error.status === 409 && error.message === '采集器未登录')
})

test('non-JSON proxy response cannot masquerade as successful API data', async () => {
  globalThis.fetch = async () => new Response('<html>SPA fallback</html>', { headers: { 'content-type': 'text/html' } })
  await assert.rejects(() => api('/status'), /非 JSON/)
})

test('network failure explicitly reports absence of fabricated data', async () => {
  globalThis.fetch = async () => { throw new TypeError('failed to fetch') }
  await assert.rejects(() => api('/overview'), /无法连接后端 API/)
})

test('external cancellation aborts the effective request signal', async () => {
  const controller = new AbortController(); controller.abort()
  globalThis.fetch = async (_url, options) => { assert.equal(options.signal.aborted, true); throw new DOMException('Aborted', 'AbortError') }
  await assert.rejects(() => api('/status', { signal: controller.signal }), /已取消/)
})

test('source links allow only valid HTTP(S), rejecting script and file schemes', () => {
  assert.equal(safeUrl('https://example.com/post'), 'https://example.com/post')
  assert.equal(safeUrl('http://localhost:8765/post'), 'http://localhost:8765/post')
  for (const url of ['javascript:alert(1)', 'data:text/html,test', 'file:///C:/secret', '//evil.test', 'not a url', 'http://']) assert.equal(safeUrl(url), undefined)
})
