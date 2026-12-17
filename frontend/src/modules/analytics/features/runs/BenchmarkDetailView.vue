<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NPopover,
  NRadioButton,
  NRadioGroup,
  NSelect,
  NTag,
  type SelectOption,
  useMessage,
} from 'naive-ui'
import {
  ArrowLeft,
  ChevronRight,
  Clock,
  Copy,
  GitCompareArrows,
  Link2,
  ShieldCheck,
} from 'lucide-vue-next'
import { fetchRecords, fetchRuns } from '@/modules/analytics/api/analyticsApi'
import BenchmarkInspectorPane, {
  type InspectorTab,
} from '@/modules/analytics/features/explorer/BenchmarkInspectorPane.vue'
import { createDefaultFilters } from '@/modules/analytics/features/explorer/useExplorerState'
import type { PerfRecord, RunSummary } from '@/modules/analytics/types/analytics'
import {
  compareTokenRatios,
  formatDeployModeCn,
  formatRouteWithAlgo,
  formatTestModeCn,
  getScenarioMeta,
} from '@/modules/analytics/utils/scenario'
import {
  formatBuildTime,
  formatDateTime,
  formatDuration,
  formatMsExact,
  formatPercent,
} from '@/shared/utils/format'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const routeRunId = computed(() => String(route.params.runId ?? ''))
const routeBenchmarkId = computed(() => String(route.params.benchmarkId ?? ''))

function parseTabQuery(raw: unknown): InspectorTab {
  if (raw === 'overview' || raw === 'timeline' || raw === 'traces') return raw
  return 'overview'
}

const initialTab = computed<InspectorTab>(() => parseTabQuery(route.query.tab))
const initialNode = computed<string>(() =>
  typeof route.query.node === 'string' ? route.query.node : '',
)
const initialTrace = computed<string>(() =>
  typeof route.query.trace === 'string' ? route.query.trace : '',
)

const runInfo = shallowRef<RunSummary | null>(null)
const runRecords = shallowRef<PerfRecord[]>([])
const loading = shallowRef(false)
const error = shallowRef<string | null>(null)
let loadSeq = 0

async function loadRunContext(runId: string) {
  if (!runId) return
  const seq = ++loadSeq
  loading.value = true
  error.value = null
  try {
    const [runsRes, recordsRes] = await Promise.all([
      fetchRuns({ includeStats: false, q: runId }),
      fetchRecords({
        ...createDefaultFilters(),
        scope: 'all',
        runIds: [runId],
      }),
    ])
    if (seq !== loadSeq) return
    runInfo.value = runsRes.runs.find((r) => r.run_id === runId) ?? null
    runRecords.value = recordsRes.records
  } catch (err) {
    if (seq !== loadSeq) return
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    if (seq === loadSeq) {
      loading.value = false
    }
  }
}

watch(
  routeRunId,
  (nextRunId) => {
    if (nextRunId) {
      loadRunContext(nextRunId)
    }
  },
  { immediate: true },
)

const currentRecord = computed<PerfRecord | null>(
  () => runRecords.value.find((r) => r.benchmark_id === routeBenchmarkId.value) ?? null,
)

// Same-scenario sibling concurrencies (same testcase_id) sorted ascending for C=100|200|400|600 quick switch
const sameScenarioPeers = computed<PerfRecord[]>(() => {
  const cur = currentRecord.value
  if (!cur) return []
  return runRecords.value
    .filter(
      (r) =>
        r.testcase_id === cur.testcase_id &&
        r.router_type === cur.router_type &&
        r.router_algorithm === cur.router_algorithm &&
        r.token_ratio === cur.token_ratio,
    )
    .sort((a, b) => a.concurrency - b.concurrency)
})

const allBenchmarkOptions = computed<SelectOption[]>(() => {
  const sorted = [...runRecords.value].sort(
    (a, b) =>
      (a.router_type ?? '').localeCompare(b.router_type ?? '') ||
      (a.router_algorithm ?? '').localeCompare(b.router_algorithm ?? '') ||
      compareTokenRatios(a.token_ratio, b.token_ratio) ||
      a.concurrency - b.concurrency,
  )
  return sorted.map((r) => {
    const routeText = formatRouteWithAlgo(r.access_path, r.router_type, r.router_algorithm)
    const statusMark = r.slo_passed === false ? ' [未达]' : ''
    return {
      value: r.benchmark_id,
      label: `${routeText} · ${r.token_ratio ?? '-'} · C=${r.concurrency}${statusMark}`,
    }
  })
})

const scenarioMeta = computed(() => {
  const cur = currentRecord.value
  if (!cur) return null
  return getScenarioMeta(cur.access_path, cur.router_type)
})

const routerConfigEntries = computed(() => {
  const cur = currentRecord.value
  const cfg = cur?.router_config
  if (!cfg) return []
  const algo = cur.router_algorithm?.trim()
  return Object.entries(cfg).filter(([k, v]) => {
    if (v === null || v === undefined || v === '') return false
    if (algo && (k === 'policy' || k === 'algorithm' || k === 'router_algorithm') && String(v).trim() === algo) {
      return false
    }
    return true
  })
})

const displayVersion = computed(
  () =>
    currentRecord.value?.build_info.version ??
    runInfo.value?.build_info.version ??
    currentRecord.value?.version ??
    '—',
)

const displayProduct = computed(
  () => currentRecord.value?.build_info.product || runInfo.value?.build_info.product || 'ACG',
)

const productInfoPayload = computed(() => {
  const b = currentRecord.value?.build_info ?? runInfo.value?.build_info
  return {
    product: b?.product ?? 'ACG',
    version: b?.version ?? currentRecord.value?.version ?? '',
    buildTime: b?.build_time ?? '',
    gitBranch: b?.git_branch ?? '',
    gitCommitID: b?.git_commit_id ?? '',
  }
})

function switchToBenchmark(nextBenchmarkId: string) {
  if (!nextBenchmarkId || nextBenchmarkId === routeBenchmarkId.value) return
  const tab = initialTab.value
  router.push({
    name: 'benchmark-detail',
    params: { runId: routeRunId.value, benchmarkId: nextBenchmarkId },
    query: tab === 'overview' ? undefined : { tab },
  })
}

function onInspectorStateChange(state: {
  tab: InspectorTab
  node: string
  trace: string | null
}) {
  const nextQuery: Record<string, string | undefined> = {
    tab: state.tab === 'overview' ? undefined : state.tab,
    node: state.tab === 'traces' && state.node ? state.node : undefined,
    trace: state.tab === 'traces' && state.trace ? state.trace : undefined,
  }
  const curTab = typeof route.query.tab === 'string' ? route.query.tab : undefined
  const curNode = typeof route.query.node === 'string' ? route.query.node : undefined
  const curTrace = typeof route.query.trace === 'string' ? route.query.trace : undefined
  if (
    curTab === nextQuery.tab &&
    curNode === nextQuery.node &&
    curTrace === nextQuery.trace
  ) {
    return
  }
  router.replace({ query: nextQuery })
}

async function copyShareLink() {
  try {
    await navigator.clipboard.writeText(window.location.href)
    message.success('已复制当前并发档位分享链接（含当前视角）', { duration: 2400 })
  } catch {
    message.warning('剪贴板不可用，请直接复制浏览器地址栏链接', { duration: 2400 })
  }
}

async function copyAllProductInfo() {
  try {
    await navigator.clipboard.writeText(JSON.stringify(productInfoPayload.value, null, 2))
    message.success('已一键复制全部产品版本信息（JSON）', { duration: 2200 })
  } catch {
    message.warning('剪贴板不可用，请手动复制', { duration: 2200 })
  }
}

function goBackToRun() {
  router.push({ name: 'run-detail', params: { runId: routeRunId.value } })
}

function goBackToRuns() {
  router.push({ name: 'runs' })
}

function goCompareSeries() {
  if (!currentRecord.value) return
  router.push({ name: 'compare', query: { baseline: currentRecord.value.series_key } })
}
</script>

<template>
  <div class="space-y-3.5">
    <!-- Top Action & Breadcrumb Bar -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex min-w-0 flex-wrap items-center gap-2">
        <NButton size="small" secondary @click="goBackToRun">
          <template #icon>
            <ArrowLeft class="h-3.5 w-3.5" />
          </template>
          返回轮次
        </NButton>

        <nav
          aria-label="面包屑导航"
          class="flex min-w-0 flex-wrap items-center gap-1 text-xs text-[var(--ink-muted)]"
        >
          <button
            type="button"
            class="cursor-pointer transition-colors hover:text-[var(--accent-cobalt)]"
            @click="goBackToRuns"
          >
            测试轮次
          </button>
          <ChevronRight class="h-3.5 w-3.5 shrink-0 opacity-60" />
          <button
            type="button"
            class="cursor-pointer font-mono-num transition-colors hover:text-[var(--accent-cobalt)]"
            @click="goBackToRun"
          >
            {{ displayVersion }} · {{ formatDeployModeCn(currentRecord?.deploy_mode ?? runInfo?.deploy_mode) }}
          </button>
          <template v-if="currentRecord">
            <ChevronRight class="h-3.5 w-3.5 shrink-0 opacity-60" />
            <span class="truncate font-mono-num font-semibold text-[var(--ink-primary)]">
              {{ formatRouteWithAlgo(currentRecord.access_path, currentRecord.router_type, currentRecord.router_algorithm) }}
              · {{ currentRecord.token_ratio ?? '-' }} · C={{ currentRecord.concurrency }}
            </span>
          </template>
        </nav>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <NButton size="small" secondary @click="copyShareLink">
          <template #icon>
            <Link2 class="h-3.5 w-3.5" />
          </template>
          复制分享链接
        </NButton>
        <NButton
          v-if="currentRecord"
          size="small"
          type="primary"
          @click="goCompareSeries"
        >
          <template #icon>
            <GitCompareArrows class="h-3.5 w-3.5" />
          </template>
          拿此曲线对比
        </NButton>
      </div>
    </div>

    <NAlert v-if="error" type="error" :bordered="true" title="加载失败">
      {{ error }}
    </NAlert>

    <!-- Loading Skeleton -->
    <section v-if="loading && !currentRecord" class="bench-panel space-y-3 p-5">
      <div class="skeleton-line h-6 w-2/3" />
      <div class="skeleton-line h-4 w-1/2" />
      <div class="skeleton-line h-64 w-full" />
    </section>

    <!-- Not Found State -->
    <section
      v-else-if="!loading && !currentRecord"
      class="bench-panel flex flex-col items-center justify-center gap-3 px-6 py-14 text-center"
    >
      <div class="font-display text-sm font-bold text-[var(--ink-primary)]">
        未找到该并发档位记录
      </div>
      <div class="font-mono-num text-xs text-[var(--ink-muted)]">
        run_id: {{ routeRunId }} · benchmark_id: {{ routeBenchmarkId }}
      </div>
      <NButton size="small" type="primary" @click="goBackToRun">
        返回轮次详情
      </NButton>
    </section>

    <!-- Main Benchmark Context + Full-Width Inspector -->
    <template v-else-if="currentRecord">
      <!-- Slim Context Header Card -->
      <section class="bench-panel overflow-hidden">
        <!-- Row 1: Identity + Concurrency Quick-Switcher -->
        <div class="flex flex-wrap items-center justify-between gap-x-5 gap-y-3 px-5 py-3.5">
          <div class="flex flex-wrap items-center gap-2">
            <!-- Version Hover Popover + 1-click Copy -->
            <NPopover trigger="hover" placement="bottom-start" :show-arrow="false" raw>
              <template #trigger>
                <button
                  type="button"
                  class="group inline-flex cursor-pointer items-center gap-1.5 rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-1 transition-colors hover:border-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt-soft)]"
                  @click="copyAllProductInfo"
                >
                  <span class="font-mono-num text-sm font-bold text-[var(--ink-primary)] group-hover:text-[var(--accent-cobalt)]">
                    {{ displayProduct }} {{ displayVersion }}
                  </span>
                  <Copy class="h-3.5 w-3.5 text-[var(--ink-muted)] transition-colors group-hover:text-[var(--accent-cobalt)]" />
                </button>
              </template>

              <div class="w-[340px] rounded-[var(--r-lg)] border border-[var(--border-strong)] bg-[var(--bg-surface)] p-3.5 text-xs shadow-lg">
                <div class="flex items-center justify-between border-b border-[var(--border-hairline)] pb-2">
                  <span class="font-display font-bold text-[var(--ink-primary)]">产品构建信息</span>
                  <NButton size="tiny" type="primary" @click="copyAllProductInfo">
                    <template #icon>
                      <Copy class="h-3 w-3" />
                    </template>
                    一键复制全部
                  </NButton>
                </div>
                <dl class="mt-2.5 space-y-1.5 font-mono-num text-[11px]">
                  <div class="flex justify-between gap-3">
                    <dt class="shrink-0 text-[var(--ink-muted)]">product</dt>
                    <dd class="truncate font-semibold text-[var(--ink-primary)]">{{ productInfoPayload.product }}</dd>
                  </div>
                  <div class="flex justify-between gap-3">
                    <dt class="shrink-0 text-[var(--ink-muted)]">version</dt>
                    <dd class="truncate font-semibold text-[var(--ink-primary)]">{{ productInfoPayload.version || '—' }}</dd>
                  </div>
                  <div class="flex justify-between gap-3">
                    <dt class="shrink-0 text-[var(--ink-muted)]">buildTime</dt>
                    <dd class="truncate text-[var(--ink-primary)]">
                      {{ formatBuildTime(productInfoPayload.buildTime) }}
                      <span v-if="productInfoPayload.buildTime" class="text-[10px] text-[var(--ink-muted)]">
                        ({{ productInfoPayload.buildTime }})
                      </span>
                    </dd>
                  </div>
                  <div class="flex justify-between gap-3">
                    <dt class="shrink-0 text-[var(--ink-muted)]">gitBranch</dt>
                    <dd class="truncate text-[var(--ink-primary)]">{{ productInfoPayload.gitBranch || '—' }}</dd>
                  </div>
                  <div class="flex justify-between gap-3">
                    <dt class="shrink-0 text-[var(--ink-muted)]">gitCommitID</dt>
                    <dd class="break-all text-right text-[10.5px] text-[var(--ink-secondary)]">
                      {{ productInfoPayload.gitCommitID || '—' }}
                    </dd>
                  </div>
                </dl>
              </div>
            </NPopover>

            <!-- Route Mode Badge -->
            <span
              v-if="scenarioMeta"
              class="inline-flex items-center rounded-[var(--r-sm)] px-2 py-0.5 text-xs font-semibold"
              :style="{ backgroundColor: scenarioMeta.bg, color: scenarioMeta.color }"
            >
              {{ scenarioMeta.label }}
            </span>

            <!-- Algorithm -->
            <NTag
              v-if="currentRecord.router_algorithm"
              size="small"
              :bordered="true"
              class="font-mono-num"
            >
              {{ currentRecord.router_algorithm }}
            </NTag>

            <!-- Input / Output Ratio -->
            <span class="rounded-[var(--r-sm)] bg-[var(--bg-subtle)] px-2 py-0.5 font-mono-num text-xs font-bold text-[var(--ink-primary)]">
              {{ currentRecord.token_ratio ?? '-' }}
            </span>

            <!-- Deploy & Test Mode -->
            <NTag
              size="small"
              :bordered="false"
              :type="currentRecord.deploy_mode === 'cluster' ? 'info' : 'default'"
            >
              {{ formatDeployModeCn(currentRecord.deploy_mode) }}
            </NTag>

            <NTag size="small" :bordered="false">
              {{ formatTestModeCn(currentRecord.test_mode) }}
            </NTag>

            <!-- Router Config Chips -->
            <span
              v-for="[k, v] in routerConfigEntries"
              :key="k"
              class="rounded-[var(--r-sm)] border border-[var(--border-hairline)] px-1.5 py-0.5 font-mono-num text-[11px] text-[var(--ink-secondary)]"
            >
              {{ k }}={{ v }}
            </span>
          </div>

          <!-- Right: Same-Scenario Concurrency Quick-Switcher + Any-Benchmark Jump -->
          <div class="flex flex-wrap items-center gap-2.5">
            <div v-if="sameScenarioPeers.length > 1" class="flex items-center gap-1.5">
              <span class="text-[11px] font-medium text-[var(--ink-muted)]">同场景并发</span>
              <NRadioGroup
                :value="currentRecord.benchmark_id"
                size="small"
                name="concurrency-peer-switcher"
                @update:value="switchToBenchmark"
              >
                <NRadioButton
                  v-for="peer in sameScenarioPeers"
                  :key="peer.benchmark_id"
                  :value="peer.benchmark_id"
                  class="font-mono-num"
                >
                  <span class="inline-flex items-center gap-1.5">
                    <span
                      class="inline-block h-1.5 w-1.5 rounded-full"
                      :style="{
                        backgroundColor:
                          peer.slo_passed === true
                            ? 'var(--status-pass)'
                            : peer.slo_passed === false
                              ? 'var(--status-fail)'
                              : 'var(--ink-muted)',
                      }"
                    />
                    C={{ peer.concurrency }}
                  </span>
                </NRadioButton>
              </NRadioGroup>
            </div>

            <NSelect
              v-if="allBenchmarkOptions.length > 1"
              :value="currentRecord.benchmark_id"
              :options="allBenchmarkOptions"
              size="small"
              filterable
              placeholder="切换本轮其他档位…"
              style="width: 248px"
              class="font-mono-num"
              @update:value="switchToBenchmark"
            />
          </div>
        </div>

        <!-- Row 2: Calm Metadata + Inline SLO Readout -->
        <div
          class="flex flex-wrap items-center justify-between gap-x-5 gap-y-1.5 border-t border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-2 font-mono-num text-[11.5px] text-[var(--ink-secondary)]"
        >
          <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span class="inline-flex items-center gap-1">
              <Clock class="h-3.5 w-3.5 text-[var(--ink-muted)]" />
              {{ formatDateTime(currentRecord.run_started_at) }}
              <span v-if="currentRecord.duration_s" class="text-[var(--ink-muted)]">
                ({{ formatDuration(currentRecord.duration_s) }})
              </span>
            </span>
          </div>

          <div v-if="currentRecord.slo" class="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span class="inline-flex items-center gap-1 text-[var(--ink-muted)]">
              <ShieldCheck class="h-3.5 w-3.5" />
              SLO {{ currentRecord.slo.tier ?? '' }}
            </span>

            <span v-if="currentRecord.p90_acg_overhead_ms !== null">
              过ACG P90
              <strong
                :style="{
                  color:
                    currentRecord.slo_acg_passed === false
                      ? 'var(--status-fail)'
                      : 'var(--status-pass)',
                }"
              >
                {{ formatMsExact(currentRecord.p90_acg_overhead_ms) }}
              </strong>
              <span class="text-[var(--ink-muted)]">
                (≤{{ Math.round(currentRecord.slo.p90_acg_overhead_ms ?? 0) }}ms)
              </span>
            </span>
            <span v-else class="text-[var(--ink-muted)]">直连不计过ACG耗时</span>

            <span>
              成功率
              <strong
                :style="{
                  color:
                    currentRecord.slo_success_passed === false
                      ? 'var(--status-fail)'
                      : 'var(--status-pass)',
                }"
              >
                {{ formatPercent(currentRecord.success_rate, 2) }}
              </strong>
              <span
                v-if="currentRecord.slo.success_rate_min !== null"
                class="text-[var(--ink-muted)]"
              >
                (≥{{ Number((currentRecord.slo.success_rate_min * 100).toFixed(1)) }}%)
              </span>
            </span>
          </div>
        </div>
      </section>

      <!-- Full-Width Deep Benchmark Inspector -->
      <section class="bench-panel overflow-hidden">
        <BenchmarkInspectorPane
          :record="currentRecord"
          full-page
          :initial-tab="initialTab"
          :initial-node="initialNode"
          :initial-trace="initialTrace"
          @state-change="onInspectorStateChange"
        />
      </section>
    </template>
  </div>
</template>
