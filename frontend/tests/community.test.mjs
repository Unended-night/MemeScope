import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

const read = path => fs.readFile(new URL(path, import.meta.url), 'utf8')
const source = await read('../src/communityModel.ts')
const { outputText } = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } })
const { compareRelations, defaults, filteredGraph, matchingEntry, matchingEntries, nestedForms, relationText } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`)
const graph = JSON.parse(await read('../../data/research/community-graph.json'))
const records = JSON.parse(await read('../../data/research/meme-features.json'))
const data = { ...graph, records }
const view = (filters, neighbor = null) => filteredGraph(data, { ...defaults, ...filters }, neighbor)

test('edge explanations keep the claim without trailing caveats', () => {
  const [co] = view({ kind: '共现' }).edges
  assert.equal(relationText(co), '清洗样本中，两种词形出现在同一篇帖子里。')
  for (const edge of view({ kind: '语义' }).edges) {
    assert.match(relationText(edge), /.+。$/)
    assert.doesNotMatch(relationText(edge), /不等于|不把|不是同义|仅确认|只建立/)
  }
})

test('nested forms identify a shared literal hit in either order, not homonyms or unrelated words', () => {
  assert.equal(nestedForms('乐子人', '乐子'), '“乐子人”包含“乐子”，一次出现可同时命中两词。')
  assert.equal(nestedForms('乐子', '乐子人'), nestedForms('乐子人', '乐子'))
  assert.equal(nestedForms('你个老六', '老六'), '“你个老六”包含“老六”，一次出现可同时命中两词。')
  assert.equal(nestedForms('老六', '老六'), '')
  assert.equal(nestedForms('人机', '乐子人'), '')
})

test('initial view includes exactly the original four edge types and fixed coordinates', () => {
  assert.deepEqual(view({}), graph)
  for (const [kind, count] of Object.entries({ '出处': 54, '语义': 8, '补录': 9, '共现': 400 })) {
    const { edges } = view({ kind })
    assert.equal(edges.length, count)
    assert.ok(edges.every(e => e[2] === kind))
  }
  assert.deepEqual(view({ threshold: '60' }).edges, graph.edges.filter(e => e[2] !== '共现' || e[3] >= 60))
})

test('direct relations follow original priority and use weight only for co-occurrences', () => {
  const edges = [
    ['a','b','共现',100,'','',0.01], ['a','c','共现',8,'','',0.2],
    ['a','d','补录',0], ['a','e','语义',0], ['a','f','出处',0]
  ]
  assert.deepEqual(edges.sort(compareRelations).map(e => e[1]), ['f','e','d','c','b'])
})

test('homonyms and records without graph nodes retain their own IDs', () => {
  assert.equal(matchingEntry(data, ' 老六 ').id, 'm016')
  assert.equal(matchingEntry(data, '老六 · m071').id, 'm071')
  assert.equal(matchingEntry(data, 'M071').id, 'm071')
  assert.equal(matchingEntry(data, 'm100').name, '给')
  assert.equal(matchingEntry(data, '  '), undefined)
  assert.equal(matchingEntry(data, '不存在的用语'), undefined)
  assert.deepEqual(matchingEntries(data, '老六').slice(0, 2).map(item => item.id), ['m016', 'm071'])
  assert.equal(matchingEntries(data, '老六').length, 3)
  assert.equal(matchingEntries(data, '未知词条').length, 0)
  assert.equal(matchingEntry(data, 'ext-上头').name, '上头')
})

test('community 0, nonconsecutive IDs, feature intersections and one-hop neighborhoods', () => {
  assert.equal(view({ community: '0' }).nodes.length, 53)
  assert.equal(view({ community: '10' }).nodes.length, 19)
  const { nodes, edges } = view({ kind: '语义' }, 'm016')
  assert.deepEqual(nodes.map(n => n.id).sort(), ['m016','m134'])
  assert.equal(edges.length, 1)
  const filtered = view({ year: '2025', source: '游戏/电竞' })
  assert.ok(filtered.nodes.length)
  assert.ok(filtered.nodes.every(n => records.some(r => r.id === n.id && r.years.includes(2025) && r.source === '游戏/电竞')))
  const ids = new Set(filtered.nodes.map(n => n.id))
  assert.ok(filtered.edges.every(([a,b]) => ids.has(a) && ids.has(b)))
})

test('app defaults to catalog, routes atlas to the community map, and exposes no data dialog', async () => {
  const app = await read('../src/App.tsx')
  const source = await read('../src/navigation.ts')
  const { outputText } = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } })
  const { parseRoute, routeHash, home } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`)
  for (const hash of ['', '#invalid', '#catalog/annual/bad', '#catalog?word=../bad']) assert.deepEqual(parseRoute(hash), home)
  for (const hash of ['#catalog', '#catalog/evidence', '#annotations', '#atlas', '#analysis', '#catalog?word=m001', '#atlas?node=m016&word=m071', '#analysis?word=m003', ...['wb','tieba','zhihu'].map(p => `#catalog/annual/${p}?word=m002`)]) {
    assert.equal(routeHash(parseRoute(hash)), hash)
  }
  assert.equal(parseRoute('#annotations').section, 'annotations')
  assert.equal(parseRoute('#atlas').page, 'atlas')
  assert.match(app, /import\('\.\/CommunityAtlas'\)/)
  assert.match(await read('../src/Catalog.tsx'), /aria-label="搜索梗词条"/)
  assert.doesNotMatch(app, /DataDialog|onData=|成果导览|数据与采集|showcase/i)
})
