import { useCallback, useState } from 'react'
import { useApi } from './api'
import type { CatalogWithOverview, DataMode } from './types'

/** Give each real activation's first annual read priority over the catalog snapshot. */
export function useCatalogReads(mode: DataMode, revision: number, query: string, category: string, sort: string) {
  const [activation, setActivation] = useState({ mode, generation: 0, settled: false, annualRevision: 0 })
  let current = activation
  if (activation.mode !== mode) {
    // Adjust our own state during render: re-arm before children/effects can
    // issue real reads, including real -> demo -> real with stale callbacks.
    current = { mode, generation: activation.generation + 1, settled: false, annualRevision: 0 }
    setActivation(current)
  }
  const generation = current.generation
  const onAnnualUpdated = useCallback(() => {
    setActivation(value => value.mode === mode && mode === 'real' && value.generation === generation
      ? { ...value, annualRevision: value.annualRevision + 1 } : value)
  }, [mode, generation])
  const onAnnualSettled = useCallback(() => {
    setActivation(value => value.mode === mode && mode === 'real' && value.generation === generation && !value.settled
      ? { ...value, settled: true } : value)
  }, [mode, generation])
  const waitingForAnnual = mode === 'real' && !current.settled
  const effectiveRevision = revision + current.annualRevision
  const combined = useApi<CatalogWithOverview>(waitingForAnnual ? null : `/memes?q=${encodeURIComponent(query)}&category=${encodeURIComponent(category)}&sort=${sort}&data_mode=${mode}&include_overview=true`, effectiveRevision)
  const snapshot = waitingForAnnual ? { data: null, loading: true, error: '' } : combined
  return {
    waitingForAnnual, onAnnualUpdated, onAnnualSettled,
    // Both consumers share the same request lifecycle and response snapshot.
    catalog: snapshot,
    overview: { ...snapshot, data: snapshot.data ? snapshot.data.overview : null },
  }
}
