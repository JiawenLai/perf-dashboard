<script setup lang="ts">
const { passed, tier = null } = defineProps<{
  passed: boolean | null
  tier?: string | null
}>()
</script>

<template>
  <span
    v-if="passed === true"
    class="inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-mono-num text-[11px] font-semibold"
    style="background: var(--status-pass-soft); color: var(--status-pass)"
  >
    <span class="h-1.5 w-1.5 rounded-full bg-current" />
    {{ tier ? `${tier} PASS` : 'PASS' }}
  </span>
  <span
    v-else-if="passed === false"
    class="inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-mono-num text-[11px] font-semibold"
    style="background: var(--status-fail-soft); color: var(--status-fail)"
  >
    <span class="h-1.5 w-1.5 rounded-full bg-current" />
    {{ tier ? `${tier} FAIL` : 'FAIL' }}
  </span>
  <span
    v-else
    class="inline-flex items-center rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-mono-num text-[11px] text-[var(--ink-muted)]"
  >
    N/A
  </span>
</template>
