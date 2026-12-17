<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NButton, NSelect, type SelectOption } from 'naive-ui'
import { ArrowLeftRight, Layers } from 'lucide-vue-next'
import DeltaPill from '@/shared/ui/DeltaPill.vue'
import type { PerfRecord, PerfSeries } from '@/modules/analytics/types/analytics'
import { formatUs } from '@/modules/analytics/utils/acgLifecycle'
import { formatMsExact, formatThroughput } from '@/shared/utils/format'
import {
  compareTokenRatios,
  detectScenarioType,
  formatDeployModeCn,
  formatRouteWithAlgo,
} from '@/modules/analytics/utils/scenario'

const { series, initialRunA = '', initialRunB = '' } = defineProps<{
  series: PerfSeries[]
  initialRunA?: string
  initialRunB?: string
}>()

const emit = defineEmits<{
  selectRecord: [record: PerfRecord]
}>()

interface RunOption {
  runId: string
  label: string
  records: PerfRecord[]
}

const runOptions = computed<RunOption[]>(() => {
  const map = new Map<string, PerfRecord[]>()
  for (const s of series) {
    const list = map.get(s.run_id) ?? []
    list.push(...s.points)
    map.set(s.run_id, list)
  }
  return Array.from(map.entries()).map(([runId, pts]) => {
    const first = pts[0]
    const tag = first?.baseline ? '基线' : '候选'
    return {
      runId,
      label: `${runId} · ${first?.version ?? '-'} ${formatDeployModeCn(first?.deploy_mode)} [${tag}]`,
      records: pts,
    }
  })
})

const runSelectOptions = computed<SelectOption[]>(() =>
  runOptions.value.map((o) => ({ label: o.label, value: o.runId })),
)

const runAId = shallowRef('')
const runBId = shallowRef('')

watch(
  [runOptions, () => initialRunA, () => initialRunB],
  ([opts, initA, initB]) => {
    if (opts.length === 0) return
    if (!runAId.value || !opts.some((o) => o.runId === runAId.value)) {
      runAId.value = initA && opts.some((o) => o.runId === initA) ? initA : opts[0].runId
    }
    if (!runBId.value || !opts.some((o) => o.runId === runBId.value) || runBId.value === runAId.value) {
      const cand =
        (initB && initB !== runAId.value && opts.some((o) => o.runId === initB) ? initB : null) ??
        opts.find((o) => o.runId !== runAId.value)?.runId ??
        opts[0].runId
      runBId.value = cand
    }
  },
  { immediate: true },
)

const runARecords = computed(() => runOptions.value.find((o) => o.runId === runAId.value)?.records ?? [])
const runBRecords = computed(() => runOptions.value.find((o) => o.runId === runBId.value)?.records ?? [])

type DiffMetric = 'ttft' | 'throughput' | 'acg_req'
const activeMetric = shallowRef<DiffMetric>('ttft')

function routeKey(r: PerfRecord): string {
  const st = detectScenarioType(r.access_path, r.router_type)
  return st === 'direct' ? 'direct::none' : `${st}::${r.router_algorithm ?? 'default'}`
}

interface RouteChoice {
  key: string
  label: string
  sharedCount: number
}

const routeChoices = computed<RouteChoice[]>(() => {
  const keysA = new Set(runARecords.value.map(routeKey))
  const map = new Map<string, RouteChoice>()
  for (const r of [...runARecords.value, ...runBRecords.value]) {
    const k = routeKey(r)
    if (!map.has(k)) {
      map.set(k, {
        key: k,
        label: formatRouteWithAlgo(r.access_path, r.router_type, r.router_algorithm),
        sharedCount: 0,
      })
    }
  }
  for (const r of runBRecords.value) {
    const k = routeKey(r)
    if (keysA.has(k)) {
      const item = map.get(k)
      if (item) item.sharedCount += 1
    }
  }
  return Array.from(map.values()).sort((a, b) => b.sharedCount - a.sharedCount || a.label.localeCompare(b.label))
})

const selectedRouteKey = shallowRef('')

watch(
  routeChoices,
  (list) => {
    if (list.length === 0) {
      selectedRouteKey.value = ''
      return
    }
    if (!list.some((c) => c.key === selectedRouteKey.value)) {
      selectedRouteKey.value = list[0].key
    }
  },
  { immediate: true },
)

const filteredA = computed(() => runARecords.value.filter((r) => routeKey(r) === selectedRouteKey.value))
const filteredB = computed(() => runBRecords.value.filter((r) => routeKey(r) === selectedRouteKey.value))

const concurrencies = computed(() =>
  Array.from(new Set([...filteredA.value, ...filteredB.value].map((r) => r.concurrency))).sort(
    (a, b) => a - b,
  ),
)

const tokenRatios = computed(() =>
  Array.from(
    new Set([...filteredA.value, ...filteredB.value].map((r) => r.token_ratio ?? '默认')),
  ).sort(compareTokenRatios),
)

interface CellPair {
  a: PerfRecord | null
  b: PerfRecord | null
  pctDelta: number | null
  improved: boolean | null
  sloShift: 'FAIL->PASS' | 'PASS->FAIL' | null
}

function calcDelta(aVal: number | null | undefined, bVal: number | null | undefined, lowerIsBetter: boolean) {
  if (aVal === null || aVal === undefined || bVal === null || bVal === undefined || aVal === 0) {
    return { pct: null, improved: null }
  }
  const pct = Number((((bVal - aVal) / Math.abs(aVal)) * 100).toFixed(1))
  const improved = Math.abs(pct) < 1 ? null : lowerIsBetter ? pct < 0 : pct > 0
  return { pct, improved }
}

const matrix = computed(() => {
  const mapA = new Map<string, PerfRecord>()
  const mapB = new Map<string, PerfRecord>()
  for (const r of filteredA.value) mapA.set(`${r.token_ratio ?? '默认'}::${r.concurrency}`, r)
  for (const r of filteredB.value) mapB.set(`${r.token_ratio ?? '默认'}::${r.concurrency}`, r)

  return tokenRatios.value.map((ratio) => {
    const cells: Record<number, CellPair> = {}
    for (const c of concurrencies.value) {
      const a = mapA.get(`${ratio}::${c}`) ?? null
      const b = mapB.get(`${ratio}::${c}`) ?? null
      let delta = { pct: null as number | null, improved: null as boolean | null }
      if (activeMetric.value === 'ttft') {
        delta = calcDelta(a?.p90_ttft, b?.p90_ttft, true)
      } else if (activeMetric.value === 'throughput') {
        delta = calcDelta(a?.throughput, b?.throughput, false)
      } else {
        delta = calcDelta(
          a?.acg_lifecycle_us?.req_to_mock?.p90,
          b?.acg_lifecycle_us?.req_to_mock?.p90,
          true,
        )
      }
      let sloShift: 'FAIL->PASS' | 'PASS->FAIL' | null = null
      if (a?.slo_passed === false && b?.slo_passed === true) sloShift = 'FAIL->PASS'
      else if (a?.slo_passed === true && b?.slo_passed === false) sloShift = 'PASS->FAIL'
      cells[c] = { a, b, pctDelta: delta.pct, improved: delta.improved, sloShift }
    }
    return { ratio, cells }
  })
})

function swapRuns() {
  const prevA = runAId.value
  runAId.value = runBId.value
  runBId.value = prevA
}

function fmtValue(rec: PerfRecord | null): string {
  if (!rec) return '—'
  if (activeMetric.value === 'ttft') return formatMsExact(rec.p90_ttft)
  if (activeMetric.value === 'throughput') return formatThroughput(rec.throughput)
  return formatUs(rec.acg_lifecycle_us?.req_to_mock?.p90)
}
</script>

<template>
  <section class="bench-panel overflow-hidden">
    <!-- Top Picker Header -->
    <div class="space-y-3 border-b border-[var(--border-hairline)] p-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <Layers class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <div>
            <h2 class="font-display text-sm font-bold text-[var(--ink-primary)]">
              整轮 2D 容量矩阵 Diff（基准轮次 A → 对比轮次 B）
            </h2>
            <p class="text-xs text-[var(--ink-muted)]">
              一屏对比两个轮次在全部「输入规格 × 并发」单元格的涨跌幅度与 SLO 状态迁移；点击单元格查看 B 轮详情
            </p>
          </div>
        </div>

        <div class="seg-track inline-flex items-center gap-0.5 text-xs">
          <button
            type="button"
            class="rounded-[var(--r-sm)] px-2.5 py-1 font-medium"
            :class="activeMetric === 'ttft' ? 'bg-[var(--bg-surface)] text-[var(--ink-primary)]' : 'text-[var(--ink-secondary)]'"
            @click="activeMetric = 'ttft'"
          >
            P90 TTFT
          </button>
          <button
            type="button"
            class="rounded-[var(--r-sm)] px-2.5 py-1 font-medium"
            :class="activeMetric === 'throughput' ? 'bg-[var(--bg-surface)] text-[var(--ink-primary)]' : 'text-[var(--ink-secondary)]'"
            @click="activeMetric = 'throughput'"
          >
            总吞吐
          </button>
          <button
            type="button"
            class="rounded-[var(--r-sm)] px-2.5 py-1 font-medium"
            :class="activeMetric === 'acg_req' ? 'bg-[var(--bg-surface)] text-[var(--ink-primary)]' : 'text-[var(--ink-secondary)]'"
            @click="activeMetric = 'acg_req'"
          >
            过ACG (I1-O0)
          </button>
        </div>
      </div>

      <!-- Run A vs Run B Selector -->
      <div class="flex flex-wrap items-center gap-2">
        <div class="flex min-w-[240px] flex-1 items-center gap-2">
          <span class="shrink-0 font-mono-num text-xs font-bold text-[var(--accent-cobalt)]">基准 A</span>
          <NSelect
            v-model:value="runAId"
            :options="runSelectOptions"
            size="small"
            filterable
            placeholder="选择矩阵对比基准轮次 A"
            class="w-full font-mono-num"
          />
        </div>

        <NButton
          size="small"
          secondary
          class="shrink-0"
          title="互换轮次 A 与 B"
          @click="swapRuns"
        >
          <template #icon>
            <ArrowLeftRight class="h-3.5 w-3.5" />
          </template>
        </NButton>

        <div class="flex min-w-[240px] flex-1 items-center gap-2">
          <span class="shrink-0 font-mono-num text-xs font-bold text-[var(--accent-amber)]">对比 B</span>
          <NSelect
            v-model:value="runBId"
            :options="runSelectOptions"
            size="small"
            filterable
            placeholder="选择矩阵对比目标轮次 B"
            class="w-full font-mono-num"
          />
        </div>
      </div>

      <!-- Route / Algorithm Switch -->
      <div v-if="routeChoices.length > 0" class="flex flex-wrap items-center gap-1.5 text-xs">
        <span class="text-[11px] font-medium text-[var(--ink-muted)]">路由 / 算法：</span>
        <button
          v-for="rc in routeChoices"
          :key="rc.key"
          type="button"
          class="rounded-[var(--r-sm)] border px-2.5 py-0.5 text-[11px] font-medium transition-colors"
          :class="
            selectedRouteKey === rc.key
              ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)] font-semibold text-[var(--accent-cobalt)]'
              : 'border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
          "
          @click="selectedRouteKey = rc.key"
        >
          {{ rc.label }}
        </button>
      </div>
    </div>

    <!-- Diff Matrix Grid -->
    <div v-if="matrix.length === 0" class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]">
      当前所选轮次与路由下暂无可对比数据
    </div>
    <div v-else class="overflow-x-auto px-4 py-3.5">
      <table class="w-full border-separate border-spacing-2 text-xs">
        <thead>
          <tr class="text-[11px] font-semibold text-[var(--ink-muted)]">
            <th class="min-w-[110px] px-2 py-1 text-left">输入 : 输出</th>
            <th
              v-for="c in concurrencies"
              :key="c"
              class="min-w-[164px] px-2 py-1 text-left font-mono-num"
            >
              并发 C={{ c }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in matrix" :key="row.ratio">
            <td class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3 py-2.5 font-mono-num font-bold text-[var(--ink-primary)]">
              {{ row.ratio }}
            </td>
            <td v-for="c in concurrencies" :key="c" class="p-0">
              <button
                v-if="row.cells[c].a || row.cells[c].b"
                type="button"
                class="flex w-full flex-col items-start gap-1 rounded-[var(--r-md)] border border-[var(--border-hairline)] border-l-[3px] bg-[var(--bg-surface)] px-3 py-2 text-left transition-[transform,border-color] duration-150 hover:-translate-y-0.5 hover:border-[var(--border-strong)]"
                :style="{
                  borderLeftColor:
                    row.cells[c].improved === true
                      ? 'var(--status-pass)'
                      : row.cells[c].improved === false
                        ? 'var(--status-fail)'
                        : 'var(--border-strong)',
                }"
                @click="
                  (row.cells[c].b || row.cells[c].a) &&
                    emit('selectRecord', (row.cells[c].b || row.cells[c].a)!)
                "
              >
                <div class="flex w-full items-center justify-between gap-1.5">
                  <DeltaPill :pct="row.cells[c].pctDelta" :improved="row.cells[c].improved" />
                  <span
                    v-if="row.cells[c].sloShift === 'FAIL->PASS'"
                    class="rounded-[var(--r-sm)] px-1.5 py-0.2 font-mono-num text-[10px] font-bold"
                    style="background: var(--status-pass-soft); color: var(--status-pass)"
                  >
                    FAIL→PASS
                  </span>
                  <span
                    v-else-if="row.cells[c].sloShift === 'PASS->FAIL'"
                    class="rounded-[var(--r-sm)] px-1.5 py-0.2 font-mono-num text-[10px] font-bold"
                    style="background: var(--status-fail-soft); color: var(--status-fail)"
                  >
                    PASS→FAIL
                  </span>
                </div>
                <div class="font-mono-num text-[11px] text-[var(--ink-muted)]">
                  <span>{{ fmtValue(row.cells[c].a) }}</span>
                  <span class="mx-1">→</span>
                  <strong class="text-[var(--ink-primary)]">{{ fmtValue(row.cells[c].b) }}</strong>
                </div>
              </button>
              <div
                v-else
                class="flex h-[54px] items-center justify-center rounded-[var(--r-md)] border border-dashed border-[var(--border-hairline)] text-[11px] text-[var(--ink-muted)]"
              >
                —
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
