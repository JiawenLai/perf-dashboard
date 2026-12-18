import { computed, shallowRef } from 'vue'
import { fetchRuns } from '@/modules/analytics/api/analyticsApi'
import type { RunSummary } from '@/modules/analytics/types/analytics'

export function compareVersionsAsc(a: string, b: string): number {
  const parse = (v: string) =>
    v
      .replace(/^v/i, '')
      .split('.')
      .map((part) => {
        const n = Number(part)
        return Number.isNaN(n) ? part : n
      })

  const pa = parse(a)
  const pb = parse(b)
  const len = Math.max(pa.length, pb.length)
  for (let i = 0; i < len; i++) {
    const va = pa[i] ?? 0
    const vb = pb[i] ?? 0
    if (typeof va === 'number' && typeof vb === 'number') {
      if (va !== vb) return va - vb
    } else {
      const cmp = String(va).localeCompare(String(vb))
      if (cmp !== 0) return cmp
    }
  }
  return a.localeCompare(b)
}

export function useBaselineArchive() {
  const baselineRuns = shallowRef<RunSummary[]>([])
  const loading = shallowRef(false)
  const error = shallowRef<string | null>(null)

  async function refresh() {
    loading.value = true
    error.value = null
    try {
      const runsRes = await fetchRuns({ baselineOnly: true, includeStats: true })
      baselineRuns.value = runsRes.runs.filter((r) => r.baseline)
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  const archive = computed(() => {
    const first = baselineRuns.value[0]
    if (!first) return null
    return {
      version: first.build_info.version || first.primary_version,
      single: baselineRuns.value.find(run => run.deploy_mode === 'single'),
      cluster: baselineRuns.value.find(run => run.deploy_mode === 'cluster'),
    }
  })

  refresh()

  return { baselineRuns, archive, loading, error, refresh }
}
