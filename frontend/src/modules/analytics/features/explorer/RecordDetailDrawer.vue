<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NDrawer, NDrawerContent, NTag } from 'naive-ui'
import { ChevronLeft, ChevronRight, ExternalLink } from 'lucide-vue-next'
import SloBadge from '@/shared/ui/SloBadge.vue'
import BenchmarkInspectorPane from '@/modules/analytics/features/explorer/BenchmarkInspectorPane.vue'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import {
  formatDeployModeCn,
  formatRouteWithAlgo,
  formatTestModeCn,
} from '@/modules/analytics/utils/scenario'

const { record, siblings = [] } = defineProps<{
  record: PerfRecord | null
  siblings?: PerfRecord[]
}>()

const emit = defineEmits<{
  close: []
  select: [record: PerfRecord]
}>()

const router = useRouter()

function openFullPage() {
  if (!record) return
  emit('close')
  router.push({
    name: 'benchmark-detail',
    params: { runId: record.run_id, benchmarkId: record.benchmark_id },
  })
}

const currentIndex = computed(() => {
  if (!record || siblings.length === 0) return -1
  return siblings.findIndex((r) => r.benchmark_id === record.benchmark_id)
})

const prevRecord = computed(() =>
  currentIndex.value > 0 ? siblings[currentIndex.value - 1] : null,
)
const nextRecord = computed(() =>
  currentIndex.value >= 0 && currentIndex.value < siblings.length - 1
    ? siblings[currentIndex.value + 1]
    : null,
)

function onKeydown(e: KeyboardEvent) {
  if (!record) return
  if (e.key === 'ArrowLeft' && e.altKey && prevRecord.value) {
    emit('select', prevRecord.value)
  } else if (e.key === 'ArrowRight' && e.altKey && nextRecord.value) {
    emit('select', nextRecord.value)
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <NDrawer
    :show="record !== null"
    :width="896"
    placement="right"
    :auto-focus="false"
    style="max-width: 100vw"
    @update:show="(val: boolean) => { if (!val) emit('close') }"
  >
    <NDrawerContent v-if="record" closable :native-scrollbar="false">
      <template #header>
        <div class="flex w-full items-start justify-between gap-3 pr-2">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-1.5">
              <NTag v-if="record.baseline" size="tiny" :bordered="false" type="warning">
                BASELINE
              </NTag>
              <SloBadge :passed="record.slo_passed" :tier="record.slo?.tier" />
              <NTag size="tiny" :bordered="false" class="font-mono-num font-semibold">
                {{ formatRouteWithAlgo(record.access_path, record.router_type, record.router_algorithm) }}
              </NTag>
              <span class="font-mono-num text-xs font-semibold text-[var(--ink-secondary)]">
                {{ record.version }} · {{ formatDeployModeCn(record.deploy_mode) }} · {{ record.token_ratio }} · C={{ record.concurrency }}
              </span>
              <NTag size="tiny" :bordered="true" class="text-[10.5px]">
                {{ formatTestModeCn(record.test_mode) }}
              </NTag>
            </div>
            <div class="mt-1 truncate font-mono-num text-sm font-bold text-[var(--ink-primary)]">
              {{ record.testcase_id }}
            </div>
            <div class="mt-0.5 truncate font-mono-num text-[11px] font-normal text-[var(--ink-muted)]">
              {{ record.run_id }} · {{ record.benchmark_id }}
              <span v-if="record.build_info.git_branch"> · {{ record.build_info.git_branch }}</span>
            </div>
          </div>

          <div class="flex shrink-0 items-center gap-1.5">
            <NButton
              size="tiny"
              secondary
              title="在独立详情页打开（支持分享直链与同场景并发快切）"
              @click="openFullPage"
            >
              <template #icon>
                <ExternalLink class="h-3 w-3" />
              </template>
              独立页面
            </NButton>

            <template v-if="siblings.length > 1 && currentIndex >= 0">
              <NButton
                size="tiny"
                secondary
                :disabled="!prevRecord"
                title="上一个工况点 (Alt+←)"
                @click="prevRecord && emit('select', prevRecord)"
              >
                <template #icon>
                  <ChevronLeft class="h-3.5 w-3.5" />
                </template>
              </NButton>
              <span class="px-1 font-mono-num text-[11px] text-[var(--ink-muted)]">
                {{ currentIndex + 1 }}/{{ siblings.length }}
              </span>
              <NButton
                size="tiny"
                secondary
                :disabled="!nextRecord"
                title="下一个工况点 (Alt+→)"
                @click="nextRecord && emit('select', nextRecord)"
              >
                <template #icon>
                  <ChevronRight class="h-3.5 w-3.5" />
                </template>
              </NButton>
            </template>
          </div>
        </div>
      </template>

      <BenchmarkInspectorPane :record="record" />
    </NDrawerContent>
  </NDrawer>
</template>
