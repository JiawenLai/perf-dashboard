<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NPopover, useMessage } from 'naive-ui'
import { Copy } from 'lucide-vue-next'
import type { BuildInfo } from '@/modules/analytics/types/analytics'
import { formatBuildTime } from '@/shared/utils/format'

const {
  buildInfo,
  fallbackVersion = '',
} = defineProps<{
  buildInfo?: BuildInfo | null
  fallbackVersion?: string | null
}>()

const message = useMessage()

const productInfoPayload = computed(() => ({
  product: buildInfo?.product || 'ACG',
  version: buildInfo?.version ?? fallbackVersion ?? '',
  buildTime: buildInfo?.build_time ?? '',
  gitBranch: buildInfo?.git_branch ?? '',
  gitCommitID: buildInfo?.git_commit_id ?? '',
}))

const displayVersion = computed(() => productInfoPayload.value.version || '—')

async function copyAllProductInfo() {
  try {
    await navigator.clipboard.writeText(JSON.stringify(productInfoPayload.value, null, 2))
    message.success('已一键复制全部产品版本信息（JSON）', { duration: 2200 })
  } catch {
    message.warning('剪贴板不可用，请手动复制', { duration: 2200 })
  }
}
</script>

<template>
  <NPopover trigger="hover" placement="bottom-start" :show-arrow="false" raw>
    <template #trigger>
      <button
        type="button"
        class="group inline-flex cursor-pointer items-center gap-1.5 rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-1 transition-colors hover:border-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt-soft)]"
        @click="copyAllProductInfo"
      >
        <span class="font-mono-num text-sm font-bold text-[var(--ink-primary)] group-hover:text-[var(--accent-cobalt)]">
          {{ productInfoPayload.product }} {{ displayVersion }}
        </span>
        <Copy class="h-3.5 w-3.5 text-[var(--ink-muted)] transition-colors group-hover:text-[var(--accent-cobalt)]" />
      </button>
    </template>

    <div
      class="w-[340px] rounded-[var(--r-lg)] border border-[var(--border-strong)] bg-[var(--bg-surface)] p-3.5 text-xs shadow-lg"
    >
      <div class="flex items-center justify-between border-b border-[var(--border-hairline)] pb-2">
        <span class="font-display font-bold text-[var(--ink-primary)]">产品构建信息</span>
        <NButton size="tiny" type="primary" @click="copyAllProductInfo">
          <template #icon>
            <Copy class="h-3 w-3" />
          </template>
          一键复制全部
        </NButton>
      </div>

      <dl class="mt-2.5 space-y-1.5 font-mono-num text-[11px]">
        <div class="flex justify-between gap-3">
          <dt class="shrink-0 text-[var(--ink-muted)]">product</dt>
          <dd class="truncate font-semibold text-[var(--ink-primary)]">
            {{ productInfoPayload.product }}
          </dd>
        </div>
        <div class="flex justify-between gap-3">
          <dt class="shrink-0 text-[var(--ink-muted)]">version</dt>
          <dd class="truncate font-semibold text-[var(--ink-primary)]">
            {{ productInfoPayload.version || '—' }}
          </dd>
        </div>
        <div class="flex justify-between gap-3">
          <dt class="shrink-0 text-[var(--ink-muted)]">buildTime</dt>
          <dd class="truncate text-[var(--ink-primary)]">
            {{ formatBuildTime(productInfoPayload.buildTime) }}
            <span v-if="productInfoPayload.buildTime" class="text-[10px] text-[var(--ink-muted)]">
              ({{ productInfoPayload.buildTime }})
            </span>
          </dd>
        </div>
        <div class="flex justify-between gap-3">
          <dt class="shrink-0 text-[var(--ink-muted)]">gitBranch</dt>
          <dd class="truncate text-[var(--ink-primary)]">
            {{ productInfoPayload.gitBranch || '—' }}
          </dd>
        </div>
        <div class="flex justify-between gap-3">
          <dt class="shrink-0 text-[var(--ink-muted)]">gitCommitID</dt>
          <dd class="break-all text-right text-[10.5px] text-[var(--ink-secondary)]">
            {{ productInfoPayload.gitCommitID || '—' }}
          </dd>
        </div>
      </dl>
    </div>
  </NPopover>
</template>
