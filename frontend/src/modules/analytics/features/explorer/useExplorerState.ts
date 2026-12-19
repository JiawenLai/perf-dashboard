import { computed, shallowRef, watch } from 'vue'
import { fetchRecords, fetchRuns } from '@/modules/analytics/api/analyticsApi'
import type {
  ExplorerFilterState,
  RecordsResponse,
  RunSummary,
  SetRunBaselineResponse,
} from '@/modules/analytics/types/analytics'

export function createDefaultFilters(): ExplorerFilterState {
  return {
    scope: 'all',
    baseline: 'all',
    runIds: [],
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
      runsLoaded.value = true
      if (res.runs.length > 0 && !selectedRunId.value) {
        selectedRunId.value = res.runs[0].run_id
      }
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loadingRuns.value = false
    }
  }

  function applyBaselineUpdate(result: SetRunBaselineResponse) {
    const replaced = new Set(result.replaced_run_ids)
    runs.value = runs.value.map((run) => {
      if (run.run_id === result.run_id) return { ...run, baseline: result.baseline }
      return replaced.has(run.run_id) ? { ...run, baseline: false } : run
    })
  }

  const reportResponse = computed(() => {
    const current = response.value
    const run = selectedRun.value
    if (!current || !run) return current
    const baselineRecords = run.baseline ? current.records.length : 0
    if (
      current.summary.baseline_records === baselineRecords &&
      current.series.every((series) => series.baseline === run.baseline)
    )
      return current
    return {
      ...current,
      records: current.records.map((record) => ({ ...record, baseline: run.baseline })),
      series: current.series.map((series) => ({ ...series, baseline: run.baseline })),
      summary: { ...current.summary, baseline_records: baselineRecords },
    }
  })

  function selectRun(runId: string) {
    selectedRunId.value = runId
  }

  const queryKey = computed(() => (runsLoaded.value && selectedRunId.value ? selectedRunId.value : ''))

  watch(
    queryKey,
    (key, _prev, onCleanup) => {
      if (!key) return
      response.value = null
      const controller = new AbortController()
      let active = true
      loading.value = true
      error.value = null

      const filters = createDefaultFilters()
      filters.runIds = [selectedRunId.value]

      fetchRecords(filters, controller.signal)
        .then((data) => {
          if (!active) return
          if (!selectedRun.value && data.total === 0) {
            error.value = '当前版本下未找到该轮次，请选择其他轮次或检查链接。'
            return
          }
          response.value = data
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
    response: reportResponse,
    loading,
    error,
    selectRun,
    applyBaselineUpdate,
  }
}
