<script setup lang="ts">
import { computed } from 'vue'
import type { PerfRecord, RecordsSummary } from '@/modules/analytics/types/analytics'
import { formatMs, formatPercent, formatThroughput } from '@/shared/utils/format'
import { computeGatewayOverheads } from '@/modules/analytics/utils/scenario'

const {
  title,
  subtitle,
  badgeText = '',
  badgeTone = 'neutral',
  summary,
  records,
  loading = false,
} = defineProps<{
  title: string
  subtitle: string
  badgeText?: string
  badgeTone?: 'baseline' | 'adhoc' | 'neutral'
  summary: RecordsSummary | null
  records: PerfRecord[]
  loading?: boolean
}>()

const overheads = computed(() => computeGatewayOverheads(records))
const primaryOverhead = computed(() => overheads.value[0] ?? null)

const sloHeadlineColor = computed(() => {
  if (!summary || summary.total_records === 0) return 'var(--ink-muted)'
  return summary.slo_fail_count === 0 ? 'var(--status-pass)' : 'var(--status-fail)'
})

const sloSummaryText = computed(() => {
  if (!summary || summary.total_records === 0) return '暂无数据'
  const total = summary.slo_pass_count + summary.slo_fail_count
  if (total === 0) return `${summary.total_records} 条记录`
  return `${summary.slo_pass_count} / ${total}`
})

function formatSignedMs(val: number | null): string {
  if (val === null) return '—'
  const sign = val > 0 ? '+' : ''
  return `${sign}${val.toFixed(0)} ms`
}
</script>

<template>
  <section
    class="verdict-banner px-5 py-4 transition-opacity"
    :class="{ 'opacity-65': loading }"
  >
    <div class="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
      <!-- Left: Report Headline & Metadata -->
      <div class="min-w-0 space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="font-display text-lg font-bold tracking-tight text-[var(--ink-primary)]">
            {{ title }}
          </h1>
          <span
            v-if="badgeText"
            class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
            :class="
              badgeTone === 'baseline'
                ? 'bg-[var(--accent-amber-soft)] text-[var(--accent-amber)]'
                : badgeTone === 'adhoc'
                  ? 'bg-[var(--accent-cobalt-soft)] text-[var(--accent-cobalt)]'
                  : 'bg-[var(--bg-subtle)] text-[var(--ink-secondary)]'
            "
          >
            {{ badgeText }}
          </span>
          <span
            v-if="summary && summary.total_records > 0 && summary.slo_fail_count === 0"
            class="rounded-full bg-[var(--status-pass-soft)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--status-pass)]"
          >
            全部 SLO 达标
          </span>
          <span
            v-else-if="summary && summary.slo_fail_count > 0"
            class="rounded-full bg-[var(--status-fail-soft)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--status-fail)]"
          >
            {{ summary.slo_fail_count }} 项 SLO 超标
          </span>
        </div>
        <p class="text-xs text-[var(--ink-secondary)]">
          {{ subtitle }}
        </p>
      </div>

      <!-- Right: Crisp Rounded Stat Tiles -->
      <div class="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:shrink-0">
        <div class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5">
          <div class="text-[11px] text-[var(--ink-muted)]">SLO 达标</div>
          <div
            class="mt-0.5 font-mono-num text-lg font-bold"
            :style="{ color: sloHeadlineColor }"
          >
            {{ sloSummaryText }}
          </div>
          <div class="font-mono-num text-[10px] text-[var(--ink-muted)]">
            {{ formatPercent(summary?.slo_pass_rate, 0) }} 通过率
          </div>
        </div>

        <div class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5">
          <div class="text-[11px] text-[var(--ink-muted)]">最优 P90 TTFT</div>
          <div class="mt-0.5 font-mono-num text-lg font-bold text-[var(--ink-primary)]">
            {{ formatMs(summary?.best_p90_ttft) }}
          </div>
          <div class="font-mono-num text-[10px] text-[var(--ink-muted)]">
            均值 {{ formatMs(summary?.avg_p90_ttft) }}
          </div>
        </div>

        <div class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5">
          <div class="text-[11px] text-[var(--ink-muted)]">峰值总吞吐</div>
          <div class="mt-0.5 font-mono-num text-lg font-bold text-[var(--accent-cobalt)]">
            {{ formatThroughput(summary?.max_throughput) }}
          </div>
          <div class="font-mono-num text-[10px] text-[var(--ink-muted)]">
            {{ summary?.total_records ?? 0 }} 条数据
          </div>
        </div>

        <div
          v-if="primaryOverhead"
          class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5"
        >
          <div class="text-[11px] text-[var(--ink-muted)]">
            {{ primaryOverhead.routeLabel }}开销
          </div>
          <div
            class="mt-0.5 font-mono-num text-lg font-bold"
            style="color: var(--accent-amber)"
          >
            {{ formatSignedMs(primaryOverhead.avgTtftOverheadMs) }}
          </div>
          <div class="font-mono-num text-[10px] text-[var(--ink-muted)]">
            相对直连
            {{
              primaryOverhead.avgTtftOverheadPct !== null
                ? `${primaryOverhead.avgTtftOverheadPct > 0 ? '+' : ''}${primaryOverhead.avgTtftOverheadPct}%`
                : '—'
            }}
          </div>
        </div>

        <div
          v-else
          class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5"
        >
          <div class="text-[11px] text-[var(--ink-muted)]">成功率 / 错误</div>
          <div class="mt-0.5 font-mono-num text-lg font-bold text-[var(--ink-primary)]">
            {{ formatPercent(summary?.avg_success_rate, 2) }}
          </div>
          <div
            class="font-mono-num text-[10px]"
            :style="{
              color: (summary?.total_errors ?? 0) > 0 ? 'var(--status-fail)' : 'var(--status-pass)',
            }"
          >
            {{ summary?.total_errors ?? 0 }} 次异常
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
