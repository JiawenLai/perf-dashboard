<script setup lang="ts">
import { computed } from 'vue'
import { ArrowLeftRight, Plus, Sparkles, X } from 'lucide-vue-next'
import type { ComparePreset, PerfSeries } from '@/modules/analytics/types/analytics'
import { SERIES_PALETTE } from '@/shared/utils/format'
import {
  detectScenarioType,
  formatScenarioShort,
  formatTopologyCn,
} from '@/modules/analytics/utils/scenario'

const {
  series,
  presets,
  baselineKey,
  targetKeys,
  activePresetId,
  baselineOnly,
} = defineProps<{
  series: PerfSeries[]
  presets: ComparePreset[]
  baselineKey: string
  targetKeys: string[]
  activePresetId: string | null
  baselineOnly: boolean
}>()

const emit = defineEmits<{
  applyPreset: [preset: ComparePreset]
  'update:baselineKey': [key: string]
  setTargetAt: [index: number, key: string]
  addTarget: []
  removeTargetAt: [index: number]
  swap: []
  'update:baselineOnly': [val: boolean]
}>()

interface RunGroup {
  runId: string
  version: string | null
  baseline: boolean
  topology: string
  items: PerfSeries[]
}

const runGroups = computed<RunGroup[]>(() => {
  const map = new Map<string, PerfSeries[]>()
  for (const s of series) {
    const rid = s.run_id || s.execution_id
    const list = map.get(rid)
    if (list) list.push(s)
    else map.set(rid, [s])
  }
  return Array.from(map.entries()).map(([runId, items]) => {
    const first = items[0]
    return {
      runId,
      version: first.version,
      baseline: items.some((i) => i.baseline),
      topology: formatTopologyCn(first.node_count),
      items,
    }
  })
})

const seriesMap = computed(() => new Map(series.map((s) => [s.series_key, s])))

const baselineSeries = computed(() => seriesMap.value.get(baselineKey) ?? null)
const baselineRunId = computed(
  () => baselineSeries.value?.run_id || baselineSeries.value?.execution_id || '',
)
const baselineRunItems = computed(
  () => runGroups.value.find((g) => g.runId === baselineRunId.value)?.items ?? [],
)

function sameScenario(a: PerfSeries | null | undefined, b: PerfSeries): boolean {
  if (!a) return false
  if (a.testcase_id === b.testcase_id) return true
  return (
    detectScenarioType(a.access_path, a.router_type) ===
      detectScenarioType(b.access_path, b.router_type) &&
    a.token_ratio === b.token_ratio
  )
}

function runOptionText(g: RunGroup): string {
  const tag = g.baseline ? '基线' : '临时'
  return `${g.runId} · ${g.version ?? '-'} ${g.topology} [${tag}]`
}

function onSelectBaselineRun(runId: string) {
  const grp = runGroups.value.find((g) => g.runId === runId)
  if (!grp || grp.items.length === 0) return
  const matched = grp.items.find((i) => sameScenario(baselineSeries.value, i))
  emit('update:baselineKey', (matched ?? grp.items[0]).series_key)
}

function getTargetSeries(key: string): PerfSeries | null {
  return seriesMap.value.get(key) ?? null
}

function getTargetRunId(key: string): string {
  const s = getTargetSeries(key)
  return s?.run_id || s?.execution_id || ''
}

function getTargetRunItems(key: string): PerfSeries[] {
  const rid = getTargetRunId(key)
  return runGroups.value.find((g) => g.runId === rid)?.items ?? []
}

function onSelectTargetRun(slotIndex: number, runId: string) {
  const grp = runGroups.value.find((g) => g.runId === runId)
  if (!grp || grp.items.length === 0) return
  const used = new Set([baselineKey, ...targetKeys.filter((_, i) => i !== slotIndex)])
  const available = grp.items.filter((i) => !used.has(i.series_key))
  if (available.length === 0) return
  const matched = available.find((i) => sameScenario(baselineSeries.value, i))
  emit('setTargetAt', slotIndex, (matched ?? available[0]).series_key)
}

const canAddMore = computed(() => {
  if (targetKeys.length >= 3) return false
  const used = new Set([baselineKey, ...targetKeys])
  return series.some((s) => !used.has(s.series_key))
})

function slotLetter(idx: number): string {
  return String.fromCharCode(66 + idx) // B, C, D
}
</script>

<template>
  <section class="bench-panel p-4 space-y-3.5">
    <!-- Clean A vs B(C/D) Selector Row -->
    <div class="flex flex-col gap-3 lg:flex-row lg:items-start">
      <!-- Baseline A Card -->
      <div class="flex-1 rounded-xl border border-[var(--accent-cobalt)]/35 bg-[var(--accent-cobalt-soft)]/30 p-3">
        <div class="mb-1.5 flex items-center justify-between">
          <span class="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--accent-cobalt)]">
            <span class="h-2.5 w-2.5 rounded-full bg-[var(--accent-cobalt)]" />
            基准轮次 A
          </span>
          <span
            v-if="baselineSeries"
            class="font-mono-num text-[11px] text-[var(--ink-muted)]"
          >
            并发 [{{ baselineSeries.concurrencies.join('/') }}]
          </span>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <select
            :value="baselineRunId"
            aria-label="选择基准轮次 A"
            class="min-w-[200px] flex-1 rounded-lg border border-[var(--border-hairline)] bg-white px-2.5 py-1.5 font-mono-num text-xs font-semibold text-[var(--ink-primary)] focus:border-[var(--accent-cobalt)] focus:outline-none"
            @change="onSelectBaselineRun(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="grp in runGroups" :key="grp.runId" :value="grp.runId">
              {{ runOptionText(grp) }}
            </option>
          </select>

          <select
            v-if="baselineRunItems.length > 1"
            :value="baselineKey"
            aria-label="选择基准场景"
            class="rounded-lg border border-[var(--border-hairline)] bg-white px-2.5 py-1.5 text-xs font-medium text-[var(--ink-primary)] focus:border-[var(--accent-cobalt)] focus:outline-none"
            @change="emit('update:baselineKey', ($event.target as HTMLSelectElement).value)"
          >
            <option
              v-for="item in baselineRunItems"
              :key="item.series_key"
              :value="item.series_key"
            >
              {{ formatScenarioShort(item) }}
            </option>
          </select>
          <span
            v-else-if="baselineSeries"
            class="rounded-lg bg-white px-2.5 py-1.5 text-xs font-medium text-[var(--ink-secondary)]"
          >
            {{ formatScenarioShort(baselineSeries) }}
          </span>
        </div>
      </div>

      <!-- Swap Button -->
      <div class="flex items-center justify-center lg:pt-6">
        <button
          type="button"
          class="inline-flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] shadow-xs transition-all hover:border-[var(--accent-cobalt)] hover:text-[var(--accent-cobalt)]"
          title="互换基准 A 与对比 B"
          @click="emit('swap')"
        >
          <ArrowLeftRight class="h-4 w-4" />
        </button>
      </div>

      <!-- Target B / C / D Slots -->
      <div class="flex-[1.2] space-y-2">
        <div
          v-for="(tKey, idx) in targetKeys"
          :key="`${idx}-${tKey}`"
          class="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)]/70 p-3"
        >
          <div class="mb-1.5 flex items-center justify-between">
            <span class="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--ink-primary)]">
              <span
                class="h-2.5 w-2.5 rounded-full"
                :style="{ backgroundColor: SERIES_PALETTE[(idx + 1) % SERIES_PALETTE.length] }"
              />
              对比轮次 {{ slotLetter(idx) }}
            </span>

            <div class="flex items-center gap-2">
              <span
                v-if="getTargetSeries(tKey)"
                class="font-mono-num text-[11px] text-[var(--ink-muted)]"
              >
                并发 [{{ getTargetSeries(tKey)!.concurrencies.join('/') }}]
              </span>
              <button
                v-if="targetKeys.length > 1"
                type="button"
                class="rounded p-0.5 text-[var(--ink-muted)] hover:bg-white hover:text-[var(--status-fail)]"
                title="移除该对比组"
                @click="emit('removeTargetAt', idx)"
              >
                <X class="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <select
              :value="getTargetRunId(tKey)"
              :aria-label="`选择对比轮次 ${slotLetter(idx)}`"
              class="min-w-[200px] flex-1 rounded-lg border border-[var(--border-hairline)] bg-white px-2.5 py-1.5 font-mono-num text-xs font-semibold text-[var(--ink-primary)] focus:border-[var(--accent-cobalt)] focus:outline-none"
              @change="onSelectTargetRun(idx, ($event.target as HTMLSelectElement).value)"
            >
              <option
                v-for="grp in runGroups"
                :key="grp.runId"
                :value="grp.runId"
                :disabled="
                  grp.items.every(
                    (i) =>
                      i.series_key === baselineKey ||
                      targetKeys.some((k, kIdx) => kIdx !== idx && k === i.series_key),
                  )
                "
              >
                {{ runOptionText(grp) }}
              </option>
            </select>

            <select
              v-if="getTargetRunItems(tKey).length > 1"
              :value="tKey"
              :aria-label="`选择对比场景 ${slotLetter(idx)}`"
              class="rounded-lg border border-[var(--border-hairline)] bg-white px-2.5 py-1.5 text-xs font-medium text-[var(--ink-primary)] focus:border-[var(--accent-cobalt)] focus:outline-none"
              @change="emit('setTargetAt', idx, ($event.target as HTMLSelectElement).value)"
            >
              <option
                v-for="item in getTargetRunItems(tKey)"
                :key="item.series_key"
                :value="item.series_key"
                :disabled="
                  item.series_key === baselineKey ||
                  targetKeys.some((k, kIdx) => kIdx !== idx && k === item.series_key)
                "
              >
                {{ formatScenarioShort(item) }}{{ sameScenario(baselineSeries, item) ? ' (同场景)' : '' }}
              </option>
            </select>
            <span
              v-else-if="getTargetSeries(tKey)"
              class="rounded-lg bg-white px-2.5 py-1.5 text-xs font-medium text-[var(--ink-secondary)]"
            >
              {{ formatScenarioShort(getTargetSeries(tKey)!) }}
            </span>
          </div>
        </div>

        <button
          v-if="canAddMore"
          type="button"
          class="inline-flex items-center gap-1 rounded-lg border border-dashed border-[var(--border-strong)] bg-white px-3 py-1.5 text-xs font-medium text-[var(--ink-secondary)] transition-colors hover:border-[var(--accent-cobalt)] hover:text-[var(--accent-cobalt)]"
          @click="emit('addTarget')"
        >
          <Plus class="h-3.5 w-3.5" />
          添加对比轮次（最多 3 组）
        </button>
      </div>
    </div>

    <!-- Subtle Bottom Strip: Quick Presets + Baseline-only Toggle -->
    <div
      v-if="presets.length > 0"
      class="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] pt-2.5 text-xs"
    >
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="inline-flex items-center gap-1 text-[11px] text-[var(--ink-muted)]">
          <Sparkles class="h-3 w-3 text-[var(--accent-cobalt)]" />
          常用对比：
        </span>
        <button
          v-for="preset in presets"
          :key="preset.id"
          type="button"
          class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-all"
          :class="
            activePresetId === preset.id
              ? 'border-[var(--ink-primary)] bg-[var(--ink-primary)] text-white'
              : 'border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[var(--ink-secondary)] hover:bg-white hover:text-[var(--ink-primary)]'
          "
          :title="preset.description"
          @click="emit('applyPreset', preset)"
        >
          {{ preset.title }}
        </button>
      </div>

      <label class="inline-flex cursor-pointer items-center gap-1.5 text-[11px] text-[var(--ink-secondary)]">
        <input
          type="checkbox"
          :checked="baselineOnly"
          class="rounded border-[var(--border-strong)] accent-[var(--accent-cobalt)]"
          @change="emit('update:baselineOnly', ($event.target as HTMLInputElement).checked)"
        />
        仅列出版本基线
      </label>
    </div>
  </section>
</template>
