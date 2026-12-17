<script setup lang="ts">
import { onBeforeUnmount, onMounted, shallowRef, useTemplateRef, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, ScatterChart } from 'echarts/charts'
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import { usePlatformStore } from '@/core/state/platformStore'

echarts.use([
  LineChart,
  BarChart,
  ScatterChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  MarkLineComponent,
  MarkAreaComponent,
  DataZoomComponent,
  CanvasRenderer,
])

const { option, height = '320px' } = defineProps<{
  option: EChartsCoreOption
  height?: string
}>()

const emit = defineEmits<{
  pointClick: [params: ECElementEvent]
}>()

const { theme } = usePlatformStore()
const container = useTemplateRef<HTMLDivElement>('chartEl')
const chartInstance = shallowRef<echarts.ECharts | null>(null)
let observer: ResizeObserver | null = null

function resolveThemeColors() {
  if (typeof window === 'undefined') {
    return {
      grid: 'rgba(17,17,19,0.08)',
      axis: 'rgba(17,17,19,0.20)',
      label: '#52525b',
      tooltipBg: '#111113',
      tooltipBorder: 'rgba(255,255,255,0.12)',
      tooltipInk: '#f4f4f5',
    }
  }
  const styles = window.getComputedStyle(document.documentElement)
  const get = (k: string, fb: string) => styles.getPropertyValue(k).trim() || fb
  return {
    grid: get('--chart-grid', 'rgba(17,17,19,0.08)'),
    axis: get('--chart-axis', 'rgba(17,17,19,0.20)'),
    label: get('--chart-label', '#52525b'),
    tooltipBg: get('--chart-tooltip-bg', '#111113'),
    tooltipBorder: get('--chart-tooltip-border', 'rgba(255,255,255,0.12)'),
    tooltipInk: get('--chart-tooltip-ink', '#f4f4f5'),
  }
}

function patchAxisTheme(axis: unknown, c: ReturnType<typeof resolveThemeColors>): unknown {
  if (!axis) return axis
  if (Array.isArray(axis)) return axis.map((a) => patchAxisTheme(a, c))
  if (typeof axis !== 'object') return axis
  const obj = axis as Record<string, unknown>
  return {
    ...obj,
    nameTextStyle: {
      ...(typeof obj.nameTextStyle === 'object' && obj.nameTextStyle ? obj.nameTextStyle : {}),
      color: (obj.nameTextStyle as { color?: string } | undefined)?.color?.startsWith('#c8')
        ? (obj.nameTextStyle as { color?: string }).color
        : c.label,
    },
    axisLine: {
      ...(typeof obj.axisLine === 'object' && obj.axisLine ? obj.axisLine : {}),
      lineStyle: { color: c.axis },
    },
    splitLine:
      obj.splitLine === false || (obj.splitLine as { show?: boolean } | undefined)?.show === false
        ? obj.splitLine
        : {
            ...(typeof obj.splitLine === 'object' && obj.splitLine ? obj.splitLine : {}),
            lineStyle: { color: c.grid, type: 'dashed' },
          },
    axisLabel: {
      ...(typeof obj.axisLabel === 'object' && obj.axisLabel ? obj.axisLabel : {}),
      color: (obj.axisLabel as { color?: string } | undefined)?.color?.startsWith('#c8') ||
        (obj.axisLabel as { color?: string } | undefined)?.color?.startsWith('#dc')
        ? (obj.axisLabel as { color?: string }).color
        : c.label,
    },
  }
}

function applyOption(raw: EChartsCoreOption) {
  if (!chartInstance.value) return
  const c = resolveThemeColors()
  const base = raw as Record<string, unknown>
  const patched: Record<string, unknown> = {
    ...base,
    backgroundColor: 'transparent',
    animationDuration: 260,
    animationEasing: 'cubicOut',
  }
  if (base.xAxis) patched.xAxis = patchAxisTheme(base.xAxis, c)
  if (base.yAxis) patched.yAxis = patchAxisTheme(base.yAxis, c)
  if (base.legend && typeof base.legend === 'object') {
    patched.legend = {
      ...(base.legend as Record<string, unknown>),
      textStyle: {
        ...((base.legend as { textStyle?: Record<string, unknown> }).textStyle ?? {}),
        color: c.label,
      },
      pageTextStyle: { color: c.label },
    }
  }
  if (base.tooltip && typeof base.tooltip === 'object') {
    patched.tooltip = {
      ...(base.tooltip as Record<string, unknown>),
      backgroundColor: c.tooltipBg,
      borderColor: c.tooltipBorder,
      borderWidth: 1,
      textStyle: {
        ...((base.tooltip as { textStyle?: Record<string, unknown> }).textStyle ?? {}),
        color: c.tooltipInk,
      },
    }
  }
  chartInstance.value.setOption(patched as EChartsCoreOption, { notMerge: true })
}

onMounted(() => {
  if (!container.value) return
  const instance = echarts.init(container.value, undefined, { renderer: 'canvas' })
  chartInstance.value = instance
  applyOption(option)

  instance.on('click', (params) => {
    emit('pointClick', params)
  })

  observer = new ResizeObserver(() => {
    chartInstance.value?.resize()
  })
  observer.observe(container.value)
})

watch(
  () => [option, theme.value] as const,
  ([nextOption]) => {
    applyOption(nextOption)
  },
  { deep: false },
)

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
  chartInstance.value?.dispose()
  chartInstance.value = null
})
</script>

<template>
  <div ref="chartEl" class="chart-host" :style="{ height }" />
</template>

<style scoped>
.chart-host {
  width: 100%;
  min-height: 220px;
}
</style>
