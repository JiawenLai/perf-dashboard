import { requestJson } from '@/core/api/httpClient'
import type {
  CompareResponse,
  DataScope,
  ExplorerFilterState,
  FilterFacetsResponse,
  RecordsResponse,
  RunListResponse,
  SeriesListResponse,
  SetRunBaselineResponse,
} from '@/modules/analytics/types/analytics'

export function fetchFilterFacets(
  scope: DataScope,
  signal?: AbortSignal,
): Promise<FilterFacetsResponse> {
  const params = new URLSearchParams({ scope })
  return requestJson<FilterFacetsResponse>(`/filters?${params.toString()}`, { signal })
}

export function fetchRecords(
  filters: ExplorerFilterState,
  signal?: AbortSignal,
): Promise<RecordsResponse> {
  const params = new URLSearchParams()
  params.set('scope', filters.scope)
  params.set('sort_by', filters.sortBy)
  params.set('sort_order', filters.sortOrder)

  if (filters.baseline !== 'all') params.set('baseline', filters.baseline)
  if (filters.sloStatus !== 'all') params.set('slo_status', filters.sloStatus)
  if (filters.hasErrors !== 'all') params.set('has_errors', filters.hasErrors)

  for (const v of filters.runIds) params.append('run_id', v)
  for (const v of filters.versions) params.append('version', v)
  for (const v of filters.accessPaths) params.append('access_path', v)
  for (const v of filters.routerTypes) params.append('router_type', v)
  for (const v of filters.tokenRatios) params.append('token_ratio', v)
  for (const v of filters.productTypes) params.append('product_type', v)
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

  return requestJson<RecordsResponse>(`/records?${params.toString()}`, { signal })
}

export function fetchRuns(
  baselineOnly = false,
  signal?: AbortSignal,
): Promise<RunListResponse> {
  const params = new URLSearchParams()
  if (baselineOnly) params.set('baseline_only', 'true')
  const qs = params.toString()
  return requestJson<RunListResponse>(`/runs${qs ? `?${qs}` : ''}`, { signal })
}

export function setRunBaseline(
  runId: string,
  payload: { baseline: boolean; replace_existing?: boolean },
): Promise<SetRunBaselineResponse> {
  return requestJson<SetRunBaselineResponse>(`/runs/${encodeURIComponent(runId)}/baseline`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function fetchSeriesList(signal?: AbortSignal): Promise<SeriesListResponse> {
  return requestJson<SeriesListResponse>('/series', { signal })
}

export function runBaselineCompare(
  baselineKey: string,
  targetKeys: string[],
  signal?: AbortSignal,
): Promise<CompareResponse> {
  return requestJson<CompareResponse>('/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      baseline_key: baselineKey,
      target_keys: targetKeys,
    }),
    signal,
  })
}
