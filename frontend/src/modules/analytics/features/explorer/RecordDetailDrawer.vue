<script setup lang="ts">
import { X } from 'lucide-vue-next'
import SloBadge from '@/shared/ui/SloBadge.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import {
  formatDateTime,
  formatMemGb,
  formatMsExact,
  formatPercent,
  formatThroughput,
} from '@/shared/utils/format'

const { record } = defineProps<{
  record: PerfRecord | null
}>()

const emit = defineEmits<{
  close: []
}>()
</script>

<template>
  <Teleport to="body">
    <div
      v-if="record"
      class="fixed inset-0 z-50 flex justify-end bg-slate-900/35 backdrop-blur-[1px]"
      @click.self="emit('close')"
    >
      <aside class="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
        <div class="flex items-start justify-between border-b border-[var(--border-hairline)] px-5 py-4">
          <div>
            <div class="flex items-center gap-2">
              <span
                v-if="record.baseline"
                class="rounded bg-[var(--accent-cobalt)] px-1.5 py-0.5 text-[10px] font-semibold text-white"
              >
                BASELINE
              </span>
              <SloBadge :passed="record.slo_passed" :tier="record.slo?.tier" />
              <span class="font-mono-num text-xs font-semibold text-[var(--ink-secondary)]">
                {{ record.version }} · C={{ record.concurrency }}
              </span>
            </div>
            <h3 class="mt-1 font-mono-num text-sm font-bold text-[var(--ink-primary)]">
              {{ record.testcase_id }}
            </h3>
            <p class="mt-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]">
              {{ record.execution_id }} / {{ record.run_id }}
            </p>
          </div>
          <button
            type="button"
            class="rounded-md p-1 text-[var(--ink-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--ink-primary)]"
            @click="emit('close')"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <div class="flex-1 space-y-5 overflow-y-auto px-5 py-4 text-xs">
          <!-- Core Metrics -->
          <div>
            <h4 class="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
              核心性能指标
            </h4>
            <div class="grid grid-cols-2 gap-2.5">
              <div class="rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5">
                <div class="text-[11px] text-[var(--ink-muted)]">P90 TTFT / Mean TTFT</div>
                <div class="mt-1 font-mono-num text-sm font-bold text-[var(--ink-primary)]">
                  {{ formatMsExact(record.p90_ttft) }}
                  <span class="text-xs font-normal text-[var(--ink-muted)]">
                    / {{ formatMsExact(record.mean_ttft) }}
                  </span>
                </div>
              </div>
              <div class="rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5">
                <div class="text-[11px] text-[var(--ink-muted)]">总吞吐 / 单请求吞吐</div>
                <div class="mt-1 font-mono-num text-sm font-bold text-[var(--accent-cobalt)]">
                  {{ formatThroughput(record.throughput) }}
                  <span class="text-xs font-normal text-[var(--ink-muted)]">
                    / {{ record.mean_throughput ?? '—' }}
                  </span>
                </div>
              </div>
              <div class="rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5">
                <div class="text-[11px] text-[var(--ink-muted)]">P90 E2EL / Mean E2EL</div>
                <div class="mt-1 font-mono-num text-sm font-semibold text-[var(--ink-primary)]">
                  {{ formatMsExact(record.p90_e2el) }}
                  <span class="text-xs font-normal text-[var(--ink-muted)]">
                    / {{ formatMsExact(record.mean_e2el) }}
                  </span>
                </div>
              </div>
              <div class="rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5">
                <div class="text-[11px] text-[var(--ink-muted)]">成功率 & 样本数</div>
                <div class="mt-1 font-mono-num text-sm font-semibold text-[var(--ink-primary)]">
                  {{ formatPercent(record.success_rate, 2) }}
                  <span class="text-xs font-normal text-[var(--ink-muted)]">
                    ({{ record.sample_count ?? '—' }} reqs / {{ record.duration_s ?? '—' }}s)
                  </span>
                </div>
              </div>
            </div>
          </div>

          <!-- SLO Thresholds -->
          <div v-if="record.slo">
            <h4 class="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
              SLO 判定明细 ({{ record.slo.tier ?? '-' }})
            </h4>
            <div class="space-y-1.5 rounded-lg border border-[var(--border-hairline)] p-3 font-mono-num">
              <div class="flex justify-between">
                <span class="text-[var(--ink-secondary)]">P90 TTFT ≤ {{ record.slo.p90_ttft_ms }} ms</span>
                <span :style="{ color: record.slo_ttft_passed ? 'var(--status-pass)' : 'var(--status-fail)' }">
                  {{ record.p90_ttft }} ms ({{ record.slo_ttft_passed ? 'PASS' : 'BREACH' }})
                </span>
              </div>
              <div class="flex justify-between">
                <span class="text-[var(--ink-secondary)]">
                  成功率 ≥ {{ formatPercent(record.slo.success_rate_min, 1) }}
                </span>
                <span :style="{ color: record.slo_success_passed ? 'var(--status-pass)' : 'var(--status-fail)' }">
                  {{ formatPercent(record.success_rate, 2) }} ({{ record.slo_success_passed ? 'PASS' : 'BREACH' }})
                </span>
              </div>
            </div>
          </div>

          <!-- Resource & Errors -->
          <div>
            <h4 class="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
              资源占用与错误分布
            </h4>
            <div class="space-y-2 rounded-lg border border-[var(--border-hairline)] p-3">
              <div class="flex justify-between font-mono-num">
                <span class="text-[var(--ink-secondary)]">CPU 平均利用率</span>
                <span class="font-semibold">{{ record.resource_metrics.cpu_avg_pct ?? '—' }}%</span>
              </div>
              <div class="flex justify-between font-mono-num">
                <span class="text-[var(--ink-secondary)]">峰值内存</span>
                <span class="font-semibold">
                  {{ formatMemGb(record.resource_metrics.mem_peak_mb) }}
                  ({{ record.resource_metrics.mem_peak_mb?.toLocaleString() ?? '—' }} MB)
                </span>
              </div>
              <div class="border-t border-[var(--border-hairline)] pt-2">
                <div class="mb-1 text-[11px] text-[var(--ink-muted)]">错误分布 (custom.errors.dist)</div>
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
                    class="rounded px-2 py-0.5 font-mono-num text-[11px] font-semibold"
                    style="background: var(--status-fail-soft); color: var(--status-fail)"
                  >
                    {{ code }}: {{ cnt }}
                  </span>
                </div>
                <div v-if="record.errors.details.length > 0" class="mt-2 space-y-1">
                  <div
                    v-for="(detail, idx) in record.errors.details"
                    :key="idx"
                    class="rounded bg-[var(--status-fail-soft)]/60 p-2 font-mono-num text-[11px] text-[var(--status-fail)]"
                  >
                    {{ JSON.stringify(detail) }}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Environment Configs -->
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <h4 class="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                硬件配置 ({{ record.hw_info_id }})
              </h4>
              <dl class="space-y-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5 font-mono-num text-[11px]">
                <div
                  v-for="(val, key) in record.env_key_hardware_config"
                  :key="key"
                  class="flex justify-between gap-2"
                >
                  <dt class="text-[var(--ink-muted)]">{{ key }}</dt>
                  <dd class="text-right font-medium text-[var(--ink-primary)]">{{ val }}</dd>
                </div>
              </dl>
            </div>

            <div>
              <h4 class="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                软件栈配置
              </h4>
              <dl class="space-y-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5 font-mono-num text-[11px]">
                <div
                  v-for="(val, key) in record.env_key_software_config"
                  :key="key"
                  class="flex justify-between gap-2"
                >
                  <dt class="text-[var(--ink-muted)]">{{ key }}</dt>
                  <dd class="text-right font-medium text-[var(--ink-primary)]">{{ val }}</dd>
                </div>
              </dl>
            </div>
          </div>

          <!-- Timestamps -->
          <div class="flex justify-between border-t border-[var(--border-hairline)] pt-3 font-mono-num text-[11px] text-[var(--ink-muted)]">
            <span>开始: {{ formatDateTime(record.run_started_at) }}</span>
            <span>结束: {{ formatDateTime(record.run_finished_at) }}</span>
          </div>
        </div>
      </aside>
    </div>
  </Teleport>
</template>
