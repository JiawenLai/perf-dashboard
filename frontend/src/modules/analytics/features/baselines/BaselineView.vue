<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NTab,
  NTabs,
  NTag,
  useMessage,
} from 'naive-ui'
import {
  ArrowRight,
  BookmarkCheck,
  BookmarkX,
  Clock,
  Cpu,
  ExternalLink,
  GitCompareArrows,
  Layers,
  Server,
  ShieldCheck,
  TrendingUp,
} from 'lucide-vue-next'
import BaselineMarkModal from '@/modules/analytics/components/BaselineMarkModal.vue'
import BuildInfoPopover from '@/modules/analytics/components/BuildInfoPopover.vue'
import type {
  PerfRecord,
  RunSloPolicy,
  RunSummary,
  SetRunBaselineResponse,
} from '@/modules/analytics/types/analytics'
import { formatBuildTime, formatDateTime, formatDuration } from '@/shared/utils/format'
import {
  detectRunScenarioTypes,
  formatTestModeCn,
  getScenarioMetaByType,
} from '@/modules/analytics/utils/scenario'
import { fetchBaselineEvolution } from '@/modules/analytics/api/analyticsApi'
import BaselineEvolutionPanel from './BaselineEvolutionPanel.vue'
import { useBaselineArchive } from './useBaselineArchive'

type BaselineTab = 'archive' | 'evolution'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const {
  baselineRuns,
  archive,
  loading,
  error,
  refresh,
} = useBaselineArchive()

const activeTab = computed<BaselineTab>(() => route.query.tab === 'evolution' ? 'evolution' : 'archive')
const editingBaselineRun = shallowRef<RunSummary | null>(null)
const evolutionRecords = shallowRef<PerfRecord[]>([])
const evolutionError = shallowRef('')
const evolutionLoading = shallowRef(false)

watch(activeTab, async (tab, _, onCleanup) => {
  evolutionRecords.value = []
  evolutionError.value = ''
  if (tab !== 'evolution') return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  evolutionLoading.value = true
  try {
    const result = await fetchBaselineEvolution(controller.signal)
    if (!controller.signal.aborted) evolutionRecords.value = result.records
  } catch (err) {
    if (!controller.signal.aborted) evolutionError.value = String(err)
  } finally {
    if (!controller.signal.aborted) evolutionLoading.value = false
  }
}, { immediate: true })

function switchTab(tab: BaselineTab) {
  const nextQuery = { ...route.query }
  if (tab === 'archive') delete nextQuery.tab
  else nextQuery.tab = tab
  router.replace({ query: nextQuery })
}

function formatSloBrief(slo: RunSloPolicy | null | undefined): string {
  if (!slo) return '未配置 SLO'
  const parts: string[] = []
  if (slo.default?.p90_acg_overhead_ms !== null && slo.default?.p90_acg_overhead_ms !== undefined) {
    const overrides = Object.entries(slo.by_input ?? {})
      .filter(([, c]) => c?.p90_acg_overhead_ms !== null && c?.p90_acg_overhead_ms !== undefined)
      .map(([k, c]) => `${k.replace(':1K', '')}≤${Math.round(c.p90_acg_overhead_ms!)}ms`)
    const baseText = `过ACG ≤ ${Math.round(slo.default.p90_acg_overhead_ms)}ms`
    parts.push(overrides.length > 0 ? `${baseText} (${overrides.join(' / ')})` : baseText)
  }
  if (slo.default?.success_rate_min !== null && slo.default?.success_rate_min !== undefined) {
    parts.push(`成功率 ≥ ${Number((slo.default.success_rate_min * 100).toFixed(1))}%`)
  }
  return parts.join(' · ') || '未配置 SLO'
}

function formatBuildTriggerLabel(run: RunSummary): string {
  if (run.build_info.build_time) {
    return `构建 ${formatBuildTime(run.build_info.build_time)}`
  }
  if (run.build_info.git_commit_id) {
    return `commit ${run.build_info.git_commit_id.slice(0, 7)}`
  }
  return `${run.build_info.product || 'ACG'} ${run.build_info.version || run.primary_version || ''}`.trim()
}

function openRunDetail(runId: string) {
  router.push({ name: 'run-detail', params: { runId } })
}

function openBenchmarkDetail(rec: PerfRecord) {
  router.push({
    name: 'benchmark-detail',
    params: { runId: rec.run_id, benchmarkId: rec.benchmark_id },
    query: { version: rec.version },
  })
}

function goRunsList(deployMode?: 'single' | 'cluster') {
  const query: Record<string, string> = {}
  if (deployMode) query.deploy_mode = deployMode
  router.push({ name: 'runs', query })
}

async function onBaselineUpdated(res: SetRunBaselineResponse) {
  editingBaselineRun.value = null
  const topo = res.deploy_mode === 'cluster' ? '3节点集群' : '单节点'
  if (res.baseline) {
    const replacedText =
      res.replaced_run_ids.length > 0
        ? `（已自动替换原基线：${res.replaced_run_ids.join(', ')}）`
        : ''
    message.success(`已将 ${res.run_id} 设为 ${res.version} ${topo}基线${replacedText}`, {
      duration: 4500,
    })
  } else {
    message.info(`已取消 ${res.version || res.run_id} ${topo}基线标记`, { duration: 3500 })
  }
  await refresh()
}
</script>

<template>
  <div class="space-y-3.5">
    <!-- Slim Page Header -->
    <section
      class="bench-panel flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 transition-opacity"
      :class="{ 'opacity-70': loading }"
    >
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <BookmarkCheck class="h-4 w-4 shrink-0 text-[var(--accent-amber)]" />
          <h1 class="font-display text-base font-bold text-[var(--ink-primary)]">
            版本基线
          </h1>
          <NTag size="small" :bordered="false" class="font-mono-num">
            {{ route.query.version }}
          </NTag>
          <NTag size="small" :bordered="false" type="default" class="font-mono-num">
            单节点 {{ archive?.single ? 1 : 0 }}
          </NTag>
          <NTag size="small" :bordered="false" type="info" class="font-mono-num">
            3节点集群 {{ archive?.cluster ? 1 : 0 }}
          </NTag>
        </div>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          档案展示当前版本的官方基线，可在测试轮次页新增或更换基线。
        </p>
      </div>

      <NButton size="small" secondary @click="goRunsList()">
        <template #icon>
          <ExternalLink class="h-3.5 w-3.5" />
        </template>
        前往测试轮次
      </NButton>
    </section>

    <NAlert v-if="error" type="error" :bordered="true" title="加载基线档案失败">
      {{ error }}
    </NAlert>

    <!-- Two Crisp Workspace Tabs -->
    <NTabs
      :value="activeTab"
      type="line"
      size="small"
      @update:value="switchTab($event as BaselineTab)"
    >
      <NTab name="archive">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <Layers class="h-3.5 w-3.5" />
          当前版本档案
        </span>
      </NTab>
      <NTab name="evolution">
        <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
          <TrendingUp class="h-3.5 w-3.5" />
          跨版本演进
        </span>
      </NTab>
    </NTabs>

    <!-- TAB 1: Compact Official Baseline Matrix -->
    <section v-if="activeTab === 'archive'" class="bench-panel overflow-hidden">
      <div
        v-if="archive"
        class="flex flex-wrap items-center justify-between gap-2.5 border-b border-[var(--border-hairline)] px-5 py-3"
      >
        <div class="text-xs text-[var(--ink-muted)]">
          当前版本的单节点与 3 节点集群基线，悬浮构建时间可一键复制完整版本信息
        </div>
      </div>

      <!-- Empty State: No Official Baselines Yet -->
      <div
        v-if="!loading && !archive && !error"
        class="flex flex-col items-center justify-center gap-3 px-6 py-14 text-center"
      >
        <div class="text-sm font-semibold text-[var(--ink-primary)]">当前版本尚未标注基线</div>
        <p class="max-w-md text-xs text-[var(--ink-muted)]">
          在测试轮次列表中将任意合格轮次标记为「版本基线」后，该版本将自动沉淀至此处并生成跨版本性能演进趋势。
        </p>
        <NButton size="small" type="primary" @click="goRunsList()">
          前往测试轮次标注基线
          <template #icon>
            <ArrowRight class="h-3.5 w-3.5" />
          </template>
        </NButton>
      </div>

      <!-- Compact 3-Column Version Matrix -->
      <div v-else class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
              <th class="w-[156px] whitespace-nowrap px-5 py-2.5">基线版本</th>
              <th class="min-w-[340px] border-l border-[var(--border-hairline)] px-4 py-2.5">
                <span class="inline-flex items-center gap-1.5">
                  <Cpu class="h-3.5 w-3.5 text-[var(--accent-cobalt)]" />
                  单节点基线 (1N)
                </span>
              </th>
              <th class="min-w-[340px] border-l border-[var(--border-hairline)] px-4 py-2.5">
                <span class="inline-flex items-center gap-1.5">
                  <Server class="h-3.5 w-3.5 text-[var(--accent-teal)]" />
                  3节点集群基线 (3N)
                </span>
              </th>
            </tr>
          </thead>

          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-if="archive"
              class="align-top transition-colors hover:bg-[var(--bg-subtle)]/40"
            >
              <!-- Version Column -->
              <td class="whitespace-nowrap px-5 py-4">
                <div class="font-mono-num text-sm font-bold text-[var(--ink-primary)]">
                  {{ archive.version }}
                </div>
                <div class="mt-1.5">
                  <NTag
                    v-if="archive.single && archive.cluster"
                    size="tiny"
                    type="success"
                    :bordered="false"
                  >
                    1N + 3N 齐备
                  </NTag>
                  <NTag v-else size="tiny" type="warning" :bordered="false">
                    {{ archive.single ? '仅单节点' : '仅3节点集群' }}
                  </NTag>
                </div>
              </td>

              <!-- Single & Cluster Slots -->
              <td
                v-for="slotDef in [
                  { key: 'single' as const, slot: archive.single },
                  { key: 'cluster' as const, slot: archive.cluster },
                ]"
                :key="slotDef.key"
                class="border-l border-[var(--border-hairline)] px-4 py-3.5"
              >
                <template v-if="slotDef.slot">
                  <div class="flex h-full flex-col justify-between gap-2.5">
                    <div class="space-y-2">
                      <!-- Row 1: Build Info Popover + Run Time -->
                      <div class="flex flex-wrap items-center justify-between gap-2">
                        <BuildInfoPopover
                          :build-info="slotDef.slot.build_info"
                          :fallback-version="archive.version"
                          :trigger-label="formatBuildTriggerLabel(slotDef.slot)"
                          compact
                        />

                        <span class="inline-flex items-center gap-1 font-mono-num text-[11px] text-[var(--ink-muted)]">
                          <Clock class="h-3 w-3 shrink-0" />
                          {{ formatDateTime(slotDef.slot.run_started_at) }}
                          <span v-if="slotDef.slot.duration_s">
                            ({{ formatDuration(slotDef.slot.duration_s) }})
                          </span>
                        </span>
                      </div>

                      <!-- Row 2: SLO Policy + Test Mode -->
                      <div class="flex flex-wrap items-center gap-2 text-[11px] text-[var(--ink-secondary)]">
                        <span class="inline-flex items-center gap-1 font-mono-num">
                          <ShieldCheck class="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                          {{ formatSloBrief(slotDef.slot.slo) }}
                        </span>
                        <NTag size="tiny" :bordered="true">
                          {{ formatTestModeCn(slotDef.slot.test_mode) }}
                        </NTag>
                      </div>

                      <!-- Row 3: Covered Routes + Token Ratios -->
                      <div class="flex flex-wrap items-center gap-1.5">
                        <span
                          v-for="st in detectRunScenarioTypes(slotDef.slot)"
                          :key="st"
                          class="rounded-[var(--r-sm)] px-1.5 py-0.5 text-[10.5px] font-semibold"
                          :style="{
                            backgroundColor: getScenarioMetaByType(st).bg,
                            color: getScenarioMetaByType(st).color,
                          }"
                        >
                          {{ getScenarioMetaByType(st).shortLabel }}
                        </span>
                        <span
                          v-if="slotDef.slot.token_ratios.length > 0"
                          class="font-mono-num text-[11px] text-[var(--ink-muted)]"
                        >
                          · {{ slotDef.slot.token_ratios.join(' / ') }}
                        </span>
                      </div>
                    </div>

                    <!-- Row 4: Action Strip -->
                    <div class="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] pt-2">
                      <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">
                        {{ slotDef.slot.record_count }} 个工况点
                      </span>

                      <div class="flex flex-wrap items-center gap-1.5">
                        <NButton
                          size="tiny"
                          secondary
                          @click="router.push({ name: 'compare', query: { b: slotDef.slot.run_id } })"
                        >
                          <template #icon><GitCompareArrows class="h-3 w-3" /></template>
                          对比轮次
                        </NButton>

                        <NButton
                          size="tiny"
                          quaternary
                          type="error"
                          @click="editingBaselineRun = slotDef.slot"
                        >
                          <template #icon>
                            <BookmarkX class="h-3 w-3" />
                          </template>
                          取消基线
                        </NButton>

                        <NButton
                          size="tiny"
                          type="primary"
                          secondary
                          @click="openRunDetail(slotDef.slot!.run_id)"
                        >
                          <span class="inline-flex items-center gap-1">
                            查看报告
                            <ArrowRight class="h-3 w-3" />
                          </span>
                        </NButton>
                      </div>
                    </div>
                  </div>
                </template>

                <!-- Unmarked Slot: Clean Pointer to Runs List -->
                <div
                  v-else
                  class="flex h-full min-h-[92px] flex-col items-center justify-center gap-2 rounded-[var(--r-md)] border border-dashed border-[var(--border-hairline)] bg-[var(--bg-subtle)]/40 px-4 py-4 text-center"
                >
                  <span class="text-xs text-[var(--ink-muted)]">
                    未标注{{ slotDef.key === 'single' ? '单节点' : '3节点集群' }}基线
                  </span>
                  <NButton
                    size="tiny"
                    quaternary
                    type="primary"
                    @click="goRunsList(slotDef.key)"
                  >
                    去测试轮次筛选
                    <template #icon>
                      <ExternalLink class="h-3 w-3" />
                    </template>
                  </NButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 2: Cross-Version Baseline Evolution -->
    <NAlert v-else-if="evolutionError" type="error">{{ evolutionError }}</NAlert>
    <p v-else-if="evolutionLoading" class="py-12 text-center">正在加载跨版本基线…</p>
    <BaselineEvolutionPanel
      v-else
      :records="evolutionRecords"
      @select-record="openBenchmarkDetail"
    />

    <BaselineMarkModal
      :run="editingBaselineRun"
      :all-runs="baselineRuns"
      @close="editingBaselineRun = null"
      @updated="onBaselineUpdated"
    />
  </div>
</template>
