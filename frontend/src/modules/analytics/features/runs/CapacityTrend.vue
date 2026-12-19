<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { NSelect, NRadioButton, NRadioGroup, NEmpty } from 'naive-ui'
import { ArrowUpRight } from 'lucide-vue-next'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import EChartCanvas from '@/shared/charts/EChartCanvas.vue'
import { usePlatformStore } from '@/core/state/platformStore'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { compareTokenRatios } from '@/modules/analytics/utils/scenario'
import { pathKey, pathLabel, benchmarkRoute } from '@/modules/analytics/utils/runReport'

const { records, chartOnly = false } = defineProps<{ records: PerfRecord[]; chartOnly?: boolean }>()
const metric = defineModel<'qps' | 'ttft'>('metric', { required: true })
const router = useRouter()
const { theme } = usePlatformStore()

const paths = computed(() =>
  [...new Map(records.map((r) => [pathKey(r), r])).values()].map((r) => ({
    value: pathKey(r),
    label: pathLabel(r),
    semantic: r.router_type === 'semantic',
  })),
)
const selected = shallowRef<string>()
const algo = computed(
  () => selected.value ?? paths.value.find((p) => p.semantic)?.value ?? paths.value[0]?.value,
)
const points = computed(() => records.filter((r) => pathKey(r) === algo.value))
const levels = computed(() => [...new Set(points.value.map((r) => r.concurrency))].sort((a, b) => a - b))
const series = computed(() => {
  const palette =
    theme.value === 'dark'
      ? ['#65caff', '#40d5be', '#ffb956', '#fb7185', '#a3e635']
      : ['#204fca', '#008778', '#ba590c', '#be123c', '#4d7c0f']
  const bySeries = new Map<string, PerfRecord[]>()
  for (const record of points.value) {
    const group = bySeries.get(record.series_key)
    if (group) group.push(record)
    else bySeries.set(record.series_key, [record])
  }
  const groups = [...bySeries.values()].sort(
    ([a], [b]) =>
      compareTokenRatios(a.token_ratio, b.token_ratio) || a.testcase_id.localeCompare(b.testcase_id),
  )
  const seriesPerSpec = new Map<string, number>()
  for (const [record] of groups) {
    const spec = record.token_ratio || '未标明'
    seriesPerSpec.set(spec, (seriesPerSpec.get(spec) ?? 0) + 1)
  }
  return groups.map((group, i) => {
    const { series_key, token_ratio, testcase_id } = group[0]
    const spec = token_ratio || '未标明'
    const byConcurrency = new Map(group.map((r) => [r.concurrency, r]))
    const values = levels.value.map((c) => byConcurrency.get(c))
    return {
      key: series_key,
      label: (seriesPerSpec.get(spec) ?? 0) > 1 ? spec + ' · ' + testcase_id : spec,
      color: palette[i % palette.length],
      best: values.filter((p) => p?.slo_passed).at(-1),
      evaluated: group.some((r) => r.slo_passed != null),
      values,
    }
  })
})
const field = computed(() => (metric.value === 'ttft' ? 'p90_ttft' : 'rps'))
const hasMetric = computed(() => points.value.some((p) => p[field.value] != null))
const chart = computed<EChartsCoreOption>(() => {
  const unit = metric.value === 'ttft' ? 'ms' : 'QPS'
  return {
    animation: false,
    color: series.value.map((s) => s.color),
    grid: { left: 48, right: 20, top: 24, bottom: 29 },
    tooltip: {
      trigger: 'axis',
      confine: true,
      textStyle: { fontSize: 12 },
      valueFormatter: (value: unknown) =>
        typeof value !== 'number' ? '—' : value.toFixed(2) + ' ' + unit,
    },
    xAxis: {
      type: 'category',
      data: levels.value.map((c) => c + ' 并发'),
      boundaryGap: false,
      axisLabel: {
        hideOverlap: true,
        formatter: (v: string) => v.split(' ')[0],
        fontSize: 11,
        margin: 10,
      },
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { show: false },
    },
    yAxis: { type: 'value', splitNumber: 4, axisLabel: { fontSize: 11 } },
    series: series.value.map((s) => ({
      id: s.key,
      name: s.label,
      type: 'line',
      symbol: 'circle',
      showAllSymbol: true,
      symbolSize: 8,
      lineStyle: { width: 2.5 },
      data: s.values.map((point) => point?.[field.value] ?? null),
    })),
  }
})
function href(point: PerfRecord) {
  return router.resolve(benchmarkRoute(point)).href
}
function openPoint(event: ECElementEvent) {
  if (event.seriesIndex == null || event.dataIndex == null) return
  const point = series.value[event.seriesIndex]?.values[event.dataIndex]
  if (point) window.open(href(point), '_blank', 'noopener')
}
</script>

<template>
  <section
    class="trends"
    :class="{ compact: chartOnly }"
    :aria-label="chartOnly ? '并发趋势' : '并发与性能'"
  >
    <div v-if="!chartOnly" class="toolbar-row">
      <h2 id="trend-heading">并发与性能</h2>
      <NSelect
        :virtual-scroll="false"
        aria-label="访问路径"
        style="width: 164px"
        size="small"
        :value="algo"
        :options="paths"
        @update:value="selected = $event"
      />
    </div>
    <div class="metric">
      <NRadioGroup v-model:value="metric" size="small" aria-label="性能指标">
        <NRadioButton value="qps">QPS</NRadioButton>
        <NRadioButton value="ttft" title="首字时延 P90，单位毫秒">TTFT P90 (ms)</NRadioButton>
      </NRadioGroup>
      <small>横轴为并发数</small>
    </div>
    <EChartCanvas
      v-if="hasMetric"
      :height="chartOnly ? '178px' : 'clamp(155px, 22vh, 204px)'"
      :option="chart"
      @point-click="openPoint"
    />
    <NEmpty v-else description="该路径暂无此指标" class="py-8" />
    <div class="curve-key">
      <span v-for="s in series" :key="s.key">
        <i :style="{ background: s.color }"></i>
        {{ s.label }}
      </span>
    </div>
  </section>
  <section v-if="!chartOnly" class="capacity" aria-labelledby="capacity-heading">
    <h2 id="capacity-heading">各用例最高达标档位</h2>
    <table class="font-mono-num" aria-labelledby="capacity-heading">
      <thead>
        <tr>
          <th scope="col">输入 / 输出</th>
          <th scope="col">并发</th>
          <th scope="col">该档 QPS</th>
          <th scope="col">TTFT P90</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="s in series" :key="s.key">
          <th scope="row">
            <i :style="{ background: s.color }"></i>
            {{ s.label }}
          </th>
          <template v-if="s.best">
            <td>
              <a
                :href="href(s.best)"
                target="_blank"
                rel="noopener"
                :aria-label="s.label + '，查看 ' + s.best.concurrency + ' 并发档位'"
              >
                {{ s.best.concurrency }}
                <ArrowUpRight :size="13" />
              </a>
            </td>
            <td>{{ s.best.rps?.toFixed(2) ?? '—' }}</td>
            <td>{{ s.best.p90_ttft == null ? '—' : s.best.p90_ttft.toFixed(2) + ' ms' }}</td>
          </template>
          <td v-else colspan="3" class="no-pass">{{ s.evaluated ? '无达标档位' : '未评估' }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
<style scoped>
.compact {
  padding: 0;
}
.compact .metric {
  margin: 0 0 4px;
}

section {
  padding: 19px 0;
}
.capacity {
  border-top: 1px solid var(--border-hairline);
}
h2 {
  font-weight: 650;
  font-size: 15px;
  line-height: 1.5;
  margin: 0 0 13px;
}
.toolbar-row,
.curve-key,
.metric {
  display: flex;
  align-items: center;
  gap: 6px;
}
.toolbar-row {
  justify-content: space-between;
}
.toolbar-row h2 {
  margin: 0;
}
.metric {
  margin: 12px 0 2px;
}
.metric small {
  margin-left: auto;
  color: var(--ink-secondary);
  font-size: 11px;
}
.trends :deep(.chart-host) {
  min-height: 0;
}
.curve-key {
  flex-wrap: wrap;
  justify-content: center;
  gap: 22px;
  font-size: 12px;
  color: var(--ink-secondary);
  margin-top: 5px;
}
.curve-key span,
tbody th {
  overflow-wrap: anywhere;
  white-space: normal;
}
i {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 6px;
}
table {
  width: 100%;
  border-collapse: collapse;
  white-space: nowrap;
}
tr + tr {
  border-top: 1px solid var(--border-hairline);
}
th,
td {
  padding: 9px 10px;
  text-align: right;
  font-weight: 400;
  font-size: 13px;
}
th:first-child {
  text-align: left;
}
thead th {
  background: var(--bg-subtle);
  font-size: 12px;
  color: var(--ink-secondary);
  font-weight: 500;
}
td a {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: var(--accent-cobalt);
  font-weight: 550;
}
td a:hover {
  text-decoration: underline;
}
.no-pass {
  color: var(--accent-amber);
}
section.capacity {
  padding-bottom: 10px;
}
@media (max-width: 490px) {
  th,
  td,
  thead th {
    padding: 9px 3px;
    font-size: 11.5px;
  }
  .curve-key {
    gap: 16px;
  }
}
</style>
