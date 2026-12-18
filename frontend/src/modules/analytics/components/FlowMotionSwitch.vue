<script setup lang="ts">
import { onBeforeUnmount, shallowRef } from 'vue'
import { NSwitch } from 'naive-ui'

const optIn = defineModel<boolean>({ required: true })
const key = 'perf-platform-flow-motion'
const media = window.matchMedia('(prefers-reduced-motion: reduce)')
const reduced = shallowRef(media.matches)

function syncPreference() {
  reduced.value = media.matches
  try {
    optIn.value = reduced.value && localStorage.getItem(key) === 'on'
  } catch {
    optIn.value = false
  }
}

function changePreference(enabled: boolean) {
  optIn.value = enabled
  try {
    if (enabled) localStorage.setItem(key, 'on')
    else localStorage.removeItem(key)
  } catch {
    // Storage may be disabled in managed browsers. Keep the in-page choice.
  }
}

syncPreference()
media.addEventListener('change', syncPreference)
window.addEventListener('storage', syncPreference)
onBeforeUnmount(() => {
  media.removeEventListener('change', syncPreference)
  window.removeEventListener('storage', syncPreference)
})
</script>

<template>
  <span v-if="reduced" class="inline-flex items-center gap-1.5 text-xs text-[var(--ink-secondary)]"
    title="系统已开启减少动态效果。可为工作台压测链路启用动效。">
    链路动效
    <NSwitch size="small" aria-label="链路动效" :value="optIn" @update:value="changePreference" />
  </span>
</template>
