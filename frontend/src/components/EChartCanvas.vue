<script setup lang="ts">
import { onBeforeUnmount, onMounted, shallowRef, useTemplateRef, watch } from 'vue'
import * as echarts from 'echarts'
import type { ECharts, EChartsOption } from 'echarts'

const { option, height = '320px' } = defineProps<{
  option: EChartsOption
  height?: string
}>()

const container = useTemplateRef<HTMLDivElement>('chartEl')
const chartInstance = shallowRef<ECharts | null>(null)
let observer: ResizeObserver | null = null

onMounted(() => {
  if (!container.value) return
  const instance = echarts.init(container.value, undefined, { renderer: 'canvas' })
  chartInstance.value = instance
  instance.setOption(option, { notMerge: true })

  observer = new ResizeObserver(() => {
    chartInstance.value?.resize()
  })
  observer.observe(container.value)
})

watch(
  () => option,
  (nextOption) => {
    chartInstance.value?.setOption(nextOption, { notMerge: true })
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
