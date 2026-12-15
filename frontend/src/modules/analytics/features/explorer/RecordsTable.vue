<script setup lang="ts">
import { ArrowDown, ArrowUp, GitCompareArrows } from 'lucide-vue-next'
import SloBadge from '@/shared/ui/SloBadge.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { formatMemGb, formatMsExact, formatPercent, formatThroughput } from '@/shared/utils/format'
import { formatTopologyCn, getScenarioMeta } from '@/modules/analytics/utils/scenario'

const {
  records,
  sortBy,
  sortOrder,
  title = '压测明细表',
  showRunColumn = false,
  embedded = false,
} = defineProps<{
  records: PerfRecord[]
  sortBy: string
  sortOrder: 'asc' | 'desc'
  title?: string
  showRunColumn?: boolean
  embedded?: boolean
}>()

const emit = defineEmits<{
  sort: [column: string]
  select: [record: PerfRecord]
  compareSeries: [seriesKey: string]
}>()

const sortableCols = [
  { key: 'concurrency', label: '并发度' },
  { key: 'p90_ttft', label: '首字延迟 (P90)' },
  { key: 'throughput', label: '总吞吐' },
  { key: 'p90_e2el', label: '端到端 (P90)' },
  { key: 'success_rate', label: '成功率' },
] as const
</script>

<template>
  <section :class="embedded ? '' : 'bench-panel overflow-hidden'">
    <div
      v-if="!embedded"
      class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-4 py-3"
    >
      <div>
        <h2 class="font-display text-sm font-semibold text-[var(--ink-primary)]">
          {{ title }} ({{ records.length }})
        </h2>
        <p class="text-xs text-[var(--ink-muted)]">
          点击任意行查看完整软硬件环境、资源占用与错误详情
        </p>
      </div>
    </div>

    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-left text-xs">
        <thead>
          <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="px-4 py-2.5">测试场景 / 输入输出</th>
            <th v-if="showRunColumn" class="px-3 py-2.5">轮次 / 版本</th>
            <th
              v-for="col in sortableCols"
              :key="col.key"
              class="cursor-pointer select-none whitespace-nowrap px-3 py-2.5 text-right hover:text-[var(--ink-primary)]"
              @click="emit('sort', col.key)"
            >
              <span class="inline-flex items-center gap-1">
                {{ col.label }}
                <ArrowUp
                  v-if="sortBy === col.key && sortOrder === 'asc'"
                  class="h-3 w-3 text-[var(--accent-cobalt)]"
                />
                <ArrowDown
                  v-else-if="sortBy === col.key && sortOrder === 'desc'"
                  class="h-3 w-3 text-[var(--accent-cobalt)]"
                />
              </span>
            </th>
            <th class="px-3 py-2.5 text-center">SLO</th>
            <th class="px-3 py-2.5 text-right">CPU / 内存 / 错误</th>
            <th class="px-4 py-2.5 text-right">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[var(--border-hairline)]">
          <tr v-if="records.length === 0">
            <td
              :colspan="showRunColumn ? 10 : 9"
              class="px-4 py-10 text-center text-xs text-[var(--ink-muted)]"
            >
              当前条件下无匹配的压测记录
            </td>
          </tr>
          <tr
            v-for="row in records"
            :key="row.id"
            class="cursor-pointer transition-colors hover:bg-[var(--accent-cobalt-soft)]/35"
            @click="emit('select', row)"
          >
            <td class="px-4 py-2.5">
              <div class="flex flex-wrap items-center gap-1.5">
                <span
                  class="rounded px-1.5 py-0.5 text-[10px] font-semibold"
                  :style="{
                    backgroundColor: getScenarioMeta(row.access_path, row.router_type).bg,
                    color: getScenarioMeta(row.access_path, row.router_type).color,
                  }"
                >
                  {{ getScenarioMeta(row.access_path, row.router_type).label }}
                </span>
                <span class="font-mono-num font-semibold text-[var(--ink-primary)]">
                  {{ row.token_ratio ?? '-' }}
                </span>
                <span
                  v-if="row.baseline"
                  class="rounded bg-[var(--accent-amber-soft)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--accent-amber)]"
                >
                  基线
                </span>
              </div>
              <div class="mt-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
                {{ row.testcase_id }} · {{ formatTopologyCn(row.node_count) }} · {{ row.model ?? '-' }}
              </div>
            </td>

            <td v-if="showRunColumn" class="whitespace-nowrap px-3 py-2.5">
              <div class="font-mono-num text-[11px] font-semibold text-[var(--ink-primary)]">
                {{ row.run_id ?? row.execution_id }}
              </div>
              <div class="font-mono-num text-[11px] text-[var(--ink-muted)]">
                {{ row.version ?? '-' }} · {{ row.date_version ?? '-' }}
              </div>
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num font-bold text-[var(--ink-primary)]">
              C={{ row.concurrency }}
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
              <div
                class="font-semibold"
                :style="{
                  color:
                    row.slo_ttft_passed === false
                      ? 'var(--status-fail)'
                      : 'var(--ink-primary)',
                }"
              >
                {{ formatMsExact(row.p90_ttft) }}
              </div>
              <div class="text-[10px] text-[var(--ink-muted)]">
                均值 {{ formatMsExact(row.mean_ttft) }}
              </div>
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num font-semibold text-[var(--accent-cobalt)]">
              {{ formatThroughput(row.throughput) }}
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[var(--ink-secondary)]">
              {{ formatMsExact(row.p90_e2el) }}
            </td>

            <td
              class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num font-medium"
              :style="{
                color:
                  row.slo_success_passed === false
                    ? 'var(--status-fail)'
                    : 'var(--status-pass)',
              }"
            >
              {{ formatPercent(row.success_rate, 2) }}
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-center">
              <SloBadge :passed="row.slo_passed" :tier="row.slo?.tier" />
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[11px] text-[var(--ink-secondary)]">
              <div>
                {{ row.resource_metrics.cpu_avg_pct !== null ? `${row.resource_metrics.cpu_avg_pct.toFixed(1)}%` : '—' }}
                / {{ formatMemGb(row.resource_metrics.mem_peak_mb) }}
              </div>
              <div
                class="text-[10px]"
                :style="{
                  color: row.error_count > 0 ? 'var(--status-fail)' : 'var(--ink-muted)',
                }"
              >
                {{ row.error_count > 0 ? `${row.error_count} 错误` : '0 错误' }}
              </div>
            </td>

            <td class="whitespace-nowrap px-4 py-2.5 text-right">
              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-md border border-[var(--border-hairline)] bg-white px-2 py-1 text-[11px] font-medium text-[var(--accent-cobalt)] hover:border-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt-soft)]"
                title="以该场景序列为基准发起对比"
                @click.stop="emit('compareSeries', row.series_key)"
              >
                <GitCompareArrows class="h-3 w-3" />
                对比
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
