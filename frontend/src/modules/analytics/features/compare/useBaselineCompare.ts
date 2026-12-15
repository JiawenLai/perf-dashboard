import { computed, shallowRef, watch } from 'vue'
import { fetchSeriesList, runBaselineCompare } from '@/modules/analytics/api/analyticsApi'
import type { ComparePreset, CompareResponse, PerfSeries } from '@/modules/analytics/types/analytics'
import { detectScenarioType } from '@/modules/analytics/utils/scenario'

export interface CompareInitOptions {
  initialBaselineKey?: string
  initialRunIds?: string[]
}

function sameScenario(a: PerfSeries, b: PerfSeries): boolean {
  if (a.testcase_id === b.testcase_id) return true
  return (
    detectScenarioType(a.access_path, a.router_type) ===
      detectScenarioType(b.access_path, b.router_type) &&
    a.token_ratio === b.token_ratio
  )
}

export function useBaselineCompare(options: CompareInitOptions = {}) {
  const { initialBaselineKey, initialRunIds = [] } = options

  const allSeries = shallowRef<PerfSeries[]>([])
  const presets = shallowRef<ComparePreset[]>([])
  const baselineOnlyFilter = shallowRef(false)

  const baselineKey = shallowRef<string>('')
  const targetKeys = shallowRef<string[]>([])
  const activePresetId = shallowRef<string | null>(null)

  const comparison = shallowRef<CompareResponse | null>(null)
  const loadingSeries = shallowRef(false)
  const loadingCompare = shallowRef(false)
  const error = shallowRef<string | null>(null)

  const visibleSeries = computed(() =>
    baselineOnlyFilter.value ? allSeries.value.filter((s) => s.baseline) : allSeries.value,
  )

  function seriesByRun(list: PerfSeries[], runId: string): PerfSeries[] {
    return list.filter((s) => (s.run_id || s.execution_id) === runId)
  }

  function applyInitialRuns(list: PerfSeries[], runIds: string[]): boolean {
    const cleaned = Array.from(new Set(runIds.map((r) => r.trim()).filter(Boolean))).slice(0, 4)
    if (cleaned.length === 0) return false

    if (cleaned.length === 1) {
      const targetRunSeries = seriesByRun(list, cleaned[0])
      if (targetRunSeries.length === 0) return false

      // If this single run is not a baseline, try pairing against a matching baseline run
      const isBaselineRun = targetRunSeries.some((s) => s.baseline)
      if (!isBaselineRun) {
        for (const cand of targetRunSeries) {
          const matchingBase = list.find(
            (s) => s.baseline && (s.run_id || s.execution_id) !== cleaned[0] && sameScenario(s, cand),
          )
          if (matchingBase) {
            baselineKey.value = matchingBase.series_key
            targetKeys.value = [cand.series_key]
            return true
          }
        }
      }

      // Otherwise use this run as baseline A and pick best matching other series as B
      const base = targetRunSeries[0]
      const alt =
        list.find((s) => s.series_key !== base.series_key && sameScenario(s, base)) ??
        list.find((s) => s.series_key !== base.series_key)
      baselineKey.value = base.series_key
      targetKeys.value = alt ? [alt.series_key] : []
      return true
    }

    // 2 to 4 runs explicitly checked by user
    const groups = cleaned.map((rid) => seriesByRun(list, rid)).filter((g) => g.length > 0)
    if (groups.length < 2) return false

    const firstGroup = groups[0]
    const otherGroups = groups.slice(1)

    // Pick a scenario in firstGroup that matches the most other runs
    let bestBase = firstGroup[0]
    let bestMatchCount = -1
    for (const candidate of firstGroup) {
      const matches = otherGroups.filter((g) => g.some((s) => sameScenario(s, candidate))).length
      if (matches > bestMatchCount) {
        bestMatchCount = matches
        bestBase = candidate
      }
    }

    const pickedTargets: string[] = []
    for (const grp of otherGroups) {
      const match =
        grp.find((s) => s.series_key !== bestBase.series_key && sameScenario(s, bestBase)) ??
        grp.find((s) => s.series_key !== bestBase.series_key)
      if (match && !pickedTargets.includes(match.series_key)) {
        pickedTargets.push(match.series_key)
      }
    }

    baselineKey.value = bestBase.series_key
    targetKeys.value = pickedTargets.slice(0, 3)
    return pickedTargets.length > 0
  }

  async function loadSeries() {
    loadingSeries.value = true
    error.value = null
    try {
      const res = await fetchSeriesList()
      allSeries.value = res.series
      presets.value = res.presets

      if (initialRunIds.length > 0 && applyInitialRuns(res.series, initialRunIds)) {
        return
      }

      if (initialBaselineKey && res.series.some((s) => s.series_key === initialBaselineKey)) {
        baselineKey.value = initialBaselineKey
        const matchedPreset = res.presets.find((p) => p.baseline_key === initialBaselineKey)
        if (matchedPreset) {
          targetKeys.value = [...matchedPreset.target_keys]
          activePresetId.value = matchedPreset.id
        } else {
          const baseObj = res.series.find((s) => s.series_key === initialBaselineKey)
          const sameTc = baseObj
            ? res.series.find(
                (s) => s.series_key !== initialBaselineKey && sameScenario(s, baseObj),
              )
            : undefined
          const fallback = sameTc ?? res.series.find((s) => s.series_key !== initialBaselineKey)
          targetKeys.value = fallback ? [fallback.series_key] : []
        }
      } else if (res.presets.length > 0) {
        applyPreset(res.presets[0])
      } else if (res.series.length >= 2) {
        baselineKey.value = res.series[0].series_key
        targetKeys.value = [res.series[1].series_key]
      }
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loadingSeries.value = false
    }
  }

  function applyPreset(preset: ComparePreset) {
    baselineOnlyFilter.value = false
    activePresetId.value = preset.id
    baselineKey.value = preset.baseline_key
    targetKeys.value = [...preset.target_keys]
  }

  function setBaseline(key: string) {
    activePresetId.value = null
    baselineKey.value = key
    if (targetKeys.value.includes(key)) {
      targetKeys.value = targetKeys.value.filter((k) => k !== key)
    }
    if (targetKeys.value.length === 0) {
      const alt = allSeries.value.find((s) => s.series_key !== key)
      if (alt) targetKeys.value = [alt.series_key]
    }
  }

  function setTargetAt(index: number, key: string) {
    if (!key || key === baselineKey.value) return
    activePresetId.value = null
    const next = [...targetKeys.value]
    if (next.some((k, i) => i !== index && k === key)) return
    next[index] = key
    targetKeys.value = next
  }

  function addTargetSlot() {
    if (targetKeys.value.length >= 3) return
    const used = new Set([baselineKey.value, ...targetKeys.value])
    const baseObj = allSeries.value.find((s) => s.series_key === baselineKey.value)
    const candidate =
      (baseObj
        ? visibleSeries.value.find((s) => !used.has(s.series_key) && sameScenario(s, baseObj))
        : undefined) ?? visibleSeries.value.find((s) => !used.has(s.series_key))
    if (candidate) {
      activePresetId.value = null
      targetKeys.value = [...targetKeys.value, candidate.series_key]
    }
  }

  function removeTargetAt(index: number) {
    if (targetKeys.value.length <= 1) return
    activePresetId.value = null
    targetKeys.value = targetKeys.value.filter((_, i) => i !== index)
  }

  function swapBaselineAndFirstTarget() {
    if (!baselineKey.value || targetKeys.value.length === 0) return
    activePresetId.value = null
    const prevBase = baselineKey.value
    const [firstTarget, ...rest] = targetKeys.value
    baselineKey.value = firstTarget
    targetKeys.value = [prevBase, ...rest]
  }

  watch(
    [baselineKey, targetKeys],
    async ([bKey, tKeys], _prev, onCleanup) => {
      if (!bKey || tKeys.length === 0) {
        comparison.value = null
        return
      }
      const controller = new AbortController()
      let active = true
      onCleanup(() => {
        active = false
        controller.abort()
      })
      loadingCompare.value = true
      error.value = null
      try {
        const res = await runBaselineCompare(bKey, tKeys, controller.signal)
        if (active) comparison.value = res
      } catch (err) {
        if (active && !(err instanceof DOMException && err.name === 'AbortError')) {
          error.value = err instanceof Error ? err.message : String(err)
        }
      } finally {
        if (active) loadingCompare.value = false
      }
    },
    { immediate: false },
  )

  loadSeries()

  return {
    allSeries,
    visibleSeries,
    presets,
    baselineOnlyFilter,
    baselineKey,
    targetKeys,
    activePresetId,
    comparison,
    loadingSeries,
    loadingCompare,
    error,
    applyPreset,
    setBaseline,
    setTargetAt,
    addTargetSlot,
    removeTargetAt,
    swapBaselineAndFirstTarget,
  }
}
