import { computed, shallowRef, watch } from 'vue'
import { fetchRecords, fetchRuns } from '@/modules/analytics/api/analyticsApi'
import type {
  ExplorerFilterState,
  RecordsResponse,
  RunSummary,
} from '@/modules/analytics/types/analytics'

export function createDefaultFilters(): ExplorerFilterState {
  return {
    scope: 'all',
    baseline: 'all',
    runIds: [],
    versions: [],
    accessPaths: [],
    routerTypes: [],
    routerAlgorithms: [],
    tokenRatios: [],
    productTypes: [],
    testcaseIds: [],
    hwInfoIds: [],
    models: [],
    concurrencies: [],
    concurrencyMin: '',
    concurrencyMax: '',
    sloStatus: 'all',
    hasErrors: 'all',
    dateFrom: '',
    dateTo: '',
    keyword: '',
    sortBy: 'concurrency',
    sortOrder: 'asc',
  }
}

export function useExplorerState(initialRunId?: string) {
  const runs = shallowRef<RunSummary[]>([])
  const selectedRunId = shallowRef<string>(initialRunId ?? '')
  const runsLoaded = shallowRef(false)
  const loadingRuns = shallowRef(false)
  const refreshTick = shallowRef(0)

  const response = shallowRef<RecordsResponse | null>(null)
  const loading = shallowRef(false)
  const error = shallowRef<string | null>(null)

  const selectedRun = computed<RunSummary | null>(
    () => runs.value.find((r) => r.run_id === selectedRunId.value) ?? null,
  )

  async function loadRuns() {
    loadingRuns.value = true
    try {
      const res = await fetchRuns({ includeStats: false })
      runs.value = res.runs
      if (initialRunId && res.runs.some((r) => r.run_id === initialRunId)) {
        selectedRunId.value = initialRunId
      } else if (res.runs.length > 0 && !selectedRunId.value) {
        selectedRunId.value = res.runs[0].run_id
      }
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loadingRuns.value = false
      runsLoaded.value = true
    }
  }

  async function refreshRuns() {
    const res = await fetchRuns({ includeStats: false })
    runs.value = res.runs
    refreshTick.value += 1
  }

  function selectRun(runId: string) {
    selectedRunId.value = runId
  }

  const queryKey = computed(() =>
    runsLoaded.value && selectedRunId.value
      ? `${refreshTick.value}:${selectedRunId.value}`
      : '',
  )

  watch(
    queryKey,
    (key, _prev, onCleanup) => {
      if (!key) return
      const controller = new AbortController()
      let active = true
      loading.value = true
      error.value = null

      const filters = createDefaultFilters()
      filters.runIds = [selectedRunId.value]

      fetchRecords(filters, controller.signal)
        .then((data) => {
          if (active) response.value = data
        })
        .catch((err) => {
          if (active && !(err instanceof DOMException && err.name === 'AbortError')) {
            error.value = err instanceof Error ? err.message : String(err)
          }
        })
        .finally(() => {
          if (active) loading.value = false
        })

      onCleanup(() => {
        active = false
        controller.abort()
      })
    },
    { immediate: true },
  )

  loadRuns()

  return {
    runs,
    selectedRunId,
    selectedRun,
    loadingRuns,
    response,
    loading,
    error,
    selectRun,
    refreshRuns,
  }
}
