<script setup lang="ts">
import { computed } from 'vue'
import { RotateCcw, Search } from 'lucide-vue-next'
import MultiSelectMenu from '@/shared/ui/MultiSelectMenu.vue'
import type { DataScope, ExplorerFilterState, FilterFacetsResponse } from '@/modules/analytics/types/analytics'

const {
  filters,
  facets,
  activeCount = 0,
  hideScope = false,
  hideBaseline = false,
  hideVersion = false,
} = defineProps<{
  filters: ExplorerFilterState
  facets: FilterFacetsResponse | null
  activeCount?: number
  hideScope?: boolean
  hideBaseline?: boolean
  hideVersion?: boolean
}>()

const emit = defineEmits<{
  'update:scope': [scope: DataScope]
  reset: []
}>()

const scopeTabs: Array<{ value: DataScope; label: string }> = [
  { value: 'all', label: '全部数据' },
  { value: 'single', label: '仅单机' },
  { value: 'cluster', label: '仅集群' },
  { value: 'single_baseline', label: '单机基线' },
  { value: 'cluster_baseline', label: '集群基线' },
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
  <div class="mt-3 space-y-3 border-t border-[var(--border-hairline)] pt-3">
    <!-- Top quick row: search + scope + quick status toggles -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-2">
        <div class="relative">
          <Search
            class="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]"
          />
          <input
            v-model="filters.keyword"
            type="text"
            placeholder="关键词：用例 / 版本 / 模型 / run_id…"
            class="w-56 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] py-1.5 pl-8 pr-2.5 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent-cobalt)] focus:bg-white focus:outline-none"
          />
        </div>

        <div v-if="!hideScope" class="flex flex-wrap items-center gap-1 rounded-md bg-[var(--bg-subtle)] p-0.5">
          <button
            v-for="tab in scopeTabs"
            :key="tab.value"
            type="button"
            class="rounded px-2 py-1 text-[11px] font-medium transition-colors"
            :class="
              filters.scope === tab.value
                ? 'bg-white text-[var(--accent-cobalt)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="emit('update:scope', tab.value)"
          >
            {{ tab.label }}
          </button>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <template v-if="!hideBaseline">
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
            仅基线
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
            仅非基线
          </button>
        </template>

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
          SLO 违约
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
          SLO 达标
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
          含错误请求
        </button>

        <button
          v-if="activeCount > 0"
          type="button"
          class="inline-flex items-center gap-1 rounded-md border border-[var(--border-hairline)] bg-white px-2 py-0.5 text-[11px] font-medium text-[var(--ink-secondary)] hover:border-[var(--status-fail)] hover:text-[var(--status-fail)]"
          @click="emit('reset')"
        >
          <RotateCcw class="h-3 w-3" />
          清空筛选
        </button>
      </div>
    </div>

    <!-- Multi-dimensional filter grid -->
    <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
      <MultiSelectMenu
        v-if="!hideVersion"
        v-model="filters.versions"
        label="版本"
        :options="toOptions(facets?.versions)"
      />
      <MultiSelectMenu
        v-model="filters.testcaseIds"
        label="测试用例"
        :options="toOptions(facets?.testcase_ids)"
      />
      <MultiSelectMenu
        v-model="filters.accessPaths"
        label="接入路径"
        :options="toOptions(facets?.access_paths)"
      />
      <MultiSelectMenu
        v-model="filters.routerTypes"
        label="路由类型"
        :options="toOptions(facets?.router_types)"
      />
      <MultiSelectMenu
        v-model="filters.tokenRatios"
        label="Token 配比"
        :options="toOptions(facets?.token_ratios)"
      />
      <MultiSelectMenu
        v-model="filters.models"
        label="模型"
        :options="toOptions(facets?.models)"
      />
      <MultiSelectMenu
        v-model="filters.hwInfoIds"
        label="硬件标识"
        :options="toOptions(facets?.hw_info_ids)"
      />
      <MultiSelectMenu
        v-model="filters.productTypes"
        label="产品规格"
        :options="toOptions(facets?.product_types)"
      />
      <MultiSelectMenu
        :model-value="selectedConcStrings"
        label="并发度"
        :options="concOptions"
        @update:model-value="onUpdateConcurrencies"
      />

      <div>
        <div class="mb-1 text-[11px] font-medium text-[var(--ink-muted)]">并发区间</div>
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
  </div>
</template>
