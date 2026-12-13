import { useCallback, useEffect, useState } from 'react'
import { useApi } from './api'
import type { CatalogWithOverview, DataMode, MemeDetail } from './types'

export type Card = Pick<MemeDetail['meme'], 'id' | 'graph_id' | 'name' | 'category' | 'original_meaning' | 'current_meaning'> & {
  stats: Pick<MemeDetail['meme']['stats'], 'mentions' | 'trend_pct'>
}
type Snapshot = Omit<CatalogWithOverview, 'items'> & { items: Card[]; catalog_count: number }

// Remember just the default landing page. Every mount still checks the server.
let home: { data: Snapshot; revision: number; saved: number } | undefined

export function useCatalogReads(mode: DataMode, revision: number, query: string, category: string, sort: string) {
  const [annualRevision, setAnnualRevision] = useState(0)
  const onAnnualUpdated = useCallback(() => setAnnualRevision(value => value + 1), [])
  const path = `/memes?q=${encodeURIComponent(query)}&category=${encodeURIComponent(category)}&sort=${sort}&data_mode=${mode}&include_overview=true&cards=true`
  const combined = useApi<Snapshot>(path, revision + annualRevision)
  const isHome = mode === 'real' && !query && !category && sort === 'heat'
  const [previous, clearPrevious] = useState(() => isHome && home?.revision === revision && Date.now() - home.saved < 30000 ? home : null)
  useEffect(() => {
    if (!isHome || combined.data || combined.error) clearPrevious(null)
    if (!isHome || combined.loading) return
    home = combined.data && !combined.error ? { data: combined.data, revision, saved: Date.now() } : undefined
  }, [isHome, combined.data, combined.loading, combined.error, revision])
  const snapshot = isHome && combined.loading && !combined.data && !combined.error && previous?.revision === revision
    ? { ...combined, data: previous.data, loading: false } : combined
  return {
    onAnnualUpdated,
    catalog: snapshot,
    overview: { ...snapshot, data: snapshot.data?.overview ?? null },
  }
}
