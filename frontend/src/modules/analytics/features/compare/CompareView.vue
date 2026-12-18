<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NSelect,
  NRadioButton,
  NRadioGroup,
  NTab,
  NTabs,
  NTag,
  type SelectOption,
  useMessage,
} from 'naive-ui'
import {
  ArrowLeftRight,
  ExternalLink,
  Layers,
  Link2,
  TrendingUp,
} from 'lucide-vue-next'
import { usePlatformStore } from '@/core/state/platformStore'
import BuildInfoPopover from '@/modules/analytics/components/BuildInfoPopover.vue'
import type { RunSummary } from '@/modules/analytics/types/analytics'
import { formatBuildTime, formatDateTime } from '@/shared/utils/format'
import { formatDeployModeCn, formatTestModeCn } from '@/modules/analytics/utils/scenario'
import CompareDetailPanel from './CompareDetailPanel.vue'
import CompareOverviewPanel from './CompareOverviewPanel.vue'
import { formatSloPolicyCompact, useRunCompare } from './useRunCompare'

type CompareTab = 'overview' | 'detail'

const route = useRoute()
const router = useRouter()
const message = useMessage()

function parseQueryStr(v: unknown): string {
  return typeof v === 'string' ? v.trim() : ''
}

const { versions, currentVersion } = usePlatformStore()
const baseVersion = parseQueryStr(route.query.base_version)
const alternativeVersions = computed(() => versions.value
  .filter(value => value !== currentVersion.value)
  .map(value => ({ value, label: value })))

function changeBaseVersion(version?: string) {
  void router.push({
    name: 'compare',
    query: { version: currentVersion.value, base_version: version, b: runBId.value || undefined },
  })
}

const initialRunA = parseQueryStr(route.query.a)
const initialRunB = parseQueryStr(route.query.b)
const initialRuns = parseQueryStr(route.query.runs)
  ? parseQueryStr(route.query.runs).split(',').filter(Boolean)
  : []
const initialBaselineSeriesKey = parseQueryStr(route.query.baseline)
const initialScenario = parseQueryStr(route.query.scenario)

const activeTab = shallowRef<CompareTab>(
  route.query.tab === 'detail' || Boolean(initialScenario) ? 'detail' : 'overview',
)
const selectedScenarioKey = shallowRef<string>(initialScenario)

const {
  runs,
  runAId,
  runBId,
  runA,
  runB,
  loadingRuns,
  loadingRecords,
  error,
  deployModeMismatch,
  sloPolicyMismatch,
  scenarioRows,
  metricSummaries,
  resolvedScenarioFromSeries,
  swapRuns,
} = useRunCompare({
  baseVersion,
  initialRunA: initialRunA || undefined,
  initialRunB: initialRunB || undefined,
  initialRuns,
  initialBaselineSeriesKey: initialBaselineSeriesKey || undefined,
})

// Auto-jump to matched scenario detail when entered via ?baseline=run::tc
watch(resolvedScenarioFromSeries, (key) => {
  if (key) {
    selectedScenarioKey.value = key
    activeTab.value = 'detail'
  }
})

// Keep selectedScenarioKey valid when scenarioRows change
watch(
  scenarioRows,
  (list) => {
    if (list.length === 0) {
      selectedScenarioKey.value = ''
      return
    }
    if (!list.some((r) => r.key === selectedScenarioKey.value)) {
      selectedScenarioKey.value = list[0].key
    }
  },
  { immediate: true },
)

// Sync clean shareable URL (?a=&b=&tab=&scenario=)
watch(
  [runAId, runBId, activeTab, selectedScenarioKey],
  ([a, b, tab, scenario]) => {
    if (!a && !b) return
    const nextQuery: Record<string, string> = { version: currentVersion.value }
    if (baseVersion) nextQuery.base_version = baseVersion
    if (a) nextQuery.a = a
    if (b) nextQuery.b = b
    if (tab === 'detail') {
      nextQuery.tab = 'detail'
      if (scenario) nextQuery.scenario = scenario
    }
    const cur = route.query
    if (
      parseQueryStr(cur.a) !== (nextQuery.a ?? '') ||
      parseQueryStr(cur.b) !== (nextQuery.b ?? '') ||
      parseQueryStr(cur.tab) !== (nextQuery.tab ?? '') ||
      parseQueryStr(cur.scenario) !== (nextQuery.scenario ?? '') ||
      cur.runs !== undefined ||
      cur.baseline !== undefined ||
      cur.mode !== undefined
    ) {
      router.replace({ query: nextQuery })
    }
  },
)

function formatRunOption(r: RunSummary): string {
  const ver = r.build_info.version || r.primary_version || r.run_id
  const topo = formatDeployModeCn(r.deploy_mode)
  const time = formatDateTime(r.run_started_at)
  const tag = r.baseline ? ' [基线]' : ''
  return `${ver} · ${topo} · ${time}${tag}`
}

const runAOptions = computed<SelectOption[]>(() =>
  runs.value.filter(r => r.build_info.version === (baseVersion || currentVersion.value)).map((r) => ({
    value: r.run_id,
    label: formatRunOption(r),
    disabled: r.run_id === runBId.value,
  })),
)

const runBOptions = computed<SelectOption[]>(() =>
  runs.value.filter(r => r.build_info.version === currentVersion.value).map((r) => ({
    value: r.run_id,
    label: formatRunOption(r),
    disabled: r.run_id === runAId.value,
  })),
)

function buildTriggerLabel(r: RunSummary): string {
  const ver = r.build_info.version || r.primary_version || r.run_id
  if (r.build_info.build_time) {
    return `${ver} · ${formatBuildTime(r.build_info.build_time)}`
  }
  return ver
}

function handleInspectScenario(key: string) {
  selectedScenarioKey.value = key
  activeTab.value = 'detail'
}

async function copyShareLink() {
  try {
    await navigator.clipboard.writeText(window.location.href)
    message.success('已复制当前轮次对比分享链接', { duration: 2200 })
  } catch {
    message.warning('剪贴板不可用，请直接复制地址栏链接', { duration: 2200 })
  }
}
</script>

<template>
  <div class="space-y-3.5">
    <!-- Top A vs B Run Picker -->
    <section class="bench-panel space-y-3 p-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-3">
          <NRadioGroup size="small" :value="Boolean(baseVersion)" name="comparison-mode"
            @update:value="cross => changeBaseVersion(cross ? alternativeVersions[0]?.value : undefined)">
            <NRadioButton :value="false">同版本对比</NRadioButton>
            <NRadioButton :value="true" :disabled="!alternativeVersions.length">跨版本对比</NRadioButton>
          </NRadioGroup>
          <template v-if="baseVersion">
            <span class="text-xs text-[var(--ink-secondary)]">基准版本 A</span>
            <NSelect size="small" style="width: 170px" filterable :options="alternativeVersions"
              :value="baseVersion" @update:value="changeBaseVersion" />
            <span class="text-xs text-[var(--ink-secondary)]">目标版本 B · {{ currentVersion }}</span>
          </template>
        </div>
        <NButton size="tiny" secondary @click="copyShareLink">
          <template #icon>
            <Link2 class="h-3 w-3" />
          </template>
          复制分享链接
        </NButton>
      </div>

      <div class="flex flex-col gap-2.5 lg:flex-row lg:items-stretch">
        <!-- Run A Card -->
        <div class="flex-1 rounded-[var(--r-md)] border border-[var(--border-hairline)] border-l-[3px] border-l-[var(--accent-cobalt)] bg-[var(--bg-subtle)] px-3.5 py-2.5">
          <div class="mb-1.5 flex items-center justify-between gap-2">
            <span class="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--accent-cobalt)]">
              <span class="h-2 w-2 rounded-full bg-[var(--accent-cobalt)]" />
              基准轮次 A
            </span>
            <a
              v-if="runA"
              :href="`/runs/${encodeURIComponent(runA.run_id)}`"
              target="_blank"
              rel="noopener"
              class="inline-flex items-center gap-1 text-[11px] text-[var(--ink-muted)] hover:text-[var(--accent-cobalt)]"
            >
              轮次报告
              <ExternalLink class="h-3 w-3" />
            </a>
          </div>

          <NSelect
            v-model:value="runAId"
            :options="runAOptions"
            size="small"
            filterable
            :loading="loadingRuns"
            placeholder="搜索版本、形态或时间选择基准 A"
            class="font-mono-num"
          />

          <div
            v-if="runA"
            class="mt-2 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-[var(--ink-muted)]"
          >
            <BuildInfoPopover
              :build-info="runA.build_info"
              :fallback-version="runA.primary_version"
              :trigger-label="buildTriggerLabel(runA)"
              compact
            />
            <NTag size="tiny" :bordered="false" :type="runA.deploy_mode === 'cluster' ? 'info' : 'default'">
              {{ formatDeployModeCn(runA.deploy_mode) }}
            </NTag>
            <NTag v-if="runA.baseline" size="tiny" :bordered="false" type="warning">基线</NTag>
            <span>{{ formatTestModeCn(runA.test_mode) }}</span>
            <span class="font-mono-num">SLO: {{ formatSloPolicyCompact(runA.slo) }}</span>
          </div>
        </div>

        <!-- Swap A <-> B -->
        <div v-if="!baseVersion" class="flex items-center justify-center">
          <NButton
            size="small"
            secondary
            title="互换基准 A 与目标 B"
            :disabled="!runAId || !runBId"
            @click="swapRuns"
          >
            <template #icon>
              <ArrowLeftRight class="h-3.5 w-3.5" />
            </template>
          </NButton>
        </div>

        <!-- Run B Card -->
        <div class="flex-1 rounded-[var(--r-md)] border border-[var(--border-hairline)] border-l-[3px] border-l-[var(--accent-amber)] bg-[var(--bg-subtle)] px-3.5 py-2.5">
          <div class="mb-1.5 flex items-center justify-between gap-2">
            <span class="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--accent-amber)]">
              <span class="h-2 w-2 rounded-full bg-[var(--accent-amber)]" />
              目标轮次 B
            </span>
            <a
              v-if="runB"
              :href="`/runs/${encodeURIComponent(runB.run_id)}`"
              target="_blank"
              rel="noopener"
              class="inline-flex items-center gap-1 text-[11px] text-[var(--ink-muted)] hover:text-[var(--accent-cobalt)]"
            >
              轮次报告
              <ExternalLink class="h-3 w-3" />
            </a>
          </div>

          <NSelect
            v-model:value="runBId"
            :options="runBOptions"
            size="small"
            filterable
            :loading="loadingRuns"
            placeholder="搜索版本、形态或时间选择目标 B"
            class="font-mono-num"
          />

          <div
            v-if="runB"
            class="mt-2 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-[var(--ink-muted)]"
          >
            <BuildInfoPopover
              :build-info="runB.build_info"
              :fallback-version="runB.primary_version"
              :trigger-label="buildTriggerLabel(runB)"
              compact
            />
            <NTag size="tiny" :bordered="false" :type="runB.deploy_mode === 'cluster' ? 'info' : 'default'">
              {{ formatDeployModeCn(runB.deploy_mode) }}
            </NTag>
            <NTag v-if="runB.baseline" size="tiny" :bordered="false" type="warning">基线</NTag>
            <span>{{ formatTestModeCn(runB.test_mode) }}</span>
            <span class="font-mono-num">SLO: {{ formatSloPolicyCompact(runB.slo) }}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- Consistency Warnings -->
    <NAlert
      v-if="deployModeMismatch && runA && runB"
      type="warning"
      :bordered="true"
    >
      部署形态不一致：基准 A 为「{{ formatDeployModeCn(runA.deploy_mode) }}」，目标 B 为「{{ formatDeployModeCn(runB.deploy_mode) }}」，绝对性能差异请结合节点规模解读。
    </NAlert>

    <NAlert
      v-if="sloPolicyMismatch && runA && runB"
      type="warning"
      :bordered="true"
    >
      两轮 SLO 阈值不同（A：{{ formatSloPolicyCompact(runA.slo) }}；B：{{ formatSloPolicyCompact(runB.slo) }}），「SLO 最高并发」与状态迁移仅供参考。
    </NAlert>

    <NAlert v-if="error" type="error" :bordered="true" title="加载对比数据失败">
      {{ error }}
    </NAlert>

    <!-- Workspace Tabs -->
    <NTabs
      :value="activeTab"
      type="line"
      size="small"
      @update:value="(v: string) => (activeTab = v as CompareTab)"
    >
      <NTab name="overview">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <Layers class="h-3.5 w-3.5" />
          结论总览 ({{ scenarioRows.length }})
        </span>
      </NTab>
      <NTab name="detail">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <TrendingUp class="h-3.5 w-3.5" />
          逐档明细
        </span>
      </NTab>
    </NTabs>

    <!-- Loading Skeleton -->
    <div
      v-if="loadingRuns || (loadingRecords && scenarioRows.length === 0)"
      class="bench-panel space-y-3 p-5"
    >
      <div class="skeleton-line h-5 w-48" />
      <div class="skeleton-line h-36 w-full" />
    </div>

    <!-- Empty Pair -->
    <div
      v-else-if="!runAId || !runBId"
      class="bench-panel px-5 py-12 text-center text-xs text-[var(--ink-muted)]"
    >
      请在上方选择基准轮次 A 与目标轮次 B 以开始对比
    </div>

    <!-- TAB 1: Multi-Metric Overview -->
    <CompareOverviewPanel
      v-else-if="activeTab === 'overview'"
      :rows="scenarioRows"
      :metric-summaries="metricSummaries"
      :run-a="runA"
      :run-b="runB"
      :slo-policy-mismatch="sloPolicyMismatch"
      @inspect-scenario="handleInspectScenario"
    />

    <!-- TAB 2: Per-Concurrency Detail & Overlay Chart -->
    <CompareDetailPanel
      v-else
      :rows="scenarioRows"
      :selected-scenario-key="selectedScenarioKey"
      :run-a="runA"
      :run-b="runB"
      :slo-policy-mismatch="sloPolicyMismatch"
      @update:selected-scenario-key="(k) => (selectedScenarioKey = k)"
    />
  </div>
</template>
