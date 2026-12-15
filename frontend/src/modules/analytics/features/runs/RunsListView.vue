<script setup lang="ts">
import { computed, onMounted, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  BookmarkCheck,
  BookmarkPlus,
  CheckCircle2,
  GitCompareArrows,
  Search,
} from 'lucide-vue-next'
import { fetchRuns } from '@/modules/analytics/api/analyticsApi'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import type { RunSummary, SetRunBaselineResponse } from '@/modules/analytics/types/analytics'
import { formatMs, formatThroughput } from '@/shared/utils/format'
import {
  detectRunScenarioTypes,
  formatRunTopologyCn,
  getScenarioMetaByType,
} from '@/modules/analytics/utils/scenario'

const router = useRouter()

const runs = shallowRef<RunSummary[]>([])
const loading = shallowRef(false)
const error = shallowRef<string | null>(null)

type BaselineFilter = 'all' | 'baseline' | 'unmarked'
type TopoFilter = 'all' | 'single' | 'cluster'

const baselineFilter = shallowRef<BaselineFilter>('all')
const topoFilter = shallowRef<TopoFilter>('all')
const keyword = shallowRef('')

const selectedRunIds = shallowRef<string[]>([])
const editingBaselineRun = shallowRef<RunSummary | null>(null)
const noticeMessage = shallowRef<string | null>(null)

async function loadRuns() {
  loading.value = true
  error.value = null
  try {
    const res = await fetchRuns(false)
    runs.value = res.runs
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadRuns()
})

const baselineCount = computed(() => runs.value.filter((r) => r.baseline).length)
const unmarkedCount = computed(() => runs.value.filter((r) => !r.baseline).length)

const filteredRuns = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  return runs.value.filter((r) => {
    if (baselineFilter.value === 'baseline' && !r.baseline) return false
    if (baselineFilter.value === 'unmarked' && r.baseline) return false
    if (topoFilter.value === 'single' && !r.node_counts.every((n) => n === 1)) return false
    if (topoFilter.value === 'cluster' && !r.node_counts.some((n) => n > 1)) return false
    if (q) {
      const hay = [
        r.run_id,
        ...r.versions,
        ...r.models,
        ...r.testcase_ids,
        ...r.token_ratios,
        r.primary_date_version ?? '',
      ]
        .join(' ')
        .toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

function toggleCompareSelection(runId: string) {
  if (selectedRunIds.value.includes(runId)) {
    selectedRunIds.value = selectedRunIds.value.filter((id) => id !== runId)
  } else if (selectedRunIds.value.length < 4) {
    selectedRunIds.value = [...selectedRunIds.value, runId]
  }
}

function goCompareSelected() {
  if (selectedRunIds.value.length < 2) return
  router.push({
    name: 'compare',
    query: { runs: selectedRunIds.value.join(',') },
  })
}

function openRunDetail(runId: string) {
  router.push({ name: 'run-detail', params: { runId } })
}

function baselineLabel(run: RunSummary): string {
  const topo = run.node_counts.every((n) => n === 1) ? '单机' : '集群'
  return `${run.primary_version ?? ''} ${topo}基线`.trim()
}

function sloSummary(run: RunSummary): { text: string; passedAll: boolean } {
  const total = run.slo_pass_count + run.slo_fail_count
  if (total === 0) return { text: `${run.record_count} 条`, passedAll: true }
  return {
    text: `${run.slo_pass_count} / ${total}`,
    passedAll: run.slo_fail_count === 0,
  }
}

async function onBaselineUpdated(res: SetRunBaselineResponse) {
  editingBaselineRun.value = null
  const topo = res.topology === 'single' ? '单机' : '集群'
  if (res.baseline) {
    const replacedText =
      res.replaced_run_ids.length > 0
        ? `（已自动替换原基线：${res.replaced_run_ids.join(', ')}）`
        : ''
    noticeMessage.value = `已将 ${res.run_id} 标注为 ${res.version} ${topo}基线${replacedText}`
  } else {
    noticeMessage.value = `已取消 ${res.run_id} 的基线标记`
  }
  await loadRuns()
  window.setTimeout(() => {
    noticeMessage.value = null
  }, 4500)
}
</script>

<template>
  <div class="space-y-4">
    <!-- Top Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2.5">
        <!-- Baseline Filter -->
        <div class="seg-track inline-flex items-center gap-0.5 text-xs">
          <button
            type="button"
            class="rounded-lg px-3 py-1 font-medium transition-all"
            :class="
              baselineFilter === 'all'
                ? 'bg-white text-[var(--ink-primary)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="baselineFilter = 'all'"
          >
            全部轮次 ({{ runs.length }})
          </button>
          <button
            type="button"
            class="rounded-lg px-3 py-1 font-medium transition-all"
            :class="
              baselineFilter === 'baseline'
                ? 'bg-white text-[var(--accent-amber)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="baselineFilter = 'baseline'"
          >
            已标基线 ({{ baselineCount }})
          </button>
          <button
            type="button"
            class="rounded-lg px-3 py-1 font-medium transition-all"
            :class="
              baselineFilter === 'unmarked'
                ? 'bg-white text-[var(--ink-primary)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="baselineFilter = 'unmarked'"
          >
            普通轮次 ({{ unmarkedCount }})
          </button>
        </div>

        <!-- Topology Filter -->
        <div class="seg-track inline-flex items-center gap-0.5 text-xs">
          <button
            type="button"
            class="rounded-lg px-2.5 py-1 font-medium transition-all"
            :class="
              topoFilter === 'all'
                ? 'bg-white text-[var(--ink-primary)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="topoFilter = 'all'"
          >
            全部形态
          </button>
          <button
            type="button"
            class="rounded-lg px-2.5 py-1 font-medium transition-all"
            :class="
              topoFilter === 'single'
                ? 'bg-white text-[var(--accent-cobalt)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="topoFilter = 'single'"
          >
            单机
          </button>
          <button
            type="button"
            class="rounded-lg px-2.5 py-1 font-medium transition-all"
            :class="
              topoFilter === 'cluster'
                ? 'bg-white text-[var(--accent-cobalt)] shadow-xs'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            "
            @click="topoFilter = 'cluster'"
          >
            集群
          </button>
        </div>

        <!-- Search -->
        <div class="relative">
          <Search
            class="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]"
          />
          <input
            v-model="keyword"
            type="text"
            placeholder="搜索轮次 / 版本 / 模型…"
            class="w-52 rounded-xl border border-[var(--border-hairline)] bg-white py-1.5 pl-8 pr-3 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] shadow-xs focus:border-[var(--accent-cobalt)] focus:outline-none"
          />
        </div>
      </div>

      <!-- Multi-Run Compare Trigger -->
      <div class="flex items-center gap-2">
        <template v-if="selectedRunIds.length >= 2">
          <button
            type="button"
            class="text-xs text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
            @click="selectedRunIds = []"
          >
            清空勾选
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl bg-[var(--ink-primary)] px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition-opacity hover:opacity-90"
            @click="goCompareSelected"
          >
            <GitCompareArrows class="h-3.5 w-3.5" />
            对比所选轮次 ({{ selectedRunIds.length }})
          </button>
        </template>
        <span v-else class="text-xs text-[var(--ink-muted)]">
          勾选 2~4 个轮次可一键发起对比
        </span>
      </div>
    </div>

    <!-- Notice / Error -->
    <div
      v-if="noticeMessage"
      class="flex items-center gap-2 rounded-xl border border-[var(--status-pass)]/30 bg-[var(--status-pass-soft)] px-4 py-2.5 text-xs font-medium text-[var(--status-pass)]"
    >
      <CheckCircle2 class="h-4 w-4 shrink-0" />
      <span>{{ noticeMessage }}</span>
    </div>

    <div
      v-if="error"
      role="alert"
      class="rounded-xl border border-[var(--status-fail)] bg-[var(--status-fail-soft)] px-4 py-3 text-xs text-[var(--status-fail)]"
    >
      加载轮次失败：{{ error }}
    </div>

    <!-- Main Runs Table Card -->
    <section class="bench-panel overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-5 py-3.5">
        <div>
          <h1 class="font-display text-sm font-bold text-[var(--ink-primary)]">
            全部测试轮次 ({{ filteredRuns.length }})
          </h1>
          <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
            点击任意轮次进入该轮完整压测报告；可直接标注/替换版本基线，或勾选多轮发起对比
          </p>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)]/70 text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="w-10 px-4 py-3 text-center">对比</th>
              <th class="px-3 py-3">测试轮次 (run_id)</th>
              <th class="px-3 py-3">版本 / 形态</th>
              <th class="px-3 py-3">基线标注</th>
              <th class="px-3 py-3">覆盖类型 / 输入输出</th>
              <th class="px-3 py-3 text-right">SLO 达标</th>
              <th class="px-3 py-3 text-right">最优 P90 TTFT</th>
              <th class="px-3 py-3 text-right">峰值总吞吐</th>
              <th class="px-5 py-3 text-right">操作</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr v-if="loading && runs.length === 0">
              <td colspan="9" class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]">
                正在加载测试轮次…
              </td>
            </tr>
            <tr v-else-if="filteredRuns.length === 0">
              <td colspan="9" class="px-5 py-12 text-center text-xs text-[var(--ink-muted)]">
                暂无符合条件的测试轮次
              </td>
            </tr>
            <tr
              v-for="run in filteredRuns"
              :key="run.run_id"
              class="group cursor-pointer transition-colors hover:bg-[var(--accent-cobalt-soft)]/30"
              @click="openRunDetail(run.run_id)"
            >
              <!-- Checkbox for compare -->
              <td class="px-4 py-3.5 text-center" @click.stop>
                <input
                  type="checkbox"
                  :checked="selectedRunIds.includes(run.run_id)"
                  :disabled="!selectedRunIds.includes(run.run_id) && selectedRunIds.length >= 4"
                  :aria-label="`勾选 ${run.run_id} 参与对比`"
                  class="h-3.5 w-3.5 cursor-pointer rounded border-[var(--border-strong)] accent-[var(--accent-cobalt)] disabled:cursor-not-allowed disabled:opacity-40"
                  @change="toggleCompareSelection(run.run_id)"
                />
              </td>

              <!-- Run ID & Model -->
              <td class="px-3 py-3.5">
                <div class="font-mono-num text-xs font-bold text-[var(--ink-primary)] group-hover:text-[var(--accent-cobalt)]">
                  {{ run.run_id }}
                </div>
                <div class="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                  {{ run.models.join(', ') || '-' }} · {{ run.primary_date_version ?? '-' }} · {{ run.record_count }} 条记录
                </div>
              </td>

              <!-- Version & Topology -->
              <td class="whitespace-nowrap px-3 py-3.5">
                <span class="font-mono-num font-semibold text-[var(--ink-primary)]">
                  {{ run.primary_version ?? '-' }}
                </span>
                <span class="ml-1.5 rounded-md bg-[var(--bg-canvas)] px-1.5 py-0.5 text-[11px] text-[var(--ink-secondary)]">
                  {{ formatRunTopologyCn(run) }}
                </span>
              </td>

              <!-- Baseline Tag -->
              <td class="whitespace-nowrap px-3 py-3.5">
                <span
                  v-if="run.baseline"
                  class="inline-flex items-center gap-1 rounded-full bg-[var(--accent-amber-soft)] px-2.5 py-0.5 font-mono-num text-[11px] font-semibold text-[var(--accent-amber)]"
                >
                  <BookmarkCheck class="h-3 w-3" />
                  {{ baselineLabel(run) }}
                </span>
                <span v-else class="text-[11px] text-[var(--ink-muted)]">未标注</span>
              </td>

              <!-- Scenario types & Token ratios -->
              <td class="px-3 py-3.5">
                <div class="flex flex-wrap items-center gap-1">
                  <span
                    v-for="st in detectRunScenarioTypes(run)"
                    :key="st"
                    class="rounded px-1.5 py-0.5 text-[10.5px] font-semibold"
                    :style="{
                      backgroundColor: getScenarioMetaByType(st).bg,
                      color: getScenarioMetaByType(st).color,
                    }"
                  >
                    {{ getScenarioMetaByType(st).label }}
                  </span>
                </div>
                <div class="mt-1 font-mono-num text-[10.5px] text-[var(--ink-muted)]">
                  {{ run.token_ratios.join(' / ') || '-' }} · C={{ run.concurrencies.join('/') }}
                </div>
              </td>

              <!-- SLO -->
              <td class="whitespace-nowrap px-3 py-3.5 text-right font-mono-num">
                <span
                  class="rounded-md px-2 py-0.5 text-[11px] font-bold"
                  :style="{
                    backgroundColor: sloSummary(run).passedAll
                      ? 'var(--status-pass-soft)'
                      : 'var(--status-fail-soft)',
                    color: sloSummary(run).passedAll
                      ? 'var(--status-pass)'
                      : 'var(--status-fail)',
                  }"
                >
                  {{ sloSummary(run).text }}
                </span>
              </td>

              <!-- Best P90 TTFT -->
              <td class="whitespace-nowrap px-3 py-3.5 text-right font-mono-num font-semibold text-[var(--ink-primary)]">
                {{ formatMs(run.best_p90_ttft) }}
              </td>

              <!-- Max Throughput -->
              <td class="whitespace-nowrap px-3 py-3.5 text-right font-mono-num font-semibold text-[var(--accent-cobalt)]">
                {{ formatThroughput(run.max_throughput) }}
              </td>

              <!-- Actions -->
              <td class="whitespace-nowrap px-5 py-3.5 text-right" @click.stop>
                <div class="inline-flex items-center gap-1.5">
                  <button
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-medium transition-colors"
                    :class="
                      run.baseline
                        ? 'border-[var(--accent-amber)]/40 bg-[var(--accent-amber-soft)]/50 text-[var(--accent-amber)] hover:bg-[var(--accent-amber-soft)]'
                        : 'border-[var(--border-hairline)] bg-white text-[var(--ink-secondary)] hover:border-[var(--accent-amber)] hover:text-[var(--accent-amber)]'
                    "
                    @click="editingBaselineRun = run"
                  >
                    <BookmarkCheck v-if="run.baseline" class="h-3 w-3" />
                    <BookmarkPlus v-else class="h-3 w-3" />
                    {{ run.baseline ? '取消基线' : '设为基线' }}
                  </button>

                  <button
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg bg-[var(--bg-canvas)] px-2.5 py-1 text-[11px] font-semibold text-[var(--ink-primary)] transition-colors hover:bg-[var(--ink-primary)] hover:text-white"
                    @click="openRunDetail(run.run_id)"
                  >
                    详情
                    <ArrowRight class="h-3 w-3" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <BaselineMarkModal
      :run="editingBaselineRun"
      :all-runs="runs"
      @close="editingBaselineRun = null"
      @updated="onBaselineUpdated"
    />
  </div>
</template>
