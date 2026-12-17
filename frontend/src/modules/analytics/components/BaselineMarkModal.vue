<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NAlert, NButton, NModal } from 'naive-ui'
import { BookmarkCheck, BookmarkX } from 'lucide-vue-next'
import { setRunBaseline } from '@/modules/analytics/api/analyticsApi'
import type { RunSummary, SetRunBaselineResponse } from '@/modules/analytics/types/analytics'
import { formatRunTopologyCn } from '@/modules/analytics/utils/scenario'

const { run, allRuns } = defineProps<{
  run: RunSummary | null
  allRuns: RunSummary[]
}>()

const emit = defineEmits<{
  close: []
  updated: [result: SetRunBaselineResponse]
}>()

const submitting = shallowRef(false)
const error = shallowRef<string | null>(null)

watch(
  () => run,
  () => {
    error.value = null
  },
)

const isSingle = computed(() => Boolean(run && run.deploy_mode === 'single'))
const topoLabel = computed(() => (run ? formatRunTopologyCn(run) : ''))
const runVersion = computed(() => run?.primary_version?.trim() ?? '')

const conflictRuns = computed(() => {
  if (!run || !runVersion.value) return []
  return allRuns.filter((r) => {
    if (r.run_id === run.run_id) return false
    if (!r.baseline) return false
    if (r.primary_version !== runVersion.value) return false
    const rIsSingle = r.deploy_mode === 'single'
    return rIsSingle === isSingle.value
  })
})

async function handleSetBaseline() {
  if (!run || !runVersion.value) return
  submitting.value = true
  error.value = null
  try {
    const res = await setRunBaseline(run.run_id, {
      baseline: true,
      replace_existing: true,
    })
    emit('updated', res)
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    submitting.value = false
  }
}

async function handleCancelBaseline() {
  if (!run) return
  submitting.value = true
  error.value = null
  try {
    const res = await setRunBaseline(run.run_id, {
      baseline: false,
    })
    emit('updated', res)
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <NModal
    :show="run !== null"
    preset="card"
    :bordered="true"
    :segmented="{ content: false, footer: 'soft' }"
    class="!w-full !max-w-md"
    @update:show="(val: boolean) => { if (!val) emit('close') }"
  >
    <template #header>
      <div v-if="run" class="flex items-center gap-2.5">
        <div
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--r-md)]"
          :style="
            run.baseline
              ? { backgroundColor: 'var(--accent-amber-soft)', color: 'var(--accent-amber)' }
              : { backgroundColor: 'var(--accent-cobalt-soft)', color: 'var(--accent-cobalt)' }
          "
        >
          <BookmarkCheck class="h-4 w-4" />
        </div>
        <div class="min-w-0">
          <div class="font-display text-sm font-bold text-[var(--ink-primary)]">
            {{ run.baseline ? '取消基线标注' : '设为版本基线' }}
          </div>
          <div class="truncate font-mono-num text-[11px] font-normal text-[var(--ink-muted)]">
            {{ run.run_id }}{{ run.record_count > 0 ? ` · ${run.record_count} 个工况点` : '' }}
          </div>
        </div>
      </div>
    </template>

    <div v-if="run" class="space-y-3 text-xs">
      <div class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-3">
        <div class="flex items-center justify-between">
          <span class="text-[var(--ink-muted)]">归属基线槽位</span>
          <span class="font-mono-num font-bold text-[var(--ink-primary)]">
            {{ runVersion || '未记录版本' }} · {{ topoLabel }}基线
          </span>
        </div>
        <p class="mt-1.5 text-[11px] text-[var(--ink-muted)]">
          仅原子更新 <code class="font-mono-num font-semibold text-[var(--ink-secondary)]">perf_runs.is_baseline</code> 布尔字段，不修改原始版本号与压测指标。
        </p>
      </div>

      <NAlert v-if="run.baseline" type="warning" :show-icon="true">
        确认取消后，本轮的 <code class="font-mono-num font-semibold">is_baseline</code> 将恢复为
        <code class="font-mono-num font-semibold">false</code>，不再出现在「版本基线档案」官方槽位中（历史数据完整保留）。
      </NAlert>

      <NAlert v-else-if="!runVersion" type="error" :show-icon="true">
        该轮次缺少 <code class="font-mono-num font-semibold">build_info.version</code> 字段，无法标注为版本基线。
      </NAlert>

      <NAlert v-else-if="conflictRuns.length > 0" type="warning" :show-icon="true">
        <strong class="font-mono-num">{{ runVersion }} {{ topoLabel }}</strong>
        当前已有基线
        <strong class="font-mono-num">{{ conflictRuns.map((r) => r.run_id).join(', ') }}</strong>，
        确认后将<strong>自动替换覆盖</strong>其基线标记。
      </NAlert>

      <NAlert v-if="error" type="error" :show-icon="true">
        {{ error }}
      </NAlert>
    </div>

    <template #footer>
      <div v-if="run" class="flex items-center justify-end gap-2">
        <NButton size="small" @click="emit('close')">关闭</NButton>

        <NButton
          v-if="run.baseline"
          size="small"
          type="error"
          :loading="submitting"
          @click="handleCancelBaseline"
        >
          <template #icon>
            <BookmarkX class="h-3.5 w-3.5" />
          </template>
          确认取消基线
        </NButton>

        <NButton
          v-else
          size="small"
          type="primary"
          :loading="submitting"
          :disabled="!runVersion"
          @click="handleSetBaseline"
        >
          <template #icon>
            <BookmarkCheck class="h-3.5 w-3.5" />
          </template>
          {{
            conflictRuns.length > 0
              ? `替换设为 ${runVersion} 基线`
              : `设为 ${runVersion} 基线`
          }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>
