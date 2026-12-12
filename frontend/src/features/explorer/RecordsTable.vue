<script setup lang="ts">
import { ArrowDown, ArrowUp, GitCompareArrows } from 'lucide-vue-next'
import SloBadge from '@/components/SloBadge.vue'
import type { PerfRecord } from '@/types/perf'
import { formatMemGb, formatMsExact, formatPercent, formatThroughput } from '@/utils/format'

const { records, sortBy, sortOrder } = defineProps<{
  records: PerfRecord[]
  sortBy: string
  sortOrder: 'asc' | 'desc'
}>()

const emit = defineEmits<{
  sort: [column: string]
  select: [record: PerfRecord]
  compareSeries: [seriesKey: string]
}>()

const sortableCols = [
  { key: 'version', label: '版本 / 拓扑', align: 'left' },
  { key: 'concurrency', label: '并发', align: 'right' },
  { key: 'p90_ttft', label: 'P90 TTFT', align: 'right' },
  { key: 'mean_ttft', label: 'Mean TTFT', align: 'right' },
  { key: 'throughput', label: '总吞吐', align: 'right' },
  { key: 'p90_e2el', label: 'P90 E2EL', align: 'right' },
  { key: 'success_rate', label: '成功率', align: 'right' },
] as const
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <div class="flex items-center justify-between border-b border-[var(--border-hairline)] px-4 py-3">
      <div>
        <h2 class="font-display text-sm font-semibold text-[var(--ink-primary)]">
          压测明细记录 ({{ records.length }})
        </h2>
        <p class="text-xs text-[var(--ink-muted)]">
          点击任意行可展开完整硬件/软件环境、资源占用与错误详情
        </p>
      </div>
    </div>

    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-left text-xs">
        <thead>
          <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="px-3 py-2.5">用例 / 接入</th>
            <th
              v-for="col in sortableCols"
              :key="col.key"
              class="cursor-pointer select-none whitespace-nowrap px-3 py-2.5 hover:text-[var(--ink-primary)]"
              :class="col.align === 'right' ? 'text-right' : 'text-left'"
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
            <th class="px-3 py-2.5 text-right">CPU / 内存</th>
            <th class="px-3 py-2.5 text-right">错误</th>
            <th class="px-3 py-2.5 text-right">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[var(--border-hairline)]">
          <tr
            v-if="records.length === 0"
          >
            <td colspan="12" class="px-4 py-10 text-center text-xs text-[var(--ink-muted)]">
              暂无符合筛选条件的压测记录
            </td>
          </tr>
          <tr
            v-for="row in records"
            :key="row.id"
            class="cursor-pointer transition-colors hover:bg-[var(--accent-cobalt-soft)]/35"
            @click="emit('select', row)"
          >
            <td class="px-3 py-2.5">
              <div class="flex items-center gap-1.5">
                <span
                  v-if="row.baseline"
                  class="rounded bg-[var(--accent-cobalt)] px-1.5 py-0.5 text-[10px] font-semibold text-white"
                >
                  基线
                </span>
                <span class="font-mono-num font-medium text-[var(--ink-primary)]">
                  {{ row.testcase_id }}
                </span>
              </div>
              <div class="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                {{ row.access_path }}/{{ row.router_type }} · {{ row.token_ratio }} · {{ row.model ?? '-' }}
              </div>
            </td>

            <td class="whitespace-nowrap px-3 py-2.5">
              <div class="font-mono-num font-semibold text-[var(--ink-primary)]">
                {{ row.version ?? '-' }}
              </div>
              <div class="text-[11px] text-[var(--ink-muted)]">
                {{ row.node_count === 1 ? '单机' : `${row.node_count}节点集群` }} · {{ row.date_version ?? '-' }}
              </div>
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num font-semibold text-[var(--ink-primary)]">
              {{ row.concurrency }}
            </td>

            <td
              class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num font-semibold"
              :style="{
                color:
                  row.slo_ttft_passed === false
                    ? 'var(--status-fail)'
                    : 'var(--ink-primary)',
              }"
            >
              {{ formatMsExact(row.p90_ttft) }}
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[var(--ink-secondary)]">
              {{ formatMsExact(row.mean_ttft) }}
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
              {{ row.resource_metrics.cpu_avg_pct !== null ? `${row.resource_metrics.cpu_avg_pct.toFixed(1)}%` : '—' }}
              / {{ formatMemGb(row.resource_metrics.mem_peak_mb) }}
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
              <span
                v-if="row.error_count > 0"
                class="rounded px-1.5 py-0.5 text-[11px] font-semibold"
                style="background: var(--status-fail-soft); color: var(--status-fail)"
              >
                {{ row.error_count }}
              </span>
              <span v-else class="text-[var(--ink-muted)]">0</span>
            </td>

            <td class="whitespace-nowrap px-3 py-2.5 text-right">
              <button
                type="button"
                class="inline-flex items-center gap-1 rounded border border-[var(--border-hairline)] bg-white px-2 py-1 text-[11px] font-medium text-[var(--accent-cobalt)] hover:border-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt-soft)]"
                title="将该序列设为对比基准"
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
