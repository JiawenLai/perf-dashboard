<script setup lang="ts">
import { computed } from 'vue'
import { NTag } from 'naive-ui'
import { Clock, Cpu, ShieldCheck } from 'lucide-vue-next'
import BuildInfoPopover from '@/modules/analytics/components/BuildInfoPopover.vue'
import type { RunSloPolicy, RunSummary } from '@/modules/analytics/types/analytics'
import { formatDateTime, formatDuration } from '@/shared/utils/format'
import { formatDeployModeCn, formatTestModeCn } from '@/modules/analytics/utils/scenario'

const {
  run = null,
  runId = '',
  loading = false,
} = defineProps<{
  run?: RunSummary | null
  runId?: string
  loading?: boolean
}>()

const displayVersion = computed(() => run?.build_info.version ?? run?.primary_version ?? '—')
const deployModeLabel = computed(() => (run ? formatDeployModeCn(run.deploy_mode) : ''))

const baselineBadgeText = computed(() => {
  if (!run) return ''
  if (run.baseline) {
    const topo = run.deploy_mode === 'cluster' ? '3N集群' : '单节点'
    return `${displayVersion.value} ${topo}基线`
  }
  return '候选轮次'
})

function formatSloPolicySummary(slo: RunSloPolicy | null | undefined): string {
  if (!slo) return '未配置 SLO'
  const parts: string[] = []
  if (slo.default?.p90_acg_overhead_ms !== null && slo.default?.p90_acg_overhead_ms !== undefined) {
    parts.push(`过ACG P90 ≤ ${Math.round(slo.default.p90_acg_overhead_ms)}ms`)
  }
  const overrides = Object.entries(slo.by_input ?? {})
    .filter(([, c]) => c?.p90_acg_overhead_ms !== null && c?.p90_acg_overhead_ms !== undefined)
    .map(([k, c]) => `${k.replace(':1K', '')}≤${Math.round(c.p90_acg_overhead_ms!)}ms`)
  if (overrides.length > 0) {
    parts.push(`(${overrides.join(' / ')})`)
  }
  if (slo.default?.success_rate_min !== null && slo.default?.success_rate_min !== undefined) {
    parts.push(`成功率 ≥ ${Number((slo.default.success_rate_min * 100).toFixed(1))}%`)
  }
  return parts.join(' · ') || '未配置 SLO'
}

const sloPolicyText = computed(() => formatSloPolicySummary(run?.slo))

function sloTierTagType(tier: string | null | undefined): 'error' | 'info' | 'default' {
  if (tier === 'L1') return 'error'
  if (tier === 'L2') return 'info'
  return 'default'
}
</script>

<template>
  <section
    class="bench-panel px-5 py-3.5 transition-opacity"
    :class="{ 'opacity-70': loading }"
  >
    <div class="flex flex-wrap items-center justify-between gap-x-6 gap-y-2.5">
      <!-- Left: Interactive Version (hover for full product info + 1-click copy) + Deploy Mode + Baseline -->
      <div class="flex flex-wrap items-center gap-2.5">
        <BuildInfoPopover
          v-if="run"
          :build-info="run.build_info"
          :fallback-version="run.primary_version"
        />

        <span v-else class="font-mono-num text-sm font-bold text-[var(--ink-primary)]">
          {{ runId }}
        </span>

        <NTag
          v-if="deployModeLabel"
          size="small"
          :bordered="false"
          :type="run?.deploy_mode === 'cluster' ? 'info' : 'default'"
        >
          {{ deployModeLabel }}
        </NTag>

        <NTag
          v-if="baselineBadgeText"
          size="small"
          :bordered="false"
          :type="run?.baseline ? 'warning' : 'default'"
        >
          {{ baselineBadgeText }}
        </NTag>

        <NTag v-if="run" size="small" :bordered="true">
          <template #icon>
            <Cpu class="h-3 w-3 text-[var(--ink-muted)]" />
          </template>
          {{ formatTestModeCn(run.test_mode) }}
        </NTag>
      </div>

      <!-- Right: Test Time & SLO Standard (Clean, calm, zero alarmism) -->
      <div
        v-if="run"
        class="flex flex-wrap items-center gap-x-5 gap-y-1.5 font-mono-num text-xs text-[var(--ink-secondary)]"
      >
        <div class="inline-flex items-center gap-1.5">
          <Clock class="h-3.5 w-3.5 text-[var(--ink-muted)]" />
          <span class="text-[var(--ink-muted)]">测试时间</span>
          <span class="font-medium text-[var(--ink-primary)]">
            {{ formatDateTime(run.run_started_at) }}
          </span>
          <span v-if="run.duration_s" class="text-[11px] text-[var(--ink-muted)]">
            ({{ formatDuration(run.duration_s) }})
          </span>
        </div>

        <div class="inline-flex items-center gap-1.5">
          <ShieldCheck class="h-3.5 w-3.5 text-[var(--ink-muted)]" />
          <span class="text-[var(--ink-muted)]">SLO</span>
          <NTag
            v-if="run.slo?.tier"
            size="tiny"
            :bordered="false"
            :type="sloTierTagType(run.slo.tier)"
            class="font-mono-num font-bold"
          >
            {{ run.slo.tier }}
          </NTag>
          <span class="text-[11.5px] text-[var(--ink-primary)]">{{ sloPolicyText }}</span>
        </div>
      </div>
    </div>
  </section>
</template>
