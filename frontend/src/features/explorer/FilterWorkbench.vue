<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import { RotateCcw, Search, SlidersHorizontal, X } from 'lucide-vue-next'
import MultiSelectMenu from '@/components/MultiSelectMenu.vue'
import type { DataScope, ExplorerFilterState, FilterFacetsResponse } from '@/types/perf'
import type { ActiveFilterPill } from './useExplorerState'

const { filters, facets, activePills } = defineProps<{
  filters: ExplorerFilterState
  facets: FilterFacetsResponse | null
  activePills: ActiveFilterPill[]
}>()

const emit = defineEmits<{
  'update:scope': [scope: DataScope]
  reset: []
}>()

const expanded = shallowRef(true)

const scopeTabs: Array<{ value: DataScope; label: string; viewHint: string }> = [
  { value: 'all', label: '全部明细', viewHint: 'perf_latency' },
  { value: 'single', label: '单机实例', viewHint: 'single_instance' },
  { value: 'cluster', label: '多节点集群', viewHint: 'cluster_instance' },
  { value: 'single_baseline', label: '单机基线', viewHint: 'single_baseline' },
  { value: 'cluster_baseline', label: '集群基线', viewHint: 'cluster_baseline' },
]

const toOptions = (arr: string[] | undefined) => (arr ?? []).map((v) => ({ value: v, label: v }))
const concOptions = computed(() =>
  (facets?.concurrencies ?? []).map((c) => ({ value: String(c), label: `C=${c}` })),
)
const selectedConcStrings = computed(() => filters.concurrencies.map(String))

function onUpdateConcurrencies(vals: string[]) {
  filters.concurrencies = vals.map((v) => Number(v)).filter((n) => !Number.isNaN(n))
}

function toggleBaselineQuick(val: 'true' | 'false') {
  filters.baseline = filters.baseline === val ? 'all' : val
}

function toggleSloQuick(val: 'passed' | 'failed') {
  filters.sloStatus = filters.sloStatus === val ? 'all' : val
}

function toggleErrorQuick() {
  filters.hasErrors = filters.hasErrors === 'true' ? 'all' : 'true'
}
</script>

<template>
  <section class="bench-panel p-4">
    <!-- Row 1: Scope Tabs + Search + Controls -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
      <div class="flex flex-wrap items-center gap-1.5">
        <button
          v-for="tab in scopeTabs"
          :key="tab.value"
          type="button"
          class="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-all"
          :class="
            filters.scope === tab.value
              ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt)] text-white shadow-xs'
              : 'border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[var(--ink-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)]'
          "
          :title="`MongoDB: ${tab.viewHint}`"
          @click="emit('update:scope', tab.value)"
        >
          <span>{{ tab.label }}</span>
          <span
            class="rounded px-1 py-0.2 font-mono-num text-[10px]"
            :class="
              filters.scope === tab.value
                ? 'bg-white/20 text-white'
                : 'bg-white text-[var(--ink-muted)]'
            "
          >
            {{ facets?.scope_counts?.[tab.value] ?? '·' }}
          </span>
        </button>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div class="relative">
          <Search class="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
          <input
            v-model="filters.keyword"
            type="text"
            placeholder="搜索用例 / 版本 / run_id / 模型..."
            class="w-56 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] py-1.5 pl-8 pr-2.5 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent-cobalt)] focus:bg-white focus:outline-none"
          />
        </div>

        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-hairline)] bg-white px-2.5 py-1.5 text-xs font-medium text-[var(--ink-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)]"
          @click="expanded = !expanded"
        >
          <SlidersHorizontal class="h-3.5 w-3.5" />
          {{ expanded ? '收起筛选' : '展开筛选' }}
        </button>

        <button
          v-if="activePills.length > 0"
          type="button"
          class="inline-flex items-center gap-1 rounded-md border border-[var(--border-hairline)] bg-white px-2.5 py-1.5 text-xs font-medium text-[var(--ink-secondary)] hover:border-[var(--status-fail)] hover:text-[var(--status-fail)]"
          @click="emit('reset')"
        >
          <RotateCcw class="h-3.5 w-3.5" />
          重置 ({{ activePills.length }})
        </button>
      </div>
    </div>

    <!-- Row 2: Quick Filter Chips -->
    <div class="mt-3 flex flex-wrap items-center gap-2 text-xs">
      <span class="text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
        快捷过滤
      </span>
      <button
        type="button"
        class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
        :class="
          filters.baseline === 'true'
            ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)] text-[var(--accent-cobalt)]'
            : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
        "
        @click="toggleBaselineQuick('true')"
      >
        仅看基线 (baseline=true)
      </button>
      <button
        type="button"
        class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
        :class="
          filters.baseline === 'false'
            ? 'border-[var(--accent-amber)] bg-[var(--accent-amber-soft)] text-[var(--accent-amber)]'
            : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
        "
        @click="toggleBaselineQuick('false')"
      >
        仅看新版本/实验组
      </button>
      <button
        type="button"
        class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
        :class="
          filters.sloStatus === 'failed'
            ? 'border-[var(--status-fail)] bg-[var(--status-fail-soft)] text-[var(--status-fail)]'
            : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
        "
        @click="toggleSloQuick('failed')"
      >
        仅看 SLO 违约
      </button>
      <button
        type="button"
        class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
        :class="
          filters.sloStatus === 'passed'
            ? 'border-[var(--status-pass)] bg-[var(--status-pass-soft)] text-[var(--status-pass)]'
            : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
        "
        @click="toggleSloQuick('passed')"
      >
        仅看 SLO 达标
      </button>
      <button
        type="button"
        class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
        :class="
          filters.hasErrors === 'true'
            ? 'border-[var(--status-fail)] bg-[var(--status-fail-soft)] text-[var(--status-fail)]'
            : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
        "
        @click="toggleErrorQuick"
      >
        仅看含错误请求
      </button>
    </div>

    <!-- Row 3: Multi-Dimensional Filter Grid -->
    <div
      v-if="expanded"
      class="mt-3 grid grid-cols-2 gap-3 border-t border-[var(--border-hairline)] pt-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6"
    >
      <MultiSelectMenu
        v-model="filters.versions"
        label="版本 (version)"
        :options="toOptions(facets?.versions)"
      />
      <MultiSelectMenu
        v-model="filters.accessPaths"
        label="接入路径 (access_path)"
        :options="toOptions(facets?.access_paths)"
      />
      <MultiSelectMenu
        v-model="filters.routerTypes"
        label="路由类型 (router_type)"
        :options="toOptions(facets?.router_types)"
      />
      <MultiSelectMenu
        v-model="filters.tokenRatios"
        label="Token 比 (token_ratio)"
        :options="toOptions(facets?.token_ratios)"
      />
      <MultiSelectMenu
        v-model="filters.models"
        label="模型 (model)"
        :options="toOptions(facets?.models)"
      />
      <MultiSelectMenu
        v-model="filters.testcaseIds"
        label="测试用例 (testcaseID)"
        :options="toOptions(facets?.testcase_ids)"
      />
      <MultiSelectMenu
        v-model="filters.hwInfoIds"
        label="硬件标识 (hw_info_id)"
        :options="toOptions(facets?.hw_info_ids)"
      />
      <MultiSelectMenu
        v-model="filters.productTypes"
        label="产品规格 (product_type)"
        :options="toOptions(facets?.product_types)"
      />
      <MultiSelectMenu
        :model-value="selectedConcStrings"
        label="并发度点选"
        :options="concOptions"
        @update:model-value="onUpdateConcurrencies"
      />

      <!-- Concurrency Range -->
      <div>
        <div class="mb-1 text-[11px] font-medium text-[var(--ink-muted)]">并发区间 (Min ~ Max)</div>
        <div class="flex items-center gap-1">
          <input
            v-model="filters.concurrencyMin"
            type="number"
            min="1"
            :placeholder="facets?.concurrency_min ? String(facets.concurrency_min) : 'Min'"
            class="w-full rounded-md border border-[var(--border-hairline)] bg-white px-2 py-1.5 font-mono-num text-xs focus:border-[var(--accent-cobalt)] focus:outline-none"
          />
          <span class="text-xs text-[var(--ink-muted)]">-</span>
          <input
            v-model="filters.concurrencyMax"
            type="number"
            min="1"
            :placeholder="facets?.concurrency_max ? String(facets.concurrency_max) : 'Max'"
            class="w-full rounded-md border border-[var(--border-hairline)] bg-white px-2 py-1.5 font-mono-num text-xs focus:border-[var(--accent-cobalt)] focus:outline-none"
          />
        </div>
      </div>

      <!-- Date Range -->
      <div>
        <div class="mb-1 text-[11px] font-medium text-[var(--ink-muted)]">起始日期</div>
        <input
          v-model="filters.dateFrom"
          type="date"
          class="w-full rounded-md border border-[var(--border-hairline)] bg-white px-2 py-1.5 font-mono-num text-xs focus:border-[var(--accent-cobalt)] focus:outline-none"
        />
      </div>
      <div>
        <div class="mb-1 text-[11px] font-medium text-[var(--ink-muted)]">截止日期</div>
        <input
          v-model="filters.dateTo"
          type="date"
          class="w-full rounded-md border border-[var(--border-hairline)] bg-white px-2 py-1.5 font-mono-num text-xs focus:border-[var(--accent-cobalt)] focus:outline-none"
        />
      </div>
    </div>

    <!-- Active Filter Pills -->
    <div
      v-if="activePills.length > 0"
      class="mt-3 flex flex-wrap items-center gap-1.5 border-t border-[var(--border-hairline)] pt-2.5"
    >
      <span class="text-[11px] text-[var(--ink-muted)]">已启用条件:</span>
      <button
        v-for="pill in activePills"
        :key="pill.key"
        type="button"
        class="inline-flex items-center gap-1 rounded bg-[var(--accent-cobalt-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt)] hover:text-white"
        @click="pill.clear()"
      >
        <span>{{ pill.label }}</span>
        <X class="h-3 w-3" />
      </button>
    </div>
  </section>
</template>
