import type {
  CompareResponse,
  DataScope,
  ExplorerFilterState,
  FilterFacetsResponse,
  HealthResponse,
  RecordsResponse,
  RunListResponse,
  SeriesListResponse,
  SetRunBaselineResponse,
} from '@/types/perf'

const API_BASE = '/api/v1'

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = (await res.json()) as { detail?: string }
      if (body.detail) detail = body.detail
    } catch {
      // keep status text
    }
    throw new Error(detail)
  }
  return (await res.json()) as T
}

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>(`${API_BASE}/health`, { signal })
}

export function fetchFilterFacets(
  scope: DataScope,
  signal?: AbortSignal,
): Promise<FilterFacetsResponse> {
  const params = new URLSearchParams({ scope })
  return requestJson<FilterFacetsResponse>(`${API_BASE}/filters?${params.toString()}`, { signal })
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

  return requestJson<RecordsResponse>(`${API_BASE}/records?${params.toString()}`, { signal })
}

export function fetchRuns(
  baselineOnly = false,
  signal?: AbortSignal,
): Promise<RunListResponse> {
  const params = new URLSearchParams()
  if (baselineOnly) params.set('baseline_only', 'true')
  const qs = params.toString()
  return requestJson<RunListResponse>(`${API_BASE}/runs${qs ? `?${qs}` : ''}`, { signal })
}

export function setRunBaseline(
  runId: string,
  payload: { baseline: boolean; replace_existing?: boolean },
): Promise<SetRunBaselineResponse> {
  return requestJson<SetRunBaselineResponse>(
    `${API_BASE}/runs/${encodeURIComponent(runId)}/baseline`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  )
}

export function fetchSeriesList(signal?: AbortSignal): Promise<SeriesListResponse> {
  return requestJson<SeriesListResponse>(`${API_BASE}/series`, { signal })
}

export function runBaselineCompare(
  baselineKey: string,
  targetKeys: string[],
  signal?: AbortSignal,
): Promise<CompareResponse> {
  return requestJson<CompareResponse>(`${API_BASE}/compare`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      baseline_key: baselineKey,
      target_keys: targetKeys,
    }),
    signal,
  })
}
