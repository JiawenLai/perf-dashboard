import { requestJson } from '@/core/api/httpClient'
import { usePlatformStore, versionSignal } from '@/core/state/platformStore'
import type {
  BenchmarkDetailResponse,
  CompareResponse,
  DataScope,
  ExplorerFilterState,
  FilterFacetsResponse,
  OverviewResponse,
  RecordsResponse,
  RunListResponse,
  SeriesListResponse,
  SetRunBaselineResponse,
  TraceListResponse,
} from '@/modules/analytics/types/analytics'

function requestScoped<T>(path: string, init: RequestInit = {}, version?: string | null) {
  const selected = version ?? usePlatformStore().currentVersion.value
  if (!selected) throw new Error('请先选择压测版本')
  const query = new URLSearchParams({ version: selected })
  const scope = versionSignal()
  const signal = init.signal && AbortSignal.any ? AbortSignal.any([scope, init.signal]) : init.signal ?? scope
  return requestJson<T>(path + (path.includes('?') ? '&' : '?') + query, { ...init, signal })
}

export function fetchBaselineEvolution(signal?: AbortSignal) {
  return requestScoped<RecordsResponse>('/baselines/evolution', { signal })
}

export function fetchOverview(
  range: { from: string | null; to: string | null },
  signal?: AbortSignal,
): Promise<OverviewResponse> {
  const params = new URLSearchParams()
  if (range.from) params.set('started_from', range.from)
  if (range.to) params.set('started_to', range.to)
  return requestScoped<OverviewResponse>(`/analytics/overview?${params.toString()}`, { signal })
}

export function fetchFilterFacets(
  scope: DataScope,
  signal?: AbortSignal,
): Promise<FilterFacetsResponse> {
  const params = new URLSearchParams({ scope })
  return requestScoped<FilterFacetsResponse>(`/filters?${params.toString()}`, { signal })
}

export function fetchRecords(
  filters: ExplorerFilterState,
  signal?: AbortSignal,
  version?: string,
): Promise<RecordsResponse> {
  const params = new URLSearchParams()
  params.set('scope', filters.scope)
  params.set('sort_by', filters.sortBy)
  params.set('sort_order', filters.sortOrder)

  if (filters.baseline !== 'all') params.set('baseline', filters.baseline)
  if (filters.sloStatus !== 'all') params.set('slo_status', filters.sloStatus)
  if (filters.hasErrors !== 'all') params.set('has_errors', filters.hasErrors)

  for (const v of filters.runIds) params.append('run_id', v)
  for (const v of filters.accessPaths) params.append('access_path', v)
  for (const v of filters.routerTypes) params.append('router_type', v)
  for (const v of filters.routerAlgorithms) params.append('router_algorithm', v)
  for (const v of filters.tokenRatios) params.append('token_ratio', v)
  for (const v of filters.testcaseIds) params.append('testcase_id', v)
  for (const v of filters.hwInfoIds) params.append('hw_info_id', v)
  for (const v of filters.models) params.append('model', v)
  for (const c of filters.concurrencies) params.append('concurrency', String(c))

  if (filters.concurrencyMin.trim()) params.set('concurrency_min', filters.concurrencyMin.trim())
  if (filters.concurrencyMax.trim()) params.set('concurrency_max', filters.concurrencyMax.trim())
  if (filters.dateFrom) params.set('date_from', new Date(filters.dateFrom).toISOString())
  if (filters.dateTo) {
    const end = new Date(filters.dateTo)
    end.setHours(23, 59, 59, 999)
    params.set('date_to', end.toISOString())
  }
  if (filters.keyword.trim()) params.set('q', filters.keyword.trim())

  return requestScoped<RecordsResponse>(`/records?${params.toString()}`, { signal }, version)
}

export function fetchBenchmarkDetail(
  benchmarkId: string,
  signal?: AbortSignal,
): Promise<BenchmarkDetailResponse> {
  const qs = new URLSearchParams({ benchmark_id: benchmarkId })
  return requestScoped<BenchmarkDetailResponse>(`/benchmarks/detail?${qs.toString()}`, { signal })
}

export function fetchBenchmarkTraces(
  params: {
    benchmarkId: string
    status?: string
    phase?: string
    node?: string
    q?: string
    minTtftMs?: number | null
    sortBy?: 'ttft' | 'req_to_mock' | 'resp_to_perf' | 'e2el' | 'offset'
    page?: number
    pageSize?: number
  },
  signal?: AbortSignal,
): Promise<TraceListResponse> {
  const qs = new URLSearchParams({
    benchmark_id: params.benchmarkId,
    sort_by: params.sortBy ?? 'ttft',
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 25),
  })
  if (params.status && params.status !== 'all') qs.set('status', params.status)
  if (params.phase && params.phase !== 'all') qs.set('phase', params.phase)
  if (params.node && params.node !== 'all') qs.set('node', params.node)
  if (params.q && params.q.trim()) qs.set('q', params.q.trim())
  if (params.minTtftMs !== null && params.minTtftMs !== undefined) {
    qs.set('min_ttft_ms', String(params.minTtftMs))
  }
  return requestScoped<TraceListResponse>(`/benchmarks/traces?${qs.toString()}`, { signal })
}

export type RunsSortField = 'started_at' | 'build_time' | 'version' | 'duration_s'

export interface FetchRunsParams {
  baselineOnly?: boolean
  baseline?: boolean | null
  deployMode?: 'single' | 'cluster' | null
  version?: string | null
  testMode?: string | null
  q?: string | null
  startedFrom?: string | null
  startedTo?: string | null
  sortBy?: RunsSortField
  sortOrder?: 'asc' | 'desc'
  page?: number
  pageSize?: number
  includeStats?: boolean
}

export function fetchRuns(
  options: FetchRunsParams | boolean = false,
  signal?: AbortSignal,
): Promise<RunListResponse> {
  const opts: FetchRunsParams = typeof options === 'boolean' ? { baselineOnly: options } : options
  const params = new URLSearchParams()
  if (opts.baselineOnly) params.set('baseline_only', 'true')
  else if (opts.baseline !== undefined && opts.baseline !== null) {
    params.set('baseline', String(opts.baseline))
  }
  if (opts.deployMode) params.set('deploy_mode', opts.deployMode)
  if (opts.testMode) params.set('test_mode', opts.testMode)
  if (opts.q && opts.q.trim()) params.set('q', opts.q.trim())
  if (opts.startedFrom) params.set('started_from', opts.startedFrom)
  if (opts.startedTo) params.set('started_to', opts.startedTo)
  if (opts.sortBy) params.set('sort_by', opts.sortBy)
  if (opts.sortOrder) params.set('sort_order', opts.sortOrder)
  if (opts.page !== undefined) params.set('page', String(opts.page))
  if (opts.pageSize !== undefined) params.set('page_size', String(opts.pageSize))
  if (opts.includeStats !== undefined) params.set('include_stats', String(opts.includeStats))

  const qs = params.toString()
  return requestScoped<RunListResponse>(`/runs${qs ? `?${qs}` : ''}`, { signal }, opts.version)
}

export function setRunBaseline(
  runId: string,
  payload: { baseline: boolean; replace_existing?: boolean },
): Promise<SetRunBaselineResponse> {
  return requestScoped<SetRunBaselineResponse>(`/runs/${encodeURIComponent(runId)}/baseline`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function fetchSeriesList(signal?: AbortSignal): Promise<SeriesListResponse> {
  return requestScoped<SeriesListResponse>('/series', { signal })
}

export function runBaselineCompare(
  baselineKey: string,
  targetKeys: string[],
  signal?: AbortSignal,
): Promise<CompareResponse> {
  return requestScoped<CompareResponse>('/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      baseline_key: baselineKey,
      target_keys: targetKeys,
    }),
    signal,
  })
}

interface RunFocus {
  benchmark_ids: string[]
}

export function fetchRunFocus(runId: string, signal: AbortSignal) {
  return requestScoped<RunFocus>('/focus/runs/' + encodeURIComponent(runId), { signal })
}

export function setBenchmarkFocus(runId: string, benchmarkId: string, focused: boolean, signal: AbortSignal) {
  return requestScoped<RunFocus>('/focus/runs/' + encodeURIComponent(runId), {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ benchmark_id: benchmarkId, focused }),
    signal,
  })
}
