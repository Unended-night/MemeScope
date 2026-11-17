import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const source = await fs.readFile(new URL('../src/api.ts', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS } }).outputText

// Runs the actual hook AND api() transport with deferred fetches. Aborting a
// signal deliberately does not resolve the fake fetch: late work must be safe.
function mount(initialPath = '/memes?data_mode=real', initialRevision = 0) {
  const state = [], effects = [], requests = [], renders = [], timers = new Map()
  let path = initialPath, revision = initialRevision, cursor = 0, dirty = false, alive = true, value, timerId = 0
  const hooks = {
    useState(initial) { const i = cursor++; if (!(i in state)) state[i] = typeof initial === 'function' ? initial() : initial; return [state[i], update => { const next = typeof update === 'function' ? update(state[i]) : update; if (!Object.is(next, state[i])) { state[i] = next; dirty = true } }] },
    useRef(initial) { const i = cursor++; if (!(i in state)) state[i] = { current: initial }; return state[i] },
    useEffect(run, deps) { const i = cursor++, previous = effects[i]; if (!previous || deps.some((v, j) => !Object.is(v, previous.deps[j]))) effects[i] = { run, deps, pending: true, cleanup: previous?.cleanup } },
  }
  const window = { setTimeout(fn, delay) { const id = ++timerId; timers.set(id, { fn, delay }); return id }, clearTimeout(id) { timers.delete(id) } }
  const fetch = (url, options) => new Promise((resolve, reject) => { requests.push({ url, options, resolve, reject }) })
  const exports = {}
  new Function('require', 'exports', 'window', 'fetch', code)(name => { assert.equal(name, 'react'); return hooks }, exports, window, fetch)
  function flush() {
    if (!alive) return
    let loops = 0
    do {
      assert.ok(loops++ < 20, 'hook must not loop rendering')
      cursor = 0; dirty = false; value = exports.useApi(path, revision); renders.push(value)
      for (const effect of effects) if (effect?.pending) { effect.pending = false; effect.cleanup?.(); effect.cleanup = effect.run() }
    } while (dirty)
  }
  async function settle() { await new Promise(resolve => setImmediate(resolve)); flush() }
  flush()
  return { requests, renders, timers, get value() { return value },
    render(nextPath = path, nextRevision = revision) { path = nextPath; revision = nextRevision; flush() },
    revise(nextRevision) { revision = nextRevision; flush() },
    async resolve(index, body, status = 200) { assert.ok(requests[index]); requests[index].resolve({ ok: status >= 200 && status < 300, status, headers: { get: () => 'application/json' }, json: async () => body }); await settle() },
    async reject(index, error = new Error('offline')) { assert.ok(requests[index]); requests[index].reject(error); await settle() },
    unmount() { alive = false; for (const effect of effects) effect?.cleanup?.() },
  }
}

test('revision 1→2→3 surge keeps ONE initial request and queues exactly ONE follow-up', async () => {
  const h = mount('/memes?data_mode=real', 0)
  assert.equal(h.requests.length, 1); assert.deepEqual(h.value, { data: null, loading: true, error: '' })
  h.revise(1); h.revise(2); h.revise(3)
  assert.equal(h.requests.length, 1); assert.equal(h.requests[0].options.signal.aborted, false)
  assert.equal(h.requests[0].url, '/api/memes?data_mode=real')
  assert.deepEqual([...h.timers.values()].map(t => t.delay), [20000], 'api timeout is unchanged')
  await h.resolve(0, { version: 'initial' })
  assert.equal(h.requests.length, 2); assert.deepEqual(h.value, { data: { version: 'initial' }, loading: true, error: '' })
  assert.equal(h.requests[0].options.signal.aborted, false)
  await h.resolve(1, { version: 'latest' })
  assert.equal(h.requests.length, 2); assert.deepEqual(h.value, { data: { version: 'latest' }, loading: false, error: '' })
  assert.equal(h.timers.size, 0)
  h.unmount()
})

test('more revisions during the queued refresh coalesce to one further request, then stop', async () => {
  const h = mount(); h.revise(1); h.revise(2); await h.resolve(0, 'initial')
  h.revise(3); h.revise(4); h.revise(5); h.revise(5)
  assert.equal(h.requests.length, 2); assert.equal(h.requests[1].options.signal.aborted, false)
  await h.resolve(1, 'intermediate'); assert.equal(h.requests.length, 3)
  h.revise(5); h.render(); assert.equal(h.requests.length, 3)
  await h.resolve(2, 'latest'); h.render(); assert.equal(h.requests.length, 3)
  assert.deepEqual(h.value, { data: 'latest', loading: false, error: '' })
  h.unmount()
})

test('same revision rerenders never refetch; settled revision change retains last successful data', async () => {
  const h = mount('/overview?data_mode=real', 8)
  h.revise(8); h.render(); assert.equal(h.requests.length, 1)
  await h.resolve(0, { count: 4 }); h.revise(8); assert.equal(h.requests.length, 1)
  h.revise(9); assert.equal(h.requests.length, 2)
  assert.deepEqual(h.value, { data: { count: 4 }, loading: true, error: '' })
  assert.equal(h.requests[0].options.signal.aborted, false)
  await h.resolve(1, { count: 5 }); assert.equal(h.value.data.count, 5)
  h.unmount()
})

for (const [before, after] of [
  ['/memes?data_mode=real', '/memes?data_mode=demo'],
  ['/memes?q=old', '/memes?q=new'],
  ['/memes/m001?data_mode=real', '/memes/m002?data_mode=real'],
]) test(`path switch cancels pending and drops old dirty refresh: ${after}`, async () => {
  const h = mount(before); h.revise(1); h.revise(2)
  h.render(after, 3)
  assert.equal(h.requests.length, 2, 'path+revision change starts only one new request')
  assert.equal(h.requests[0].options.signal.aborted, true)
  assert.equal(h.requests[1].url, `/api${after}`)
  await h.resolve(0, 'OLD_PATH'); assert.equal(h.requests.length, 2)
  assert.deepEqual(h.value, { data: null, loading: true, error: '' })
  await h.resolve(1, 'NEW_PATH'); assert.deepEqual(h.value, { data: 'NEW_PATH', loading: false, error: '' })
  h.unmount()
})

test('cross-path data is hidden in the render before effect cleanup', async () => {
  const h = mount('/memes/m001'); await h.resolve(0, 'OLD_PATH')
  const before = h.renders.length; h.render('/memes/m002')
  for (const value of h.renders.slice(before)) assert.deepEqual(value, { data: null, loading: true, error: '' })
  h.unmount(); await h.resolve(1, 'ignored')
})

test('cross-path errors are hidden before effects and null path clears all state', async () => {
  const h = mount('/old'); await h.resolve(0, { detail: 'OLD_ERROR' }, 503)
  assert.deepEqual(h.value, { data: null, loading: false, error: 'OLD_ERROR' })
  const before = h.renders.length; h.render('/new')
  for (const value of h.renders.slice(before)) assert.deepEqual(value, { data: null, loading: true, error: '' })
  h.render(null); assert.equal(h.requests[1].options.signal.aborted, true)
  assert.deepEqual(h.value, { data: null, loading: false, error: '' })
  await h.reject(1); assert.deepEqual(h.value, { data: null, loading: false, error: '' })
  h.revise(7); assert.equal(h.requests.length, 2)
  h.unmount()
})

test('null path aborts and discards queued refresh; reopening uses latest revision without duplicate', async () => {
  const h = mount(null); h.revise(1); h.revise(2); assert.equal(h.requests.length, 0)
  assert.deepEqual(h.value, { data: null, loading: false, error: '' })
  h.render('/status'); h.revise(3); h.render(null)
  assert.equal(h.requests[0].options.signal.aborted, true)
  await h.resolve(0, 'STALE'); assert.equal(h.requests.length, 1)
  h.revise(4); h.render('/status'); assert.equal(h.requests.length, 2)
  await h.resolve(1, 'FRESH'); assert.equal(h.requests.length, 2); assert.equal(h.value.data, 'FRESH')
  h.unmount()
})

test('unmount aborts and prevents queued refresh or late state updates', async () => {
  const h = mount(); h.revise(1); h.revise(2)
  h.unmount(); const rendered = h.renders.length
  assert.equal(h.requests[0].options.signal.aborted, true)
  await h.resolve(0, 'LATE'); assert.equal(h.requests.length, 1); assert.equal(h.renders.length, rendered)
})

test('A→B→A rejects both late success and late failure from earlier path generations', async () => {
  const h = mount('/A'); h.revise(1); h.render('/B', 2); h.revise(3); h.render('/A', 4)
  assert.equal(h.requests.length, 3)
  assert.equal(h.requests[0].options.signal.aborted, true); assert.equal(h.requests[1].options.signal.aborted, true)
  await h.resolve(2, 'NEW_A'); await h.reject(1); await h.resolve(0, 'OLD_A')
  assert.equal(h.requests.length, 3); assert.deepEqual(h.value, { data: 'NEW_A', loading: false, error: '' })
  h.unmount()
})

test('failed request still starts exactly one dirty refresh and allows recovery', async () => {
  const h = mount(); h.revise(1); h.revise(2)
  await h.resolve(0, { detail: 'TEMPORARY' }, 503)
  assert.equal(h.requests.length, 2); assert.deepEqual(h.value, { data: null, loading: true, error: '' })
  await h.resolve(1, { value: null, count: 0 })
  assert.deepEqual(h.value, { data: { value: null, count: 0 }, loading: false, error: '' })
  assert.equal(h.requests.length, 2); h.unmount()
})

test('same-path refresh failure retains the last successful data and visible error', async () => {
  const h = mount('/overview?data_mode=real')
  const previous = { count: 4, heat_score: null }
  await h.resolve(0, previous)
  h.revise(1); assert.equal(h.value.data, previous); assert.equal(h.value.loading, true)
  await h.resolve(1, { detail: 'REFRESH_FAILED' }, 503)
  assert.deepEqual(h.value, { data: previous, loading: false, error: 'REFRESH_FAILED' })
  h.render(); assert.equal(h.requests.length, 2, 'failure does not schedule automatic retries')
  h.unmount()
})

test('clean failure stays visible without retry; manual settled revision clears error and retries once', async () => {
  const h = mount(); await h.resolve(0, { detail: 'VISIBLE_ERROR' }, 404)
  assert.deepEqual(h.value, { data: null, loading: false, error: 'VISIBLE_ERROR' })
  h.render(); assert.equal(h.requests.length, 1)
  h.revise(1); assert.equal(h.requests.length, 2); assert.deepEqual(h.value, { data: null, loading: true, error: '' })
  await h.resolve(1, 'RECOVERED'); assert.deepEqual(Object.keys(h.value).sort(), ['data', 'error', 'loading'])
  assert.equal(h.value.data, 'RECOVERED'); h.unmount()
})
