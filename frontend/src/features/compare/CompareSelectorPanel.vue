<script setup lang="ts">
import { ArrowLeftRight, Check, Sparkles } from 'lucide-vue-next'
import type { ComparePreset, PerfSeries } from '@/types/perf'
import { SERIES_PALETTE } from '@/utils/format'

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
  toggleTarget: [key: string]
  swap: []
  'update:baselineOnly': [val: boolean]
}>()

function targetColor(seriesKey: string): string {
  const idx = targetKeys.indexOf(seriesKey)
  if (idx === -1) return '#94a3b8'
  return SERIES_PALETTE[(idx + 1) % SERIES_PALETTE.length]
}
</script>

<template>
  <section class="bench-panel p-4 space-y-4">
    <!-- Quick Comparison Presets -->
    <div v-if="presets.length > 0">
      <div class="mb-2 flex items-center justify-between">
        <div class="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
          <Sparkles class="h-3.5 w-3.5 text-[var(--accent-cobalt)]" />
          推荐对比预设（一键加载）
        </div>
        <label class="inline-flex cursor-pointer items-center gap-1.5 text-xs text-[var(--ink-secondary)]">
          <input
            type="checkbox"
            :checked="baselineOnly"
            class="rounded border-[var(--border-strong)] accent-[var(--accent-cobalt)]"
            @change="emit('update:baselineOnly', ($event.target as HTMLInputElement).checked)"
          />
          仅列出基线序列 (baseline=true)
        </label>
      </div>
      <div class="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-4">
        <button
          v-for="preset in presets"
          :key="preset.id"
          type="button"
          class="rounded-lg border p-2.5 text-left transition-all"
          :class="
            activePresetId === preset.id
              ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)]/70 shadow-xs'
              : 'border-[var(--border-hairline)] bg-[var(--bg-canvas)] hover:border-[var(--border-strong)] hover:bg-white'
          "
          @click="emit('applyPreset', preset)"
        >
          <div class="text-xs font-semibold text-[var(--ink-primary)]">{{ preset.title }}</div>
          <div class="mt-0.5 line-clamp-2 text-[11px] text-[var(--ink-muted)]">
            {{ preset.description }}
          </div>
        </button>
      </div>
    </div>

    <!-- Custom Baseline A vs Targets B/C/D -->
    <div class="grid grid-cols-1 gap-4 border-t border-[var(--border-hairline)] pt-3 lg:grid-cols-12">
      <!-- Baseline A Picker -->
      <div class="lg:col-span-5">
        <div class="mb-1.5 flex items-center justify-between">
          <span class="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--ink-primary)]">
            <span class="h-2.5 w-2.5 rounded-full" style="background: var(--accent-cobalt)" />
            基准组 A (Reference Baseline)
          </span>
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded border border-[var(--border-hairline)] bg-white px-2 py-0.5 text-[11px] font-medium text-[var(--ink-secondary)] hover:border-[var(--accent-cobalt)] hover:text-[var(--accent-cobalt)]"
            @click="emit('swap')"
          >
            <ArrowLeftRight class="h-3 w-3" />
            互换 A ↔ B
          </button>
        </div>

        <select
          :value="baselineKey"
          class="w-full rounded-md border border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)]/35 px-3 py-2 text-xs font-medium text-[var(--ink-primary)] focus:outline-none"
          @change="emit('update:baselineKey', ($event.target as HTMLSelectElement).value)"
        >
          <option v-for="s in series" :key="s.series_key" :value="s.series_key">
            {{ s.label }} · 并发 [{{ s.concurrencies.join('/') }}]
          </option>
        </select>
      </div>

      <!-- Target Pickers B/C/D -->
      <div class="lg:col-span-7">
        <div class="mb-1.5 flex items-center justify-between">
          <span class="text-xs font-semibold text-[var(--ink-primary)]">
            对比目标组 B/C/D（可多选，最多 3 组）
          </span>
          <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">
            已选 {{ targetKeys.length }} / 3
          </span>
        </div>

        <div class="flex flex-wrap gap-2">
          <button
            v-for="s in series"
            :key="s.series_key"
            type="button"
            :disabled="s.series_key === baselineKey"
            class="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs transition-all disabled:cursor-not-allowed disabled:opacity-40"
            :class="
              targetKeys.includes(s.series_key)
                ? 'border-transparent font-semibold text-white shadow-xs'
                : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
            "
            :style="
              targetKeys.includes(s.series_key)
                ? { backgroundColor: targetColor(s.series_key) }
                : undefined
            "
            @click="emit('toggleTarget', s.series_key)"
          >
            <Check v-if="targetKeys.includes(s.series_key)" class="h-3.5 w-3.5" />
            <span>{{ s.label }}</span>
            <span class="font-mono-num text-[10px] opacity-80">
              [{{ s.concurrencies.join('/') }}]
            </span>
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
