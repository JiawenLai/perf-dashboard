<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { NAlert, NButton, NDrawer, NDrawerContent, NEmpty, NSpin, NTag, NTooltip } from 'naive-ui'
import { ArrowUpRight, ChevronDown } from 'lucide-vue-next'
import { fetchRecords } from '@/modules/analytics/api/analyticsApi'
import type { PerfRecord, RunSummary } from '@/modules/analytics/types/analytics'
import { detectRunScenarioTypes, formatDeployModeCn } from '@/modules/analytics/utils/scenario'
import { formatDateTime, formatDuration } from '@/shared/utils/format'
import { createDefaultFilters } from '../explorer/useExplorerState'
import { formatRate, loadProfile, modeName, percent, reportRoute } from './runPresentation'
import CapacityTrend from './CapacityTrend.vue'

const { inspect } = defineProps<{ inspect: RunSummary | null }>()
const emit = defineEmits<{ close: [] }>()
const metric = defineModel<'qps' | 'ttft'>('metric', { required: true })
const records = shallowRef<PerfRecord[]>([])
const loading = shallowRef(false)
const error = shallowRef('')
const retry = shallowRef(0)

watch(
  [() => inspect?.run_id, retry],
  async ([runId], _, onCleanup) => {
    records.value = []
    error.value = ''
    loading.value = !!runId
    if (!runId) return
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    try {
      const response = await fetchRecords(
        { ...createDefaultFilters(), runIds: [runId] },
        controller.signal,
      )
      if (!controller.signal.aborted) records.value = response.records
    } catch (err) {
      if (!controller.signal.aborted) error.value = err instanceof Error ? err.message : String(err)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
  { immediate: true },
)

const standard = computed(() => inspect?.slo?.default)
const routes = computed(() => {
  if (!inspect) return ''
  const names = { direct: '直连', aggregate: '聚合路由', semantic: '语义路由' }
  return detectRunScenarioTypes(inspect)
    .map((key) => names[key])
    .join('、')
})
const peak = computed(() =>
  records.value.reduce<number | null>(
    (max, r) => (r.rps != null && (max == null || r.rps > max) ? r.rps : max),
    null,
  ),
)
const failureSummary = computed(() => {
  let success = 0,
    delay = 0,
    both = 0
  for (const r of records.value) {
    if (r.slo_acg_passed === false && r.slo_success_passed === false) both++
    else if (r.slo_acg_passed === false) delay++
    else if (r.slo_success_passed === false) success++
  }
  const items = []
  if (success) items.push('仅成功率不足 ' + success + ' 个')
  if (delay) items.push('仅网关耗时超标 ' + delay + ' 个')
  if (both) items.push('两项均未达标 ' + both + ' 个')
  return items.join('，')
})
</script>
<template>
  <NDrawer
    :show="!!inspect"
    @update:show="
      (v) => {
        if (!v) emit('close')
      }
    "
    :width="620"
    style="max-width: 100vw; --run-inset: clamp(16px, 4vw, 24px)"
  >
    <NDrawerContent
      v-if="inspect"
      title="轮次信息"
      header-style="padding:16px var(--run-inset)"
      body-content-style="padding:0 var(--run-inset)"
      footer-style="padding:8px var(--run-inset)"
      closable
    >
      <article class="sheet">
        <dl class="result-grid" aria-label="压测结果">
          <div>
            <dt>SLO 达标率</dt>
            <dd :title="inspect.slo_pass_count + ' 个工况达标'">{{ formatRate(inspect) }}</dd>
          </div>
          <div>
            <dt>未达标工况</dt>
            <dd :class="{ warning: inspect.slo_fail_count }">
              <NTooltip v-if="failureSummary">
                <template #trigger>
                  <span tabindex="0">{{ inspect.slo_fail_count }}</span>
                </template>
                {{ failureSummary }}
              </NTooltip>
              <span v-else>
                {{ inspect.slo_pass_count + inspect.slo_fail_count ? inspect.slo_fail_count : '—' }}
              </span>
            </dd>
          </div>
          <div>
            <dt>全轮峰值 QPS</dt>
            <dd>{{ peak?.toFixed(2) ?? '—' }}</dd>
          </div>
        </dl>
        <div v-if="loading" class="grid place-items-center py-20">
          <NSpin aria-label="正在加载工况" />
        </div>
        <NAlert v-else-if="error" type="error" title="工况加载失败" class="my-4">
          {{ error }}
          <NButton text type="primary" @click="retry++">重试</NButton>
        </NAlert>
        <CapacityTrend
          v-else-if="records.length"
          :key="inspect.run_id"
          :records="records"
          v-model:metric="metric"
        />
        <NEmpty v-else description="该轮次暂无工况数据" class="py-10" />
        <section aria-labelledby="slo-heading">
          <h2 id="slo-heading">
            SLO 标准
            <NTag v-if="inspect.slo?.tier" :bordered="false" type="info" size="tiny">
              {{ inspect.slo.tier }}
            </NTag>
          </h2>
          <dl class="facts limits">
            <div>
              <dt>网关耗时 P90</dt>
              <dd>
                {{
                  standard?.p90_acg_overhead_ms == null
                    ? '—'
                    : '≤ ' + standard.p90_acg_overhead_ms + ' ms'
                }}
              </dd>
            </div>
            <div>
              <dt>请求成功率</dt>
              <dd>
                {{
                  standard?.success_rate_min == null ? '—' : '≥ ' + percent(standard.success_rate_min)
                }}
              </dd>
            </div>
          </dl>
        </section>
        <details>
          <summary id="scene-heading">
            压测场景
            <ChevronDown :size="16" aria-hidden="true" />
          </summary>
          <dl class="facts">
            <div>
              <dt>测试方式</dt>
              <dd>{{ modeName(inspect.test_mode) }}</dd>
            </div>
            <div>
              <dt>部署形态</dt>
              <dd>
                <NTag
                  size="small"
                  :bordered="false"
                  :type="inspect.deploy_mode === 'cluster' ? 'info' : 'default'"
                >
                  {{ formatDeployModeCn(inspect.deploy_mode) }}
                </NTag>
              </dd>
            </div>
            <div>
              <dt>输入 / 输出</dt>
              <dd>{{ inspect.token_ratios.join('、') || '—' }}</dd>
            </div>
            <div>
              <dt>并发档位</dt>
              <dd>{{ inspect.concurrencies.join('、') || '—' }}</dd>
            </div>
            <div class="long">
              <dt>负载设置</dt>
              <dd>{{ loadProfile(inspect) || '—' }}</dd>
            </div>
            <div class="long">
              <dt>访问路径</dt>
              <dd>{{ routes || '—' }}</dd>
            </div>
          </dl>
        </details>
        <details>
          <summary id="info-heading">
            基础信息
            <ChevronDown :size="16" aria-hidden="true" />
          </summary>
          <dl class="facts">
            <div>
              <dt>开始时间</dt>
              <dd>{{ formatDateTime(inspect.run_started_at) }}</dd>
            </div>
            <div>
              <dt>持续时间</dt>
              <dd>{{ formatDuration(inspect.duration_s) }}</dd>
            </div>
            <div>
              <dt>版本</dt>
              <dd>{{ inspect.build_info.version }}</dd>
            </div>
            <div>
              <dt>基线</dt>
              <dd>
                <NTag :type="inspect.baseline ? 'warning' : 'default'" size="small" :bordered="false">
                  {{ inspect.baseline ? '是' : '否' }}
                </NTag>
              </dd>
            </div>
            <div class="full">
              <dt>轮次 ID</dt>
              <dd class="font-mono-num run-id">{{ inspect.run_id }}</dd>
            </div>
          </dl>
        </details>
      </article>
      <template #footer>
        <RouterLink class="report" target="_blank" rel="noopener" :to="reportRoute(inspect)">
          查看完整报告
          <ArrowUpRight :size="15" aria-hidden="true" />
        </RouterLink>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>
<style scoped>
.report {
  display: flex;
  align-items: center;
  gap: 3px;
  color: var(--accent-cobalt);
  font-weight: 500;
}
.report:hover {
  text-decoration: underline;
}
dd,
dt {
  margin: 0;
  overflow-wrap: anywhere;
}
.sheet {
  color: var(--ink-primary);
  font: 14px/1.5 var(--font-body);
  font-variant-numeric: tabular-nums;
}
.sheet section {
  padding: 19px 0;
}
.sheet section + section {
  border-top: 1px solid var(--border-hairline);
}
.sheet h2 {
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 0 0 13px;
  font-size: 15px;
  line-height: 1.5;
  font-weight: 650;
}
.result-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  padding: 18px 0;
  margin: 0;
  border: 0;
  border-bottom: 1px solid var(--border-hairline);
  gap: 0;
}
.result-grid > div + div {
  border-left: 1px solid var(--border-hairline);
  padding-left: 22px;
}
.result-grid dt,
.facts dt {
  font-size: 12px;
  color: var(--ink-secondary);
}
.result-grid dd {
  font: 650 26px/1.3 var(--font-display);
  margin-top: 4px;
  letter-spacing: -0.45px;
}
.result-grid .warning {
  color: var(--accent-amber);
}
.sheet details {
  border-top: 1px solid var(--border-hairline);
}
.sheet summary {
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
  font-size: 14px;
  cursor: pointer;
  padding: 16px 0;
}
.sheet summary::-webkit-details-marker {
  display: none;
}
.sheet summary svg {
  color: var(--ink-secondary);
}
.sheet summary:hover {
  color: var(--accent-cobalt);
}
.sheet details[open] svg {
  transform: rotate(180deg);
}
.sheet details .facts {
  padding-bottom: 20px;
}
.facts {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
  gap: 16px 24px;
  margin: 0;
  border: 0;
  padding: 0;
  font-size: inherit;
}
.facts > div {
  min-width: 0;
  display: grid;
  align-content: start;
  gap: 4px;
}
.facts .full {
  grid-column: 1 / -1;
}
.facts dd {
  min-width: 0;
  line-height: 22px;
  color: var(--ink-primary);
  text-wrap: pretty;
}
.facts dd .n-tag {
  vertical-align: top;
}
.facts .run-id {
  font-size: 13px;
  user-select: all;
}
.limits > div {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}
.limits dd {
  font-weight: 550;
  font-size: 13px;
}
.report {
  min-height: 34px;
}
@media (max-width: 619px) {
  .result-grid {
    padding: 15px 0;
  }
  .result-grid > div + div {
    padding-left: 14px;
  }
  .result-grid dd {
    font-size: 22px;
  }
  .limits > div {
    display: grid;
    gap: 3px;
  }
  .facts {
    grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
    gap: 14px 16px;
  }
  .facts .long {
    grid-column: 1 / -1;
  }
  .facts .run-id {
    font-size: 12px;
  }
}
@media (max-width: 370px) {
  .facts dd {
    font-size: 13px;
  }
}
</style>
