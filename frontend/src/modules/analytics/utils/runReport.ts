import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { compareTokenRatios, formatRouteWithAlgo } from '@/modules/analytics/utils/scenario'

export function acgTtftLossMs(r: PerfRecord) {
  const phases = r.acg_lifecycle_us
  if (r.access_path === 'direct' || r.router_type === 'direct') return null
  // 接口允许只上报一段耗时，完整的 TTFT 损耗需要请求和首响两段。
  if (phases?.req_to_mock?.p90 == null || phases.resp_to_perf?.p90 == null) return null
  return r.p90_acg_overhead_ms
}

export function pathKey(r: PerfRecord) {
  return JSON.stringify([r.access_path, r.router_type, r.router_algorithm])
}

export function pathLabel(r: PerfRecord) {
  if (r.access_path === 'direct' || r.router_type === 'direct') return '直连'
  if (r.router_type === 'semantic' && r.router_algorithm === 'embedding_cosine') return '语义路由'
  if (r.router_type === 'aggregate') {
    if (r.router_algorithm === 'least_conn') return '聚合 · 最少连接'
    if (r.router_algorithm === 'round_robin') return '聚合 · 轮询'
  }
  return formatRouteWithAlgo(r.access_path, r.router_type, r.router_algorithm)
}

export function benchmarkRoute(r: PerfRecord) {
  return {
    name: 'benchmark-detail',
    params: { runId: r.run_id, benchmarkId: r.benchmark_id },
    query: { version: r.build_info.version },
  }
}

export function sloMatrix(records: PerfRecord[]) {
  const specs = [...new Set(records.map((r) => r.token_ratio))].sort(compareTokenRatios)
  const groups = new Map<string, PerfRecord[]>()
  for (const r of records) {
    const key = pathKey(r)
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(r)
  }
  const paths = [...groups]
    .map(([key, points]) => {
      const cells = specs.map((spec) => {
        const group = points.filter((r) => r.token_ratio === spec)
        const evaluated = group.filter((r) => r.slo_passed != null)
        const passed = evaluated.filter((r) => r.slo_passed).length
        return {
          spec,
          passed,
          evaluated: evaluated.length,
          total: group.length,
          rate: evaluated.length ? passed / evaluated.length : null,
        }
      })
      return {
        key,
        label: pathLabel(points[0]),
        semantic: points[0].router_type === 'semantic',
        points,
        cells,
      }
    })
    .sort((a, b) => a.label.localeCompare(b.label, 'zh-CN'))
  return { specs, paths }
}
