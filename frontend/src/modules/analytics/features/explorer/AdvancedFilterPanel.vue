<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NInput, NRadioButton, NRadioGroup, NSelect, type SelectOption } from 'naive-ui'
import { RotateCcw, Search } from 'lucide-vue-next'
import type { DataScope, ExplorerFilterState, FilterFacetsResponse } from '@/modules/analytics/types/analytics'

const {
  filters,
  facets,
  activeCount = 0,
  hideScope = false,
  hideBaseline = false,
  hideVersion = false,
  singleRunMode = false,
} = defineProps<{
  filters: ExplorerFilterState
  facets: FilterFacetsResponse | null
  activeCount?: number
  hideScope?: boolean
  hideBaseline?: boolean
  hideVersion?: boolean
  singleRunMode?: boolean
}>()

const emit = defineEmits<{
  'update:scope': [scope: DataScope]
  reset: []
}>()

const scopeTabs: Array<{ value: DataScope; label: string }> = [
  { value: 'all', label: '全部数据' },
  { value: 'single', label: '仅单节点' },
  { value: 'cluster', label: '仅3节点集群' },
  { value: 'single_baseline', label: '单节点基线' },
  { value: 'cluster_baseline', label: '3节点基线' },
]

const toOptions = (arr: string[] | undefined): SelectOption[] =>
  (arr ?? []).map((v) => ({ value: v, label: v }))

const concOptions = computed<SelectOption[]>(() =>
  (facets?.concurrencies ?? []).map((c) => ({ value: c, label: `C=${c}` })),
)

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
  <div class="space-y-3 pt-2">
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-2">
        <NInput
          v-model:value="filters.keyword"
          size="small"
          clearable
          placeholder="关键词：用例 / 路由算法 / 规格…"
          style="width: 220px"
        >
          <template #prefix>
            <Search class="h-3.5 w-3.5 text-[var(--ink-muted)]" />
          </template>
        </NInput>

        <NRadioGroup
          v-if="!hideScope"
          :value="filters.scope"
          size="small"
          @update:value="emit('update:scope', $event as DataScope)"
        >
          <NRadioButton v-for="tab in scopeTabs" :key="tab.value" :value="tab.value">
            {{ tab.label }}
          </NRadioButton>
        </NRadioGroup>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <template v-if="!hideBaseline">
          <NButton
            size="tiny"
            :type="filters.baseline === 'true' ? 'primary' : 'default'"
            :secondary="filters.baseline === 'true'"
            @click="toggleBaselineQuick('true')"
          >
            仅基线
          </NButton>
          <NButton
            size="tiny"
            :type="filters.baseline === 'false' ? 'warning' : 'default'"
            :secondary="filters.baseline === 'false'"
            @click="toggleBaselineQuick('false')"
          >
            仅非基线
          </NButton>
        </template>

        <NButton
          size="tiny"
          :type="filters.sloStatus === 'failed' ? 'error' : 'default'"
          :secondary="filters.sloStatus === 'failed'"
          @click="toggleSloQuick('failed')"
        >
          仅看 SLO 违约
        </NButton>
        <NButton
          size="tiny"
          :type="filters.sloStatus === 'passed' ? 'success' : 'default'"
          :secondary="filters.sloStatus === 'passed'"
          @click="toggleSloQuick('passed')"
        >
          仅看 SLO 达标
        </NButton>
        <NButton
          size="tiny"
          :type="filters.hasErrors === 'true' ? 'error' : 'default'"
          :secondary="filters.hasErrors === 'true'"
          @click="toggleErrorQuick"
        >
          含异常请求
        </NButton>

        <NButton v-if="activeCount > 0" size="tiny" quaternary @click="emit('reset')">
          <template #icon>
            <RotateCcw class="h-3 w-3" />
          </template>
          清空筛选
        </NButton>
      </div>
    </div>

    <!-- Multi-dimensional Naive UI Select Grid -->
    <div
      class="grid grid-cols-2 gap-2.5 sm:grid-cols-3"
      :class="singleRunMode ? 'lg:grid-cols-5' : 'lg:grid-cols-6'"
    >
      <NSelect
        v-if="!hideVersion && !singleRunMode"
        v-model:value="filters.versions"
        :options="toOptions(facets?.versions)"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="版本"
      />
      <NSelect
        v-model:value="filters.routerTypes"
        :options="toOptions(facets?.router_types)"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="路由类型"
      />
      <NSelect
        v-model:value="filters.routerAlgorithms"
        :options="toOptions(facets?.router_algorithms)"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="路由算法"
      />
      <NSelect
        v-model:value="filters.tokenRatios"
        :options="toOptions(facets?.token_ratios)"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="输入规格 (Token)"
      />
      <NSelect
        v-model:value="filters.concurrencies"
        :options="concOptions"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="并发档位"
      />
      <NSelect
        v-model:value="filters.testcaseIds"
        :options="toOptions(facets?.testcase_ids)"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="测试用例"
      />
      <NSelect
        v-if="!singleRunMode"
        v-model:value="filters.models"
        :options="toOptions(facets?.models)"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="模型"
      />
      <NSelect
        v-if="!singleRunMode"
        v-model:value="filters.hwInfoIds"
        :options="toOptions(facets?.hw_info_ids)"
        multiple
        filterable
        clearable
        max-tag-count="responsive"
        size="small"
        placeholder="硬件标识"
      />
    </div>
  </div>
</template>
