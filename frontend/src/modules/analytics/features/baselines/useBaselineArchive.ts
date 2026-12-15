import { computed, shallowRef } from 'vue'
import { fetchRecords, fetchRuns } from '@/modules/analytics/api/analyticsApi'
import { createDefaultFilters } from '@/modules/analytics/features/explorer/useExplorerState'
import type { PerfRecord, RunSummary } from '@/modules/analytics/types/analytics'

export interface VersionBaselineSlot {
  official: RunSummary | null
  candidates: RunSummary[]
  prevOfficial: RunSummary | null
}

export interface VersionArchiveItem {
  version: string
  single: VersionBaselineSlot
  cluster: VersionBaselineSlot
  completeness: 'complete' | 'partial' | 'empty'
}

function compareVersionsAsc(a: string, b: string): number {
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
  const allRuns = shallowRef<RunSummary[]>([])
  const baselineRecords = shallowRef<PerfRecord[]>([])
  const loading = shallowRef(false)
  const error = shallowRef<string | null>(null)

  async function refresh() {
    loading.value = true
    error.value = null
    try {
      const [runsRes, recRes] = await Promise.all([
        fetchRuns(false),
        fetchRecords({
          ...createDefaultFilters(),
          scope: 'all',
          baseline: 'true',
          sortBy: 'concurrency',
          sortOrder: 'asc',
        }),
      ])
      allRuns.value = runsRes.runs
      baselineRecords.value = recRes.records
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  const versionArchives = computed<VersionArchiveItem[]>(() => {
    const versionSet = new Set<string>()
    for (const r of allRuns.value) {
      if (r.primary_version) versionSet.add(r.primary_version)
      for (const v of r.versions) versionSet.add(v)
    }

    const sortedAsc = Array.from(versionSet).sort(compareVersionsAsc)

    // First compute raw single/cluster official & candidates per version in ascending order
    const rawItems = sortedAsc.map((version) => {
      const runsForVer = allRuns.value.filter(
        (r) => r.primary_version === version || r.versions.includes(version),
      )
      const singleRuns = runsForVer.filter((r) => r.node_counts.every((n) => n === 1))
      const clusterRuns = runsForVer.filter((r) => r.node_counts.some((n) => n > 1))

      const singleOfficial = singleRuns.find((r) => r.baseline) ?? null
      const clusterOfficial = clusterRuns.find((r) => r.baseline) ?? null

      const singleCandidates = singleRuns.filter((r) => !r.baseline)
      const clusterCandidates = clusterRuns.filter((r) => !r.baseline)

      const hasSingle = Boolean(singleOfficial)
      const hasCluster = Boolean(clusterOfficial)
      const completeness: VersionArchiveItem['completeness'] =
        hasSingle && hasCluster ? 'complete' : hasSingle || hasCluster ? 'partial' : 'empty'

      return {
        version,
        singleOfficial,
        singleCandidates,
        clusterOfficial,
        clusterCandidates,
        completeness,
      }
    })

    // Attach previous version's official baseline for quick comparison
    let prevSingle: RunSummary | null = null
    let prevCluster: RunSummary | null = null
    const enrichedAsc: VersionArchiveItem[] = rawItems.map((item) => {
      const entry: VersionArchiveItem = {
        version: item.version,
        single: {
          official: item.singleOfficial,
          candidates: item.singleCandidates,
          prevOfficial: prevSingle,
        },
        cluster: {
          official: item.clusterOfficial,
          candidates: item.clusterCandidates,
          prevOfficial: prevCluster,
        },
        completeness: item.completeness,
      }
      if (item.singleOfficial) prevSingle = item.singleOfficial
      if (item.clusterOfficial) prevCluster = item.clusterOfficial
      return entry
    })

    // Display newest version first in archive cards
    return enrichedAsc.reverse()
  })

  const stats = computed(() => {
    const totalVersions = versionArchives.value.length
    const archivedVersions = versionArchives.value.filter((v) => v.completeness !== 'empty').length
    const singleCount = versionArchives.value.filter((v) => v.single.official !== null).length
    const clusterCount = versionArchives.value.filter((v) => v.cluster.official !== null).length
    return {
      totalVersions,
      archivedVersions,
      singleCount,
      clusterCount,
    }
  })

  refresh()

  return {
    allRuns,
    baselineRecords,
    versionArchives,
    stats,
    loading,
    error,
    refresh,
  }
}
