import { computed, shallowRef } from 'vue'
import { fetchRecords, fetchRuns } from '@/modules/analytics/api/analyticsApi'
import { createDefaultFilters } from '@/modules/analytics/features/explorer/useExplorerState'
import type { PerfRecord, RunSummary } from '@/modules/analytics/types/analytics'

export interface VersionBaselineSlot {
  official: RunSummary | null
  prevOfficial: RunSummary | null
}

export interface VersionArchiveItem {
  version: string
  single: VersionBaselineSlot
  cluster: VersionBaselineSlot
  completeness: 'complete' | 'partial'
}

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
  const baselineRecords = shallowRef<PerfRecord[]>([])
  const loading = shallowRef(false)
  const error = shallowRef<string | null>(null)

  async function refresh() {
    loading.value = true
    error.value = null
    try {
      const [runsRes, recRes] = await Promise.all([
        fetchRuns({ baselineOnly: true, includeStats: true }),
        fetchRecords({
          ...createDefaultFilters(),
          scope: 'all',
          baseline: 'true',
          sortBy: 'concurrency',
          sortOrder: 'asc',
        }),
      ])
      baselineRuns.value = runsRes.runs.filter((r) => r.baseline)
      baselineRecords.value = recRes.records
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  const versionArchives = computed<VersionArchiveItem[]>(() => {
    const versionSet = new Set<string>()
    for (const r of baselineRuns.value) {
      const ver = r.build_info.version || r.primary_version
      if (ver) versionSet.add(ver)
    }

    const sortedAsc = Array.from(versionSet).sort(compareVersionsAsc)

    let prevSingle: RunSummary | null = null
    let prevCluster: RunSummary | null = null

    const enrichedAsc: VersionArchiveItem[] = sortedAsc.map((version) => {
      const runsForVer = baselineRuns.value.filter(
        (r) => (r.build_info.version || r.primary_version) === version,
      )
      const singleOfficial = runsForVer.find((r) => r.deploy_mode === 'single') ?? null
      const clusterOfficial = runsForVer.find((r) => r.deploy_mode === 'cluster') ?? null

      const entry: VersionArchiveItem = {
        version,
        single: {
          official: singleOfficial,
          prevOfficial: prevSingle,
        },
        cluster: {
          official: clusterOfficial,
          prevOfficial: prevCluster,
        },
        completeness: singleOfficial && clusterOfficial ? 'complete' : 'partial',
      }

      if (singleOfficial) prevSingle = singleOfficial
      if (clusterOfficial) prevCluster = clusterOfficial
      return entry
    })

    // Newest baseline version first
    return enrichedAsc.reverse()
  })

  const stats = computed(() => {
    const archivedVersions = versionArchives.value.length
    const completeVersions = versionArchives.value.filter((v) => v.completeness === 'complete').length
    const singleCount = versionArchives.value.filter((v) => v.single.official !== null).length
    const clusterCount = versionArchives.value.filter((v) => v.cluster.official !== null).length
    return {
      archivedVersions,
      completeVersions,
      singleCount,
      clusterCount,
    }
  })

  refresh()

  return {
    baselineRuns,
    baselineRecords,
    versionArchives,
    stats,
    loading,
    error,
    refresh,
  }
}
