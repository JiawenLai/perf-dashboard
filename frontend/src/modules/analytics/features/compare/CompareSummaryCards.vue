<script setup lang="ts">
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import type { PerfSeries, TargetComparisonSummary } from '@/modules/analytics/types/analytics'
import { SERIES_PALETTE } from '@/shared/utils/format'
import { formatSeriesDisplayName } from '@/modules/analytics/utils/scenario'

const { baseline, targets, summaries } = defineProps<{
  baseline: PerfSeries
  targets: PerfSeries[]
  summaries: TargetComparisonSummary[]
}>()

function targetDisplayLabel(targetKey: string, fallback: string): string {
  const found = targets.find((t) => t.series_key === targetKey)
  return found ? formatSeriesDisplayName(found) : fallback
}

function verdictMeta(verdict: TargetComparisonSummary['verdict']) {
  switch (verdict) {
    case 'improved':
      return { text: '综合优化 IMPROVED', bg: 'var(--status-pass-soft)', color: 'var(--status-pass)' }
    case 'regressed':
      return { text: '性能退化 REGRESSED', bg: 'var(--status-fail-soft)', color: 'var(--status-fail)' }
    case 'mixed':
      return { text: '涨跌互现 MIXED', bg: 'var(--accent-amber-soft)', color: 'var(--accent-amber)' }
    default:
      return { text: '无显著差异 / 无重叠并发', bg: 'var(--bg-subtle)', color: 'var(--ink-muted)' }
  }
}
</script>

<template>
  <section class="grid grid-cols-1 gap-4" :class="summaries.length > 1 ? 'lg:grid-cols-2' : ''">
    <div
      v-for="(item, idx) in summaries"
      :key="item.target_key"
      class="bench-panel overflow-hidden"
    >
      <div
        class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-4 py-3"
        :style="{ borderLeft: `4px solid ${SERIES_PALETTE[(idx + 1) % SERIES_PALETTE.length]}` }"
      >
        <div>
          <div class="text-xs font-bold text-[var(--ink-primary)]">
            {{ targetDisplayLabel(item.target_key, item.target_label) }}
            <span class="mx-1.5 font-normal text-[var(--ink-muted)]">vs</span>
            <span class="text-[var(--accent-cobalt)]">{{ formatSeriesDisplayName(baseline) }}</span>
          </div>
          <div class="mt-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
            对齐共有并发点:
            {{ item.shared_concurrencies.length > 0 ? item.shared_concurrencies.map((c) => `C=${c}`).join(', ') : '无重叠（下方仅展示独立曲线）' }}
          </div>
        </div>
        <span
          class="rounded-[var(--r-sm)] px-2 py-0.5 font-mono-num text-[11px] font-bold"
          :style="{
            backgroundColor: verdictMeta(item.verdict).bg,
            color: verdictMeta(item.verdict).color,
          }"
        >
          {{ verdictMeta(item.verdict).text }}
        </span>
      </div>

      <div class="grid grid-cols-2 gap-3 p-4 sm:grid-cols-5">
        <div>
          <div class="text-[11px] text-[var(--ink-muted)]">P90 TTFT 平均变化</div>
          <div class="mt-1.5">
            <DeltaPill
              :pct="item.avg_p90_ttft_pct_delta"
              :improved="item.avg_p90_ttft_pct_delta !== null ? item.avg_p90_ttft_pct_delta < 0 : null"
            />
          </div>
        </div>

        <div>
          <div class="text-[11px] text-[var(--ink-muted)]">总吞吐平均变化</div>
          <div class="mt-1.5">
            <DeltaPill
              :pct="item.avg_throughput_pct_delta"
              :improved="item.avg_throughput_pct_delta !== null ? item.avg_throughput_pct_delta > 0 : null"
            />
          </div>
        </div>

        <div>
          <div class="text-[11px] text-[var(--ink-muted)]">P90 E2EL 平均变化</div>
          <div class="mt-1.5">
            <DeltaPill
              :pct="item.avg_p90_e2el_pct_delta"
              :improved="item.avg_p90_e2el_pct_delta !== null ? item.avg_p90_e2el_pct_delta < 0 : null"
            />
          </div>
        </div>

        <div>
          <div class="text-[11px] text-[var(--ink-muted)]">成功率平均变化</div>
          <div class="mt-1.5">
            <DeltaPill
              :pct="item.avg_success_rate_delta"
              suffix="pp"
              :improved="item.avg_success_rate_delta !== null && item.avg_success_rate_delta !== 0 ? item.avg_success_rate_delta > 0 : null"
            />
          </div>
        </div>

        <div>
          <div class="text-[11px] text-[var(--ink-muted)]">SLO 达标点迁移</div>
          <div class="mt-1 font-mono-num text-xs font-semibold text-[var(--ink-primary)]">
            {{ item.baseline_slo_pass_count }}/{{ item.shared_concurrencies.length }}
            →
            {{ item.target_slo_pass_count }}/{{ item.shared_concurrencies.length }}
          </div>
          <div
            v-if="item.slo_recovered_count > 0"
            class="font-mono-num text-[10px] font-semibold"
            style="color: var(--status-pass)"
          >
            修复 +{{ item.slo_recovered_count }} 个违约点
          </div>
          <div
            v-else-if="item.slo_regressed_count > 0"
            class="font-mono-num text-[10px] font-semibold"
            style="color: var(--status-fail)"
          >
            新增 {{ item.slo_regressed_count }} 个违约点
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
