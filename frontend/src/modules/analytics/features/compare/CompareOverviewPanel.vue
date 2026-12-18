<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import {
  NButton,
  NRadioButton,
  NRadioGroup,
  NSelect,
  NTag,
  type SelectOption,
  useMessage,
} from 'naive-ui'
import { ArrowRight, Copy, RotateCcw } from 'lucide-vue-next'
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import type { RunSummary } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import {
  formatDeltaPct,
  formatMs,
  formatMsExact,
  formatPercent,
} from '@/shared/utils/format'
import {
  compareTokenRatios,
  getScenarioMetaByType,
  type ScenarioType,
} from '@/modules/analytics/utils/scenario'
import {
  LATENCY_THRESHOLD_PCT,
  SUCCESS_THRESHOLD_PP,
  type MetricDirection,
  type MetricSummaryStat,
  type ScenarioCompareRow,
} from './useRunCompare'

const {
  rows,
  metricSummaries,
  runA,
  runB,
  sloPolicyMismatch,
} = defineProps<{
  rows: ScenarioCompareRow[]
  metricSummaries: MetricSummaryStat[]
  runA: RunSummary | null
  runB: RunSummary | null
  sloPolicyMismatch: boolean
}>()

const emit = defineEmits<{
  inspectScenario: [scenarioKey: string]
}>()

const message = useMessage()

const onlyRegressed = shallowRef(false)
const ratioFilter = shallowRef<string>('all')
const routeModeFilter = shallowRef<ScenarioType | null>(null)
const algoFilter = shallowRef<string | null>(null)

const SCENARIO_ORDER: Record<ScenarioType, number> = {
  aggregate: 0,
  semantic: 1,
  direct: 2,
  other: 3,
}

const regressedScenarioCount = computed(
  () => rows.filter((r) => r.regressedCount > 0).length,
)

const availableRatios = computed(() =>
  Array.from(new Set(rows.map((r) => r.tokenRatio))).sort(compareTokenRatios),
)

const routeModeOptions = computed<SelectOption[]>(() => {
  const seen = new Map<ScenarioType, string>()
  for (const r of rows) {
    if (!seen.has(r.scenarioType)) seen.set(r.scenarioType, r.routeModeLabel)
  }
  return Array.from(seen.entries())
    .sort((a, b) => SCENARIO_ORDER[a[0]] - SCENARIO_ORDER[b[0]])
    .map(([value, label]) => ({ value, label }))
})

const algoOptions = computed<SelectOption[]>(() => {
  const set = new Set<string>()
  for (const r of rows) {
    if (r.routeAlgorithm && r.routeAlgorithm !== '—') set.add(r.routeAlgorithm)
  }
  return Array.from(set)
    .sort((a, b) => a.localeCompare(b))
    .map((v) => ({ value: v, label: v }))
})

const filteredRows = computed(() =>
  rows.filter((row) => {
    if (onlyRegressed.value && row.regressedCount === 0) return false
    if (ratioFilter.value !== 'all' && row.tokenRatio !== ratioFilter.value) return false
    if (routeModeFilter.value && row.scenarioType !== routeModeFilter.value) return false
    if (algoFilter.value && row.routeAlgorithm !== algoFilter.value) return false
    return true
  }),
)

const hasFilters = computed(
  () =>
    onlyRegressed.value ||
    ratioFilter.value !== 'all' ||
    routeModeFilter.value !== null ||
    algoFilter.value !== null,
)

function resetFilters() {
  onlyRegressed.value = false
  ratioFilter.value = 'all'
  routeModeFilter.value = null
  algoFilter.value = null
}

function dirToImproved(dir: MetricDirection): boolean | null {
  if (dir === 'improved') return true
  if (dir === 'regressed') return false
  return null
}

function formatConcVal(val: number | null, tested: number | null): string {
  if (val !== null) return `C=${val}`
  if (tested !== null) return '未达标'
  return '—'
}

async function copyMarkdownSummary() {
  const labelA = runA ? `${runA.primary_version ?? runA.run_id} (${runA.run_id})` : '基准 A'
  const labelB = runB ? `${runB.primary_version ?? runB.run_id} (${runB.run_id})` : '目标 B'
  const lines = [
    `### 轮次对比结论总览：${labelA} → ${labelB}`,
    '',
    '| 路由模式 | 算法 | 输入 / 输出 (参考并发) | SLO 最高并发 | 过ACG P90 | TTFT P90 | E2E P90 | 成功率 | 指标变化 |',
    '| :--- | :--- | :---: | :---: | ---: | ---: | ---: | ---: | :---: |',
  ]
  for (const row of filteredRows.value) {
    const refText = row.shared && row.refConcurrency ? ` (C=${row.refConcurrency})` : row.onlySide ? ` (仅${row.onlySide})` : ''
    const concText = `${formatConcVal(row.maxPassA, row.maxTestedA)} → ${formatConcVal(row.maxPassB, row.maxTestedB)}${sloPolicyMismatch ? ' [标准不同]' : ''}`
    const acgText =
      row.scenarioType === 'direct'
        ? '直连'
        : `${formatMsExact(row.acg.aVal)} → ${formatMsExact(row.acg.bVal)}${row.acg.delta !== null ? ` (${formatDeltaPct(row.acg.delta)})` : ''}`
    const ttftText = `${formatMsExact(row.ttft.aVal)} → ${formatMsExact(row.ttft.bVal)}${row.ttft.delta !== null ? ` (${formatDeltaPct(row.ttft.delta)})` : ''}`
    const e2elText = `${formatMs(row.e2el.aVal)} → ${formatMs(row.e2el.bVal)}${row.e2el.delta !== null ? ` (${formatDeltaPct(row.e2el.delta)})` : ''}`
    const srText = `${formatPercent(row.successRate.aVal, 2)} → ${formatPercent(row.successRate.bVal, 2)}`
    const countText = row.shared
      ? `↑${row.improvedCount} ↓${row.regressedCount} ＝${row.neutralCount}`
      : `仅 ${row.onlySide}`
    lines.push(
      `| ${row.routeModeLabel} | ${row.routeAlgorithm} | ${row.inputLabel}/${row.outputLabel}${refText} | ${concText} | ${acgText} | ${ttftText} | ${e2elText} | ${srText} | ${countText} |`,
    )
  }
  try {
    await navigator.clipboard.writeText(lines.join('\n'))
    message.success('已复制多指标对比结论（Markdown）到剪贴板', { duration: 2200 })
  } catch {
    message.warning('剪贴板不可用', { duration: 2000 })
  }
}
</script>

<template>
  <div class="space-y-3.5">
    <!-- Per-Metric Summary Strip (No Single-Verdict Masking) -->
    <section class="bench-panel overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-5 py-2.5">
        <span class="text-xs font-bold text-[var(--ink-primary)]">各指标场景分布汇总</span>
        <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">
          显著阈值：延迟 ±{{ LATENCY_THRESHOLD_PCT }}% · 成功率 ±{{ SUCCESS_THRESHOLD_PP }}pp · 最高并发档位变化
        </span>
      </div>

      <div class="grid grid-cols-2 divide-y divide-[var(--border-hairline)] sm:grid-cols-5 sm:divide-x sm:divide-y-0">
        <div
          v-for="stat in metricSummaries"
          :key="stat.key"
          class="px-4 py-3"
        >
          <div class="flex items-center justify-between gap-1">
            <span class="text-[11px] font-medium text-[var(--ink-muted)]">{{ stat.label }}</span>
            <NTag
              v-if="stat.key === 'conc' && sloPolicyMismatch"
              size="tiny"
              type="warning"
              :bordered="false"
            >
              标准不同
            </NTag>
          </div>

          <div
            v-if="stat.key === 'conc' && sloPolicyMismatch"
            class="mt-1.5 text-xs text-[var(--ink-muted)]"
          >
            两轮 SLO 阈值不一致
          </div>
          <div
            v-else-if="stat.total === 0"
            class="mt-1.5 font-mono-num text-xs text-[var(--ink-muted)]"
          >
            无可比场景
          </div>
          <div v-else class="mt-1.5 flex flex-wrap items-center gap-2 font-mono-num text-xs">
            <span
              class="font-bold"
              :style="{ color: stat.improved > 0 ? 'var(--status-pass)' : 'var(--ink-muted)' }"
            >
              {{ stat.key === 'conc' ? '升' : '改善' }} {{ stat.improved }}
            </span>
            <span class="text-[var(--border-strong)]">·</span>
            <span
              class="font-bold"
              :style="{ color: stat.regressed > 0 ? 'var(--status-fail)' : 'var(--ink-muted)' }"
            >
              {{ stat.key === 'conc' ? '降' : '退化' }} {{ stat.regressed }}
            </span>
            <span class="text-[var(--border-strong)]">·</span>
            <span class="text-[var(--ink-muted)]">持平 {{ stat.neutral }}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- Multi-Metric Scenario Compare Table -->
    <section class="bench-panel overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-2.5 border-b border-[var(--border-hairline)] px-5 py-3">
        <div class="flex flex-wrap items-center gap-2">
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            全场景多指标对比
          </h2>
          <NTag size="small" :bordered="false" class="font-mono-num">
            {{ filteredRows.length }} 组场景
          </NTag>
          <span class="text-[11px] text-[var(--ink-muted)]">
            按各场景最高共有并发档位对比；点击任意行进入逐档明细
          </span>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <NButton
            v-if="regressedScenarioCount > 0"
            size="small"
            :type="onlyRegressed ? 'error' : 'default'"
            :secondary="!onlyRegressed"
            @click="onlyRegressed = !onlyRegressed"
          >
            仅看有退化 ({{ regressedScenarioCount }})
          </NButton>

          <NRadioGroup
            v-if="availableRatios.length > 1"
            v-model:value="ratioFilter"
            size="small"
            name="compare-overview-ratio"
          >
            <NRadioButton value="all">全部规格</NRadioButton>
            <NRadioButton
              v-for="r in availableRatios"
              :key="r"
              :value="r"
              class="font-mono-num"
            >
              {{ r }}
            </NRadioButton>
          </NRadioGroup>

          <NSelect
            v-if="routeModeOptions.length > 1"
            v-model:value="routeModeFilter"
            :options="routeModeOptions"
            size="small"
            clearable
            placeholder="路由模式"
            style="width: 120px"
          />

          <NSelect
            v-if="algoOptions.length > 0"
            v-model:value="algoFilter"
            :options="algoOptions"
            size="small"
            clearable
            placeholder="路由算法"
            style="width: 152px"
          />

          <NButton v-if="hasFilters" size="small" quaternary @click="resetFilters">
            <template #icon>
              <RotateCcw class="h-3.5 w-3.5" />
            </template>
            重置
          </NButton>

          <NButton
            v-if="filteredRows.length > 0"
            size="small"
            secondary
            @click="copyMarkdownSummary"
          >
            <template #icon>
              <Copy class="h-3.5 w-3.5" />
            </template>
            复制结论
          </NButton>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="whitespace-nowrap px-4 py-2.5">路由模式</th>
              <th class="whitespace-nowrap px-3 py-2.5">算法</th>
              <th class="whitespace-nowrap px-3 py-2.5">输入 / 输出</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">
                SLO 最高并发
                <span v-if="sloPolicyMismatch" class="ml-1 font-normal text-[var(--accent-amber)]">
                  (标准不同)
                </span>
              </th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">过ACG P90 (过 / 回)</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">TTFT P90</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">E2E P90</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-right">成功率</th>
              <th class="whitespace-nowrap px-3 py-2.5 text-center">指标变化</th>
              <th class="whitespace-nowrap px-4 py-2.5 text-right">明细</th>
            </tr>
          </thead>

          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr v-if="filteredRows.length === 0">
              <td colspan="10" class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]">
                暂无符合筛选条件的对比场景
              </td>
            </tr>

            <tr
              v-for="row in filteredRows"
              :key="row.key"
              class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
              :style="
                row.regressedCount > 0
                  ? {
                      backgroundColor: 'var(--status-fail-soft)',
                      boxShadow: 'inset 3px 0 0 var(--status-fail)',
                    }
                  : undefined
              "
              @click="emit('inspectScenario', row.key)"
            >
              <!-- 1. 路由模式 -->
              <td class="whitespace-nowrap px-4 py-3">
                <span
                  class="inline-flex items-center rounded-[var(--r-sm)] px-2 py-0.5 text-[11px] font-semibold"
                  :style="{
                    backgroundColor: getScenarioMetaByType(row.scenarioType).bg,
                    color: getScenarioMetaByType(row.scenarioType).color,
                  }"
                >
                  {{ row.routeModeLabel }}
                </span>
              </td>

              <!-- 2. 算法 -->
              <td class="whitespace-nowrap px-3 py-3 font-mono-num text-xs font-medium text-[var(--ink-primary)]">
                {{ row.routeAlgorithm }}
              </td>

              <!-- 3. 输入 / 输出 + 参考并发 -->
              <td class="whitespace-nowrap px-3 py-3 font-mono-num">
                <div class="font-semibold text-[var(--ink-primary)]">
                  {{ row.inputLabel }}
                  <span class="font-normal text-[var(--ink-muted)]">/</span>
                  {{ row.outputLabel }}
                </div>
                <div class="text-[10.5px] text-[var(--ink-muted)]">
                  <template v-if="row.shared && row.refConcurrency !== null">
                    参考 C={{ row.refConcurrency }}
                  </template>
                  <template v-else-if="row.onlySide">
                    仅轮次 {{ row.onlySide }} 有数据
                  </template>
                  <template v-else>
                    无重叠并发
                  </template>
                </div>
              </td>

              <!-- 4. SLO 最高并发 -->
              <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
                <div class="inline-flex items-center gap-1">
                  <span class="text-[var(--ink-muted)]">
                    {{ formatConcVal(row.maxPassA, row.maxTestedA) }}
                  </span>
                  <span class="text-[var(--ink-muted)]">→</span>
                  <span
                    class="font-bold"
                    :style="{
                      color:
                        row.concDirection === 'improved'
                          ? 'var(--status-pass)'
                          : row.concDirection === 'regressed'
                            ? 'var(--status-fail)'
                            : 'var(--ink-primary)',
                    }"
                  >
                    {{ formatConcVal(row.maxPassB, row.maxTestedB) }}
                  </span>
                </div>
                <div
                  v-if="sloPolicyMismatch"
                  class="text-[10px] text-[var(--accent-amber)]"
                >
                  标准不同
                </div>
              </td>

              <!-- 5. 过ACG P90 -->
              <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
                <template v-if="row.scenarioType === 'direct'">
                  <span class="text-[11px] text-[var(--ink-muted)]">直连</span>
                </template>
                <template v-else>
                  <div>
                    <span class="text-[var(--ink-muted)]">{{ formatMsExact(row.acg.aVal) }}</span>
                    <span class="mx-1 text-[var(--ink-muted)]">→</span>
                    <span class="font-semibold text-[var(--ink-primary)]">
                      {{ formatMsExact(row.acg.bVal) }}
                    </span>
                    <DeltaPill
                      v-if="row.acg.delta !== null"
                      class="ml-1.5"
                      :pct="row.acg.delta"
                      :improved="dirToImproved(row.acg.direction)"
                    />
                  </div>
                  <div
                    v-if="row.refRecordB?.acg_lifecycle_us"
                    class="text-[10.5px] text-[var(--ink-muted)]"
                  >
                    B: {{ formatUs(row.refRecordB.acg_lifecycle_us.req_to_mock?.p90) }} /
                    {{ formatUs(row.refRecordB.acg_lifecycle_us.resp_to_perf?.p90) }}
                  </div>
                </template>
              </td>

              <!-- 6. TTFT P90 -->
              <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">{{ formatMsExact(row.ttft.aVal) }}</span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatMsExact(row.ttft.bVal) }}
                </span>
                <DeltaPill
                  v-if="row.ttft.delta !== null"
                  class="ml-1.5"
                  :pct="row.ttft.delta"
                  :improved="dirToImproved(row.ttft.direction)"
                />
              </td>

              <!-- 7. E2E P90 -->
              <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">{{ formatMs(row.e2el.aVal) }}</span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-medium text-[var(--ink-primary)]">
                  {{ formatMs(row.e2el.bVal) }}
                </span>
                <DeltaPill
                  v-if="row.e2el.delta !== null"
                  class="ml-1.5"
                  :pct="row.e2el.delta"
                  :improved="dirToImproved(row.e2el.direction)"
                />
              </td>

              <!-- 8. 成功率 -->
              <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
                <span class="text-[var(--ink-muted)]">
                  {{ formatPercent(row.successRate.aVal, 2) }}
                </span>
                <span class="mx-1 text-[var(--ink-muted)]">→</span>
                <span class="font-semibold text-[var(--ink-primary)]">
                  {{ formatPercent(row.successRate.bVal, 2) }}
                </span>
                <DeltaPill
                  v-if="row.successRate.delta !== null && row.successRate.direction !== 'neutral'"
                  class="ml-1.5"
                  :pct="row.successRate.delta"
                  suffix="pp"
                  :improved="dirToImproved(row.successRate.direction)"
                />
              </td>

              <!-- 9. 指标变化计数 -->
              <td class="whitespace-nowrap px-3 py-3 text-center font-mono-num text-[11px]">
                <template v-if="row.shared">
                  <span
                    class="font-bold"
                    :style="{
                      color: row.improvedCount > 0 ? 'var(--status-pass)' : 'var(--ink-muted)',
                    }"
                  >
                    ↑{{ row.improvedCount }}
                  </span>
                  <span
                    class="ml-1.5 font-bold"
                    :style="{
                      color: row.regressedCount > 0 ? 'var(--status-fail)' : 'var(--ink-muted)',
                    }"
                  >
                    ↓{{ row.regressedCount }}
                  </span>
                  <span class="ml-1.5 text-[var(--ink-muted)]">＝{{ row.neutralCount }}</span>
                </template>
                <NTag v-else size="tiny" :bordered="false">
                  仅 {{ row.onlySide }}
                </NTag>
              </td>

              <!-- 10. 操作 -->
              <td class="whitespace-nowrap px-4 py-3 text-right">
                <span class="inline-flex items-center gap-0.5 text-[11px] font-medium text-[var(--accent-cobalt)]">
                  逐档
                  <ArrowRight class="h-3 w-3" />
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
