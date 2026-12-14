export type Section = 'library' | 'annual' | 'evidence' | 'annotations'
export type Platform = 'wb' | 'tieba' | 'zhihu'
export type Route = {
  page: 'catalog' | 'atlas' | 'analysis'
  section: Section
  platform: Platform
  word: string | null
  node: string | null
}

export const home: Route = { page: 'catalog', section: 'library', platform: 'wb', word: null, node: null }
const validId = (value: string | null) => value && /^[a-zA-Z0-9_-]{1,80}$/.test(value) ? value : null

// Preserve the original bookmark forms. Never put a sentence, context or key in a URL.
export function parseRoute(hash: string): Route {
  const [path, query] = hash.replace(/^#/, '').split('?')
  const params = new URLSearchParams(query)
  const word = validId(params.get('word'))
  if (path === 'atlas') return { ...home, page: 'atlas', node: validId(params.get('node')), word }
  if (path === 'analysis') return { ...home, page: 'analysis', word }
  const match = /^catalog\/annual(?:\/(wb|tieba|zhihu))?$/.exec(path)
  if (!match && !['catalog', 'catalog/evidence', 'annotations'].includes(path)) return home
  const section = match ? 'annual' : path === 'annotations' ? 'annotations' : path === 'catalog/evidence' ? 'evidence' : 'library'
  return { ...home, section, platform: (match?.[1] as Platform) || 'wb', word: validId(params.get('word')) }
}

export function routeHash({ page, node, section, platform, word }: Route) {
  const path = page === 'atlas' ? '#atlas' : page === 'analysis' ? '#analysis' : section === 'annotations' ? '#annotations' : section === 'annual' ? `#catalog/annual/${platform}` : section === 'evidence' ? '#catalog/evidence' : '#catalog'
  const params = new URLSearchParams()
  if (node && page === 'atlas') params.set('node', node)
  if (word) params.set('word', word)
  return params.size ? `${path}?${params}` : path
}
