import type { PerfRecord, PerfSeries, RunSummary } from '@/modules/analytics/types/analytics'

export type ScenarioType = 'direct' | 'aggregate' | 'semantic' | 'other'

export interface ScenarioBadgeMeta {
  type: ScenarioType
  label: string
  shortLabel: string
  bg: string
  color: string
  border: string
}

const SCENARIO_META: Record<ScenarioType, ScenarioBadgeMeta> = {
  direct: {
    type: 'direct',
    label: '直连 Mock',
    shortLabel: '直连',
    bg: 'var(--accent-teal-soft)',
    color: 'var(--accent-teal)',
    border: 'var(--accent-teal)',
  },
  aggregate: {
    type: 'aggregate',
    label: '聚合路由',
    shortLabel: '聚合',
    bg: 'var(--accent-cobalt-soft)',
    color: 'var(--accent-cobalt)',
    border: 'var(--accent-cobalt)',
  },
  semantic: {
    type: 'semantic',
    label: '语义路由',
    shortLabel: '语义',
    bg: 'var(--accent-amber-soft)',
    color: 'var(--accent-amber)',
    border: 'var(--accent-amber)',
  },
  other: {
    type: 'other',
    label: '其他类型',
    shortLabel: '其他',
    bg: 'var(--bg-muted)',
    color: 'var(--ink-secondary)',
    border: 'var(--border-strong)',
  },
}

export const SCENARIO_FILTER_OPTIONS: Array<{
  value: Exclude<ScenarioType, 'other'>
  label: string
}> = [
  { value: 'direct', label: '直连 Mock' },
  { value: 'aggregate', label: '聚合路由' },
  { value: 'semantic', label: '语义路由' },
]

export function detectScenarioType(
  accessPath?: string | null,
  routerType?: string | null,
): ScenarioType {
  if (accessPath === 'direct' || routerType === 'direct') return 'direct'
  if (routerType === 'aggregate') return 'aggregate'
  if (routerType === 'semantic') return 'semantic'
  return 'other'
}

export function getScenarioMeta(
  accessPath?: string | null,
  routerType?: string | null,
): ScenarioBadgeMeta {
  return SCENARIO_META[detectScenarioType(accessPath, routerType)]
}

export function getScenarioMetaByType(type: ScenarioType): ScenarioBadgeMeta {
  return SCENARIO_META[type]
}

export function detectRunScenarioTypes(run: RunSummary): Array<Exclude<ScenarioType, 'other'>> {
  const result: Array<Exclude<ScenarioType, 'other'>> = []
  if (run.access_paths.includes('direct') || run.router_types.includes('direct')) {
    result.push('direct')
  }
  if (run.router_types.includes('aggregate')) {
    result.push('aggregate')
  }
  if (run.router_types.includes('semantic')) {
    result.push('semantic')
  }
  return result
}

export function formatTopologyCn(nodeCount: number): string {
  return nodeCount === 1 ? '单节点' : `${nodeCount}节点集群`
}

export function formatDeployModeCn(deployMode?: string | null): string {
  return deployMode === 'cluster' ? '3节点集群' : '单节点'
}

export function formatRunTopologyCn(run: RunSummary): string {
  return formatDeployModeCn(run.deploy_mode)
}

function parseTokenPart(raw: string): number | null {
  const m = /^\s*(\d+(?:\.\d+)?)\s*([kKmM])?\s*$/.exec(raw)
  if (!m) return null
  const num = Number(m[1])
  const unit = (m[2] ?? '').toLowerCase()
  if (unit === 'k') return Math.round(num * 1024)
  if (unit === 'm') return Math.round(num * 1024 * 1024)
  return Math.round(num)
}

export function parseTokenRatio(ratio?: string | null): { input: number | null; output: number | null } {
  if (!ratio || !ratio.includes(':')) return { input: null, output: null }
  const [l, r] = ratio.split(':', 2)
  return { input: parseTokenPart(l), output: parseTokenPart(r) }
}

export function compareTokenRatios(a?: string | null, b?: string | null): number {
  const pa = parseTokenRatio(a)
  const pb = parseTokenRatio(b)
  const ia = pa.input ?? Number.MAX_SAFE_INTEGER
  const ib = pb.input ?? Number.MAX_SAFE_INTEGER
  if (ia !== ib) return ia - ib
  const oa = pa.output ?? Number.MAX_SAFE_INTEGER
  const ob = pb.output ?? Number.MAX_SAFE_INTEGER
  if (oa !== ob) return oa - ob
  return String(a ?? '').localeCompare(String(b ?? ''))
}

export function formatTestModeCn(mode?: string | null): string {
  if (!mode || mode === 'step_steady') return '爬坡+稳态'
  if (mode === 'open_loop_rps') return '开放到达率(RPS)'
  if (mode === 'mixed_workload') return '长短混合负载'
  if (mode === 'spike') return '突发脉冲'
  if (mode === 'soak') return '长稳耐力'
  if (mode === 'chaos') return '异常混沌'
  if (mode === 'binary_search') return '二分寻优'
  return mode
}

export function formatRouteWithAlgo(
  accessPath?: string | null,
  routerType?: string | null,
  routerAlgorithm?: string | null,
): string {
  const meta = getScenarioMeta(accessPath, routerType)
  if (meta.type === 'direct' || !routerAlgorithm) return meta.label
  return `${meta.label} · ${routerAlgorithm}`
}

/**
 * Concise scenario label for chips/tables, e.g. "聚合路由 · least_conn · 300K:1K"
 */
export function formatScenarioShort(
  item: Pick<PerfSeries, 'access_path' | 'router_type' | 'router_algorithm' | 'token_ratio' | 'testcase_id'>,
): string {
  const parts = [formatRouteWithAlgo(item.access_path, item.router_type, item.router_algorithm)]
  if (item.token_ratio) parts.push(item.token_ratio)
  return parts.join(' · ')
}

/**
 * Human-friendly series label for compare headers/charts
 */
export function formatSeriesDisplayName(
  s: Pick<
    PerfSeries,
    | 'version'
    | 'node_count'
    | 'access_path'
    | 'router_type'
    | 'router_algorithm'
    | 'token_ratio'
    | 'baseline'
    | 'run_id'
  >,
  includeRunId = false,
): string {
  const routeLabel = formatRouteWithAlgo(s.access_path, s.router_type, s.router_algorithm)
  const ver = s.version ?? '-'
  const topo = formatTopologyCn(s.node_count)
  const ratio = s.token_ratio ? ` ${s.token_ratio}` : ''
  const tag = s.baseline ? ' [基线]' : ''
  if (includeRunId && s.run_id) {
    return `${s.run_id} · ${routeLabel}${ratio}`
  }
  return `${ver} ${topo} · ${routeLabel}${ratio}${tag}`
}

export interface GatewayOverheadItem {
  routeType: 'aggregate' | 'semantic'
  routeLabel: string
  tokenRatio: string
  sharedConcurrencies: number[]
  avgTtftOverheadMs: number | null
  avgTtftOverheadPct: number | null
  avgThroughputDeltaPct: number | null
}

/**
 * Computes gateway overhead vs direct mock when records contain both direct and gateway
 * points under matching (node_count, token_ratio, concurrency).
 */
export function computeGatewayOverheads(records: PerfRecord[]): GatewayOverheadItem[] {
  const directMap = new Map<string, PerfRecord>()
  const routeGroups = new Map<
    string,
    {
      routeType: 'aggregate' | 'semantic'
      nodeCount: number
      tokenRatio: string
      records: PerfRecord[]
    }
  >()

  for (const r of records) {
    const type = detectScenarioType(r.access_path, r.router_type)
    const ratio = r.token_ratio ?? '-'
    if (type === 'direct') {
      const key = `${r.node_count}::${ratio}::${r.concurrency}`
      if (!directMap.has(key)) directMap.set(key, r)
    } else if (type === 'aggregate' || type === 'semantic') {
      const grpKey = `${type}::${r.node_count}::${ratio}`
      const existing = routeGroups.get(grpKey)
      if (existing) existing.records.push(r)
      else {
        routeGroups.set(grpKey, {
          routeType: type,
          nodeCount: r.node_count,
          tokenRatio: ratio,
          records: [r],
        })
      }
    }
  }

  const results: GatewayOverheadItem[] = []
  for (const grp of routeGroups.values()) {
    const sharedConcs: number[] = []
    const ttftAbsList: number[] = []
    const ttftPctList: number[] = []
    const tpPctList: number[] = []

    for (const r of grp.records) {
      const direct = directMap.get(`${grp.nodeCount}::${grp.tokenRatio}::${r.concurrency}`)
      if (!direct) continue
      sharedConcs.push(r.concurrency)
      if (r.p90_ttft !== null && direct.p90_ttft !== null && direct.p90_ttft > 0) {
        const diff = r.p90_ttft - direct.p90_ttft
        ttftAbsList.push(diff)
        ttftPctList.push((diff / direct.p90_ttft) * 100)
      }
      if (r.throughput !== null && direct.throughput !== null && direct.throughput > 0) {
        tpPctList.push(((r.throughput - direct.throughput) / direct.throughput) * 100)
      }
    }

    if (sharedConcs.length === 0) continue
    sharedConcs.sort((a, b) => a - b)

    results.push({
      routeType: grp.routeType,
      routeLabel: SCENARIO_META[grp.routeType].label,
      tokenRatio: grp.tokenRatio,
      sharedConcurrencies: sharedConcs,
      avgTtftOverheadMs:
        ttftAbsList.length > 0
          ? Number((ttftAbsList.reduce((a, b) => a + b, 0) / ttftAbsList.length).toFixed(1))
          : null,
      avgTtftOverheadPct:
        ttftPctList.length > 0
          ? Number((ttftPctList.reduce((a, b) => a + b, 0) / ttftPctList.length).toFixed(1))
          : null,
      avgThroughputDeltaPct:
        tpPctList.length > 0
          ? Number((tpPctList.reduce((a, b) => a + b, 0) / tpPctList.length).toFixed(1))
          : null,
    })
  }

  return results
}
