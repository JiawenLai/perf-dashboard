<script setup lang="ts">
import { shallowRef } from 'vue'
import { Check, Copy } from 'lucide-vue-next'
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import SloBadge from '@/shared/ui/SloBadge.vue'
import type { CompareResponse, PerfRecord } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import {
  formatDeltaPct,
  formatMsExact,
  formatPercent,
  formatThroughput,
  SERIES_PALETTE,
} from '@/shared/utils/format'
import { formatSeriesDisplayName } from '@/modules/analytics/utils/scenario'

const { data } = defineProps<{
  data: CompareResponse
}>()

const emit = defineEmits<{
  selectRecord: [record: PerfRecord]
}>()

const copied = shallowRef(false)

async function copyCompareMarkdown() {
  const baseName = formatSeriesDisplayName(data.baseline)
  const lines = [
    `### 轮次对比汇报（基准 A：${baseName}）`,
    '',
    '| 并发 | 对比目标 | P90 TTFT (A → 目标 / Δ%) | 总吞吐 (A → 目标 / Δ%) | 过ACG I1-O0 (A → 目标) | SLO 迁移 |',
    '| :--- | :--- | :--- | :--- | :--- | :--- |',
  ]
  for (const row of data.diff_rows) {
    for (const target of data.targets) {
      const diff = row.diffs[target.series_key]
      const tp = row.target_points[target.series_key]
      const ttftDelta = diff ? ` (${formatDeltaPct(diff.p90_ttft.pct_delta)})` : ''
      const thrDelta = diff ? ` (${formatDeltaPct(diff.throughput.pct_delta)})` : ''
      const slo = diff ? diff.slo_transition : tp?.slo_passed ? 'PASS' : '—'
      const acgA = formatUs(row.baseline_point?.acg_lifecycle_us?.req_to_mock?.p90)
      const acgB = formatUs(tp?.acg_lifecycle_us?.req_to_mock?.p90)
      lines.push(
        `| C=${row.concurrency} | ${formatSeriesDisplayName(target)} | ${formatMsExact(row.baseline_point?.p90_ttft)} → ${formatMsExact(tp?.p90_ttft)}${ttftDelta} | ${formatThroughput(row.baseline_point?.throughput)} → ${formatThroughput(tp?.throughput)}${thrDelta} | ${acgA} → ${acgB} | ${slo} |`,
      )
    }
  }
  try {
    await navigator.clipboard.writeText(lines.join('\n'))
    copied.value = true
    window.setTimeout(() => {
      copied.value = false
    }, 2000)
  } catch {
    // clipboard unavailable
  }
}
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-5 py-3">
      <div>
        <h3 class="font-display text-sm font-bold text-[var(--ink-primary)]">
          逐并发度差异对比表
        </h3>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          绿色表示相对基准 A 优化，红色表示退化；点击任意行可下钻查看目标点 ACG 生命周期详情
        </p>
      </div>
      <button
        type="button"
        class="btn-secondary px-2.5 py-1 text-xs"
        title="复制 Markdown 对比表格到剪贴板"
        @click="copyCompareMarkdown"
      >
        <Check v-if="copied" class="h-3.5 w-3.5 text-[var(--status-pass)]" />
        <Copy v-else class="h-3.5 w-3.5" />
        {{ copied ? '已复制' : '复制对比汇报' }}
      </button>
    </div>

    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-left text-xs">
        <thead>
          <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="px-3.5 py-2.5">并发</th>
            <th class="px-3 py-2.5">对比目标</th>
            <th class="px-3 py-2.5 text-right">P90 TTFT (A → 目标 / Δ%)</th>
            <th class="px-3 py-2.5 text-right">总吞吐 (A → 目标 / Δ%)</th>
            <th class="px-3 py-2.5 text-right">过ACG I1-O0 (A → 目标)</th>
            <th class="px-3 py-2.5 text-right">长尾比 P99/P50</th>
            <th class="px-3 py-2.5 text-right">成功率</th>
            <th class="px-3.5 py-2.5 text-center">SLO 迁移</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[var(--border-hairline)]">
          <template v-for="row in data.diff_rows" :key="row.concurrency">
            <tr
              v-for="(target, tIdx) in data.targets"
              :key="`${row.concurrency}-${target.series_key}`"
              class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
              @click="
                (row.target_points[target.series_key] || row.baseline_point) &&
                  emit('selectRecord', (row.target_points[target.series_key] || row.baseline_point)!)
              "
            >
              <td class="whitespace-nowrap px-3.5 py-2.5 font-mono-num font-bold text-[var(--ink-primary)]">
                <span v-if="tIdx === 0">C={{ row.concurrency }}</span>
                <span
                  v-if="tIdx === 0 && !row.shared_with_baseline"
                  class="ml-1.5 rounded-[var(--r-sm)] bg-[var(--bg-muted)] px-1.5 py-0.5 text-[10px] font-normal text-[var(--ink-muted)]"
                >
                  单侧点
                </span>
              </td>

              <td class="whitespace-nowrap px-3 py-2.5">
                <span
                  class="mr-1.5 inline-block h-2 w-2 rounded-full"
                  :style="{ backgroundColor: SERIES_PALETTE[(tIdx + 1) % SERIES_PALETTE.length] }"
                />
                <span class="font-medium text-[var(--ink-primary)]">{{ formatSeriesDisplayName(target) }}</span>
              </td>

              <!-- P90 TTFT -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">
                  {{ formatMsExact(row.baseline_point?.p90_ttft) }}
                </span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatMsExact(row.target_points[target.series_key]?.p90_ttft) }}
                </span>
                <DeltaPill
                  v-if="row.diffs[target.series_key]"
                  class="ml-1.5"
                  :pct="row.diffs[target.series_key].p90_ttft.pct_delta"
                  :improved="row.diffs[target.series_key].p90_ttft.improved"
                />
              </td>

              <!-- Throughput -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">
                  {{ formatThroughput(row.baseline_point?.throughput) }}
                </span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--accent-cobalt)]">
                  {{ formatThroughput(row.target_points[target.series_key]?.throughput) }}
                </span>
                <DeltaPill
                  v-if="row.diffs[target.series_key]"
                  class="ml-1.5"
                  :pct="row.diffs[target.series_key].throughput.pct_delta"
                  :improved="row.diffs[target.series_key].throughput.improved"
                />
              </td>

              <!-- ACG I1-O0 P90 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[11px]">
                <span class="text-[var(--ink-muted)]">
                  {{ formatUs(row.baseline_point?.acg_lifecycle_us?.req_to_mock?.p90) }}
                </span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--accent-cobalt)]">
                  {{ formatUs(row.target_points[target.series_key]?.acg_lifecycle_us?.req_to_mock?.p90) }}
                </span>
              </td>

              <!-- Tail Ratio P99/P50 -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num text-[11px]">
                <span class="text-[var(--ink-muted)]">
                  {{
                    row.baseline_point?.p99_p50_ratio !== null && row.baseline_point?.p99_p50_ratio !== undefined
                      ? `${row.baseline_point.p99_p50_ratio.toFixed(2)}x`
                      : '—'
                  }}
                </span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{
                    row.target_points[target.series_key]?.p99_p50_ratio !== null &&
                    row.target_points[target.series_key]?.p99_p50_ratio !== undefined
                      ? `${row.target_points[target.series_key]!.p99_p50_ratio!.toFixed(2)}x`
                      : '—'
                  }}
                </span>
              </td>

              <!-- Success Rate -->
              <td class="whitespace-nowrap px-3 py-2.5 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">
                  {{ formatPercent(row.baseline_point?.success_rate, 2) }}
                </span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatPercent(row.target_points[target.series_key]?.success_rate, 2) }}
                </span>
              </td>

              <!-- SLO Transition -->
              <td class="whitespace-nowrap px-3.5 py-2.5 text-center">
                <template v-if="row.diffs[target.series_key]">
                  <span
                    v-if="row.diffs[target.series_key].slo_transition === 'FAIL->PASS'"
                    class="rounded-[var(--r-sm)] px-2 py-0.5 font-mono-num text-[11px] font-bold"
                    style="background: var(--status-pass-soft); color: var(--status-pass)"
                  >
                    FAIL → PASS
                  </span>
                  <span
                    v-else-if="row.diffs[target.series_key].slo_transition === 'PASS->FAIL'"
                    class="rounded-[var(--r-sm)] px-2 py-0.5 font-mono-num text-[11px] font-bold"
                    style="background: var(--status-fail-soft); color: var(--status-fail)"
                  >
                    PASS → FAIL
                  </span>
                  <SloBadge v-else :passed="row.diffs[target.series_key].target_slo_passed" />
                </template>
                <SloBadge
                  v-else
                  :passed="
                    row.target_points[target.series_key]?.slo_passed ??
                    row.baseline_point?.slo_passed ??
                    null
                  "
                />
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </section>
</template>
