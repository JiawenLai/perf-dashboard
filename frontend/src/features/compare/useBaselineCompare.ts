import { computed, shallowRef, watch } from 'vue'
import { fetchSeriesList, runBaselineCompare } from '@/api/perfApi'
import type { ComparePreset, CompareResponse, PerfSeries } from '@/types/perf'

export function useBaselineCompare(initialBaselineKey?: string) {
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

  async function loadSeries() {
    loadingSeries.value = true
    error.value = null
    try {
      const res = await fetchSeriesList()
      allSeries.value = res.series
      presets.value = res.presets

      if (initialBaselineKey && res.series.some((s) => s.series_key === initialBaselineKey)) {
        baselineKey.value = initialBaselineKey
        const matchedPreset = res.presets.find((p) => p.baseline_key === initialBaselineKey)
        if (matchedPreset) {
          targetKeys.value = [...matchedPreset.target_keys]
          activePresetId.value = matchedPreset.id
        } else {
          const fallback = res.series.find((s) => s.series_key !== initialBaselineKey)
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

  function toggleTarget(key: string) {
    if (key === baselineKey.value) return
    activePresetId.value = null
    if (targetKeys.value.includes(key)) {
      if (targetKeys.value.length > 1) {
        targetKeys.value = targetKeys.value.filter((k) => k !== key)
      }
    } else if (targetKeys.value.length < 3) {
      targetKeys.value = [...targetKeys.value, key]
    }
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
    toggleTarget,
    swapBaselineAndFirstTarget,
  }
}
