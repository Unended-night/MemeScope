import type { GraphEdge, GraphNode, GraphPanel } from './CommunityCanvas'

export type Entry = { id: string; name: string; source: string; mechanisms: string[]; years: number[]; time: string; current: string; cause: string; original: string; forms: string[]; semantic: string }
export type Dataset = { nodes: GraphNode[]; edges: GraphEdge[]; panels: GraphPanel[]; records: Entry[] }
export const defaults = { community: '', kind: '', scope: '', threshold: '5', group: '', source: '', mechanism: '', year: '' }
export const adjacent = (e: GraphEdge, id: string) => e[0] === id || e[1] === id

export function nestedForms(a: string, b: string) {
  const [long, short] = a.length > b.length ? [a, b] : [b, a]
  return short && long !== short && long.includes(short) ? `“${long}”包含“${short}”，一次出现可同时命中两词。` : ''
}

// The same short explanation appears on hover and in the detail panel.
export function relationText(edge: GraphEdge) {
  const [, , kind, , claim] = edge
  if (kind === '共现') return '清洗样本中，两种词形出现在同一篇帖子里。'
  if (kind === '语义') return claim.split('；')[0].replace(/，不是同义或全称事实。$/, '。').replace(/([^。])$/, '$1。')
  return claim.replace('，日常英语 man 不计', '').replace('，不涉及网安缩写', '')
}

const relationOrder = { '出处': 0, '语义': 1, '补录': 2, '共现': 3 }

// The source ranks co-occurrences by normalized weight, not raw post count.
export function compareRelations(a: GraphEdge, b: GraphEdge) {
  return relationOrder[a[2]] - relationOrder[b[2]] || (a[2] === '共现' ? (b[6] ?? 0) - (a[6] ?? 0) : 0)
}

export function matchingEntries(data: Dataset, query: string) {
  const normalize = (s: string) => s.trim().normalize('NFKC').toLowerCase()
  const q = normalize(query)
  if (!q) return []
  // Prefer the graph node when the same ID is also a dictionary record.
  const nodes = new Set(data.nodes.map(node => node.id))
  const items = [...data.nodes, ...data.records.filter(record => !nodes.has(record.id))]
  const rank = (item: GraphNode | Entry) => {
    const name = normalize(item.name), id = normalize(item.id)
    if (id === q || `${name} · ${id}` === q) return 0
    if (name === q) return 1
    if (name.startsWith(q) || id.startsWith(q)) return 2
    return name.includes(q) ? 3 : -1
  }
  return items.map(item => ({ item, rank: rank(item) })).filter(hit => hit.rank >= 0)
    .sort((a, b) => a.rank - b.rank).map(hit => hit.item)
}

export function matchingEntry(data: Dataset, query: string) {
  return matchingEntries(data, query)[0]
}

// Keep node metadata and relation eligibility separate: a candidate's neighbor
// must be one hop away on an eligible edge, not just in the same community.
export function filteredGraph(data: Dataset, f: typeof defaults, neighborOf: string | null) {
  const entries = new Map(data.records.map(r => [r.id, r]))
  let nodes = data.nodes.filter(n => {
    const record = entries.get(n.id)
    return (!f.community || n.community === Number(f.community))
      && (!f.group || n.originalGroup === f.group) && (!f.source || record?.source === f.source)
      && (!f.mechanism || record?.mechanisms.includes(f.mechanism)) && (!f.year || record?.years.includes(Number(f.year)))
  })
  const ids = new Set(nodes.map(n => n.id))
  let edges = data.edges.filter(([a,b,kind,count]) => ids.has(a) && ids.has(b)
    && (!f.kind || kind === f.kind) && (kind !== '共现' || count >= Number(f.threshold)))
  if (f.scope) {
    const seeds = new Set(nodes.filter(n => f.scope === 'risk' ? n.candidate : n.external).map(n => n.id))
    const expanded = new Set(seeds)
    for (const [a,b] of edges) {
      if (seeds.has(a)) expanded.add(b)
      if (seeds.has(b)) expanded.add(a)
    }
    nodes = nodes.filter(n => expanded.has(n.id))
    edges = edges.filter(([a,b]) => expanded.has(a) && expanded.has(b))
  }
  if (neighborOf) edges = edges.filter(e => adjacent(e, neighborOf))
  // A node-only filter can leave isolated entries. An explicit relation filter
  // should instead show just the matching endpoints, not unrelated dots.
  if (neighborOf || f.kind || f.threshold !== defaults.threshold) {
    const endpoints = new Set(edges.flatMap(([a,b]) => [a,b]))
    nodes = nodes.filter(n => n.id === neighborOf || endpoints.has(n.id))
  }
  const panels = data.panels.map(p => ({ ...p, count: nodes.filter(n => n.community === p.group).length })).filter(p => p.count)
  return { nodes, edges, panels }
}
