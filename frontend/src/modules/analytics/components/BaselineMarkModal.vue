<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { AlertTriangle, BookmarkCheck, BookmarkX, X } from 'lucide-vue-next'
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

const isSingle = computed(() => Boolean(run && run.node_counts.every((n) => n === 1)))
const topoLabel = computed(() => (run ? formatRunTopologyCn(run) : ''))
const runVersion = computed(() => run?.primary_version?.trim() ?? '')

const conflictRuns = computed(() => {
  if (!run || !runVersion.value) return []
  return allRuns.filter((r) => {
    if (r.run_id === run.run_id) return false
    if (!r.baseline) return false
    if (!r.versions.includes(runVersion.value)) return false
    const rIsSingle = r.node_counts.every((n) => n === 1)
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
  <Teleport to="body">
    <div
      v-if="run"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
      @click.self="emit('close')"
    >
      <div class="w-full max-w-md rounded-2xl border border-[var(--border-hairline)] bg-white p-5 shadow-2xl">
        <!-- Header -->
        <div class="flex items-start justify-between gap-3">
          <div class="flex items-center gap-2">
            <div
              class="flex h-8 w-8 items-center justify-center rounded-xl"
              :class="
                run.baseline
                  ? 'bg-[var(--accent-amber-soft)] text-[var(--accent-amber)]'
                  : 'bg-[var(--accent-cobalt-soft)] text-[var(--accent-cobalt)]'
              "
            >
              <BookmarkCheck class="h-4 w-4" />
            </div>
            <div>
              <h3 class="font-display text-sm font-bold text-[var(--ink-primary)]">
                {{ run.baseline ? '取消基线标注' : '设为版本基线' }}
              </h3>
              <p class="font-mono-num text-[11px] text-[var(--ink-muted)]">
                {{ run.run_id }} · {{ run.record_count }} 条记录
              </p>
            </div>
          </div>
          <button
            type="button"
            class="rounded-lg p-1 text-[var(--ink-muted)] hover:bg-[var(--bg-canvas)] hover:text-[var(--ink-primary)]"
            @click="emit('close')"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <!-- Body -->
        <div class="mt-4 space-y-3 text-xs">
          <!-- Locked Version + Topology Info -->
          <div class="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3.5 py-3">
            <div class="flex items-center justify-between">
              <span class="text-[var(--ink-muted)]">归属基线槽位</span>
              <span class="font-mono-num font-bold text-[var(--ink-primary)]">
                {{ runVersion || '未记录版本' }} · {{ topoLabel }}基线
              </span>
            </div>
            <p class="mt-1.5 text-[11px] text-[var(--ink-muted)]">
              仅更新数据库中的 <code class="font-mono-num font-semibold text-[var(--ink-secondary)]">baseline</code> 字段，不修改原始版本号与压测指标。
            </p>
          </div>

          <!-- Already baseline -->
          <div
            v-if="run.baseline"
            class="rounded-xl border border-[var(--accent-amber)]/35 bg-[var(--accent-amber-soft)]/50 px-3.5 py-2.5 text-[var(--accent-amber)]"
          >
            确认取消后，本轮记录的 <code class="font-mono-num font-semibold">baseline</code> 将恢复为
            <code class="font-mono-num font-semibold">false</code>，不再出现在「基线版本」视图中（历史测试数据完整保留）。
          </div>

          <!-- Not baseline yet: missing version error -->
          <div
            v-else-if="!runVersion"
            class="rounded-xl border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-3.5 py-2.5 text-[var(--status-fail)]"
          >
            该轮次缺少 <code class="font-mono-num font-semibold">version</code> 字段，无法标注为版本基线。
          </div>

          <!-- Not baseline yet: conflict warning -->
          <div
            v-else-if="conflictRuns.length > 0"
            class="flex items-start gap-2 rounded-xl border border-[var(--accent-amber)]/40 bg-[var(--accent-amber-soft)]/60 px-3 py-2.5 text-[11.5px] text-[var(--accent-amber)]"
          >
            <AlertTriangle class="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <strong class="font-mono-num">{{ runVersion }} {{ topoLabel }}</strong>
              当前已有基线
              <strong class="font-mono-num">{{ conflictRuns.map((r) => r.run_id).join(', ') }}</strong>，
              确认后将<strong>自动替换覆盖</strong>其基线标记。
            </div>
          </div>

          <div
            v-if="error"
            role="alert"
            class="rounded-xl border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-3 py-2 text-[var(--status-fail)]"
          >
            {{ error }}
          </div>
        </div>

        <!-- Footer -->
        <div class="mt-5 flex items-center justify-end gap-2 border-t border-[var(--border-hairline)] pt-3.5">
          <button
            type="button"
            class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-1.5 text-xs font-medium text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
            @click="emit('close')"
          >
            关闭
          </button>

          <button
            v-if="run.baseline"
            type="button"
            :disabled="submitting"
            class="inline-flex items-center gap-1.5 rounded-xl bg-[var(--status-fail)] px-4 py-1.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-50"
            @click="handleCancelBaseline"
          >
            <BookmarkX class="h-3.5 w-3.5" />
            {{ submitting ? '处理中…' : '确认取消基线' }}
          </button>

          <button
            v-else
            type="button"
            :disabled="submitting || !runVersion"
            class="inline-flex items-center gap-1.5 rounded-xl bg-[var(--ink-primary)] px-4 py-1.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-45"
            @click="handleSetBaseline"
          >
            <BookmarkCheck class="h-3.5 w-3.5" />
            {{
              submitting
                ? '保存中…'
                : conflictRuns.length > 0
                  ? `替换设为 ${runVersion} 基线`
                  : `设为 ${runVersion} 基线`
            }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
