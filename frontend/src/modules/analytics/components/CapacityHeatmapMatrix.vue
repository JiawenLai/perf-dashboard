<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NRadioButton, NRadioGroup, NTag } from 'naive-ui'
import { Activity, Layers } from 'lucide-vue-next'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import {
  formatMemGb,
  formatMs,
  formatMsExact,
  formatPercent,
  formatThroughput,
} from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  formatRouteWithAlgo,
} from '@/modules/analytics/utils/scenario'

const { records } = defineProps<{
  records: PerfRecord[]
}>()

const emit = defineEmits<{
  select: [record: PerfRecord]
}>()

type MetricMode = 'acg' | 'ttft' | 'throughput' | 'tail' | 'resource'

const metricMode = shallowRef<MetricMode>('acg')

const metricOptions: Array<{ key: MetricMode; label: string }> = [
  { key: 'acg', label: '过ACG消耗 & SLO' },
  { key: 'ttft', label: 'P90 TTFT' },
  { key: 'throughput', label: '系统总吞吐' },
  { key: 'tail', label: '长尾比 (P99/P50)' },
  { key: 'resource', label: '内存 & 带宽' },
]

interface RouteOption {
  key: string
  label: string
  isDirect: boolean
  count: number
}

function makeRouteKey(r: PerfRecord): string {
  const st = detectScenarioType(r.access_path, r.router_type)
  if (st === 'direct') return 'direct::none'
  return `${st}::${r.router_algorithm ?? 'default'}`
}

const routeOptions = computed<RouteOption[]>(() => {
  const map = new Map<string, RouteOption>()
  for (const r of records) {
    const key = makeRouteKey(r)
    const existing = map.get(key)
    if (existing) {
      existing.count += 1
    } else {
      const st = detectScenarioType(r.access_path, r.router_type)
      map.set(key, {
        key,
        label: formatRouteWithAlgo(r.access_path, r.router_type, r.router_algorithm),
        isDirect: st === 'direct',
        count: 1,
      })
    }
  }
  return Array.from(map.values()).sort((a, b) => {
    if (a.isDirect !== b.isDirect) return a.isDirect ? 1 : -1
    return a.label.localeCompare(b.label)
  })
})

const selectedRouteKey = shallowRef<string>('')

watch(
  routeOptions,
  (opts) => {
    if (opts.length === 0) {
      selectedRouteKey.value = ''
      return
    }
    if (!opts.some((o) => o.key === selectedRouteKey.value)) {
      selectedRouteKey.value = opts[0].key
    }
  },
  { immediate: true },
)

const activeRecords = computed(() =>
  records.filter((r) => makeRouteKey(r) === selectedRouteKey.value),
)

const concurrencies = computed(() =>
  Array.from(new Set(activeRecords.value.map((r) => r.concurrency))).sort((a, b) => a - b),
)

interface HeatmapRow {
  tokenRatio: string
  inputTokens: number | null
  cells: Record<number, PerfRecord | null>
  maxPassConcurrency: number | null
  sloLabel: string
}

const rows = computed<HeatmapRow[]>(() => {
  const byRatio = new Map<string, PerfRecord[]>()
  for (const r of activeRecords.value) {
    const ratio = r.token_ratio ?? '默认'
    const list = byRatio.get(ratio)
    if (list) list.push(r)
    else byRatio.set(ratio, [r])
  }

  return Array.from(byRatio.entries())
    .sort((a, b) => compareTokenRatios(a[0], b[0]))
    .map(([tokenRatio, list]) => {
      const cells: Record<number, PerfRecord | null> = {}
      for (const c of concurrencies.value) cells[c] = null
      for (const r of list) {
        if (!cells[r.concurrency]) cells[r.concurrency] = r
      }
      const passed = list.filter((r) => r.slo_passed === true)
      const maxPassConcurrency =
        passed.length > 0 ? Math.max(...passed.map((r) => r.concurrency)) : null
      const slo = list[0]?.slo
      const sloLabel =
        slo && slo.p90_acg_overhead_ms !== null
          ? `ACG P90 ≤${slo.p90_acg_overhead_ms}ms · ≥${formatPercent(slo.success_rate_min, 0)}`
          : '未设 SLO'
      return {
        tokenRatio,
        inputTokens: list[0]?.input_tokens ?? null,
        cells,
        maxPassConcurrency,
        sloLabel,
      }
    })
})

function breachTag(rec: PerfRecord): string | null {
  if (rec.slo_passed !== false) return null
  if (rec.slo_acg_passed === false && rec.slo_success_passed === false) return '双项违约'
  if (rec.slo_acg_passed === false) return 'ACG超标'
  if (rec.slo_success_passed === false) return '成功率低'
  return 'SLO违约'
}

function cellBorderStyle(rec: PerfRecord): Record<string, string> {
  if (rec.slo_passed === false) {
    return {
      borderLeftColor: 'var(--status-fail)',
      backgroundColor: 'var(--status-fail-soft)',
    }
  }
  if (rec.slo_passed === true) {
    const nearLimit =
      rec.slo?.p90_acg_overhead_ms !== null &&
      rec.slo?.p90_acg_overhead_ms !== undefined &&
      rec.p90_acg_overhead_ms !== null &&
      rec.p90_acg_overhead_ms >= rec.slo.p90_acg_overhead_ms * 0.85
    if (nearLimit) {
      return {
        borderLeftColor: 'var(--accent-amber)',
      }
    }
    return {
      borderLeftColor: 'var(--status-pass)',
    }
  }
  return {
    borderLeftColor: 'var(--border-strong)',
  }
}

function formatCellDisplay(rec: PerfRecord): { main: string; sub: string; warn?: boolean } {
  if (metricMode.value === 'acg') {
    if (rec.p90_acg_overhead_ms !== null) {
      return {
        main: formatMsExact(rec.p90_acg_overhead_ms),
        sub: `TTFT ${formatMs(rec.p90_ttft)} · 成功 ${formatPercent(rec.success_rate, 1)}`,
        warn: rec.slo_acg_passed === false || rec.slo_passed === false,
      }
    }
    return {
      main: '直连 0 ms',
      sub: `TTFT ${formatMs(rec.p90_ttft)} · 成功 ${formatPercent(rec.success_rate, 1)}`,
      warn: rec.slo_passed === false,
    }
  }
  if (metricMode.value === 'ttft') {
    const acgStr =
      rec.p90_acg_overhead_ms !== null ? ` · ACG ${Math.round(rec.p90_acg_overhead_ms)}ms` : ''
    return {
      main: formatMsExact(rec.p90_ttft),
      sub: `成功 ${formatPercent(rec.success_rate, 1)}${acgStr}`,
      warn: rec.slo_passed === false,
    }
  }
  if (metricMode.value === 'throughput') {
    const netGbps =
      rec.resource_metrics.net_in_mbps !== null
        ? `${(rec.resource_metrics.net_in_mbps / 1000).toFixed(2)} Gbps`
        : `单流 ${rec.mean_throughput ?? '—'}`
    return {
      main: formatThroughput(rec.throughput),
      sub: netGbps,
    }
  }
  if (metricMode.value === 'tail') {
    const ratio = rec.p99_p50_ratio
    return {
      main: ratio !== null ? `${ratio.toFixed(2)}x` : '—',
      sub: rec.p99_ttft !== null ? `P99 ${formatMsExact(rec.p99_ttft)}` : '无 P99',
      warn: ratio !== null && ratio >= 2.5,
    }
  }
  const mem = formatMemGb(rec.resource_metrics.mem_peak_mb)
  const net =
    rec.resource_metrics.net_in_mbps !== null
      ? `${(rec.resource_metrics.net_in_mbps / 1000).toFixed(2)} Gbps`
      : `CPU ${rec.resource_metrics.cpu_avg_pct ?? '—'}%`
  return {
    main: mem,
    sub: net,
  }
}

function promptHint(inputTokens: number | null): string {
  if (inputTokens === null) return '常规上下文'
  if (inputTokens <= 4096) return '短上下文 · 高 QPS'
  if (inputTokens <= 100000) return '长上下文 · 大包转发'
  return '超长上下文 · 内存高压'
}
</script>

<template>
  <section v-if="records.length > 0 && rows.length > 0" class="bench-panel overflow-hidden">
    <!-- Header -->
    <div
      class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-3"
    >
      <div>
        <div class="flex items-center gap-2">
          <Layers class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            2D 能力边界热力矩阵（输入长度 × 并发档位）
          </h2>
        </div>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          左侧色条标示 SLO 状态（绿达标 / 琥珀逼近上限 / 红违约并注明原因）；点击任意单元格穿透 ACG 16 点生命周期
        </p>
      </div>

      <!-- Naive UI Metric Switcher -->
      <NRadioGroup v-model:value="metricMode" size="small" name="heatmap-metric">
        <NRadioButton v-for="opt in metricOptions" :key="opt.key" :value="opt.key">
          {{ opt.label }}
        </NRadioButton>
      </NRadioGroup>
    </div>

    <!-- Route & Algorithm Switcher -->
    <div
      v-if="routeOptions.length > 1"
      class="flex flex-wrap items-center gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-2 text-xs"
    >
      <span class="text-[11px] font-medium text-[var(--ink-muted)]">路由 / 算法：</span>
      <NRadioGroup v-model:value="selectedRouteKey" size="small" name="heatmap-route">
        <NRadioButton v-for="opt in routeOptions" :key="opt.key" :value="opt.key">
          {{ opt.label }} ({{ opt.count }})
        </NRadioButton>
      </NRadioGroup>
    </div>

    <!-- Matrix Table -->
    <div class="overflow-x-auto px-4 py-3.5">
      <table class="w-full border-separate border-spacing-2 text-xs">
        <thead>
          <tr class="text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="min-w-[140px] px-2 py-1 text-left">输入 : 输出</th>
            <th
              v-for="c in concurrencies"
              :key="c"
              class="min-w-[144px] px-2 py-1 text-left font-mono-num"
            >
              并发 C={{ c }}
            </th>
            <th class="min-w-[148px] px-2 py-1 text-center">最大达标并发</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.tokenRatio">
            <td class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3 py-2.5">
              <div class="font-mono-num text-xs font-bold text-[var(--ink-primary)]">
                {{ row.tokenRatio }}
              </div>
              <div class="mt-0.5 text-[10.5px] text-[var(--ink-muted)]">
                {{ promptHint(row.inputTokens) }}
              </div>
            </td>

            <td v-for="c in concurrencies" :key="c" class="p-0">
              <button
                v-if="row.cells[c]"
                type="button"
                class="group flex w-full cursor-pointer flex-col items-start justify-center rounded-[var(--r-md)] border border-[var(--border-hairline)] border-l-[3px] bg-[var(--bg-surface)] px-3 py-2.5 text-left transition-[transform,border-color,background-color] duration-150 hover:-translate-y-0.5 hover:border-[var(--border-strong)] hover:bg-[var(--bg-subtle)]"
                :style="cellBorderStyle(row.cells[c]!)"
                @click="emit('select', row.cells[c]!)"
              >
                <div class="flex w-full items-center justify-between gap-1.5">
                  <span
                    class="font-mono-num text-[13.5px] font-bold"
                    :style="{
                      color: formatCellDisplay(row.cells[c]!).warn
                        ? 'var(--status-fail)'
                        : 'var(--ink-primary)',
                    }"
                  >
                    {{ formatCellDisplay(row.cells[c]!).main }}
                  </span>

                  <NTag
                    v-if="breachTag(row.cells[c]!)"
                    size="tiny"
                    :bordered="false"
                    type="error"
                  >
                    {{ breachTag(row.cells[c]!) }}
                  </NTag>
                  <Activity
                    v-else
                    class="h-3 w-3 shrink-0 text-[var(--accent-cobalt)] opacity-0 transition-opacity group-hover:opacity-100"
                  />
                </div>
                <span class="mt-0.5 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
                  {{ formatCellDisplay(row.cells[c]!).sub }}
                </span>
              </button>
              <div
                v-else
                class="flex h-[58px] items-center justify-center rounded-[var(--r-md)] border border-dashed border-[var(--border-hairline)] text-[11px] text-[var(--ink-muted)]"
              >
                —
              </div>
            </td>

            <td
              class="rounded-[var(--r-md)] border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] px-3 py-2.5 text-center"
            >
              <div
                class="font-mono-num text-xs font-bold"
                :style="{
                  color:
                    row.maxPassConcurrency !== null
                      ? 'var(--status-pass)'
                      : 'var(--status-fail)',
                }"
              >
                {{ row.maxPassConcurrency !== null ? `C=${row.maxPassConcurrency}` : '全档违约' }}
              </div>
              <div class="mt-0.5 font-mono-num text-[10px] text-[var(--ink-muted)]">
                {{ row.sloLabel }}
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
