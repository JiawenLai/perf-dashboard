<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import {
  NButton,
  NInput,
  NRadioButton,
  NRadioGroup,
  NSelect,
  NTag,
  type SelectOption,
  useMessage,
} from 'naive-ui'
import type { EChartsCoreOption } from 'echarts/core'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Check,
  Copy,
  HardDrive,
  Link2,
  Search,
  Server,
} from 'lucide-vue-next'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import AcgLifecycleVisualizer from '@/modules/analytics/components/AcgLifecycleVisualizer.vue'
import { fetchBenchmarkDetail, fetchBenchmarkTraces } from '@/modules/analytics/api/analyticsApi'
import type {
  BenchmarkDetailResponse,
  PerfRecord,
  RequestTraceItem,
  TraceListResponse,
} from '@/modules/analytics/types/analytics'
import {
  analyzeAcgLifecycle,
  formatBodyModeLabel,
  formatUs,
} from '@/modules/analytics/utils/acgLifecycle'
import {
  formatBandwidthGbps,
  formatDateTime,
  formatMemGb,
  formatMs,
  formatMsExact,
  formatPercent,
  formatThroughput,
} from '@/shared/utils/format'

export type InspectorTab = 'overview' | 'timeline' | 'traces'

const {
  record,
  compact = false,
  fullPage = false,
  initialTab = 'overview',
  initialNode = '',
  initialTrace = '',
} = defineProps<{
  record: PerfRecord
  compact?: boolean
  fullPage?: boolean
  initialTab?: InspectorTab
  initialNode?: string
  initialTrace?: string
}>()

const emit = defineEmits<{
  stateChange: [state: { tab: InspectorTab; node: string; trace: string | null }]
}>()

const message = useMessage()
const activeTab = shallowRef<InspectorTab>(initialTab)
const pendingInitialTrace = shallowRef<string>(initialTrace)

// On-demand detail state with request sequence guard against race conditions
const detail = shallowRef<BenchmarkDetailResponse | null>(null)
const detailLoading = shallowRef(false)
const detailError = shallowRef<string | null>(null)
let detailReqSeq = 0

// On-demand Parquet trace explorer state with sequence guard
const traceStatus = shallowRef<string>('all')
const tracePhase = shallowRef<string>('all')
const traceNode = shallowRef<string>('')
const traceSort = shallowRef<'ttft' | 'req_to_mock' | 'resp_to_perf' | 'e2el' | 'offset'>('ttft')

const traceSortOptions: SelectOption[] = [
  { label: '按 TTFT 倒序（最慢优先）', value: 'ttft' },
  { label: '按过 ACG (I1-O0) 倒序', value: 'req_to_mock' },
  { label: '按回 Perf (O3-I2) 倒序', value: 'resp_to_perf' },
  { label: '按 E2EL 倒序', value: 'e2el' },
  { label: '按压测时间顺序', value: 'offset' },
]

const traceStatusOptions: SelectOption[] = [
  { label: '全部状态', value: 'all' },
  { label: '仅正常 (OK)', value: 'ok' },
  { label: '仅异常 / 超时', value: 'error' },
]

const tracePhaseOptions: SelectOption[] = [
  { label: '全部窗口', value: 'all' },
  { label: '仅稳态期', value: 'steady' },
  { label: '爬坡期', value: 'ramp_up' },
  { label: '收尾期', value: 'cooldown' },
]
const traceQuery = shallowRef<string>('')
const tracePage = shallowRef<number>(1)
const traceResponse = shallowRef<TraceListResponse | null>(null)
const tracesLoading = shallowRef(false)
const tracesError = shallowRef<string | null>(null)
const selectedTrace = shallowRef<RequestTraceItem | null>(null)
const copiedTraceKey = shallowRef<string | null>(null)
let traceReqSeq = 0

const isCluster = computed(() => record.deploy_mode === 'cluster' || record.node_count > 1)

async function loadDetail(rec: PerfRecord) {
  const seq = ++detailReqSeq
  detailLoading.value = true
  detailError.value = null
  try {
    const res = await fetchBenchmarkDetail(rec.benchmark_id)
    if (seq !== detailReqSeq) return
    detail.value = res
  } catch (err) {
    if (seq !== detailReqSeq) return
    detailError.value = err instanceof Error ? err.message : String(err)
  } finally {
    if (seq === detailReqSeq) {
      detailLoading.value = false
    }
  }
}

async function loadTraces(rec: PerfRecord, page = 1) {
  const seq = ++traceReqSeq
  tracesLoading.value = true
  tracesError.value = null
  tracePage.value = page
  try {
    const res = await fetchBenchmarkTraces({
      benchmarkId: rec.benchmark_id,
      status: traceStatus.value,
      phase: tracePhase.value,
      node: traceNode.value || undefined,
      q: traceQuery.value,
      sortBy: traceSort.value,
      page,
      pageSize: 25,
    })
    if (seq !== traceReqSeq) return
    traceResponse.value = res
    if (res.items.length > 0) {
      if (pendingInitialTrace.value) {
        const target = pendingInitialTrace.value
        const matched = res.items.find(
          (x) => x.req_id === target || x.trace_id === target,
        )
        selectedTrace.value = matched ?? res.items[0]
        pendingInitialTrace.value = ''
      } else if (
        !selectedTrace.value ||
        !res.items.some((x) => x.req_id === selectedTrace.value?.req_id)
      ) {
        selectedTrace.value = res.items[0]
      }
    } else {
      selectedTrace.value = null
      pendingInitialTrace.value = ''
    }
  } catch (err) {
    if (seq !== traceReqSeq) return
    tracesError.value = err instanceof Error ? err.message : String(err)
  } finally {
    if (seq === traceReqSeq) {
      tracesLoading.value = false
    }
  }
}

function emitCurrentState() {
  emit('stateChange', {
    tab: activeTab.value,
    node: traceNode.value,
    trace: activeTab.value === 'traces' ? (selectedTrace.value?.req_id ?? null) : null,
  })
}

watch(
  () => record.benchmark_id,
  (_nextId, prevId) => {
    const isInitialMount = prevId === undefined
    detail.value = null
    traceResponse.value = null
    selectedTrace.value = null
    traceStatus.value = 'all'
    tracePhase.value = 'all'
    traceSort.value = 'ttft'
    tracePage.value = 1
    if (isInitialMount) {
      traceNode.value = initialNode
      traceQuery.value = initialTrace
      pendingInitialTrace.value = initialTrace
    } else {
      traceNode.value = ''
      traceQuery.value = ''
      pendingInitialTrace.value = ''
    }
    loadDetail(record)
    if (activeTab.value === 'traces') {
      loadTraces(record, 1)
    }
  },
  { immediate: true },
)

watch(
  () => initialTab,
  (nextTab) => {
    if (nextTab && nextTab !== activeTab.value) {
      activeTab.value = nextTab
    }
  },
)

watch(activeTab, (tab) => {
  if (tab === 'traces' && !traceResponse.value && !tracesLoading.value) {
    loadTraces(record, 1)
  }
  emitCurrentState()
})

watch(
  () => selectedTrace.value?.req_id ?? null,
  () => {
    if (activeTab.value === 'traces') {
      emitCurrentState()
    }
  },
)

function triggerTraceSearch() {
  loadTraces(record, 1)
}

function drillIntoNode(nodeId: string, hasHighErrors: boolean) {
  traceNode.value = nodeId
  traceStatus.value = hasHighErrors ? 'error' : 'all'
  traceSort.value = 'req_to_mock'
  activeTab.value = 'traces'
  emitCurrentState()
  loadTraces(record, 1)
}

function clearNodeFilter() {
  traceNode.value = ''
  emitCurrentState()
  loadTraces(record, 1)
}

function buildTraceShareUrl(reqId: string): string {
  const params = new URLSearchParams()
  params.set('tab', 'traces')
  if (traceNode.value) params.set('node', traceNode.value)
  params.set('trace', reqId)
  const path = `/runs/${encodeURIComponent(record.run_id)}/benchmarks/${encodeURIComponent(record.benchmark_id)}`
  return `${window.location.origin}${path}?${params.toString()}`
}

async function copyText(key: string, text: string, toastLabel?: string) {
  try {
    await navigator.clipboard.writeText(text)
    copiedTraceKey.value = key
    if (toastLabel) {
      message.success(toastLabel, { duration: 2200 })
    }
    window.setTimeout(() => {
      if (copiedTraceKey.value === key) copiedTraceKey.value = null
    }, 1800)
  } catch {
    message.warning('剪贴板不可用，请手动复制', { duration: 2200 })
  }
}

// Timeline ECharts option (10s buckets with steady-state highlight band, ZERO violet!)
const timelineOption = computed<EChartsCoreOption>(() => {
  const buckets = detail.value?.time_buckets ?? []
  if (buckets.length === 0) return {}

  const labels = buckets.map((b) => `${b.t_s}s`)
  const steadyStartIdx = buckets.findIndex((b) => b.phase === 'steady')
  const steadyEndIdx = buckets.reduce((acc, b, idx) => (b.phase === 'steady' ? idx : acc), -1)

  const markAreas: Array<
    [{ xAxis: string; name?: string; itemStyle?: { color: string } }, { xAxis: string }]
  > = []
  if (steadyStartIdx >= 0 && steadyEndIdx >= steadyStartIdx) {
    markAreas.push([
      {
        name: '稳态统计窗',
        xAxis: labels[steadyStartIdx],
        itemStyle: { color: 'rgba(4, 120, 87, 0.08)' },
      },
      { xAxis: labels[steadyEndIdx] },
    ])
  }

  return {
    tooltip: {
      trigger: 'axis',
      textStyle: { fontSize: 11.5, fontFamily: 'JetBrains Mono, monospace' },
    },
    legend: { bottom: 2, textStyle: { fontSize: 11 } },
    grid: { top: 34, left: 56, right: 48, bottom: 52 },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 10 },
    },
    yAxis: [
      {
        type: 'value',
        name: '延迟 (ms)',
        nameTextStyle: { fontSize: 11 },
        axisLabel: { fontFamily: 'JetBrains Mono, monospace', fontSize: 10 },
      },
      {
        type: 'value',
        name: '错误数',
        minInterval: 1,
        nameTextStyle: { color: '#c81e1e', fontSize: 11 },
        splitLine: { show: false },
        axisLabel: { color: '#c81e1e', fontFamily: 'JetBrains Mono, monospace', fontSize: 10 },
      },
    ],
    series: [
      {
        name: 'P90 TTFT (ms)',
        type: 'line',
        smooth: true,
        symbolSize: 5,
        itemStyle: { color: '#1a4be0' },
        lineStyle: { width: 2.2, color: '#1a4be0' },
        data: buckets.map((b) => b.p90_ttft_ms),
        markArea: markAreas.length > 0 ? { silent: true, data: markAreas } : undefined,
      },
      {
        name: 'ACG 网关耗时 P90 (ms)',
        type: 'line',
        smooth: true,
        symbolSize: 4,
        itemStyle: { color: '#d97706' },
        lineStyle: { width: 1.8, type: 'dashed', color: '#d97706' },
        data: buckets.map((b) => b.p90_gw_ms),
      },
      {
        name: '窗口错误数',
        type: 'bar',
        yAxisIndex: 1,
        barMaxWidth: 12,
        itemStyle: { color: 'rgba(200, 30, 30, 0.72)', borderRadius: [3, 3, 0, 0] },
        data: buckets.map((b) => b.err_cnt),
      },
    ],
  }
})

// Single selected trace BigInt lifecycle analysis
const traceAnalysis = computed(() =>
  selectedTrace.value
    ? analyzeAcgLifecycle(selectedTrace.value.acg_us, selectedTrace.value.client_us)
    : null,
)
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <!-- Tab Navigation Bar -->
    <div
      class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-4 py-2.5"
    >
      <NRadioGroup v-model:value="activeTab" size="small" name="benchmark-inspector-tabs">
        <NRadioButton value="overview">
          总览 &amp; ACG 网关耗时
        </NRadioButton>
        <NRadioButton value="timeline">
          {{ isCluster ? '爬坡/稳态时间轴 & 3节点均衡' : '爬坡/稳态时间轴' }}
        </NRadioButton>
        <NRadioButton value="traces">
          <span class="inline-flex items-center gap-1.5">
            <Activity class="h-3.5 w-3.5" />
            单请求轨迹
          </span>
        </NRadioButton>
      </NRadioGroup>

      <div
        v-if="detail?.trace_file"
        class="inline-flex items-center gap-1.5 font-mono-num text-[11px] text-[var(--ink-muted)]"
      >
        <HardDrive class="h-3.5 w-3.5" />
        单请求共 {{ detail.trace_file.total_count.toLocaleString() }} 条
      </div>
    </div>

    <!-- Inspector Body -->
    <div
      class="flex-1 space-y-4 text-xs"
      :class="[fullPage ? '' : 'overflow-y-auto', compact ? 'p-4' : 'px-5 py-4']"
    >
      <!-- TAB 1: Overview & ACG 2-Stage Summary -->
      <template v-if="activeTab === 'overview'">
        <!-- Single-Level 4-Column Metric Strip -->
        <div
          class="grid grid-cols-2 divide-y divide-[var(--border-hairline)] overflow-hidden rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] sm:grid-cols-4 sm:divide-x sm:divide-y-0"
        >
          <div class="p-3">
            <div class="text-[11px] text-[var(--ink-muted)]">P90 / Mean TTFT</div>
            <div class="mt-1 flex flex-wrap items-baseline gap-1 font-mono-num text-sm font-bold text-[var(--ink-primary)]">
              <span class="whitespace-nowrap">{{ formatMsExact(record.p90_ttft) }}</span>
              <span class="whitespace-nowrap text-[11px] font-normal text-[var(--ink-muted)]">
                / {{ formatMs(record.mean_ttft) }}
              </span>
            </div>
            <div class="mt-0.5 flex flex-wrap items-center gap-x-1.5 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
              <span class="whitespace-nowrap">P50 {{ formatMs(record.p50_ttft) }}</span>
              <span>·</span>
              <span class="whitespace-nowrap">P99 {{ formatMs(record.p99_ttft) }}</span>
            </div>
          </div>

          <div class="p-3">
            <div class="text-[11px] text-[var(--ink-muted)]">端到端 E2EL &amp; 长尾比</div>
            <div class="mt-1 font-mono-num text-sm font-bold text-[var(--ink-primary)]">
              {{ formatMsExact(record.p90_e2el) }}
            </div>
            <div class="mt-0.5 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
              P99/P50:
              <strong
                :style="{
                  color: (record.p99_p50_ratio ?? 0) >= 2.5 ? 'var(--status-fail)' : 'var(--ink-primary)',
                }"
              >
                {{ record.p99_p50_ratio !== null ? `${record.p99_p50_ratio.toFixed(2)}x` : '—' }}
              </strong>
            </div>
          </div>

          <div class="p-3">
            <div class="text-[11px] text-[var(--ink-muted)]">总吞吐 / TPOT / ITL</div>
            <div class="mt-1 font-mono-num text-sm font-bold text-[var(--accent-cobalt)]">
              {{ formatThroughput(record.throughput) }}
            </div>
            <div class="mt-0.5 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
              TPOT {{ formatMsExact(record.p90_tpot) }} · ITL {{ formatMsExact(record.p99_itl) }}
            </div>
          </div>

          <div class="p-3">
            <div class="text-[11px] text-[var(--ink-muted)]">成功率（成功 / 总计）</div>
            <div class="mt-1 font-mono-num text-sm font-bold text-[var(--ink-primary)]">
              {{ formatPercent(record.counts.success_rate, 2) }}
            </div>
            <div class="mt-0.5 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
              {{ record.counts.succeeded.toLocaleString() }} / {{ record.counts.total.toLocaleString() }}
              <span
                v-if="record.counts.failed || record.counts.cancelled"
                style="color: var(--status-fail)"
              >
                (失{{ record.counts.failed }} 取消{{ record.counts.cancelled }})
              </span>
            </div>
          </div>
        </div>

        <!-- ACG Lifecycle 2-Stage Summary -->
        <div
          v-if="record.acg_lifecycle_us"
          class="overflow-hidden rounded-[var(--r-md)] border border-[var(--border-hairline)]"
        >
          <div class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2 font-semibold text-[var(--ink-primary)]">
            ACG 网关生命周期两段耗时（微秒汇总）
          </div>
          <div class="grid grid-cols-1 divide-y divide-[var(--border-hairline)] sm:grid-cols-2 sm:divide-x sm:divide-y-0">
            <div class="p-3.5">
              <div class="flex items-center justify-between">
                <span class="font-semibold text-[var(--ink-primary)]">请求经过 ACG → Mock</span>
                <span
                  class="rounded-[var(--r-sm)] px-1.5 py-0.5 font-mono-num text-[10px] font-semibold"
                  style="background: var(--accent-cobalt-soft); color: var(--accent-cobalt)"
                >
                  I1 - O0
                </span>
              </div>
              <div class="mt-2.5 grid grid-cols-4 gap-2 text-center font-mono-num">
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">Mean</div>
                  <div class="font-bold text-[var(--ink-primary)]">
                    {{ formatUs(record.acg_lifecycle_us.req_to_mock?.mean) }}
                  </div>
                </div>
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">P50</div>
                  <div class="font-bold text-[var(--ink-primary)]">
                    {{ formatUs(record.acg_lifecycle_us.req_to_mock?.p50) }}
                  </div>
                </div>
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">P90</div>
                  <div class="font-bold text-[var(--accent-cobalt)]">
                    {{ formatUs(record.acg_lifecycle_us.req_to_mock?.p90) }}
                  </div>
                </div>
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">P99</div>
                  <div class="font-bold text-[var(--ink-primary)]">
                    {{ formatUs(record.acg_lifecycle_us.req_to_mock?.p99) }}
                  </div>
                </div>
              </div>
            </div>

            <div class="p-3.5">
              <div class="flex items-center justify-between">
                <span class="font-semibold text-[var(--ink-primary)]">Mock 响应经过 ACG → Perf</span>
                <span
                  class="rounded-[var(--r-sm)] px-1.5 py-0.5 font-mono-num text-[10px] font-semibold"
                  style="background: var(--accent-amber-soft); color: var(--accent-amber)"
                >
                  O3 - I2
                </span>
              </div>
              <div class="mt-2.5 grid grid-cols-4 gap-2 text-center font-mono-num">
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">Mean</div>
                  <div class="font-bold text-[var(--ink-primary)]">
                    {{ formatUs(record.acg_lifecycle_us.resp_to_perf?.mean) }}
                  </div>
                </div>
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">P50</div>
                  <div class="font-bold text-[var(--ink-primary)]">
                    {{ formatUs(record.acg_lifecycle_us.resp_to_perf?.p50) }}
                  </div>
                </div>
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">P90</div>
                  <div class="font-bold text-[var(--accent-amber)]">
                    {{ formatUs(record.acg_lifecycle_us.resp_to_perf?.p90) }}
                  </div>
                </div>
                <div>
                  <div class="text-[10px] text-[var(--ink-muted)]">P99</div>
                  <div class="font-bold text-[var(--ink-primary)]">
                    {{ formatUs(record.acg_lifecycle_us.resp_to_perf?.p99) }}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Resources & Environment/Errors (Flat 2-Column Split) -->
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div class="rounded-[var(--r-md)] border border-[var(--border-hairline)] p-3.5">
            <h4 class="mb-2 text-[11px] font-semibold text-[var(--ink-muted)]">
              运行期 ACG 产品资源监控 &amp; SLO ({{ record.slo?.tier ?? '-' }})
            </h4>
            <div class="space-y-1.5 font-mono-num">
              <div class="flex justify-between">
                <span class="text-[var(--ink-secondary)]">CPU 平均 / 峰值</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ record.resource_metrics.cpu_avg_pct ?? '—' }}% /
                  {{ record.resource_metrics.cpu_peak_pct ?? '—' }}%
                </span>
              </div>
              <div class="flex justify-between">
                <span class="text-[var(--ink-secondary)]">峰值内存</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatMemGb(record.resource_metrics.mem_peak_mb) }}
                </span>
              </div>
              <div class="flex justify-between">
                <span class="text-[var(--ink-secondary)]">网卡入站 / 出站</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatBandwidthGbps(record.resource_metrics.net_in_mbps) }} /
                  {{ formatBandwidthGbps(record.resource_metrics.net_out_mbps) }}
                </span>
              </div>
              <div class="flex justify-between">
                <span class="text-[var(--ink-secondary)]">峰值活跃连接 / FD</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ record.resource_metrics.active_fds_peak?.toLocaleString() ?? '—' }}
                </span>
              </div>
              <div
                v-if="record.slo"
                class="flex justify-between border-t border-[var(--border-hairline)] pt-1.5"
              >
                <span class="text-[var(--ink-secondary)]">
                  SLO 过ACG P90 ≤ {{ record.slo.p90_acg_overhead_ms }}ms
                </span>
                <span
                  class="font-semibold"
                  :style="{
                    color:
                      record.slo_acg_passed === true
                        ? 'var(--status-pass)'
                        : record.slo_acg_passed === false
                          ? 'var(--status-fail)'
                          : 'var(--ink-muted)',
                  }"
                >
                  {{
                    record.p90_acg_overhead_ms !== null
                      ? `${formatMsExact(record.p90_acg_overhead_ms)} · ${record.slo_acg_passed ? 'PASS' : 'BREACH'}`
                      : '直连不计'
                  }}
                </span>
              </div>
            </div>
          </div>

          <div class="rounded-[var(--r-md)] border border-[var(--border-hairline)] p-3.5">
            <h4 class="mb-2 text-[11px] font-semibold text-[var(--ink-muted)]">
              构建版本、环境与错误分布
            </h4>
            <div
              v-if="Object.keys(record.errors.dist).length === 0"
              class="font-mono-num text-[var(--status-pass)]"
            >
              无错误记录 (0 errors)
            </div>
            <div v-else class="flex flex-wrap gap-1.5">
              <span
                v-for="(cnt, code) in record.errors.dist"
                :key="code"
                class="rounded-[var(--r-sm)] px-2 py-0.5 font-mono-num text-[11px] font-semibold"
                style="background: var(--status-fail-soft); color: var(--status-fail)"
              >
                {{ code }}: {{ cnt }}
              </span>
            </div>
            <div class="mt-2.5 space-y-1 border-t border-[var(--border-hairline)] pt-2 font-mono-num text-[11px] text-[var(--ink-secondary)]">
              <div>
                构建：{{ record.build_info.product }} {{ record.build_info.version ?? '-' }}
                <span v-if="record.build_info.build_time"> ({{ record.build_info.build_time }})</span>
              </div>
              <div v-if="record.build_info.git_commit_id" class="truncate">
                Commit：{{ record.build_info.git_commit_id.slice(0, 12) }} ·
                {{ record.build_info.git_branch ?? '-' }}
              </div>
              <div>
                环境：{{ record.env.hw_info_id ?? '—' }} · 套组：{{ record.env.testbed_id ?? '—' }}
              </div>
              <div>
                时间：{{ formatDateTime(record.run_started_at) }}（{{ record.duration_s ?? '—' }}s）
              </div>
            </div>
          </div>
        </div>
      </template>

      <!-- TAB 2: Ramp-up / Steady Timeline & Optional 3-Node Cluster Balance -->
      <template v-else-if="activeTab === 'timeline'">
        <div v-if="detailLoading" class="space-y-3 py-6">
          <div class="skeleton-line h-5 w-48" />
          <div class="skeleton-line h-56 w-full" />
        </div>
        <div
          v-else-if="detailError"
          class="rounded-[var(--r-md)] bg-[var(--status-fail-soft)] p-3 text-[var(--status-fail)]"
        >
          加载详情失败：{{ detailError }}
        </div>
        <div v-else-if="!detail?.has_detail" class="py-12 text-center text-[var(--ink-muted)]">
          当前压测点暂无时序分桶数据
        </div>
        <template v-else>
          <div class="rounded-[var(--r-md)] border border-[var(--border-hairline)] p-3.5">
            <div class="mb-2">
              <h4 class="text-xs font-bold text-[var(--ink-primary)]">
                爬坡期 → 稳态统计窗 → 收尾期时间轴（10s 分桶）
              </h4>
              <p class="text-[11px] text-[var(--ink-muted)]">
                浅绿区域为稳态统计区间，便于排查中途抖动、延迟爬坡或集中超时毛刺
              </p>
            </div>
            <EChartCanvas :option="timelineOption" :height="fullPage ? '310px' : '255px'" />
          </div>

          <div
            v-if="isCluster && detail.by_node.length > 0"
            class="overflow-hidden rounded-[var(--r-md)] border border-[var(--border-hairline)]"
          >
            <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2.5">
              <div class="flex items-center gap-1.5">
                <Server class="h-3.5 w-3.5 text-[var(--accent-cobalt)]" />
                <h4 class="text-xs font-bold text-[var(--ink-primary)]">
                  3 节点负载均衡诊断
                </h4>
              </div>
              <span class="text-[11px] text-[var(--ink-muted)]">
                点击任意节点可直接跳转单请求 Tab 并自动筛选该节点
              </span>
            </div>
            <div class="overflow-x-auto">
              <table class="w-full border-collapse text-left font-mono-num text-xs">
                <thead>
                  <tr class="border-b border-[var(--border-hairline)] text-[11px] text-[var(--ink-muted)]">
                    <th class="px-3.5 py-2">节点 ID</th>
                    <th class="px-3 py-2 text-right">请求占比</th>
                    <th class="px-3 py-2 text-right">P90 TTFT</th>
                    <th class="px-3 py-2 text-right">过 ACG (I1-O0)</th>
                    <th class="px-3 py-2 text-right">回 Perf (O3-I2)</th>
                    <th class="px-3.5 py-2 text-right">错误率</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--border-hairline)]">
                  <tr
                    v-for="n in detail.by_node"
                    :key="n.node_id"
                    class="group cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
                    :style="
                      (n.error_rate ?? 0) >= 0.05
                        ? { backgroundColor: 'var(--status-fail-soft)' }
                        : undefined
                    "
                    @click="drillIntoNode(n.node_id, (n.error_rate ?? 0) >= 0.05)"
                  >
                    <td class="px-3.5 py-2 font-bold text-[var(--ink-primary)] group-hover:text-[var(--accent-cobalt)]">
                      <span class="inline-flex items-center gap-1">
                        {{ n.node_id }}
                        <ArrowRight class="h-3 w-3 opacity-0 transition-opacity group-hover:opacity-100" />
                      </span>
                    </td>
                    <td class="px-3 py-2 text-right">{{ formatPercent(n.req_share, 1) }}</td>
                    <td class="px-3 py-2 text-right font-semibold">{{ formatMsExact(n.p90_ttft_ms) }}</td>
                    <td class="px-3 py-2 text-right">{{ formatMsExact(n.p90_req_to_mock_ms) }}</td>
                    <td class="px-3 py-2 text-right">{{ formatMsExact(n.p90_resp_to_perf_ms) }}</td>
                    <td
                      class="px-3.5 py-2 text-right font-semibold"
                      :style="{
                        color: (n.error_rate ?? 0) >= 0.05 ? 'var(--status-fail)' : 'var(--status-pass)',
                      }"
                    >
                      {{ formatPercent(n.error_rate, 2) }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </template>
      </template>

      <!-- TAB 3: On-Demand Parquet Single-Request Trace Explorer -->
      <template v-else-if="activeTab === 'traces'">
        <div
          class="flex flex-wrap items-center justify-between gap-2 rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-2.5"
        >
          <div class="flex flex-wrap items-center gap-1.5">
            <NSelect
              v-model:value="traceSort"
              :options="traceSortOptions"
              size="tiny"
              style="width: 184px"
              @update:value="triggerTraceSearch"
            />

            <NSelect
              v-model:value="traceStatus"
              :options="traceStatusOptions"
              size="tiny"
              style="width: 120px"
              @update:value="triggerTraceSearch"
            />

            <NSelect
              v-model:value="tracePhase"
              :options="tracePhaseOptions"
              size="tiny"
              style="width: 108px"
              @update:value="triggerTraceSearch"
            />

            <NTag
              v-if="traceNode"
              size="small"
              type="info"
              closable
              class="font-mono-num"
              @close="clearNodeFilter"
            >
              节点: {{ traceNode }}
            </NTag>
          </div>

          <div class="flex items-center gap-1.5">
            <NInput
              v-model:value="traceQuery"
              size="tiny"
              clearable
              placeholder="按 trace_id / 节点搜索…"
              style="width: 176px"
              @keyup.enter="triggerTraceSearch"
            >
              <template #prefix>
                <Search class="h-3 w-3 text-[var(--ink-muted)]" />
              </template>
            </NInput>
            <NButton size="tiny" type="primary" @click="triggerTraceSearch">
              检索
            </NButton>
          </div>
        </div>

        <div
          v-if="tracesError"
          class="rounded-[var(--r-md)] bg-[var(--status-fail-soft)] p-3 text-[var(--status-fail)]"
        >
          {{ tracesError }}
        </div>

        <!-- Trace Table -->
        <div class="overflow-hidden rounded-[var(--r-md)] border border-[var(--border-hairline)]">
          <div :class="fullPage ? 'max-h-80 overflow-y-auto' : 'max-h-52 overflow-y-auto'">
            <table class="w-full border-collapse text-left font-mono-num text-[11px]">
              <thead class="sticky top-0 bg-[var(--bg-subtle)] text-[10.5px] text-[var(--ink-muted)]">
                <tr class="border-b border-[var(--border-hairline)]">
                  <th class="px-3 py-2">Request / Trace ID</th>
                  <th class="px-2 py-2">偏移/阶段</th>
                  <th class="px-2 py-2">节点</th>
                  <th class="px-2 py-2 text-right">TTFT</th>
                  <th class="px-2 py-2 text-right">过ACG(I1-O0)</th>
                  <th class="px-2 py-2 text-right">回Perf(O3-I2)</th>
                  <th class="px-3 py-2 text-right">状态</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--border-hairline)]">
                <tr v-if="tracesLoading">
                  <td colspan="7" class="px-3 py-6">
                    <div class="space-y-2">
                      <div class="skeleton-line h-4 w-full" />
                      <div class="skeleton-line h-4 w-5/6" />
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!traceResponse || traceResponse.items.length === 0">
                  <td colspan="7" class="py-8 text-center text-[var(--ink-muted)]">无匹配请求记录</td>
                </tr>
                <tr
                  v-for="item in traceResponse?.items ?? []"
                  v-else
                  :key="item.req_id"
                  class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
                  :style="
                    selectedTrace?.req_id === item.req_id
                      ? { backgroundColor: 'var(--accent-cobalt-soft)' }
                      : undefined
                  "
                  @click="selectedTrace = item"
                >
                  <td class="px-3 py-1.5">
                    <div class="font-bold text-[var(--ink-primary)]">{{ item.req_id }}</div>
                    <div class="text-[10px] text-[var(--ink-muted)]">{{ item.trace_id ?? '-' }}</div>
                  </td>
                  <td class="px-2 py-1.5">
                    <span>+{{ item.offset_s }}s</span>
                    <span class="ml-1 rounded-[var(--r-sm)] bg-[var(--bg-muted)] px-1 text-[9.5px]">
                      {{ item.phase }}
                    </span>
                  </td>
                  <td class="px-2 py-1.5 text-[var(--ink-secondary)]">
                    {{ item.nodes.outer ?? 'direct' }}
                    <span v-if="item.nodes.inner" class="text-[var(--ink-muted)]">→{{ item.nodes.inner }}</span>
                  </td>
                  <td class="px-2 py-1.5 text-right font-semibold text-[var(--ink-primary)]">
                    {{ formatUs(item.client_us.ttft) }}
                  </td>
                  <td class="px-2 py-1.5 text-right text-[var(--accent-cobalt)]">
                    {{ formatUs(item.req_to_mock_us) }}
                  </td>
                  <td class="px-2 py-1.5 text-right text-[var(--accent-amber)]">
                    {{ formatUs(item.resp_to_perf_us) }}
                  </td>
                  <td class="px-3 py-1.5 text-right">
                    <span
                      class="rounded-[var(--r-sm)] px-1.5 py-0.5 text-[10px] font-bold"
                      :style="{
                        backgroundColor:
                          item.status === 'ok' ? 'var(--status-pass-soft)' : 'var(--status-fail-soft)',
                        color: item.status === 'ok' ? 'var(--status-pass)' : 'var(--status-fail)',
                      }"
                    >
                      {{ item.status === 'ok' ? '200 OK' : `${item.http_status ?? ''} ${item.status}` }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Pagination Bar -->
          <div
            v-if="traceResponse"
            class="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3 py-2 text-[11px] text-[var(--ink-muted)]"
          >
            <span class="font-mono-num">
              命中 {{ traceResponse.total.toLocaleString() }} 条（第 {{ traceResponse.page }} 页）
            </span>
            <div class="flex items-center gap-1.5">
              <NButton
                size="tiny"
                secondary
                :disabled="tracePage <= 1 || tracesLoading"
                @click="loadTraces(record, tracePage - 1)"
              >
                上一页
              </NButton>
              <NButton
                size="tiny"
                secondary
                :disabled="!traceResponse.has_more || tracesLoading"
                @click="loadTraces(record, tracePage + 1)"
              >
                下一页
              </NButton>
            </div>
          </div>
        </div>

        <!-- Selected Single Request ACG 16-Point Microsecond Waterfall -->
        <div
          v-if="selectedTrace && traceAnalysis"
          class="rounded-[var(--r-md)] border border-[var(--border-hairline)] p-3.5"
        >
          <div class="mb-2.5 flex flex-wrap items-start justify-between gap-2">
            <div>
              <div class="flex flex-wrap items-center gap-2">
                <h4 class="font-mono-num text-xs font-bold text-[var(--ink-primary)]">
                  单请求 ACG 16 时间戳微秒瀑布图：{{ selectedTrace.req_id }}
                </h4>
                <NButton
                  size="tiny"
                  secondary
                  @click="
                    copyText(
                      'link',
                      buildTraceShareUrl(selectedTrace.req_id),
                      `已复制 ${selectedTrace.req_id} 单请求直链`,
                    )
                  "
                >
                  <template #icon>
                    <Check v-if="copiedTraceKey === 'link'" class="h-3 w-3 text-[var(--status-pass)]" />
                    <Link2 v-else class="h-3 w-3" />
                  </template>
                  复制此请求直链
                </NButton>
                <NButton
                  v-if="selectedTrace.trace_id"
                  size="tiny"
                  secondary
                  @click="copyText('tid', selectedTrace.trace_id, '已复制 trace_id')"
                >
                  <template #icon>
                    <Check v-if="copiedTraceKey === 'tid'" class="h-3 w-3 text-[var(--status-pass)]" />
                    <Copy v-else class="h-3 w-3" />
                  </template>
                  复制 trace_id
                </NButton>
                <NButton
                  v-if="selectedTrace.acg_us"
                  size="tiny"
                  secondary
                  @click="
                    copyText(
                      'json',
                      JSON.stringify(selectedTrace.acg_us, null, 2),
                      '已复制 ACG 16 点时间戳 JSON',
                    )
                  "
                >
                  <template #icon>
                    <Check v-if="copiedTraceKey === 'json'" class="h-3 w-3 text-[var(--status-pass)]" />
                    <Copy v-else class="h-3 w-3" />
                  </template>
                  复制 16 点 JSON
                </NButton>
              </div>
              <p class="mt-0.5 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
                外层 {{ selectedTrace.nodes.outer ?? 'direct' }} → 内层 {{ selectedTrace.nodes.inner ?? '-' }} →
                Mock {{ selectedTrace.nodes.mock ?? '-' }}
              </p>
            </div>

            <div v-if="traceAnalysis.hasAcg" class="flex flex-wrap gap-1.5 text-[10.5px] font-semibold">
              <span
                class="rounded-[var(--r-sm)] px-2 py-0.5"
                :style="
                  traceAnalysis.outerBodyMode === 'buffering'
                    ? { backgroundColor: 'var(--accent-amber-soft)', color: 'var(--accent-amber)' }
                    : { backgroundColor: 'var(--status-pass-soft)', color: 'var(--status-pass)' }
                "
              >
                外层：{{ formatBodyModeLabel(traceAnalysis.outerBodyMode) }}
              </span>
              <span
                class="rounded-[var(--r-sm)] px-2 py-0.5"
                :style="
                  traceAnalysis.innerBodyMode === 'buffering'
                    ? { backgroundColor: 'var(--accent-amber-soft)', color: 'var(--accent-amber)' }
                    : { backgroundColor: 'var(--status-pass-soft)', color: 'var(--status-pass)' }
                "
              >
                内层：{{ formatBodyModeLabel(traceAnalysis.innerBodyMode) }}
              </span>
              <span
                v-if="traceAnalysis.hasClockSkew"
                class="inline-flex items-center gap-1 rounded-[var(--r-sm)] px-2 py-0.5"
                style="background: var(--status-fail-soft); color: var(--status-fail)"
              >
                <AlertTriangle class="h-3 w-3" />
                跨节点时钟偏移（已自动抵消 Δ）
              </span>
            </div>
          </div>

          <div
            v-if="selectedTrace.error_msg"
            class="mb-3 rounded-[var(--r-sm)] bg-[var(--status-fail-soft)] px-3 py-2 font-mono-num text-[11px] text-[var(--status-fail)]"
          >
            异常详情：{{ selectedTrace.error_msg }}
          </div>

          <AcgLifecycleVisualizer
            v-if="traceAnalysis.hasAcg"
            :trace="selectedTrace"
            :analysis="traceAnalysis"
          />
          <div v-else class="rounded-[var(--r-sm)] bg-[var(--bg-subtle)] p-3 text-[11px] text-[var(--ink-muted)]">
            直连 Mock 请求（无 ACG 网关 16 时间戳）：TTFT {{ formatUs(selectedTrace.client_us.ttft) }} ·
            E2EL {{ formatUs(selectedTrace.client_us.e2el) }}
          </div>
        </div>
      </template>
    </div>
  </div>
</template>
