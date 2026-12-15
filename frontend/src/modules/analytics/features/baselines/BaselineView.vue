<script setup lang="ts">
import { shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  BookmarkCheck,
  BookmarkPlus,
  BookmarkX,
  CheckCircle2,
  Cpu,
  GitCompareArrows,
  Server,
} from 'lucide-vue-next'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import RecordDetailDrawer from '@/modules/analytics/features/explorer/RecordDetailDrawer.vue'
import type { PerfRecord, RunSummary, SetRunBaselineResponse } from '@/modules/analytics/types/analytics'
import { formatMs, formatThroughput } from '@/shared/utils/format'
import {
  detectRunScenarioTypes,
  formatRunTopologyCn,
  getScenarioMetaByType,
} from '@/modules/analytics/utils/scenario'
import BaselineEvolutionPanel from './BaselineEvolutionPanel.vue'
import { useBaselineArchive, type VersionBaselineSlot } from './useBaselineArchive'

const router = useRouter()
const {
  allRuns,
  baselineRecords,
  versionArchives,
  stats,
  loading,
  error,
  refresh,
} = useBaselineArchive()

const editingBaselineRun = shallowRef<RunSummary | null>(null)
const selectedRecord = shallowRef<PerfRecord | null>(null)
const noticeMessage = shallowRef<string | null>(null)

function openRunDetail(runId: string) {
  router.push({ name: 'run-detail', params: { runId } })
}

function compareWithPrev(slot: VersionBaselineSlot) {
  if (!slot.official || !slot.prevOfficial) return
  router.push({
    name: 'compare',
    query: { runs: `${slot.prevOfficial.run_id},${slot.official.run_id}` },
  })
}

function sloBadge(run: RunSummary): { text: string; passedAll: boolean } {
  const total = run.slo_pass_count + run.slo_fail_count
  if (total === 0) return { text: `${run.record_count} 条`, passedAll: true }
  return {
    text: `${run.slo_pass_count}/${total} 达标`,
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
    noticeMessage.value = `已将 ${res.run_id} 设为 ${res.version} ${topo}基线${replacedText}`
  } else {
    noticeMessage.value = `已取消 ${res.run_id} 的基线标记`
  }
  await refresh()
  window.setTimeout(() => {
    noticeMessage.value = null
  }, 4500)
}
</script>

<template>
  <div class="space-y-5">
    <!-- Top Summary Banner -->
    <section class="verdict-banner px-5 py-4" :class="{ 'opacity-65': loading }">
      <div class="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div class="flex items-center gap-2">
            <BookmarkCheck class="h-5 w-5 text-[var(--accent-amber)]" />
            <h1 class="font-display text-lg font-bold tracking-tight text-[var(--ink-primary)]">
              版本基线档案
            </h1>
          </div>
          <p class="mt-1 text-xs text-[var(--ink-secondary)]">
            每个产品版本维护「单机基线」与「集群基线」官方槽位；标注后自动纳入下方跨版本性能演进趋势
          </p>
        </div>

        <div class="grid grid-cols-3 gap-2.5 lg:shrink-0">
          <div class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5">
            <div class="text-[11px] text-[var(--ink-muted)]">已建档版本</div>
            <div class="mt-0.5 font-mono-num text-lg font-bold text-[var(--ink-primary)]">
              {{ stats.archivedVersions }}
              <span class="text-xs font-normal text-[var(--ink-muted)]">/ {{ stats.totalVersions }}</span>
            </div>
          </div>
          <div class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5">
            <div class="text-[11px] text-[var(--ink-muted)]">单机基线</div>
            <div class="mt-0.5 font-mono-num text-lg font-bold text-[var(--accent-cobalt)]">
              {{ stats.singleCount }}
            </div>
          </div>
          <div class="rounded-xl border border-[var(--border-hairline)] bg-white px-3.5 py-2.5">
            <div class="text-[11px] text-[var(--ink-muted)]">集群基线</div>
            <div class="mt-0.5 font-mono-num text-lg font-bold text-[var(--accent-violet)]">
              {{ stats.clusterCount }}
            </div>
          </div>
        </div>
      </div>
    </section>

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
      加载基线档案失败：{{ error }}
    </div>

    <!-- Section 1: Per-Version Baseline Archive Cards -->
    <section class="space-y-3">
      <div
        v-if="!loading && versionArchives.length === 0"
        class="bench-panel px-5 py-12 text-center text-xs text-[var(--ink-muted)]"
      >
        暂无压测版本数据
      </div>

      <article
        v-for="verItem in versionArchives"
        :key="verItem.version"
        class="bench-panel overflow-hidden"
      >
        <!-- Version Header -->
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)]/55 px-5 py-3">
          <div class="flex items-center gap-2.5">
            <span class="font-mono-num text-base font-bold text-[var(--ink-primary)]">
              {{ verItem.version }}
            </span>
            <span
              v-if="verItem.completeness === 'complete'"
              class="rounded-full bg-[var(--status-pass-soft)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--status-pass)]"
            >
              单机 + 集群基线齐备
            </span>
            <span
              v-else-if="verItem.completeness === 'partial'"
              class="rounded-full bg-[var(--accent-amber-soft)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--accent-amber)]"
            >
              部分基线已标注
            </span>
            <span
              v-else
              class="rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[11px] font-medium text-[var(--ink-muted)]"
            >
              待标注基线
            </span>
          </div>
        </div>

        <!-- 2 Side-by-Side Slots: Single Instance vs Cluster -->
        <div class="grid grid-cols-1 gap-4 p-5 lg:grid-cols-2">
          <!-- Slot Renderer (Single & Cluster) -->
          <div
            v-for="slotDef in [
              { key: 'single', label: '单机基线 (1N)', icon: Cpu, slot: verItem.single },
              { key: 'cluster', label: '集群基线 (Multi-N)', icon: Server, slot: verItem.cluster },
            ]"
            :key="slotDef.key"
            class="flex flex-col justify-between rounded-xl border p-4 transition-all"
            :class="
              slotDef.slot.official
                ? 'border-[var(--border-hairline)] bg-white shadow-xs'
                : 'border-dashed border-[var(--border-strong)] bg-[var(--bg-canvas)]/45'
            "
          >
            <!-- Official Baseline Present -->
            <template v-if="slotDef.slot.official">
              <div>
                <div class="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div class="flex items-center gap-1.5">
                      <component
                        :is="slotDef.icon"
                        class="h-3.5 w-3.5 text-[var(--accent-cobalt)]"
                      />
                      <span class="text-xs font-bold text-[var(--ink-primary)]">
                        {{ slotDef.label }}
                      </span>
                      <span class="rounded bg-[var(--accent-amber-soft)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--accent-amber)]">
                        官方基线
                      </span>
                    </div>
                    <div class="mt-1 font-mono-num text-xs font-semibold text-[var(--ink-secondary)]">
                      {{ slotDef.slot.official.run_id }}
                      <span class="font-normal text-[var(--ink-muted)]">
                        · {{ formatRunTopologyCn(slotDef.slot.official) }} · {{ slotDef.slot.official.primary_date_version ?? '-' }}
                      </span>
                    </div>
                  </div>

                  <span
                    class="rounded-md px-2 py-0.5 font-mono-num text-[11px] font-bold"
                    :style="{
                      backgroundColor: sloBadge(slotDef.slot.official).passedAll
                        ? 'var(--status-pass-soft)'
                        : 'var(--status-fail-soft)',
                      color: sloBadge(slotDef.slot.official).passedAll
                        ? 'var(--status-pass)'
                        : 'var(--status-fail)',
                    }"
                  >
                    {{ sloBadge(slotDef.slot.official).text }}
                  </span>
                </div>

                <!-- Metrics & Scenarios -->
                <div class="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-[var(--bg-canvas)] px-3 py-2.5 text-xs">
                  <div>
                    <div class="text-[10.5px] text-[var(--ink-muted)]">最优 P90 TTFT</div>
                    <div class="mt-0.5 font-mono-num text-sm font-bold text-[var(--ink-primary)]">
                      {{ formatMs(slotDef.slot.official.best_p90_ttft) }}
                    </div>
                  </div>
                  <div>
                    <div class="text-[10.5px] text-[var(--ink-muted)]">峰值总吞吐</div>
                    <div class="mt-0.5 font-mono-num text-sm font-bold text-[var(--accent-cobalt)]">
                      {{ formatThroughput(slotDef.slot.official.max_throughput) }}
                    </div>
                  </div>
                  <div>
                    <div class="text-[10.5px] text-[var(--ink-muted)]">覆盖类型</div>
                    <div class="mt-1 flex flex-wrap gap-1">
                      <span
                        v-for="st in detectRunScenarioTypes(slotDef.slot.official)"
                        :key="st"
                        class="rounded px-1.5 py-0.2 text-[10px] font-semibold"
                        :style="{
                          backgroundColor: getScenarioMetaByType(st).bg,
                          color: getScenarioMetaByType(st).color,
                        }"
                      >
                        {{ getScenarioMetaByType(st).shortLabel }}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Slot Action Bar -->
              <div class="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] pt-2.5 text-xs">
                <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">
                  {{ slotDef.slot.official.models.join(', ') || '-' }} · {{ slotDef.slot.official.token_ratios.join(' / ') }}
                </span>

                <div class="flex flex-wrap items-center gap-1.5">
                  <button
                    v-if="slotDef.slot.prevOfficial"
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg border border-[var(--accent-cobalt)]/35 bg-[var(--accent-cobalt-soft)] px-2.5 py-1 text-[11px] font-semibold text-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt)] hover:text-white"
                    @click="compareWithPrev(slotDef.slot)"
                  >
                    <GitCompareArrows class="h-3 w-3" />
                    对比 {{ slotDef.slot.prevOfficial.primary_version }}
                  </button>

                  <button
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg border border-[var(--border-hairline)] bg-white px-2.5 py-1 text-[11px] font-medium text-[var(--ink-secondary)] hover:border-[var(--status-fail)] hover:text-[var(--status-fail)]"
                    @click="editingBaselineRun = slotDef.slot.official"
                  >
                    <BookmarkX class="h-3 w-3" />
                    取消基线
                  </button>

                  <button
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg bg-[var(--ink-primary)] px-2.5 py-1 text-[11px] font-semibold text-white hover:opacity-90"
                    @click="openRunDetail(slotDef.slot.official!.run_id)"
                  >
                    看报告
                    <ArrowRight class="h-3 w-3" />
                  </button>
                </div>
              </div>
            </template>

            <!-- Empty Slot (Unmarked, shows candidate runs if any!) -->
            <template v-else>
              <div>
                <div class="flex items-center justify-between">
                  <div class="flex items-center gap-1.5">
                    <component
                      :is="slotDef.icon"
                      class="h-3.5 w-3.5 text-[var(--ink-muted)]"
                    />
                    <span class="text-xs font-bold text-[var(--ink-secondary)]">
                      {{ slotDef.label }}
                    </span>
                  </div>
                  <span class="text-[11px] text-[var(--ink-muted)]">暂未标注</span>
                </div>

                <div
                  v-if="slotDef.slot.candidates.length > 0"
                  class="mt-3 space-y-2"
                >
                  <div class="text-[11px] text-[var(--ink-muted)]">
                    本版本已有候选测试轮次，可直接设为基线：
                  </div>
                  <div
                    v-for="cand in slotDef.slot.candidates"
                    :key="cand.run_id"
                    class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border-hairline)] bg-white px-3 py-2 text-xs"
                  >
                    <div class="min-w-0">
                      <div class="truncate font-mono-num font-semibold text-[var(--ink-primary)]">
                        {{ cand.run_id }}
                      </div>
                      <div class="font-mono-num text-[10.5px] text-[var(--ink-muted)]">
                        {{ sloBadge(cand).text }} · {{ formatMs(cand.best_p90_ttft) }} · {{ formatThroughput(cand.max_throughput) }}
                      </div>
                    </div>
                    <div class="flex shrink-0 items-center gap-1.5">
                      <button
                        type="button"
                        class="rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px] font-medium text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                        @click="openRunDetail(cand.run_id)"
                      >
                        详情
                      </button>
                      <button
                        type="button"
                        class="inline-flex items-center gap-1 rounded-lg bg-[var(--ink-primary)] px-2.5 py-1 text-[11px] font-semibold text-white hover:opacity-90"
                        @click="editingBaselineRun = cand"
                      >
                        <BookmarkPlus class="h-3 w-3" />
                        设为基线
                      </button>
                    </div>
                  </div>
                </div>

                <div
                  v-else
                  class="mt-4 text-center text-xs text-[var(--ink-muted)]"
                >
                  暂无 {{ verItem.version }} 的{{ slotDef.key === 'single' ? '单机' : '集群' }}压测记录
                </div>
              </div>
            </template>
          </div>
        </div>
      </article>
    </section>

    <!-- Section 2: Cross-Version Baseline Evolution -->
    <BaselineEvolutionPanel
      :records="baselineRecords"
      @select-record="(r) => (selectedRecord = r)"
    />

    <RecordDetailDrawer
      :record="selectedRecord"
      @close="selectedRecord = null"
    />

    <BaselineMarkModal
      :run="editingBaselineRun"
      :all-runs="allRuns"
      @close="editingBaselineRun = null"
      @updated="onBaselineUpdated"
    />
  </div>
</template>
