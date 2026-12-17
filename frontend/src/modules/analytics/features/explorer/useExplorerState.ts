import { computed, reactive, shallowRef, watch } from 'vue'
import { fetchFilterFacets, fetchRecords, fetchRuns } from '@/modules/analytics/api/analyticsApi'
import type {
  DataScope,
  ExplorerFilterState,
  FilterFacetsResponse,
  RecordsResponse,
  RunSummary,
} from '@/modules/analytics/types/analytics'
import type { ScenarioType } from '@/modules/analytics/utils/scenario'

export interface ActiveFilterPill {
  key: string
  label: string
  clear: () => void
}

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
  const filters = reactive<ExplorerFilterState>(createDefaultFilters())
  const runs = shallowRef<RunSummary[]>([])
  const selectedRunId = shallowRef<string>(initialRunId ?? '')
  const runsLoaded = shallowRef(false)
  const loadingRuns = shallowRef(false)
  const refreshTick = shallowRef(0)

  const facets = shallowRef<FilterFacetsResponse | null>(null)
  const response = shallowRef<RecordsResponse | null>(null)
  const loading = shallowRef(false)
  const error = shallowRef<string | null>(null)

  const selectedRun = computed<RunSummary | null>(
    () => runs.value.find((r) => r.run_id === selectedRunId.value) ?? null,
  )

  const activeScenarioType = computed<Exclude<ScenarioType, 'other'> | null>(() => {
    if (
      filters.accessPaths.length === 1 &&
      filters.accessPaths[0] === 'direct' &&
      filters.routerTypes.length === 0
    ) {
      return 'direct'
    }
    if (
      filters.routerTypes.length === 1 &&
      filters.routerTypes[0] === 'aggregate' &&
      filters.accessPaths.length === 0
    ) {
      return 'aggregate'
    }
    if (
      filters.routerTypes.length === 1 &&
      filters.routerTypes[0] === 'semantic' &&
      filters.accessPaths.length === 0
    ) {
      return 'semantic'
    }
    return null
  })

  const activeTokenRatio = computed<string | null>(() =>
    filters.tokenRatios.length === 1 ? filters.tokenRatios[0] : null,
  )

  async function loadRuns() {
    loadingRuns.value = true
    try {
      const res = await fetchRuns({ includeStats: false })
      runs.value = res.runs
      if (initialRunId && res.runs.some((r) => r.run_id === initialRunId)) {
        selectedRunId.value = initialRunId
      } else if (res.runs.length > 0) {
        selectedRunId.value = res.runs[0].run_id
      }
      filters.runIds = selectedRunId.value ? [selectedRunId.value] : []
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
    filters.runIds = runId ? [runId] : []
    filters.accessPaths = []
    filters.routerTypes = []
    filters.routerAlgorithms = []
    filters.tokenRatios = []
    filters.testcaseIds = []
  }

  function selectScenarioTypeQuick(type: Exclude<ScenarioType, 'other'> | null) {
    if (type === null) {
      filters.accessPaths = []
      filters.routerTypes = []
    } else if (type === 'direct') {
      filters.accessPaths = ['direct']
      filters.routerTypes = []
    } else {
      filters.accessPaths = []
      filters.routerTypes = [type]
    }
  }

  function selectTokenRatioQuick(ratio: string | null) {
    filters.tokenRatios = ratio ? [ratio] : []
  }

  watch(
    () => filters.scope,
    async (scope, _prev, onCleanup) => {
      const controller = new AbortController()
      let active = true
      onCleanup(() => {
        active = false
        controller.abort()
      })
      try {
        const nextFacets = await fetchFilterFacets(scope, controller.signal)
        if (active) facets.value = nextFacets
      } catch (err) {
        if (active && !(err instanceof DOMException && err.name === 'AbortError')) {
          error.value = err instanceof Error ? err.message : String(err)
        }
      }
    },
    { immediate: true },
  )

  const filterSignature = computed(() =>
    runsLoaded.value ? `${refreshTick.value}:${JSON.stringify(filters)}` : '',
  )

  watch(
    filterSignature,
    (sig, _prev, onCleanup) => {
      if (!sig) return
      const controller = new AbortController()
      let active = true
      const timer = window.setTimeout(async () => {
        loading.value = true
        error.value = null
        try {
          const data = await fetchRecords(filters, controller.signal)
          if (active) response.value = data
        } catch (err) {
          if (active && !(err instanceof DOMException && err.name === 'AbortError')) {
            error.value = err instanceof Error ? err.message : String(err)
          }
        } finally {
          if (active) loading.value = false
        }
      }, 80)

      onCleanup(() => {
        active = false
        window.clearTimeout(timer)
        controller.abort()
      })
    },
    { immediate: true },
  )

  function setScope(scope: DataScope) {
    filters.scope = scope
  }

  function resetAdvancedFilters() {
    const keepRunIds = [...filters.runIds]
    Object.assign(filters, createDefaultFilters())
    filters.runIds = keepRunIds
  }

  function toggleSort(column: string) {
    if (filters.sortBy === column) {
      filters.sortOrder = filters.sortOrder === 'asc' ? 'desc' : 'asc'
    } else {
      filters.sortBy = column
      filters.sortOrder = column === 'throughput' || column === 'success_rate' ? 'desc' : 'asc'
    }
  }

  const activeAdvancedPills = computed<ActiveFilterPill[]>(() => {
    const pills: ActiveFilterPill[] = []

    if (filters.scope !== 'all') {
      const scopeLabels: Record<DataScope, string> = {
        all: '全部',
        single: '单机实例',
        cluster: '多节点集群',
        single_baseline: '单机基线',
        cluster_baseline: '集群基线',
      }
      pills.push({
        key: 'scope',
        label: `视图: ${scopeLabels[filters.scope]}`,
        clear: () => (filters.scope = 'all'),
      })
    }

    if (filters.baseline === 'true') {
      pills.push({ key: 'baseline', label: '类型: 仅基线', clear: () => (filters.baseline = 'all') })
    } else if (filters.baseline === 'false') {
      pills.push({ key: 'baseline', label: '类型: 仅临时测试', clear: () => (filters.baseline = 'all') })
    }

    if (filters.sloStatus !== 'all') {
      pills.push({
        key: 'slo',
        label: `SLO: ${filters.sloStatus === 'passed' ? '仅达标' : '仅违约'}`,
        clear: () => (filters.sloStatus = 'all'),
      })
    }

    if (filters.hasErrors !== 'all') {
      pills.push({
        key: 'errors',
        label: `错误: ${filters.hasErrors === 'true' ? '含错误' : '零错误'}`,
        clear: () => (filters.hasErrors = 'all'),
      })
    }

    const pushArray = (prefix: string, arr: string[], assign: (v: string[]) => void) => {
      for (const item of arr) {
        pills.push({
          key: `${prefix}:${item}`,
          label: `${prefix}: ${item}`,
          clear: () => assign(arr.filter((x) => x !== item)),
        })
      }
    }

    pushArray('版本', filters.versions, (v) => (filters.versions = v))
    pushArray('接入', filters.accessPaths, (v) => (filters.accessPaths = v))
    pushArray('路由', filters.routerTypes, (v) => (filters.routerTypes = v))
    pushArray('算法', filters.routerAlgorithms, (v) => (filters.routerAlgorithms = v))
    pushArray('输入输出', filters.tokenRatios, (v) => (filters.tokenRatios = v))
    pushArray('产品', filters.productTypes, (v) => (filters.productTypes = v))
    pushArray('模型', filters.models, (v) => (filters.models = v))
    pushArray('用例', filters.testcaseIds, (v) => (filters.testcaseIds = v))
    pushArray('硬件', filters.hwInfoIds, (v) => (filters.hwInfoIds = v))

    for (const c of filters.concurrencies) {
      pills.push({
        key: `conc:${c}`,
        label: `并发: C=${c}`,
        clear: () => (filters.concurrencies = filters.concurrencies.filter((x) => x !== c)),
      })
    }

    if (filters.concurrencyMin) {
      pills.push({
        key: 'concMin',
        label: `并发 ≥ ${filters.concurrencyMin}`,
        clear: () => (filters.concurrencyMin = ''),
      })
    }
    if (filters.concurrencyMax) {
      pills.push({
        key: 'concMax',
        label: `并发 ≤ ${filters.concurrencyMax}`,
        clear: () => (filters.concurrencyMax = ''),
      })
    }
    if (filters.dateFrom) {
      pills.push({
        key: 'dateFrom',
        label: `起始日期: ${filters.dateFrom}`,
        clear: () => (filters.dateFrom = ''),
      })
    }
    if (filters.dateTo) {
      pills.push({
        key: 'dateTo',
        label: `截止日期: ${filters.dateTo}`,
        clear: () => (filters.dateTo = ''),
      })
    }
    if (filters.keyword.trim()) {
      pills.push({
        key: 'keyword',
        label: `关键词: "${filters.keyword.trim()}"`,
        clear: () => (filters.keyword = ''),
      })
    }

    return pills
  })

  loadRuns()

  return {
    filters,
    runs,
    selectedRunId,
    selectedRun,
    activeScenarioType,
    activeTokenRatio,
    loadingRuns,
    facets,
    response,
    loading,
    error,
    activeAdvancedPills,
    selectRun,
    refreshRuns,
    selectScenarioTypeQuick,
    selectTokenRatioQuick,
    setScope,
    resetAdvancedFilters,
    toggleSort,
  }
}
