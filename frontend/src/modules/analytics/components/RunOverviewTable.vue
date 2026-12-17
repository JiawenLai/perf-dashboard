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
import { Copy, ExternalLink, GitCompareArrows, RotateCcw } from 'lucide-vue-next'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import {
  formatMs,
  formatMsExact,
  formatPercent,
} from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  getScenarioMetaByType,
  type ScenarioType,
} from '@/modules/analytics/utils/scenario'

const { records, reportName = '' } = defineProps<{
  records: PerfRecord[]
  reportName?: string
}>()

const emit = defineEmits<{
  select: [record: PerfRecord]
  compareSeries: [seriesKey: string]
}>()

const message = useMessage()

const ratioFilter = shallowRef<string>('all')
const routeModeFilter = shallowRef<ScenarioType | null>(null)
const algoFilter = shallowRef<string | null>(null)

const SCENARIO_ORDER: Record<ScenarioType, number> = {
  direct: 0,
  aggregate: 1,
  semantic: 2,
  other: 3,
}

interface OverviewRow {
  key: string
  scenarioType: ScenarioType
  routeModeLabel: string
  routeAlgorithm: string
  tokenRatio: string
  inputLabel: string
  outputLabel: string
  maxPassConcurrency: number | null
  maxTestedConcurrency: number
  /** Best passing record at highest compliant concurrency; falls back to lowest tested concurrency when all fail */
  record: PerfRecord
  passed: boolean
}

function splitTokenRatio(ratio: string): { input: string; output: string } {
  if (!ratio.includes(':')) return { input: ratio, output: '—' }
  const [inp, out] = ratio.split(':', 2)
  return { input: inp.trim(), output: out.trim() }
}

const allOverviewRows = computed<OverviewRow[]>(() => {
  const groups = new Map<string, PerfRecord[]>()
  for (const r of records) {
    const st = detectScenarioType(r.access_path, r.router_type)
    const algo = st === 'direct' ? '' : (r.router_algorithm ?? '')
    const ratio = r.token_ratio ?? '默认'
    const key = `${st}::${algo}::${ratio}`
    const list = groups.get(key)
    if (list) list.push(r)
    else groups.set(key, [r])
  }

  const rows: OverviewRow[] = []
  for (const [key, list] of groups.entries()) {
    const sorted = [...list].sort((a, b) => a.concurrency - b.concurrency)
    const passing = sorted.filter((r) => r.slo_passed === true)
    const lastPassing = passing.length > 0 ? passing[passing.length - 1] : null
    const chosen = lastPassing ?? sorted[0]
    const maxTestedConcurrency = sorted[sorted.length - 1].concurrency
    const st = detectScenarioType(chosen.access_path, chosen.router_type)
    const meta = getScenarioMetaByType(st)
    const ratio = chosen.token_ratio ?? '默认'
    const { input, output } = splitTokenRatio(ratio)

    rows.push({
      key,
      scenarioType: st,
      routeModeLabel: meta.label,
      routeAlgorithm: st === 'direct' ? '—' : (chosen.router_algorithm ?? '默认'),
      tokenRatio: ratio,
      inputLabel: input,
      outputLabel: output,
      maxPassConcurrency: lastPassing ? lastPassing.concurrency : null,
      maxTestedConcurrency,
      record: chosen,
      passed: lastPassing !== null,
    })
  }

  return rows.sort(
    (a, b) =>
      compareTokenRatios(a.tokenRatio, b.tokenRatio) ||
      SCENARIO_ORDER[a.scenarioType] - SCENARIO_ORDER[b.scenarioType] ||
      a.routeAlgorithm.localeCompare(b.routeAlgorithm),
  )
})

const availableRatios = computed(() =>
  Array.from(new Set(allOverviewRows.value.map((r) => r.tokenRatio))).sort(compareTokenRatios),
)

const routeModeOptions = computed<SelectOption[]>(() => {
  const seen = new Map<ScenarioType, string>()
  for (const r of allOverviewRows.value) {
    if (!seen.has(r.scenarioType)) seen.set(r.scenarioType, r.routeModeLabel)
  }
  return Array.from(seen.entries())
    .sort((a, b) => SCENARIO_ORDER[a[0]] - SCENARIO_ORDER[b[0]])
    .map(([value, label]) => ({ value, label }))
})

const algoOptions = computed<SelectOption[]>(() => {
  const set = new Set<string>()
  for (const r of allOverviewRows.value) {
    if (r.routeAlgorithm && r.routeAlgorithm !== '—') set.add(r.routeAlgorithm)
  }
  return Array.from(set)
    .sort((a, b) => a.localeCompare(b))
    .map((v) => ({ value: v, label: v }))
})

const filteredRows = computed(() =>
  allOverviewRows.value.filter((row) => {
    if (ratioFilter.value !== 'all' && row.tokenRatio !== ratioFilter.value) return false
    if (routeModeFilter.value && row.scenarioType !== routeModeFilter.value) return false
    if (algoFilter.value && row.routeAlgorithm !== algoFilter.value) return false
    return true
  }),
)

const hasFilters = computed(
  () => ratioFilter.value !== 'all' || routeModeFilter.value !== null || algoFilter.value !== null,
)

function resetFilters() {
  ratioFilter.value = 'all'
  routeModeFilter.value = null
  algoFilter.value = null
}

async function copyMarkdownSummary() {
  const titleLine = `### ${reportName || '压测轮次'} — SLO 下最高合规并发概览`
  const header =
    '| 路由模式 | 路由算法 | 输入 / 输出 | SLO 下最高并发 | TTFT P90 | E2E P90 | 过ACG P90 (过 / 回) | 成功率 |'
  const sep = '| :--- | :--- | :---: | :---: | ---: | ---: | ---: | ---: |'
  const body = filteredRows.value.map((row) => {
    const r = row.record
    const maxConc =
      row.maxPassConcurrency !== null
        ? `C=${row.maxPassConcurrency}${row.maxPassConcurrency < row.maxTestedConcurrency ? ` (测至 C=${row.maxTestedConcurrency})` : ''}`
        : `未达标 (最低 C=${r.concurrency})`
    const acg =
      r.p90_acg_overhead_ms !== null
        ? `${formatMsExact(r.p90_acg_overhead_ms)} (${formatUs(r.acg_lifecycle_us?.req_to_mock?.p90)} / ${formatUs(r.acg_lifecycle_us?.resp_to_perf?.p90)})`
        : '直连'
    return `| ${row.routeModeLabel} | ${row.routeAlgorithm} | ${row.inputLabel} / ${row.outputLabel} | ${maxConc} | ${formatMsExact(r.p90_ttft)} | ${formatMs(r.p90_e2el)} | ${acg} | ${formatPercent(r.success_rate, 2)} |`
  })
  try {
    await navigator.clipboard.writeText([titleLine, '', header, sep, ...body].join('\n'))
    message.success('已复制概览 Markdown 表格到剪贴板', { duration: 2200 })
  } catch {
    message.warning('剪贴板不可用', { duration: 2000 })
  }
}
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Header + Filter Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2.5 border-b border-[var(--border-hairline)] px-5 py-3">
      <div>
        <div class="flex items-center gap-2">
          <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            SLO 达标极限档位概览
          </h2>
          <NTag size="small" :bordered="false" class="font-mono-num">
            {{ filteredRows.length }} 组场景
          </NTag>
        </div>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          每组「路由模式 × 算法 × 输入输出」自动定位满足 SLO 的最后一个最高并发档位；点击任意行查看该档位 16 点生命周期详情
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <NRadioGroup
          v-if="availableRatios.length > 1"
          v-model:value="ratioFilter"
          size="small"
          name="overview-ratio-filter"
        >
          <NRadioButton value="all">全部规格</NRadioButton>
          <NRadioButton v-for="r in availableRatios" :key="r" :value="r" class="font-mono-num">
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

    <!-- Overview Table -->
    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-left text-xs">
        <thead>
          <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="whitespace-nowrap px-4 py-2.5">路由模式</th>
            <th class="whitespace-nowrap px-3 py-2.5">路由算法</th>
            <th class="whitespace-nowrap px-3 py-2.5">输入 / 输出</th>
            <th class="whitespace-nowrap px-3 py-2.5 text-right">SLO 下最高并发</th>
            <th class="whitespace-nowrap px-3 py-2.5 text-right">TTFT P90</th>
            <th class="whitespace-nowrap px-3 py-2.5 text-right">E2E P90</th>
            <th class="whitespace-nowrap px-3 py-2.5 text-right">过ACG P90 (过 / 回)</th>
            <th class="whitespace-nowrap px-3 py-2.5 text-right">成功率</th>
            <th class="whitespace-nowrap px-4 py-2.5 text-right">操作</th>
          </tr>
        </thead>

        <tbody class="divide-y divide-[var(--border-hairline)]">
          <tr v-if="filteredRows.length === 0">
            <td colspan="9" class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]">
              暂无符合筛选条件的场景数据
            </td>
          </tr>

          <tr
            v-for="row in filteredRows"
            :key="row.key"
            class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
            :style="
              !row.passed
                ? {
                    backgroundColor: 'var(--status-fail-soft)',
                    boxShadow: 'inset 3px 0 0 var(--status-fail)',
                  }
                : undefined
            "
            @click="emit('select', row.record)"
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

            <!-- 2. 路由算法 -->
            <td class="whitespace-nowrap px-3 py-3 font-mono-num text-xs font-medium text-[var(--ink-primary)]">
              {{ row.routeAlgorithm }}
            </td>

            <!-- 3. 输入 / 输出 -->
            <td class="whitespace-nowrap px-3 py-3 font-mono-num text-xs font-semibold text-[var(--ink-primary)]">
              {{ row.inputLabel }}
              <span class="font-normal text-[var(--ink-muted)]">/</span>
              {{ row.outputLabel }}
            </td>

            <!-- 4. SLO 下最高并发 -->
            <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
              <template v-if="row.maxPassConcurrency !== null">
                <div class="text-[13px] font-bold text-[var(--accent-cobalt)]">
                  C={{ row.maxPassConcurrency }}
                </div>
                <div
                  v-if="row.maxPassConcurrency < row.maxTestedConcurrency"
                  class="text-[10.5px] text-[var(--ink-muted)]"
                >
                  最高测至 C={{ row.maxTestedConcurrency }}
                </div>
                <div v-else class="text-[10.5px] text-[var(--status-pass)]">
                  全档达标
                </div>
              </template>
              <template v-else>
                <div class="font-bold text-[var(--status-fail)]">全档未达标</div>
                <div class="text-[10.5px] text-[var(--ink-muted)]">
                  参考最低 C={{ row.record.concurrency }}
                </div>
              </template>
            </td>

            <!-- 5. TTFT P90 -->
            <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
              <div class="font-semibold text-[var(--ink-primary)]">
                {{ formatMsExact(row.record.p90_ttft) }}
              </div>
              <div class="text-[10.5px] text-[var(--ink-muted)]">
                均值 {{ formatMs(row.record.mean_ttft) }}
              </div>
            </td>

            <!-- 6. E2E P90 -->
            <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num text-[var(--ink-secondary)]">
              <div class="font-medium text-[var(--ink-primary)]">
                {{ formatMs(row.record.p90_e2el) }}
              </div>
              <div v-if="row.record.p99_p50_ratio !== null" class="text-[10.5px] text-[var(--ink-muted)]">
                长尾 {{ row.record.p99_p50_ratio.toFixed(2) }}x
              </div>
            </td>

            <!-- 7. 过ACG P90 (过 / 回) -->
            <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
              <template v-if="row.record.p90_acg_overhead_ms !== null">
                <div
                  class="font-semibold"
                  :style="{
                    color:
                      row.record.slo_acg_passed === false
                        ? 'var(--status-fail)'
                        : 'var(--ink-primary)',
                  }"
                >
                  {{ formatMsExact(row.record.p90_acg_overhead_ms) }}
                </div>
                <div class="text-[10.5px] text-[var(--ink-muted)]">
                  {{ formatUs(row.record.acg_lifecycle_us?.req_to_mock?.p90) }} /
                  {{ formatUs(row.record.acg_lifecycle_us?.resp_to_perf?.p90) }}
                </div>
              </template>
              <span v-else class="text-[11px] text-[var(--ink-muted)]">直连</span>
            </td>

            <!-- 8. 成功率 -->
            <td class="whitespace-nowrap px-3 py-3 text-right font-mono-num">
              <div
                class="font-semibold"
                :style="{
                  color:
                    row.record.slo_success_passed === false
                      ? 'var(--status-fail)'
                      : 'var(--status-pass)',
                }"
              >
                {{ formatPercent(row.record.success_rate, 2) }}
              </div>
              <div class="text-[10.5px] text-[var(--ink-muted)]">
                {{ row.record.counts.succeeded.toLocaleString() }}/{{ row.record.counts.total.toLocaleString() }}
              </div>
            </td>

            <!-- 9. 操作 -->
            <td class="whitespace-nowrap px-4 py-3 text-right" @click.stop>
              <div class="inline-flex items-center gap-1.5">
                <a
                  :href="`/runs/${encodeURIComponent(row.record.run_id)}/benchmarks/${encodeURIComponent(row.record.benchmark_id)}`"
                  target="_blank"
                  rel="noopener"
                  title="新标签页打开该并发档位详情"
                  class="inline-flex h-[22px] w-[22px] items-center justify-center rounded-[var(--r-sm)] border border-[var(--border-hairline)] text-[var(--ink-muted)] transition-colors hover:border-[var(--accent-cobalt)] hover:text-[var(--accent-cobalt)]"
                >
                  <ExternalLink class="h-3 w-3" />
                </a>
                <NButton
                  size="tiny"
                  secondary
                  title="以该曲线为基准发起跨轮对比"
                  @click="emit('compareSeries', row.record.series_key)"
                >
                  <template #icon>
                    <GitCompareArrows class="h-3 w-3" />
                  </template>
                  对比
                </NButton>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
