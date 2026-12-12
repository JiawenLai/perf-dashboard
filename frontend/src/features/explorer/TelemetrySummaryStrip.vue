<script setup lang="ts">
import type { RecordsSummary } from '@/types/perf'
import { formatMs, formatPercent, formatThroughput } from '@/utils/format'

const { summary, loading = false } = defineProps<{
  summary: RecordsSummary | null
  loading?: boolean
}>()
</script>

<template>
  <section class="grid grid-cols-2 gap-3 lg:grid-cols-5" :class="{ 'opacity-65': loading }">
    <div class="bench-panel px-4 py-3">
      <div class="text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
        命中记录 / 序列
      </div>
      <div class="mt-1 flex items-baseline gap-2">
        <span class="font-mono-num text-2xl font-bold text-[var(--ink-primary)]">
          {{ summary?.total_records ?? 0 }}
        </span>
        <span class="font-mono-num text-xs text-[var(--ink-muted)]">
          / {{ summary?.series_count ?? 0 }} 组序列
        </span>
      </div>
      <div class="mt-1 text-[11px] text-[var(--ink-secondary)]">
        含基线记录 <span class="font-mono-num font-semibold">{{ summary?.baseline_records ?? 0 }}</span> 条
      </div>
    </div>

    <div class="bench-panel px-4 py-3">
      <div class="text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
        SLO 达标率
      </div>
      <div class="mt-1 flex items-baseline gap-2">
        <span
          class="font-mono-num text-2xl font-bold"
          :style="{
            color:
              (summary?.slo_fail_count ?? 0) === 0
                ? 'var(--status-pass)'
                : 'var(--accent-amber)',
          }"
        >
          {{ formatPercent(summary?.slo_pass_rate, 1) }}
        </span>
      </div>
      <div class="mt-1 font-mono-num text-[11px] text-[var(--ink-secondary)]">
        <span style="color: var(--status-pass)">{{ summary?.slo_pass_count ?? 0 }} PASS</span>
        ·
        <span :style="{ color: (summary?.slo_fail_count ?? 0) > 0 ? 'var(--status-fail)' : 'var(--ink-muted)' }">
          {{ summary?.slo_fail_count ?? 0 }} FAIL
        </span>
      </div>
    </div>

    <div class="bench-panel px-4 py-3">
      <div class="text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
        最优 P90 TTFT
      </div>
      <div class="mt-1 font-mono-num text-2xl font-bold text-[var(--accent-cobalt)]">
        {{ formatMs(summary?.best_p90_ttft) }}
      </div>
      <div class="mt-1 font-mono-num text-[11px] text-[var(--ink-secondary)]">
        均值 {{ formatMs(summary?.avg_p90_ttft) }}
      </div>
    </div>

    <div class="bench-panel px-4 py-3">
      <div class="text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
        峰值总吞吐
      </div>
      <div class="mt-1 font-mono-num text-2xl font-bold text-[var(--ink-primary)]">
        {{ formatThroughput(summary?.max_throughput) }}
      </div>
      <div class="mt-1 text-[11px] text-[var(--ink-secondary)]">
        端到端聚合 Token/s
      </div>
    </div>

    <div class="bench-panel px-4 py-3">
      <div class="text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
        平均成功率 / 错误数
      </div>
      <div class="mt-1 flex items-baseline gap-2">
        <span class="font-mono-num text-2xl font-bold text-[var(--ink-primary)]">
          {{ formatPercent(summary?.avg_success_rate, 2) }}
        </span>
      </div>
      <div class="mt-1 font-mono-num text-[11px]">
        <span
          :style="{
            color: (summary?.total_errors ?? 0) > 0 ? 'var(--status-fail)' : 'var(--status-pass)',
          }"
        >
          累计异常 {{ summary?.total_errors ?? 0 }} 次
        </span>
      </div>
    </div>
  </section>
</template>
