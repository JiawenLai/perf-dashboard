<script setup lang="ts">
import { computed } from 'vue'
import { formatDeltaPct } from '@/shared/utils/format'

const { pct, improved, suffix = '' } = defineProps<{
  pct: number | null | undefined
  improved: boolean | null | undefined
  suffix?: string
}>()

const display = computed(() => {
  if (pct === null || pct === undefined) return '—'
  if (suffix) {
    const sign = pct > 0 ? '+' : ''
    return `${sign}${pct.toFixed(2)}${suffix}`
  }
  return formatDeltaPct(pct)
})

const styleObj = computed(() => {
  if (improved === true) {
    return { backgroundColor: 'var(--status-pass-soft)', color: 'var(--status-pass)' }
  }
  if (improved === false) {
    return { backgroundColor: 'var(--status-fail-soft)', color: 'var(--status-fail)' }
  }
  return { backgroundColor: 'var(--bg-subtle)', color: 'var(--ink-muted)' }
})
</script>

<template>
  <span
    class="inline-flex items-center rounded px-1.5 py-0.5 font-mono-num text-[11px] font-semibold"
    :style="styleObj"
  >
    {{ display }}
  </span>
</template>
