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

export function matchingEntry(data: Dataset, query: string) {
  const normalize = (s: string) => s.trim().normalize('NFKC').toLowerCase()
  const q = normalize(query)
  if (!q) return
  const items = [...data.nodes, ...data.records]
  return items.find(n => normalize(n.id) === q || normalize(`${n.name} · ${n.id}`) === q)
    ?? items.find(n => normalize(n.name) === q)
    ?? items.find(n => normalize(n.name).includes(q))
}

// Keep node metadata and relation eligibility separate: a candidate's neighbor
// must be one hop away on an eligible edge, not just in the same community.
export function filteredGraph(data: Dataset, f: typeof defaults, neighborOf: string | null) {
  const entries = new Map(data.records.map(r => [r.id, r]))
  const links = data.edges.filter(e => (!f.kind || e[2] === f.kind) && (e[2] !== '共现' || e[3] >= Number(f.threshold)))
  const expanded = new Set<string>()
  if (f.scope || neighborOf) {
    const seeds = new Set(neighborOf ? [neighborOf] : data.nodes.filter(n => f.scope === 'risk' ? n.candidate : n.external).map(n => n.id))
    seeds.forEach(id => expanded.add(id))
    for (const [a,b] of links) {
      if (seeds.has(a)) expanded.add(b)
      if (seeds.has(b)) expanded.add(a)
    }
  }
  const nodes = data.nodes.filter(n => {
    const record = entries.get(n.id)
    return (!(f.scope || neighborOf) || expanded.has(n.id)) && (!f.community || n.community === Number(f.community))
      && (!f.group || n.originalGroup === f.group) && (!f.source || record?.source === f.source)
      && (!f.mechanism || record?.mechanisms.includes(f.mechanism)) && (!f.year || record?.years.includes(Number(f.year)))
  })
  const ids = new Set(nodes.map(n => n.id))
  const edges = links.filter(e => ids.has(e[0]) && ids.has(e[1]) && (!neighborOf || adjacent(e, neighborOf)))
  const panels = data.panels.map(p => ({ ...p, count: nodes.filter(n => n.community === p.group).length })).filter(p => p.count)
  return { nodes, edges, panels }
}
