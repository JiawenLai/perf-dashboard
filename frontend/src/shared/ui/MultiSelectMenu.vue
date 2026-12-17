<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, shallowRef, useTemplateRef } from 'vue'
import { Check, ChevronDown, X } from 'lucide-vue-next'

const {
  label,
  options,
  modelValue,
  placeholder = '全部',
} = defineProps<{
  label: string
  options: Array<{ value: string; label: string }>
  modelValue: string[]
  placeholder?: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
}>()

const open = shallowRef(false)
const rootEl = useTemplateRef<HTMLDivElement>('menuRoot')

const selectedSummary = computed(() => {
  if (modelValue.length === 0) return placeholder
  if (modelValue.length === 1) {
    const found = options.find((o) => o.value === modelValue[0])
    return found ? found.label : modelValue[0]
  }
  return `已选 ${modelValue.length} 项`
})

function toggleOption(val: string) {
  const exists = modelValue.includes(val)
  const next = exists ? modelValue.filter((v) => v !== val) : [...modelValue, val]
  emit('update:modelValue', next)
}

function clearSelection() {
  emit('update:modelValue', [])
}

function onDocumentClick(event: MouseEvent) {
  if (!open.value || !rootEl.value) return
  if (!rootEl.value.contains(event.target as Node)) {
    open.value = false
  }
}

onMounted(() => document.addEventListener('click', onDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick))
</script>

<template>
  <div ref="menuRoot" class="relative">
    <div class="mb-1 flex items-center justify-between text-[11px] font-medium text-[var(--ink-muted)]">
      <span>{{ label }}</span>
      <button
        v-if="modelValue.length > 0"
        type="button"
        class="inline-flex items-center gap-0.5 text-[11px] text-[var(--accent-cobalt)] hover:underline"
        @click.stop="clearSelection"
      >
        <X class="h-3 w-3" />
        清空
      </button>
    </div>

    <button
      type="button"
      class="flex w-full items-center justify-between gap-2 rounded-[var(--r-sm)] border px-2.5 py-1.5 text-left text-xs transition-colors"
      :class="
        modelValue.length > 0
          ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)] font-medium text-[var(--ink-primary)]'
          : 'border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--ink-secondary)] hover:border-[var(--border-strong)]'
      "
      @click="open = !open"
    >
      <span class="truncate">{{ selectedSummary }}</span>
      <ChevronDown class="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
    </button>

    <div
      v-if="open"
      class="absolute left-0 right-0 z-30 mt-1 max-h-56 overflow-y-auto rounded-[var(--r-md)] border border-[var(--border-strong)] bg-[var(--bg-surface)] p-1 shadow-lg"
    >
      <div
        v-if="options.length === 0"
        class="px-2 py-2 text-center text-xs text-[var(--ink-muted)]"
      >
        当前范围无可选项
      </div>
      <button
        v-for="opt in options"
        :key="opt.value"
        type="button"
        class="flex w-full items-center justify-between gap-2 rounded px-2 py-1.5 text-left text-xs transition-colors hover:bg-[var(--bg-subtle)]"
        :class="modelValue.includes(opt.value) ? 'bg-[var(--accent-cobalt-soft)]/50 font-medium text-[var(--ink-primary)]' : 'text-[var(--ink-secondary)]'"
        @click="toggleOption(opt.value)"
      >
        <span class="truncate font-mono-num">{{ opt.label }}</span>
        <Check
          v-if="modelValue.includes(opt.value)"
          class="h-3.5 w-3.5 shrink-0 text-[var(--accent-cobalt)]"
        />
      </button>
    </div>
  </div>
</template>
