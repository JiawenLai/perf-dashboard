<script setup lang="ts">
import type { RunSloPolicy } from '@/modules/analytics/types/analytics'
import { formatRunSlo } from '@/modules/analytics/utils/slo'

const { slo } = defineProps<{ slo: RunSloPolicy | null }>()
</script>

<template>
  <span class="policy">SLO {{ slo?.tier }}　{{ formatRunSlo(slo) }}</span>
</template>

<style scoped>
.policy {
  text-wrap: pretty;
}
@container report (max-width:650px) {
  .policy {
    flex-basis: 100%;
  }
}
</style>
