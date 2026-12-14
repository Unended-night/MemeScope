import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const source = await fs.readFile(new URL('../src/AnnotationPage.tsx', import.meta.url), 'utf8')
const { outputText } = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } })
const text = el => el == null || typeof el === 'boolean' ? '' : Array.isArray(el) ? el.map(text).join('') : typeof el === 'object' ? text(el.props.children) : String(el)
const elements = el => !el || typeof el !== 'object' ? [] : Array.isArray(el) ? el.flatMap(elements) : [el,...elements(el.props.children)]
function mount(response) {
  let cursor, tree
  const state = [], calls = []
  const jsx = (type,props) => typeof type === 'function' ? type(props) : {type,props}
  const modules = {
    react: {useState(initial) {
      const i = cursor++
      if (!(i in state)) state[i] = initial
      return [state[i],next => { state[i] = typeof next === 'function' ? next(state[i]) : next }]
    }},
    'react/jsx-runtime': {jsx,jsxs:jsx,Fragment:'fragment'}, 'lucide-react': {}, './annotations.css': {},
    './api': { useApi(path,revision) { assert.equal(path,'/annotations'); calls.push(revision); return response } },
    './ui': { Loading:'loading', ErrorState:'error', EmptyState:'empty', Chart:'chart', chartBase:{} },
  }
  const exports = {}
  new Function('require','exports',outputText)(key => modules[key], exports)
  const render = () => { cursor = 0; tree = exports.default({revision:7}) }
  const all = type => elements(tree).filter(n => n.type === type)
  const click = label => { all('button').find(b => text(b) === label).props.onClick(); render() }
  render()
  return { all, click, render, calls, text: () => text(tree) }
}

test('annotations distinguish loading, retryable errors, empty corpus and incomplete labels', () => {
  assert.equal(mount({loading:true}).all('loading').length,1)
  const failed = mount({error:'读取失败'})
  failed.all('error')[0].props.retry(); failed.render()
  assert.deepEqual(failed.calls,[7,8])
  for (const total of [0,40]) {
    const page = mount({ data: { total, cells:[0,0,0,0], terms:[] } })
    assert.equal(page.all('chart').length,0)
    assert.match(page.all('empty')[0].props.title, total ? /标记/ : /语料/)
  }
})

test('annotations use complete cases, independent term denominators and no percentages for absent groups', () => {
  const page = mount({data: {total:25,cells:[4,1,9,6],terms:[{term:'测试',samples:5,cells:[0,0,3,2]}]}})
  assert.deepEqual(page.all('strong').slice(0,3).map(text),['20','75.0%','35.0%'])
  assert.match(page.text(),/80.0%/)
  const charts = page.all('chart')
  assert.deepEqual(charts[1].props.option.series.map(s => s.data), [[100],[40]])
  charts[0].props.onClick({name:'测试'}); page.render()
  assert.match(page.text(),/测试 · 表达倾向/)
  const values = () => page.all('chart').at(-1).props.option.series.map(s => s.data)
  assert.deepEqual(values(), [[null,60],[null,40]])
  assert.match(page.text(), /无样本/)
  page.click('记录数')
  assert.deepEqual(values(), [[0,3],[0,2]])
  page.click('全部样本')
  assert.deepEqual(values(), [[4,9],[1,6]])
})

test('records without query terms still contribute to the overall distribution', () => {
  const page = mount({data:{total:40,cells:[4,6,8,2],terms:[]}})
  assert.equal(page.all('chart').length,1)
  assert.match(page.text(), /暂无标记齐全的检索词/)
  assert.deepEqual(page.all('chart')[0].props.option.series.map(s => s.data), [[40,80],[60,20]])
})
