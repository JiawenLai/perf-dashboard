import { computed, shallowRef, watch } from 'vue'
import { fetchRecords, fetchRuns } from '@/modules/analytics/api/analyticsApi'
import { createDefaultFilters } from '@/modules/analytics/features/explorer/useExplorerState'
import type {
  PerfRecord,
  RunSloPolicy,
  RunSummary,
} from '@/modules/analytics/types/analytics'
import {
  compareTokenRatios,
  detectScenarioType,
  getScenarioMetaByType,
  type ScenarioType,
} from '@/modules/analytics/utils/scenario'

export const LATENCY_THRESHOLD_PCT = 5
export const SUCCESS_THRESHOLD_PP = 0.1

export type MetricDirection = 'improved' | 'regressed' | 'neutral'

export interface MetricCompareCell {
  aVal: number | null
  bVal: number | null
  /** Percentage delta for latency metrics; percentage-point delta for success rate */
  delta: number | null
  direction: MetricDirection
}

export interface ConcurrencyComparePoint {
  concurrency: number
  recordA: PerfRecord | null
  recordB: PerfRecord | null
  shared: boolean
  acg: MetricCompareCell
  ttft: MetricCompareCell
  e2el: MetricCompareCell
  successRate: MetricCompareCell
  sloTransition: 'FAIL->PASS' | 'PASS->FAIL' | null
  hasRegression: boolean
}

export interface ScenarioCompareRow {
  key: string
  scenarioType: ScenarioType
  routeModeLabel: string
  routeAlgorithm: string
  tokenRatio: string
  inputLabel: string
  outputLabel: string
  /** Whether both runs contain this scenario */
  shared: boolean
  onlySide: 'A' | 'B' | null
  sharedConcurrencies: number[]
  /** Representative shared concurrency (highest shared concurrency) for overview values */
  refConcurrency: number | null
  refRecordA: PerfRecord | null
  refRecordB: PerfRecord | null
  /** Highest SLO-compliant concurrency for each run */
  maxPassA: number | null
  maxPassB: number | null
  maxTestedA: number | null
  maxTestedB: number | null
  concDirection: MetricDirection
  acg: MetricCompareCell
  ttft: MetricCompareCell
  e2el: MetricCompareCell
  successRate: MetricCompareCell
  improvedCount: number
  regressedCount: number
  neutralCount: number
  points: ConcurrencyComparePoint[]
}

export interface MetricSummaryStat {
  key: 'conc' | 'acg' | 'ttft' | 'e2el' | 'success'
  label: string
  improved: number
  regressed: number
  neutral: number
  total: number
}

export interface RunCompareInitOptions {
  baseVersion?: string
  initialRunA?: string
  initialRunB?: string
  initialRuns?: string[]
  initialBaselineSeriesKey?: string
}

const SCENARIO_ORDER: Record<ScenarioType, number> = {
  aggregate: 0,
  semantic: 1,
  direct: 2,
  other: 3,
}

function splitTokenRatio(ratio: string): { input: string; output: string } {
  if (!ratio.includes(':')) return { input: ratio, output: '—' }
  const [inp, out] = ratio.split(':', 2)
  return { input: inp.trim(), output: out.trim() }
}

export function buildScenarioKey(r: PerfRecord): string {
  const st = detectScenarioType(r.access_path, r.router_type)
  const algo = st === 'direct' ? 'none' : (r.router_algorithm ?? '默认')
  const ratio = r.token_ratio ?? '默认'
  return `${st}::${algo}::${ratio}`
}

function evalLatencyMetric(aVal: number | null, bVal: number | null): MetricCompareCell {
  if (aVal === null || bVal === null || aVal <= 0) {
    return { aVal, bVal, delta: null, direction: 'neutral' }
  }
  const pct = Number((((bVal - aVal) / aVal) * 100).toFixed(1))
  let direction: MetricDirection = 'neutral'
  if (pct <= -LATENCY_THRESHOLD_PCT) direction = 'improved'
  else if (pct >= LATENCY_THRESHOLD_PCT) direction = 'regressed'
  return { aVal, bVal, delta: pct, direction }
}

function evalSuccessMetric(aVal: number | null, bVal: number | null): MetricCompareCell {
  if (aVal === null || bVal === null) {
    return { aVal, bVal, delta: null, direction: 'neutral' }
  }
  const pp = Number(((bVal - aVal) * 100).toFixed(2))
  let direction: MetricDirection = 'neutral'
  if (pp >= SUCCESS_THRESHOLD_PP) direction = 'improved'
  else if (pp <= -SUCCESS_THRESHOLD_PP) direction = 'regressed'
  return { aVal, bVal, delta: pp, direction }
}

function evalMaxConcurrencyDirection(
  aMax: number | null,
  bMax: number | null,
  hasA: boolean,
  hasB: boolean,
): MetricDirection {
  if (!hasA || !hasB) return 'neutral'
  const av = aMax ?? 0
  const bv = bMax ?? 0
  if (bv > av) return 'improved'
  if (bv < av) return 'regressed'
  return 'neutral'
}

function sloSignature(slo: RunSloPolicy | null | undefined): string {
  if (!slo) return ''
  const defAcg = slo.default?.p90_acg_overhead_ms ?? ''
  const defSr = slo.default?.success_rate_min ?? ''
  const overrides = Object.entries(slo.by_input ?? {})
    .sort(([ka], [kb]) => ka.localeCompare(kb))
    .map(([k, v]) => `${k}:${v?.p90_acg_overhead_ms ?? ''}:${v?.success_rate_min ?? ''}`)
    .join(',')
  return `${defAcg}|${defSr}|${overrides}`
}

export function formatSloPolicyCompact(slo: RunSloPolicy | null | undefined): string {
  if (!slo) return '未配置'
  const parts: string[] = []
  if (slo.default?.p90_acg_overhead_ms !== null && slo.default?.p90_acg_overhead_ms !== undefined) {
    const overrides = Object.entries(slo.by_input ?? {})
      .filter(([, c]) => c?.p90_acg_overhead_ms !== null && c?.p90_acg_overhead_ms !== undefined)
      .map(([k, c]) => `${k.replace(':1K', '')}≤${Math.round(c.p90_acg_overhead_ms!)}ms`)
    const base = `过ACG ≤ ${Math.round(slo.default.p90_acg_overhead_ms)}ms`
    parts.push(overrides.length > 0 ? `${base} (${overrides.join('/')})` : base)
  }
  if (slo.default?.success_rate_min !== null && slo.default?.success_rate_min !== undefined) {
    parts.push(`成功率 ≥ ${Number((slo.default.success_rate_min * 100).toFixed(1))}%`)
  }
  return parts.join(' · ') || '未配置'
}

export function useRunCompare(options: RunCompareInitOptions = {}) {
  const runs = shallowRef<RunSummary[]>([])
  const runAId = shallowRef<string>('')
  const runBId = shallowRef<string>('')
  const recordsA = shallowRef<PerfRecord[]>([])
  const recordsB = shallowRef<PerfRecord[]>([])

  const loadingRuns = shallowRef(false)
  const loadingRecords = shallowRef(false)
  const error = shallowRef<string | null>(null)
  const resolvedScenarioFromSeries = shallowRef<string | null>(null)

  const runMap = computed(() => new Map(runs.value.map((r) => [r.run_id, r])))
  const runA = computed(() => runMap.value.get(runAId.value) ?? null)
  const runB = computed(() => runMap.value.get(runBId.value) ?? null)

  function pickDefaultPair(list: RunSummary[]): { a: string; b: string } {
    if (list.length === 0) return { a: '', b: '' }
    if (list.length === 1) return { a: list[0].run_id, b: '' }

    // Prefer latest candidate (B) vs latest same-topology baseline (A)
    const latestCandidate = list.find((r) => !r.baseline)
    if (latestCandidate) {
      const sameTopoBase = list.find(
        (r) => r.baseline && r.deploy_mode === latestCandidate.deploy_mode,
      )
      if (sameTopoBase) {
        return { a: sameTopoBase.run_id, b: latestCandidate.run_id }
      }
    }

    // Fallback: latest two same-topology runs (older as A, newer as B)
    const first = list[0]
    const sameTopoSecond = list.find(
      (r) => r.run_id !== first.run_id && r.deploy_mode === first.deploy_mode,
    )
    if (sameTopoSecond) {
      return { a: sameTopoSecond.run_id, b: first.run_id }
    }
    return { a: list[1].run_id, b: first.run_id }
  }

  function findBaselineFor(target: RunSummary, list: RunSummary[]): RunSummary | null {
    return (
      list.find(
        (r) =>
          r.run_id !== target.run_id && r.baseline && r.deploy_mode === target.deploy_mode,
      ) ??
      list.find((r) => r.run_id !== target.run_id && r.deploy_mode === target.deploy_mode) ??
      list.find((r) => r.run_id !== target.run_id) ??
      null
    )
  }

  async function loadRuns() {
    loadingRuns.value = true
    error.value = null
    try {
      const res = await fetchRuns({
        includeStats: false,
        sortBy: 'started_at',
        sortOrder: 'desc',
      })
      if (options.baseVersion) {
        const bases = await fetchRuns({ version: options.baseVersion, includeStats: false })
        runs.value = [...bases.runs, ...res.runs]
        const target = res.runs.find(r => r.run_id === options.initialRunB) ?? res.runs[0]
        const matching = bases.runs.filter(r => r.deploy_mode === target?.deploy_mode)
        const base = bases.runs.find(r => r.run_id === options.initialRunA)
          ?? matching.find(r => r.baseline) ?? matching[0] ?? bases.runs[0]
        runAId.value = base?.run_id ?? ''
        runBId.value = target?.run_id ?? ''
        return
      }
      runs.value = res.runs
      const byId = new Map(res.runs.map((r) => [r.run_id, r]))

      // Resolve initial selection priority: ?a=&b= -> ?runs= -> ?baseline=run::tc -> default
      const initA = options.initialRunA?.trim()
      const initB = options.initialRunB?.trim()
      if (initA && initB && byId.has(initA) && byId.has(initB) && initA !== initB) {
        runAId.value = initA
        runBId.value = initB
        return
      }
      if (initB && byId.has(initB)) {
        const targetRun = byId.get(initB)!
        const base = findBaselineFor(targetRun, res.runs)
        runAId.value = base?.run_id ?? ''
        runBId.value = initB
        return
      }
      if (initA && byId.has(initA)) {
        const baseRun = byId.get(initA)!
        const alt = findBaselineFor(baseRun, res.runs)
        runAId.value = initA
        runBId.value = alt?.run_id ?? ''
        return
      }

      const initRuns = (options.initialRuns ?? []).filter((id) => byId.has(id))
      if (initRuns.length >= 2) {
        runAId.value = initRuns[0]
        runBId.value = initRuns[1]
        return
      }
      if (initRuns.length === 1) {
        const single = byId.get(initRuns[0])!
        const paired = findBaselineFor(single, res.runs)
        if (!single.baseline && paired?.baseline) {
          runAId.value = paired.run_id
          runBId.value = single.run_id
        } else {
          runAId.value = single.run_id
          runBId.value = paired?.run_id ?? ''
        }
        return
      }

      if (options.initialBaselineSeriesKey && options.initialBaselineSeriesKey.includes('::')) {
        const [seriesRunId] = options.initialBaselineSeriesKey.split('::', 2)
        const r = byId.get(seriesRunId)
        if (r) {
          const paired = findBaselineFor(r, res.runs)
          if (!r.baseline && paired?.baseline) {
            runAId.value = paired.run_id
            runBId.value = r.run_id
          } else {
            runAId.value = r.run_id
            runBId.value = paired?.run_id ?? ''
          }
          return
        }
      }

      const def = pickDefaultPair(res.runs)
      runAId.value = def.a
      runBId.value = def.b
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loadingRuns.value = false
    }
  }

  watch(
    [runAId, runBId],
    async ([aId, bId], _prev, onCleanup) => {
      if (!aId || !bId || aId === bId) {
        recordsA.value = []
        recordsB.value = []
        return
      }
      const controller = new AbortController()
      let active = true
      onCleanup(() => {
        active = false
        controller.abort()
      })
      loadingRecords.value = true
      error.value = null
      try {
        const load = (runIds: string[], version?: string) => fetchRecords(
          { ...createDefaultFilters(), runIds },
          controller.signal,
          version,
        )
        const batches = options.baseVersion
          ? await Promise.all([load([aId], options.baseVersion), load([bId])])
          : [await load([aId, bId])]
        const records = batches.flatMap(batch => batch.records)
        if (!active) return
        recordsA.value = records.filter((r) => r.run_id === aId)
        recordsB.value = records.filter((r) => r.run_id === bId)

        // If entered from ?baseline=run::tc, locate matching scenario key once
        if (options.initialBaselineSeriesKey && !resolvedScenarioFromSeries.value) {
          const matched = records.find(
            (r) => r.series_key === options.initialBaselineSeriesKey,
          )
          if (matched) {
            resolvedScenarioFromSeries.value = buildScenarioKey(matched)
          }
        }
      } catch (err) {
        if (active && !(err instanceof DOMException && err.name === 'AbortError')) {
          error.value = err instanceof Error ? err.message : String(err)
        }
      } finally {
        if (active) loadingRecords.value = false
      }
    },
    { immediate: false },
  )

  const deployModeMismatch = computed(
    () => Boolean(runA.value && runB.value && runA.value.deploy_mode !== runB.value.deploy_mode),
  )

  const sloPolicyMismatch = computed(() => {
    if (!runA.value || !runB.value) return false
    return sloSignature(runA.value.slo) !== sloSignature(runB.value.slo)
  })

  const scenarioRows = computed<ScenarioCompareRow[]>(() => {
    const mapA = new Map<string, PerfRecord[]>()
    const mapB = new Map<string, PerfRecord[]>()

    for (const r of recordsA.value) {
      const k = buildScenarioKey(r)
      const list = mapA.get(k)
      if (list) list.push(r)
      else mapA.set(k, [r])
    }
    for (const r of recordsB.value) {
      const k = buildScenarioKey(r)
      const list = mapB.get(k)
      if (list) list.push(r)
      else mapB.set(k, [r])
    }

    const allKeys = Array.from(new Set([...mapA.keys(), ...mapB.keys()]))
    const rows: ScenarioCompareRow[] = []

    for (const key of allKeys) {
      const listA = (mapA.get(key) ?? []).slice().sort((a, b) => a.concurrency - b.concurrency)
      const listB = (mapB.get(key) ?? []).slice().sort((a, b) => a.concurrency - b.concurrency)
      const sample = listB[0] ?? listA[0]
      if (!sample) continue

      const st = detectScenarioType(sample.access_path, sample.router_type)
      const meta = getScenarioMetaByType(st)
      const algo = st === 'direct' ? '—' : (sample.router_algorithm ?? '默认')
      const ratio = sample.token_ratio ?? '默认'
      const { input, output } = splitTokenRatio(ratio)

      const byConcA = new Map(listA.map((r) => [r.concurrency, r]))
      const byConcB = new Map(listB.map((r) => [r.concurrency, r]))
      const allConcs = Array.from(new Set([...byConcA.keys(), ...byConcB.keys()])).sort(
        (a, b) => a - b,
      )
      const sharedConcurrencies = allConcs.filter((c) => byConcA.has(c) && byConcB.has(c))

      const points: ConcurrencyComparePoint[] = allConcs.map((c) => {
        const ra = byConcA.get(c) ?? null
        const rb = byConcB.get(c) ?? null
        const acg = evalLatencyMetric(ra?.p90_acg_overhead_ms ?? null, rb?.p90_acg_overhead_ms ?? null)
        const ttft = evalLatencyMetric(ra?.p90_ttft ?? null, rb?.p90_ttft ?? null)
        const e2el = evalLatencyMetric(ra?.p90_e2el ?? null, rb?.p90_e2el ?? null)
        const successRate = evalSuccessMetric(ra?.success_rate ?? null, rb?.success_rate ?? null)

        let sloTransition: 'FAIL->PASS' | 'PASS->FAIL' | null = null
        if (ra?.slo_passed === false && rb?.slo_passed === true) sloTransition = 'FAIL->PASS'
        else if (ra?.slo_passed === true && rb?.slo_passed === false) sloTransition = 'PASS->FAIL'

        const hasRegression =
          acg.direction === 'regressed' ||
          ttft.direction === 'regressed' ||
          e2el.direction === 'regressed' ||
          successRate.direction === 'regressed' ||
          sloTransition === 'PASS->FAIL'

        return {
          concurrency: c,
          recordA: ra,
          recordB: rb,
          shared: Boolean(ra && rb),
          acg,
          ttft,
          e2el,
          successRate,
          sloTransition,
          hasRegression,
        }
      })

      const passingA = listA.filter((r) => r.slo_passed === true)
      const passingB = listB.filter((r) => r.slo_passed === true)
      const maxPassA = passingA.length > 0 ? passingA[passingA.length - 1].concurrency : null
      const maxPassB = passingB.length > 0 ? passingB[passingB.length - 1].concurrency : null
      const maxTestedA = listA.length > 0 ? listA[listA.length - 1].concurrency : null
      const maxTestedB = listB.length > 0 ? listB[listB.length - 1].concurrency : null

      const shared = listA.length > 0 && listB.length > 0
      const onlySide: 'A' | 'B' | null = shared ? null : listA.length > 0 ? 'A' : 'B'

      // Representative point: highest shared concurrency (or highest point of single side)
      const refConcurrency =
        sharedConcurrencies.length > 0
          ? sharedConcurrencies[sharedConcurrencies.length - 1]
          : allConcs[allConcs.length - 1] ?? null
      const refPoint =
        refConcurrency !== null ? points.find((p) => p.concurrency === refConcurrency) : undefined

      const concDirection = sloPolicyMismatch.value
        ? 'neutral'
        : evalMaxConcurrencyDirection(maxPassA, maxPassB, listA.length > 0, listB.length > 0)

      const acg: MetricCompareCell = refPoint?.acg ?? {
        aVal: null,
        bVal: null,
        delta: null,
        direction: 'neutral',
      }
      const ttft: MetricCompareCell = refPoint?.ttft ?? {
        aVal: null,
        bVal: null,
        delta: null,
        direction: 'neutral',
      }
      const e2el: MetricCompareCell = refPoint?.e2el ?? {
        aVal: null,
        bVal: null,
        delta: null,
        direction: 'neutral',
      }
      const successRate: MetricCompareCell = refPoint?.successRate ?? {
        aVal: null,
        bVal: null,
        delta: null,
        direction: 'neutral',
      }

      // Count metric directions across applicable metrics for this scenario
      const dirs: MetricDirection[] = []
      if (shared && !sloPolicyMismatch.value) dirs.push(concDirection)
      if (shared && st !== 'direct' && acg.delta !== null) dirs.push(acg.direction)
      if (shared && ttft.delta !== null) dirs.push(ttft.direction)
      if (shared && e2el.delta !== null) dirs.push(e2el.direction)
      if (shared && successRate.delta !== null) dirs.push(successRate.direction)

      const improvedCount = dirs.filter((d) => d === 'improved').length
      const regressedCount = dirs.filter((d) => d === 'regressed').length
      const neutralCount = dirs.filter((d) => d === 'neutral').length

      rows.push({
        key,
        scenarioType: st,
        routeModeLabel: meta.label,
        routeAlgorithm: algo,
        tokenRatio: ratio,
        inputLabel: input,
        outputLabel: output,
        shared,
        onlySide,
        sharedConcurrencies,
        refConcurrency,
        refRecordA: refPoint?.recordA ?? null,
        refRecordB: refPoint?.recordB ?? null,
        maxPassA,
        maxPassB,
        maxTestedA,
        maxTestedB,
        concDirection,
        acg,
        ttft,
        e2el,
        successRate,
        improvedCount,
        regressedCount,
        neutralCount,
        points,
      })
    }

    return rows.sort(
      (a, b) =>
        Number(b.shared) - Number(a.shared) ||
        compareTokenRatios(a.tokenRatio, b.tokenRatio) ||
        SCENARIO_ORDER[a.scenarioType] - SCENARIO_ORDER[b.scenarioType] ||
        a.routeAlgorithm.localeCompare(b.routeAlgorithm),
    )
  })

  const metricSummaries = computed<MetricSummaryStat[]>(() => {
    const sharedRows = scenarioRows.value.filter((r) => r.shared)
    const countDir = (dirs: MetricDirection[]) => ({
      improved: dirs.filter((d) => d === 'improved').length,
      regressed: dirs.filter((d) => d === 'regressed').length,
      neutral: dirs.filter((d) => d === 'neutral').length,
      total: dirs.length,
    })

    const acgRows = sharedRows.filter((r) => r.scenarioType !== 'direct' && r.acg.delta !== null)
    const ttftRows = sharedRows.filter((r) => r.ttft.delta !== null)
    const e2elRows = sharedRows.filter((r) => r.e2el.delta !== null)
    const srRows = sharedRows.filter((r) => r.successRate.delta !== null)

    return [
      {
        key: 'acg',
        label: '过ACG P90',
        ...countDir(acgRows.map((r) => r.acg.direction)),
      },
      {
        key: 'conc',
        label: 'SLO 最高并发',
        ...countDir(sloPolicyMismatch.value ? [] : sharedRows.map((r) => r.concDirection)),
      },
      {
        key: 'ttft',
        label: 'TTFT P90',
        ...countDir(ttftRows.map((r) => r.ttft.direction)),
      },
      {
        key: 'e2el',
        label: 'E2E P90',
        ...countDir(e2elRows.map((r) => r.e2el.direction)),
      },
      {
        key: 'success',
        label: '成功率',
        ...countDir(srRows.map((r) => r.successRate.direction)),
      },
    ]
  })

  function swapRuns() {
    if (!runAId.value || !runBId.value) return
    const prevA = runAId.value
    runAId.value = runBId.value
    runBId.value = prevA
  }

  loadRuns()

  return {
    runs,
    runAId,
    runBId,
    runA,
    runB,
    recordsA,
    recordsB,
    loadingRuns,
    loadingRecords,
    error,
    deployModeMismatch,
    sloPolicyMismatch,
    scenarioRows,
    metricSummaries,
    resolvedScenarioFromSeries,
    swapRuns,
  }
}
