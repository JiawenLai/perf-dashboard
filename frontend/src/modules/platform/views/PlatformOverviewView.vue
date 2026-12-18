<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { NButton, NEmpty, NSkeleton } from 'naive-ui'
import { registeredModules } from '@/core/registry'
import { usePlatformStore } from '@/core/state/platformStore'

const { platformInfo, loading, refreshHealth, refreshPlatformState } = usePlatformStore()

let healthTimer: number | undefined
function checkHealth() {
  if (!document.hidden) void refreshHealth()
}

onMounted(() => {
  healthTimer = window.setInterval(checkHealth, 30_000)
  document.addEventListener('visibilitychange', checkHealth)
})
onBeforeUnmount(() => {
  window.clearInterval(healthTimer)
  document.removeEventListener('visibilitychange', checkHealth)
})

const overviewModules = computed(() =>
  registeredModules.filter((mod) =>
    mod.overview && platformInfo.value?.modules.some((backend) => backend.id === mod.id),
  ),
)
</script>

<template>
  <div class="space-y-4">
    <NSkeleton v-if="loading && !platformInfo" height="320px" />
    <NEmpty v-else-if="!platformInfo" description="工作台加载失败" class="bench-panel py-8">
      <template #extra>
        <NButton size="small" @click="refreshPlatformState">重新加载</NButton>
      </template>
    </NEmpty>
    <NEmpty v-else-if="!overviewModules.length" description="暂无可用的业务概览" class="bench-panel py-8" />
    <component v-for="mod in overviewModules" :key="mod.id" :is="mod.overview" />
  </div>
</template>
