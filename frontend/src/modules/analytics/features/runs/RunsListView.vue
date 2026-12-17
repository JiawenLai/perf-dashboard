<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NCheckbox,
  NInput,
  NPagination,
  NRadioButton,
  NRadioGroup,
  NSelect,
  NTag,
  NTooltip,
  type SelectOption,
  useMessage,
} from 'naive-ui'
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  ArrowUpDown,
  BookmarkCheck,
  BookmarkPlus,
  Check,
  Copy,
  GitCompareArrows,
  RotateCcw,
  Search,
} from 'lucide-vue-next'
import { fetchRuns, type RunsSortField } from '@/modules/analytics/api/analyticsApi'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import GrafanaTimeRangePicker from '@/shared/ui/GrafanaTimeRangePicker.vue'
import type {
  RunListStats,
  RunSloPolicy,
  RunSummary,
  SetRunBaselineResponse,
} from '@/modules/analytics/types/analytics'
import { formatBuildTime, formatDateTime, formatDuration } from '@/shared/utils/format'
import {
  createEmptyTimeRange,
  findTimePreset,
  isTimeRangeActive,
  resolvePresetRange,
  type TimeRangeValue,
} from '@/shared/utils/timeRange'
import { formatDeployModeCn, formatTestModeCn } from '@/modules/analytics/utils/scenario'

const route = useRoute()
const router = useRouter()
const message = useMessage()

type BaselineFilter = 'all' | 'baseline' | 'unmarked'
type TopoFilter = 'all' | 'single' | 'cluster'
type SortOrder = 'asc' | 'desc'

const VALID_SORT_FIELDS = new Set<RunsSortField>(['started_at', 'build_time', 'version', 'duration_s'])
const PAGE_SIZE_OPTIONS = [10, 20, 50]

function parseQueryStr(val: unknown): string {
  return typeof val === 'string' ? val : ''
}

function parseInitialPage(): number {
  const n = Number(parseQueryStr(route.query.page))
  return Number.isInteger(n) && n >= 1 ? n : 1
}

function parseInitialPageSize(): number {
  const n = Number(parseQueryStr(route.query.page_size))
  return PAGE_SIZE_OPTIONS.includes(n) ? n : 10
}

function parseInitialBaseline(): BaselineFilter {
  const v = parseQueryStr(route.query.baseline)
  if (v === 'baseline' || v === 'true') return 'baseline'
  if (v === 'unmarked' || v === 'false') return 'unmarked'
  return 'all'
}

function parseInitialTopo(): TopoFilter {
  const v = parseQueryStr(route.query.deploy_mode)
  return v === 'single' || v === 'cluster' ? v : 'all'
}

function parseInitialSortBy(): RunsSortField {
  const v = parseQueryStr(route.query.sort_by) as RunsSortField
  return VALID_SORT_FIELDS.has(v) ? v : 'started_at'
}

function parseInitialSortOrder(): SortOrder {
  return parseQueryStr(route.query.sort_order) === 'asc' ? 'asc' : 'desc'
}

function parseInitialTimeRange(): TimeRangeValue {
  const preset = parseQueryStr(route.query.time)
  if (preset && findTimePreset(preset)) {
    return resolvePresetRange(preset)
  }
  const from = parseQueryStr(route.query.from) || null
  const to = parseQueryStr(route.query.to) || null
  if (from || to) {
    return { preset: null, from, to }
  }
  return createEmptyTimeRange()
}

// Filter, sort & pagination state (server-side single-table on perf_runs)
const baselineFilter = shallowRef<BaselineFilter>(parseInitialBaseline())
const topoFilter = shallowRef<TopoFilter>(parseInitialTopo())
const versionFilter = shallowRef<string | null>(parseQueryStr(route.query.version) || null)
const testModeFilter = shallowRef<string | null>(parseQueryStr(route.query.test_mode) || null)
const timeRange = shallowRef<TimeRangeValue>(parseInitialTimeRange())
const keywordInput = shallowRef<string>(parseQueryStr(route.query.q))
const debouncedKeyword = shallowRef<string>(keywordInput.value.trim())

const sortBy = shallowRef<RunsSortField>(parseInitialSortBy())
const sortOrder = shallowRef<SortOrder>(parseInitialSortOrder())
const page = shallowRef<number>(parseInitialPage())
const pageSize = shallowRef<number>(parseInitialPageSize())

// Server response state
const runs = shallowRef<RunSummary[]>([])
const allBaselineRuns = shallowRef<RunSummary[]>([])
const total = shallowRef<number>(0)
const totalPages = shallowRef<number>(1)
const availableVersions = shallowRef<string[]>([])
const availableTestModes = shallowRef<string[]>([])
const stats = shallowRef<RunListStats>({
  total_runs: 0,
  baseline_count: 0,
  single_count: 0,
  cluster_count: 0,
})

const loading = shallowRef(false)
const error = shallowRef<string | null>(null)

// Cross-page compare selection & UI feedback
const selectedRunIds = shallowRef<string[]>([])
const editingBaselineRun = shallowRef<RunSummary | null>(null)
const copiedRunId = shallowRef<string | null>(null)

let debounceTimer: number | null = null
let activeAbort: AbortController | null = null
let copyTimer: number | null = null

watch(keywordInput, (val) => {
  if (debounceTimer !== null) window.clearTimeout(debounceTimer)
  debounceTimer = window.setTimeout(() => {
    const trimmed = val.trim()
    if (debouncedKeyword.value !== trimmed) {
      debouncedKeyword.value = trimmed
      page.value = 1
    }
  }, 240)
})

const versionOptions = computed<SelectOption[]>(() =>
  availableVersions.value.map((v) => ({ label: v, value: v })),
)

const testModeOptions = computed<SelectOption[]>(() =>
  availableTestModes.value.map((m) => ({ label: formatTestModeCn(m), value: m })),
)

const hasActiveFilters = computed(
  () =>
    baselineFilter.value !== 'all' ||
    topoFilter.value !== 'all' ||
    versionFilter.value !== null ||
    testModeFilter.value !== null ||
    isTimeRangeActive(timeRange.value) ||
    debouncedKeyword.value !== '',
)

function syncUrlQuery() {
  const query: Record<string, string> = {}
  if (baselineFilter.value !== 'all') query.baseline = baselineFilter.value
  if (topoFilter.value !== 'all') query.deploy_mode = topoFilter.value
  if (versionFilter.value) query.version = versionFilter.value
  if (testModeFilter.value) query.test_mode = testModeFilter.value
  if (timeRange.value.preset) {
    query.time = timeRange.value.preset
  } else {
    if (timeRange.value.from) query.from = timeRange.value.from
    if (timeRange.value.to) query.to = timeRange.value.to
  }
  if (debouncedKeyword.value) query.q = debouncedKeyword.value
  if (sortBy.value !== 'started_at') query.sort_by = sortBy.value
  if (sortOrder.value !== 'desc') query.sort_order = sortOrder.value
  if (page.value > 1) query.page = String(page.value)
  if (pageSize.value !== 10) query.page_size = String(pageSize.value)
  router.replace({ query }).catch(() => {})
}

async function loadBaselineRuns() {
  try {
    const res = await fetchRuns({ baselineOnly: true, includeStats: false })
    allBaselineRuns.value = res.runs
  } catch {
    // non-fatal; modal falls back to current page runs
  }
}

async function loadRuns() {
  if (activeAbort) activeAbort.abort()
  const controller = new AbortController()
  activeAbort = controller

  loading.value = true
  error.value = null
  syncUrlQuery()

  try {
    const res = await fetchRuns(
      {
        baseline:
          baselineFilter.value === 'baseline'
            ? true
            : baselineFilter.value === 'unmarked'
              ? false
              : null,
        deployMode: topoFilter.value === 'all' ? null : topoFilter.value,
        version: versionFilter.value,
        testMode: testModeFilter.value,
        q: debouncedKeyword.value || null,
        startedFrom: timeRange.value.from,
        startedTo: timeRange.value.to,
        sortBy: sortBy.value,
        sortOrder: sortOrder.value,
        page: page.value,
        pageSize: pageSize.value,
        includeStats: false,
      },
      controller.signal,
    )
    if (controller.signal.aborted) return

    runs.value = res.runs
    total.value = res.total
    totalPages.value = res.total_pages
    availableVersions.value = res.available_versions
    availableTestModes.value = res.available_test_modes
    stats.value = res.stats

    if (page.value > res.total_pages) {
      page.value = res.total_pages
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') return
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    if (activeAbort === controller) {
      loading.value = false
    }
  }
}

watch(
  [
    baselineFilter,
    topoFilter,
    versionFilter,
    testModeFilter,
    timeRange,
    debouncedKeyword,
    sortBy,
    sortOrder,
    page,
    pageSize,
  ],
  () => {
    loadRuns()
  },
)

onMounted(() => {
  loadRuns()
  loadBaselineRuns()
})

onBeforeUnmount(() => {
  if (activeAbort) activeAbort.abort()
  if (debounceTimer !== null) window.clearTimeout(debounceTimer)
  if (copyTimer !== null) window.clearTimeout(copyTimer)
})

function setBaselineFilter(val: BaselineFilter) {
  baselineFilter.value = val
  page.value = 1
}

function setTopoFilter(val: TopoFilter) {
  topoFilter.value = val
  page.value = 1
}

function onVersionChange(val: string | null) {
  versionFilter.value = val
  page.value = 1
}

function onTestModeChange(val: string | null) {
  testModeFilter.value = val
  page.value = 1
}

function onTimeRangeChange(val: TimeRangeValue) {
  timeRange.value = val
  page.value = 1
}

function onPageUpdate(nextPage: number) {
  page.value = nextPage
}

function onPageSizeUpdate(nextSize: number) {
  pageSize.value = nextSize
  page.value = 1
}

function resetFilters() {
  baselineFilter.value = 'all'
  topoFilter.value = 'all'
  versionFilter.value = null
  testModeFilter.value = null
  timeRange.value = createEmptyTimeRange()
  keywordInput.value = ''
  debouncedKeyword.value = ''
  page.value = 1
}

function toggleSort(field: RunsSortField) {
  if (sortBy.value === field) {
    sortOrder.value = sortOrder.value === 'desc' ? 'asc' : 'desc'
  } else {
    sortBy.value = field
    sortOrder.value = 'desc'
  }
  page.value = 1
}

const pageRangeText = computed(() => {
  if (total.value === 0) return '共 0 轮'
  const start = (page.value - 1) * pageSize.value + 1
  const end = Math.min(page.value * pageSize.value, total.value)
  return `显示第 ${start}–${end} 轮 / 共 ${total.value} 轮`
})

const unmarkedCount = computed(() => Math.max(0, stats.value.total_runs - stats.value.baseline_count))

function toggleCompareSelection(runId: string) {
  if (selectedRunIds.value.includes(runId)) {
    selectedRunIds.value = selectedRunIds.value.filter((id) => id !== runId)
  } else if (selectedRunIds.value.length < 4) {
    selectedRunIds.value = [...selectedRunIds.value, runId]
  }
}

function goCompareSelected() {
  if (selectedRunIds.value.length < 2) return
  router.push({
    name: 'compare',
    query: { runs: selectedRunIds.value.join(',') },
  })
}

function openRunDetail(runId: string) {
  router.push({ name: 'run-detail', params: { runId } })
}

async function copyRunId(runId: string) {
  try {
    await navigator.clipboard.writeText(runId)
    copiedRunId.value = runId
    message.success(`已复制轮次 ID：${runId}`, { duration: 1800 })
    if (copyTimer !== null) window.clearTimeout(copyTimer)
    copyTimer = window.setTimeout(() => {
      copiedRunId.value = null
    }, 1500)
  } catch {
    // ignore clipboard failures in restricted contexts
  }
}

function formatSloPrimary(slo: RunSloPolicy | null): string {
  if (!slo) return '未配置'
  const defMs = slo.default?.p90_acg_overhead_ms
  if (defMs !== null && defMs !== undefined) {
    return `ACG P90 ≤ ${Math.round(defMs)}ms`
  }
  return 'ACG P90 未设'
}

function formatSloSubline(slo: RunSloPolicy | null): string {
  if (!slo) return '—'
  const parts: string[] = []
  for (const [ratio, cfg] of Object.entries(slo.by_input ?? {})) {
    if (cfg?.p90_acg_overhead_ms !== null && cfg?.p90_acg_overhead_ms !== undefined) {
      const shortRatio = ratio.replace(':1K', '')
      parts.push(`${shortRatio}≤${Math.round(cfg.p90_acg_overhead_ms)}ms`)
    }
  }
  const sr = slo.default?.success_rate_min
  if (sr !== null && sr !== undefined) {
    parts.push(`≥${Number((sr * 100).toFixed(1))}%`)
  }
  return parts.join(' · ') || '—'
}

function sloTierTagType(tier: string | null | undefined): 'error' | 'info' | 'default' {
  if (tier === 'L1') return 'error'
  if (tier === 'L2') return 'info'
  return 'default'
}

function testModeTagType(mode: string): 'success' | 'warning' | 'info' | 'default' {
  if (mode === 'soak') return 'success'
  if (mode === 'spike') return 'warning'
  if (mode === 'open_loop_rps' || mode === 'mixed_workload') return 'info'
  return 'default'
}

const modalConflictPool = computed<RunSummary[]>(() => {
  const byId = new Map<string, RunSummary>()
  for (const r of allBaselineRuns.value) byId.set(r.run_id, r)
  for (const r of runs.value) byId.set(r.run_id, r)
  return Array.from(byId.values())
})

async function onBaselineUpdated(res: SetRunBaselineResponse) {
  editingBaselineRun.value = null
  const topo = res.deploy_mode === 'cluster' ? '3节点集群' : '单节点'
  if (res.baseline) {
    const replacedText =
      res.replaced_run_ids.length > 0
        ? `（已自动替换原基线：${res.replaced_run_ids.join(', ')}）`
        : ''
    message.success(`已将 ${res.run_id} 标注为 ${res.version} ${topo}基线${replacedText}`, {
      duration: 4500,
    })
  } else {
    message.info(`已取消 ${res.run_id} 的基线标记`, { duration: 3500 })
  }
  await Promise.all([loadRuns(), loadBaselineRuns()])
}
</script>

<template>
  <div class="space-y-4">
    <!-- Single-Table Fleet KPI Strip (Strictly from perf_runs, clickable quick filters) -->
    <section
      class="kpi-strip grid grid-cols-2 divide-y divide-[var(--border-hairline)] sm:grid-cols-4 sm:divide-x sm:divide-y-0"
    >
      <button
        type="button"
        class="px-5 py-3.5 text-left transition-colors hover:bg-[var(--bg-subtle)]"
        :class="!hasActiveFilters ? 'bg-[var(--bg-subtle)]/60' : ''"
        @click="resetFilters"
      >
        <div class="text-[11px] font-medium text-[var(--ink-muted)]">压测总轮次</div>
        <div class="mt-0.5 font-mono-num text-xl font-bold text-[var(--ink-primary)]">
          {{ stats.total_runs }}
        </div>
        <div class="mt-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
          覆盖 {{ availableVersions.length }} 个版本 · {{ availableTestModes.length }} 种测试方式
        </div>
      </button>

      <button
        type="button"
        class="px-5 py-3.5 text-left transition-colors hover:bg-[var(--bg-subtle)]"
        :class="baselineFilter === 'baseline' ? 'bg-[var(--accent-amber-soft)]/50' : ''"
        @click="setBaselineFilter(baselineFilter === 'baseline' ? 'all' : 'baseline')"
      >
        <div class="text-[11px] font-medium text-[var(--ink-muted)]">已标官方基线</div>
        <div class="mt-0.5 font-mono-num text-xl font-bold text-[var(--accent-amber)]">
          {{ stats.baseline_count }}
        </div>
        <div class="mt-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
          候选轮次 {{ unmarkedCount }} 轮
        </div>
      </button>

      <button
        type="button"
        class="px-5 py-3.5 text-left transition-colors hover:bg-[var(--bg-subtle)]"
        :class="topoFilter === 'cluster' ? 'bg-[var(--accent-cobalt-soft)]/50' : ''"
        @click="setTopoFilter(topoFilter === 'cluster' ? 'all' : 'cluster')"
      >
        <div class="text-[11px] font-medium text-[var(--ink-muted)]">3节点集群轮次</div>
        <div class="mt-0.5 font-mono-num text-xl font-bold text-[var(--accent-cobalt)]">
          {{ stats.cluster_count }}
        </div>
        <div class="mt-0.5 text-[11px] text-[var(--ink-muted)]">点击快速筛选集群压测</div>
      </button>

      <button
        type="button"
        class="px-5 py-3.5 text-left transition-colors hover:bg-[var(--bg-subtle)]"
        :class="topoFilter === 'single' ? 'bg-[var(--bg-muted)]/60' : ''"
        @click="setTopoFilter(topoFilter === 'single' ? 'all' : 'single')"
      >
        <div class="text-[11px] font-medium text-[var(--ink-muted)]">单节点轮次</div>
        <div class="mt-0.5 font-mono-num text-xl font-bold text-[var(--ink-primary)]">
          {{ stats.single_count }}
        </div>
        <div class="mt-0.5 text-[11px] text-[var(--ink-muted)]">点击快速筛选单节点压测</div>
      </button>
    </section>

    <!-- Naive UI Filter & Search Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-2">
        <!-- Baseline Filter -->
        <NRadioGroup
          :value="baselineFilter"
          size="small"
          name="baseline-filter"
          @update:value="setBaselineFilter($event as BaselineFilter)"
        >
          <NRadioButton value="all">全部</NRadioButton>
          <NRadioButton value="baseline">基线</NRadioButton>
          <NRadioButton value="unmarked">候选</NRadioButton>
        </NRadioGroup>

        <!-- Deploy Mode Filter -->
        <NRadioGroup
          :value="topoFilter"
          size="small"
          name="topo-filter"
          @update:value="setTopoFilter($event as TopoFilter)"
        >
          <NRadioButton value="all">全部形态</NRadioButton>
          <NRadioButton value="single">单节点</NRadioButton>
          <NRadioButton value="cluster">3节点集群</NRadioButton>
        </NRadioGroup>

        <!-- Version Select -->
        <NSelect
          :value="versionFilter"
          :options="versionOptions"
          size="small"
          clearable
          placeholder="全部版本"
          style="width: 132px"
          class="font-mono-num"
          @update:value="onVersionChange"
        />

        <!-- Test Mode Select -->
        <NSelect
          :value="testModeFilter"
          :options="testModeOptions"
          size="small"
          clearable
          placeholder="全部测试方式"
          style="width: 140px"
          @update:value="onTestModeChange"
        />

        <!-- Grafana-style Time Range Picker -->
        <GrafanaTimeRangePicker
          :model-value="timeRange"
          @update:model-value="onTimeRangeChange"
        />

        <!-- Search Input -->
        <NInput
          v-model:value="keywordInput"
          size="small"
          clearable
          placeholder="搜索轮次 ID / 版本 / 分支…"
          style="width: 212px"
        >
          <template #prefix>
            <Search class="h-3.5 w-3.5 text-[var(--ink-muted)]" />
          </template>
        </NInput>

        <NButton
          v-if="hasActiveFilters"
          size="small"
          quaternary
          @click="resetFilters"
        >
          <template #icon>
            <RotateCcw class="h-3.5 w-3.5" />
          </template>
          重置
        </NButton>
      </div>

      <div v-if="selectedRunIds.length === 0" class="text-xs text-[var(--ink-muted)]">
        勾选 2~4 个轮次可跨页发起对比
      </div>
    </div>

    <!-- Cross-Page Compare Selection Tray -->
    <div
      v-if="selectedRunIds.length > 0"
      class="flex flex-wrap items-center justify-between gap-2 rounded-[var(--r-md)] border border-[var(--accent-cobalt)]/35 bg-[var(--accent-cobalt-soft)] px-4 py-2 text-xs"
    >
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="font-semibold text-[var(--accent-cobalt)]">
          已勾选 {{ selectedRunIds.length }}/4 轮：
        </span>
        <NTag
          v-for="rid in selectedRunIds"
          :key="rid"
          size="small"
          closable
          class="font-mono-num"
          @close="toggleCompareSelection(rid)"
        >
          {{ rid }}
        </NTag>
      </div>

      <div class="flex items-center gap-2">
        <NButton size="small" quaternary @click="selectedRunIds = []">
          清空勾选
        </NButton>
        <NButton
          size="small"
          type="primary"
          :disabled="selectedRunIds.length < 2"
          @click="goCompareSelected"
        >
          <template #icon>
            <GitCompareArrows class="h-3.5 w-3.5" />
          </template>
          发起对比 ({{ selectedRunIds.length }})
        </NButton>
      </div>
    </div>

    <NAlert v-if="error" type="error" :bordered="true" title="加载轮次失败">
      {{ error }}
    </NAlert>

    <!-- Main Single-Table Runs Panel (7 User-Confirmed Columns) -->
    <section class="bench-panel overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-5 py-3">
        <div class="flex items-baseline gap-2.5">
          <h1 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            压测轮次列表
          </h1>
          <span class="font-mono-num text-xs text-[var(--ink-muted)]">
            {{ pageRangeText }}
          </span>
          <span
            v-if="loading && runs.length > 0"
            class="text-[11px] text-[var(--accent-cobalt)]"
          >
            更新中…
          </span>
        </div>
        <span class="text-[11.5px] text-[var(--ink-muted)]">
          点击任意行进入详细压测报告与单请求生命周期排障
        </span>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="w-9 whitespace-nowrap px-2.5 py-2.5 text-center">对比</th>

              <!-- 1. 轮次 / 压测时间 -->
              <th class="whitespace-nowrap px-2.5 py-2.5">
                <button
                  type="button"
                  class="inline-flex items-center gap-1 hover:text-[var(--ink-primary)]"
                  @click="toggleSort('started_at')"
                >
                  <span>轮次 / 压测时间</span>
                  <ArrowDown v-if="sortBy === 'started_at' && sortOrder === 'desc'" class="h-3 w-3 text-[var(--accent-cobalt)]" />
                  <ArrowUp v-else-if="sortBy === 'started_at' && sortOrder === 'asc'" class="h-3 w-3 text-[var(--accent-cobalt)]" />
                  <ArrowUpDown v-else class="h-3 w-3 opacity-45" />
                </button>
              </th>

              <!-- 2. 版本 / 构建时间 -->
              <th class="whitespace-nowrap px-2.5 py-2.5">
                <button
                  type="button"
                  class="inline-flex items-center gap-1 hover:text-[var(--ink-primary)]"
                  @click="toggleSort('build_time')"
                >
                  <span>版本 / 构建时间</span>
                  <ArrowDown v-if="sortBy === 'build_time' && sortOrder === 'desc'" class="h-3 w-3 text-[var(--accent-cobalt)]" />
                  <ArrowUp v-else-if="sortBy === 'build_time' && sortOrder === 'asc'" class="h-3 w-3 text-[var(--accent-cobalt)]" />
                  <ArrowUpDown v-else class="h-3 w-3 opacity-45" />
                </button>
              </th>

              <!-- 3. 部署形态 -->
              <th class="whitespace-nowrap px-2.5 py-2.5">部署形态</th>

              <!-- 4. 测试方式 -->
              <th class="whitespace-nowrap px-2.5 py-2.5">测试方式</th>

              <!-- 5. SLO 标准 -->
              <th class="whitespace-nowrap px-2.5 py-2.5">SLO 标准</th>

              <!-- 6. 持续时间 -->
              <th class="whitespace-nowrap px-2.5 py-2.5 text-right">
                <button
                  type="button"
                  class="inline-flex items-center justify-end gap-1 hover:text-[var(--ink-primary)]"
                  @click="toggleSort('duration_s')"
                >
                  <span>持续时间</span>
                  <ArrowDown v-if="sortBy === 'duration_s' && sortOrder === 'desc'" class="h-3 w-3 text-[var(--accent-cobalt)]" />
                  <ArrowUp v-else-if="sortBy === 'duration_s' && sortOrder === 'asc'" class="h-3 w-3 text-[var(--accent-cobalt)]" />
                  <ArrowUpDown v-else class="h-3 w-3 opacity-45" />
                </button>
              </th>

              <!-- 7. 是否基线 -->
              <th class="whitespace-nowrap px-2.5 py-2.5 text-center">基线</th>

              <!-- Actions -->
              <th class="whitespace-nowrap px-3 py-2.5 text-right">操作</th>
            </tr>
          </thead>

          <tbody class="divide-y divide-[var(--border-hairline)]">
            <template v-if="loading && runs.length === 0">
              <tr v-for="n in 6" :key="n">
                <td colspan="9" class="px-5 py-3.5">
                  <div class="skeleton-line h-5 w-full" />
                </td>
              </tr>
            </template>

            <tr v-else-if="runs.length === 0">
              <td colspan="9" class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]">
                <div>暂无符合条件的压测轮次</div>
                <div v-if="hasActiveFilters" class="mt-3">
                  <NButton size="small" @click="resetFilters">清空全部筛选条件</NButton>
                </div>
              </td>
            </tr>

            <tr
              v-for="run in runs"
              :key="run.run_id"
              class="group cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
              :class="selectedRunIds.includes(run.run_id) ? 'bg-[var(--accent-cobalt-soft)]/35' : ''"
              @click="openRunDetail(run.run_id)"
            >
              <!-- Checkbox -->
              <td class="px-2.5 py-2.5 text-center" @click.stop>
                <NCheckbox
                  :checked="selectedRunIds.includes(run.run_id)"
                  :disabled="!selectedRunIds.includes(run.run_id) && selectedRunIds.length >= 4"
                  @update:checked="toggleCompareSelection(run.run_id)"
                />
              </td>

              <!-- 1. 轮次 / 压测时间 -->
              <td class="whitespace-nowrap px-2.5 py-2.5">
                <div class="flex items-center gap-1">
                  <span class="font-mono-num text-xs font-semibold text-[var(--ink-primary)] group-hover:text-[var(--accent-cobalt)]">
                    {{ run.run_id }}
                  </span>
                  <button
                    type="button"
                    :title="copiedRunId === run.run_id ? '已复制轮次 ID' : '复制轮次 ID'"
                    :aria-label="`复制 ${run.run_id}`"
                    class="rounded p-0.5 text-[var(--ink-muted)] opacity-0 transition-opacity hover:bg-[var(--bg-muted)] hover:text-[var(--ink-primary)] group-hover:opacity-100"
                    :class="copiedRunId === run.run_id ? 'opacity-100 text-[var(--status-pass)]' : ''"
                    @click.stop="copyRunId(run.run_id)"
                  >
                    <Check v-if="copiedRunId === run.run_id" class="h-3 w-3" />
                    <Copy v-else class="h-3 w-3" />
                  </button>
                </div>
                <div class="mt-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
                  {{ formatDateTime(run.run_started_at) }}
                </div>
              </td>

              <!-- 2. 版本 / 构建时间 -->
              <td class="whitespace-nowrap px-2.5 py-2.5">
                <NTooltip trigger="hover" :disabled="!run.build_info.git_branch && !run.build_info.git_commit_id">
                  <template #trigger>
                    <div>
                      <div class="font-mono-num text-xs font-semibold text-[var(--ink-primary)]">
                        {{ run.build_info.version ?? run.primary_version ?? '—' }}
                      </div>
                      <div class="mt-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
                        {{ formatBuildTime(run.build_info.build_time) }}
                      </div>
                    </div>
                  </template>
                  <div class="font-mono-num text-[11px]">
                    <div v-if="run.build_info.git_branch">分支: {{ run.build_info.git_branch }}</div>
                    <div v-if="run.build_info.git_commit_id">
                      Commit: {{ run.build_info.git_commit_id.slice(0, 12) }}
                    </div>
                  </div>
                </NTooltip>
              </td>

              <!-- 3. 部署形态 -->
              <td class="whitespace-nowrap px-2.5 py-2.5">
                <NTag
                  size="small"
                  :bordered="false"
                  :type="run.deploy_mode === 'cluster' ? 'info' : 'default'"
                >
                  {{ formatDeployModeCn(run.deploy_mode) }}
                </NTag>
              </td>

              <!-- 4. 测试方式 -->
              <td class="whitespace-nowrap px-2.5 py-2.5">
                <NTag size="small" :bordered="false" :type="testModeTagType(run.test_mode)">
                  {{ formatTestModeCn(run.test_mode) }}
                </NTag>
              </td>

              <!-- 5. SLO 标准 -->
              <td class="whitespace-nowrap px-2.5 py-2.5">
                <NTooltip trigger="hover">
                  <template #trigger>
                    <div>
                      <div class="flex items-center gap-1.5">
                        <NTag
                          v-if="run.slo?.tier"
                          size="tiny"
                          :bordered="false"
                          :type="sloTierTagType(run.slo.tier)"
                          class="font-mono-num font-bold"
                        >
                          {{ run.slo.tier }}
                        </NTag>
                        <span class="font-mono-num text-[11px] font-medium text-[var(--ink-primary)]">
                          {{ formatSloPrimary(run.slo) }}
                        </span>
                      </div>
                      <div class="mt-0.5 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
                        {{ formatSloSubline(run.slo) }}
                      </div>
                    </div>
                  </template>
                  <div class="text-[11px]">
                    经过 ACG 网关的消耗 P90 上限（含分输入档位覆盖）与最低成功率
                  </div>
                </NTooltip>
              </td>

              <!-- 6. 持续时间 -->
              <td class="whitespace-nowrap px-2.5 py-2.5 text-right font-mono-num text-xs font-medium text-[var(--ink-primary)]">
                {{ formatDuration(run.duration_s) }}
              </td>

              <!-- 7. 是否基线 -->
              <td class="whitespace-nowrap px-2.5 py-2.5 text-center">
                <NTag v-if="run.baseline" size="small" :bordered="false" type="warning">
                  <template #icon>
                    <BookmarkCheck class="h-3 w-3" />
                  </template>
                  官方基线
                </NTag>
                <span v-else class="font-mono-num text-[11px] text-[var(--ink-muted)]">—</span>
              </td>

              <!-- Actions -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right" @click.stop>
                <div class="inline-flex items-center gap-1.5">
                  <NButton
                    size="tiny"
                    secondary
                    :type="run.baseline ? 'warning' : 'default'"
                    @click="editingBaselineRun = run"
                  >
                    <template #icon>
                      <BookmarkCheck v-if="run.baseline" class="h-3 w-3" />
                      <BookmarkPlus v-else class="h-3 w-3" />
                    </template>
                    {{ run.baseline ? '取消基线' : '设为基线' }}
                  </NButton>

                  <NButton
                    size="tiny"
                    quaternary
                    type="primary"
                    icon-placement="right"
                    @click="openRunDetail(run.run_id)"
                  >
                    报告
                    <template #icon>
                      <ArrowRight class="h-3 w-3" />
                    </template>
                  </NButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Naive UI Pagination Footer -->
      <div
        class="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-2.5 text-xs"
      >
        <span class="font-mono-num text-[var(--ink-secondary)]">
          {{ pageRangeText }}
        </span>

        <NPagination
          :page="page"
          :page-size="pageSize"
          :item-count="total"
          :page-sizes="PAGE_SIZE_OPTIONS"
          size="small"
          show-size-picker
          @update:page="onPageUpdate"
          @update:page-size="onPageSizeUpdate"
        />
      </div>
    </section>

    <BaselineMarkModal
      :run="editingBaselineRun"
      :all-runs="modalConflictPool"
      @close="editingBaselineRun = null"
      @updated="onBaselineUpdated"
    />
  </div>
</template>
