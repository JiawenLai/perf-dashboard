<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NButton, NDatePicker, NInput, NPopover } from 'naive-ui'
import { ChevronDown, Clock, History, Search, X } from 'lucide-vue-next'
import {
  createEmptyTimeRange,
  formatCompactRangeDate,
  formatTimeRangeLabel,
  getLocalTimezoneLabel,
  GRAFANA_TIME_PRESETS,
  isTimeRangeActive,
  resolvePresetRange,
  type TimeRangeValue,
} from '@/shared/utils/timeRange'

const RECENT_STORAGE_KEY = 'perf-platform-recent-time-ranges'

interface RecentRangeItem {
  from: string | null
  to: string | null
}

const { modelValue } = defineProps<{
  modelValue: TimeRangeValue
}>()

const emit = defineEmits<{
  'update:modelValue': [value: TimeRangeValue]
}>()

const showPopover = shallowRef(false)
const quickSearch = shallowRef('')
const draftFrom = shallowRef<number | null>(null)
const draftTo = shallowRef<number | null>(null)
const validationError = shallowRef<string | null>(null)
const recentRanges = shallowRef<RecentRangeItem[]>(loadRecentRanges())

const timezoneLabel = getLocalTimezoneLabel()

function loadRecentRanges(): RecentRangeItem[] {
  if (typeof window === 'undefined') return []
  try {
    const raw = window.localStorage.getItem(RECENT_STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed
      .filter((x): x is RecentRangeItem => Boolean(x && (x.from || x.to)))
      .slice(0, 3)
  } catch {
    return []
  }
}

function saveRecentRange(from: string | null, to: string | null) {
  if (!from && !to) return
  const next = [
    { from, to },
    ...recentRanges.value.filter((item) => item.from !== from || item.to !== to),
  ].slice(0, 3)
  recentRanges.value = next
  try {
    window.localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(next))
  } catch {
    // ignore storage errors
  }
}

function syncDraftFromModel() {
  draftFrom.value = modelValue.from ? new Date(modelValue.from).getTime() : null
  draftTo.value = modelValue.to ? new Date(modelValue.to).getTime() : null
  validationError.value = null
}

watch(showPopover, (open) => {
  if (open) {
    syncDraftFromModel()
    quickSearch.value = ''
  }
})

const isActive = computed(() => isTimeRangeActive(modelValue))
const displayLabel = computed(() => formatTimeRangeLabel(modelValue))

const filteredPresets = computed(() => {
  const q = quickSearch.value.trim().toLowerCase()
  if (!q) return GRAFANA_TIME_PRESETS
  return GRAFANA_TIME_PRESETS.filter(
    (p) =>
      p.label.toLowerCase().includes(q) ||
      p.shortExpr.toLowerCase().includes(q) ||
      p.keywords.toLowerCase().includes(q),
  )
})

function isPresetSelected(id: string): boolean {
  if (id === 'all') return !isActive.value
  return modelValue.preset === id
}

function selectPreset(id: string) {
  const resolved = resolvePresetRange(id)
  emit('update:modelValue', resolved)
  showPopover.value = false
}

function applyAbsoluteRange() {
  if (draftFrom.value !== null && draftTo.value !== null && draftFrom.value > draftTo.value) {
    validationError.value = '开始时间不能晚于结束时间'
    return
  }
  validationError.value = null
  const fromIso = draftFrom.value !== null ? new Date(draftFrom.value).toISOString() : null
  const toIso = draftTo.value !== null ? new Date(draftTo.value).toISOString() : null
  if (fromIso || toIso) {
    saveRecentRange(fromIso, toIso)
  }
  emit('update:modelValue', {
    preset: null,
    from: fromIso,
    to: toIso,
  })
  showPopover.value = false
}

function applyRecentRange(item: RecentRangeItem) {
  emit('update:modelValue', {
    preset: null,
    from: item.from,
    to: item.to,
  })
  showPopover.value = false
}

function clearRange() {
  emit('update:modelValue', createEmptyTimeRange())
  showPopover.value = false
}

function handleClickOutside(e: MouseEvent) {
  const target = e.target as HTMLElement | null
  if (target && target.closest('.n-date-panel, .v-binder-follower-container')) {
    return
  }
  showPopover.value = false
}
</script>

<template>
  <NPopover
    :show="showPopover"
    trigger="manual"
    placement="bottom-start"
    :show-arrow="false"
    raw
    :z-index="1500"
    @clickoutside="handleClickOutside"
  >
    <template #trigger>
      <button
        type="button"
        aria-label="选择压测时间范围"
        class="inline-flex h-[28px] items-center gap-1.5 rounded-[var(--r-md)] border px-2.5 text-xs transition-colors"
        :class="
          isActive
            ? 'border-[var(--accent-cobalt)]/55 bg-[var(--accent-cobalt-soft)] font-medium text-[var(--accent-cobalt)]'
            : 'border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--ink-primary)] hover:border-[var(--border-strong)] hover:bg-[var(--bg-subtle)]'
        "
        @click="showPopover = !showPopover"
      >
        <Clock class="h-3.5 w-3.5 shrink-0" :class="isActive ? 'text-[var(--accent-cobalt)]' : 'text-[var(--ink-muted)]'" />
        <span class="font-mono-num whitespace-nowrap">{{ displayLabel }}</span>
        <span
          v-if="isActive"
          role="button"
          tabindex="0"
          title="清除时间范围"
          aria-label="清除时间范围"
          class="ml-0.5 inline-flex items-center rounded p-0.5 text-[var(--accent-cobalt)]/75 hover:bg-[var(--accent-cobalt)]/15 hover:text-[var(--accent-cobalt)]"
          @click.stop="clearRange"
          @keydown.enter.stop="clearRange"
        >
          <X class="h-3 w-3" />
        </span>
        <ChevronDown
          v-else
          class="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)] transition-transform duration-150"
          :class="showPopover ? 'rotate-180' : ''"
        />
      </button>
    </template>

    <!-- Grafana-style Two-Column Time Range Panel -->
    <div
      class="flex w-[532px] max-w-[94vw] flex-col overflow-hidden rounded-[var(--r-lg)] border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs shadow-lg sm:flex-row"
    >
      <!-- Left: Absolute Time Range + Recent Ranges -->
      <div class="flex flex-1 flex-col justify-between border-b border-[var(--border-hairline)] p-4 sm:border-b-0 sm:border-r">
        <div class="space-y-3">
          <div class="flex items-center justify-between">
            <span class="font-display text-xs font-bold text-[var(--ink-primary)]">
              绝对时间范围
            </span>
            <span class="font-mono-num text-[10.5px] text-[var(--ink-muted)]">
              started_at
            </span>
          </div>

          <div class="space-y-2.5">
            <div>
              <div class="mb-1 text-[11px] font-medium text-[var(--ink-secondary)]">
                开始时间 (From)
              </div>
              <NDatePicker
                v-model:value="draftFrom"
                type="datetime"
                size="small"
                clearable
                placeholder="不限开始时间"
                style="width: 100%"
              />
            </div>

            <div>
              <div class="mb-1 text-[11px] font-medium text-[var(--ink-secondary)]">
                结束时间 (To)
              </div>
              <NDatePicker
                v-model:value="draftTo"
                type="datetime"
                size="small"
                clearable
                placeholder="不限结束时间"
                style="width: 100%"
              />
            </div>
          </div>

          <div v-if="validationError" class="text-[11px] font-medium text-[var(--status-fail)]">
            {{ validationError }}
          </div>

          <div class="flex items-center gap-2 pt-0.5">
            <NButton size="small" type="primary" @click="applyAbsoluteRange">
              应用时间范围
            </NButton>
            <NButton size="small" quaternary @click="clearRange">
              全部时间
            </NButton>
          </div>

          <!-- Recently Used Custom Ranges -->
          <div
            v-if="recentRanges.length > 0"
            class="border-t border-[var(--border-hairline)] pt-2.5"
          >
            <div class="mb-1.5 flex items-center gap-1 text-[10.5px] font-medium text-[var(--ink-muted)]">
              <History class="h-3 w-3" />
              <span>最近使用</span>
            </div>
            <div class="space-y-1">
              <button
                v-for="(item, idx) in recentRanges"
                :key="idx"
                type="button"
                class="flex w-full items-center rounded-[var(--r-sm)] px-2 py-1 text-left font-mono-num text-[11px] text-[var(--ink-secondary)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)]"
                @click="applyRecentRange(item)"
              >
                {{ formatCompactRangeDate(item.from) }} ~ {{ formatCompactRangeDate(item.to) }}
              </button>
            </div>
          </div>
        </div>

        <div class="mt-3 border-t border-[var(--border-hairline)] pt-2 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
          {{ timezoneLabel }}
        </div>
      </div>

      <!-- Right: Grafana Quick Ranges List -->
      <div class="flex w-full flex-col bg-[var(--bg-subtle)]/55 p-3 sm:w-[208px]">
        <NInput
          v-model:value="quickSearch"
          size="tiny"
          clearable
          placeholder="搜索快捷范围 (如 7d / 今天)…"
        >
          <template #prefix>
            <Search class="h-3 w-3 text-[var(--ink-muted)]" />
          </template>
        </NInput>

        <div class="mt-2 max-h-[272px] space-y-0.5 overflow-y-auto pr-0.5">
          <button
            v-for="preset in filteredPresets"
            :key="preset.id"
            type="button"
            class="flex w-full items-center justify-between rounded-[var(--r-sm)] border-l-2 px-2.5 py-1.5 text-left text-xs transition-colors"
            :class="
              isPresetSelected(preset.id)
                ? 'border-l-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)] font-semibold text-[var(--accent-cobalt)]'
                : 'border-l-transparent text-[var(--ink-secondary)] hover:bg-[var(--bg-muted)]/70 hover:text-[var(--ink-primary)]'
            "
            @click="selectPreset(preset.id)"
          >
            <span>{{ preset.label }}</span>
            <span class="font-mono-num text-[10px] opacity-65">
              {{ preset.shortExpr }}
            </span>
          </button>

          <div
            v-if="filteredPresets.length === 0"
            class="py-6 text-center text-[11px] text-[var(--ink-muted)]"
          >
            无匹配的快捷范围
          </div>
        </div>
      </div>
    </div>
  </NPopover>
</template>
