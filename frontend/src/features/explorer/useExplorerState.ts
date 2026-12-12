import { computed, reactive, shallowRef, watch } from 'vue'
import { fetchFilterFacets, fetchRecords } from '@/api/perfApi'
import type {
  DataScope,
  ExplorerFilterState,
  FilterFacetsResponse,
  RecordsResponse,
} from '@/types/perf'

export interface ActiveFilterPill {
  key: string
  label: string
  clear: () => void
}

export function createDefaultFilters(): ExplorerFilterState {
  return {
    scope: 'all',
    baseline: 'all',
    versions: [],
    accessPaths: [],
    routerTypes: [],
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

export function useExplorerState() {
  const filters = reactive<ExplorerFilterState>(createDefaultFilters())
  const facets = shallowRef<FilterFacetsResponse | null>(null)
  const response = shallowRef<RecordsResponse | null>(null)
  const loading = shallowRef(false)
  const error = shallowRef<string | null>(null)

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

  const filterSignature = computed(() => JSON.stringify(filters))

  watch(
    filterSignature,
    (_sig, _prev, onCleanup) => {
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
      }, 120)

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

  function resetFilters(keepScope = true) {
    const currentScope = filters.scope
    Object.assign(filters, createDefaultFilters())
    if (keepScope) {
      filters.scope = currentScope
    }
  }

  function toggleSort(column: string) {
    if (filters.sortBy === column) {
      filters.sortOrder = filters.sortOrder === 'asc' ? 'desc' : 'asc'
    } else {
      filters.sortBy = column
      filters.sortOrder = column === 'throughput' || column === 'success_rate' ? 'desc' : 'asc'
    }
  }

  const activePills = computed<ActiveFilterPill[]>(() => {
    const pills: ActiveFilterPill[] = []

    if (filters.baseline === 'true') {
      pills.push({ key: 'baseline', label: '类型: 仅基线', clear: () => (filters.baseline = 'all') })
    } else if (filters.baseline === 'false') {
      pills.push({ key: 'baseline', label: '类型: 仅非基线', clear: () => (filters.baseline = 'all') })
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
        label: `错误: ${filters.hasErrors === 'true' ? '有错误' : '零错误'}`,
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
    pushArray('Token比', filters.tokenRatios, (v) => (filters.tokenRatios = v))
    pushArray('产品', filters.productTypes, (v) => (filters.productTypes = v))
    pushArray('模型', filters.models, (v) => (filters.models = v))
    pushArray('用例', filters.testcaseIds, (v) => (filters.testcaseIds = v))
    pushArray('硬件', filters.hwInfoIds, (v) => (filters.hwInfoIds = v))

    for (const c of filters.concurrencies) {
      pills.push({
        key: `conc:${c}`,
        label: `并发: ${c}`,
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

  return {
    filters,
    facets,
    response,
    loading,
    error,
    activePills,
    setScope,
    resetFilters,
    toggleSort,
  }
}
