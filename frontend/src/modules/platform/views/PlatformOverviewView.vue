<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { NButton } from 'naive-ui'
import {
  ArrowRight,
  Blocks,
  Cpu,
  Database,
  Gauge,
  Puzzle,
  RefreshCw,
  Server,
} from 'lucide-vue-next'
import { registeredModules } from '@/core/registry'
import { usePlatformStore } from '@/core/state/platformStore'

const router = useRouter()
const { health, platformInfo, loading, refreshPlatformState } = usePlatformStore()

const activeFrontendModules = computed(() =>
  registeredModules.filter((m) => m.id !== 'platform'),
)

const metricProfiles = computed(() => platformInfo.value?.metric_profiles ?? [])
const runners = computed(() => platformInfo.value?.runners ?? [])
const backendModules = computed(() => platformInfo.value?.modules ?? [])
</script>

<template>
  <div class="space-y-4">
    <!-- Single-Level Header + Divided Platform KPI Strip -->
    <section class="bench-panel overflow-hidden">
      <div class="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--border-hairline)] px-5 py-4">
        <div class="space-y-1">
          <div class="inline-flex items-center gap-1.5 rounded-[var(--r-sm)] bg-[var(--accent-cobalt-soft)] px-2 py-0.5 text-[11px] font-semibold text-[var(--accent-cobalt)]">
            <Blocks class="h-3.5 w-3.5" />
            模块化性能测试平台底座
          </div>
          <h1 class="font-display text-lg font-bold text-[var(--ink-primary)] sm:text-xl">
            {{ platformInfo?.platform_name ?? 'PerfBench Platform' }}
          </h1>
          <p class="max-w-2xl text-xs leading-relaxed text-[var(--ink-secondary)]">
            后端采用 FastAPI 模块化单体（Core + Modules + EventBus + MetricRegistry + RunnerAdapter + DuckDB Parquet），前端采用微内核 Shell 与模块注册机制，后续扩展压测资产管理（infra）、任务编排与质量门禁均可即插即用。
          </p>
        </div>

        <NButton
          size="small"
          secondary
          :loading="loading"
          @click="refreshPlatformState"
        >
          <template #icon>
            <RefreshCw class="h-3.5 w-3.5" />
          </template>
          刷新状态
        </NButton>
      </div>

      <div class="grid grid-cols-2 divide-y divide-[var(--border-hairline)] sm:grid-cols-4 sm:divide-x sm:divide-y-0">
        <div class="px-5 py-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Database class="h-3.5 w-3.5" />
            结果库状态
          </div>
          <div class="mt-1 flex items-baseline gap-2">
            <span
              class="font-mono-num text-lg font-bold"
              :style="{ color: health?.mongodb_connected ? 'var(--status-pass)' : 'var(--status-fail)' }"
            >
              {{ health?.mongodb_connected ? 'Online' : 'Offline' }}
            </span>
            <span class="font-mono-num text-xs text-[var(--ink-muted)]">
              {{ health?.counts.perf_runs ?? 0 }} 轮 · {{ health?.counts.perf_benchmarks ?? 0 }} 点
            </span>
          </div>
        </div>

        <div class="px-5 py-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Server class="h-3.5 w-3.5" />
            后端已挂载模块
          </div>
          <div class="mt-1 flex items-baseline gap-2">
            <span class="font-mono-num text-lg font-bold text-[var(--ink-primary)]">
              {{ backendModules.length }}
            </span>
            <span class="font-mono-num text-xs text-[var(--ink-muted)]">
              v{{ platformInfo?.version ?? '0.2.0' }}
            </span>
          </div>
        </div>

        <div class="px-5 py-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Gauge class="h-3.5 w-3.5" />
            指标 Profile 体系
          </div>
          <div class="mt-1 flex items-baseline gap-2">
            <span class="font-mono-num text-lg font-bold text-[var(--ink-primary)]">
              {{ metricProfiles.length }}
            </span>
            <span class="text-xs text-[var(--ink-muted)]">已注册</span>
          </div>
        </div>

        <div class="px-5 py-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Cpu class="h-3.5 w-3.5" />
            压测执行器插件
          </div>
          <div class="mt-1 flex items-baseline gap-2">
            <span class="font-mono-num text-lg font-bold text-[var(--ink-primary)]">
              {{ runners.length }}
            </span>
            <span class="text-xs text-[var(--ink-muted)]">
              {{ runners.length > 0 ? '已就绪' : '待接入插件' }}
            </span>
          </div>
        </div>
      </div>
    </section>

    <!-- Registered Business Modules -->
    <section class="bench-panel p-5">
      <div>
        <h2 class="font-display text-sm font-semibold text-[var(--ink-primary)]">已加载功能模块</h2>
        <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
          通过前端模块注册中心与后端 ModuleRegistry 自动装配
        </p>
      </div>

      <div class="mt-4 grid gap-4 md:grid-cols-2">
        <div
          v-for="mod in activeFrontendModules"
          :key="mod.id"
          class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4"
        >
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <span class="font-display text-sm font-semibold text-[var(--ink-primary)]">
                {{ mod.name }}
              </span>
              <span
                class="rounded-[var(--r-sm)] px-2 py-0.5 font-mono-num text-[10px] font-semibold uppercase"
                style="background: var(--status-pass-soft); color: var(--status-pass)"
              >
                {{ mod.status }}
              </span>
            </div>
            <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">
              id: {{ mod.id }}
            </span>
          </div>
          <p class="mt-1.5 text-xs leading-relaxed text-[var(--ink-secondary)]">
            {{ mod.description }}
          </p>
          <div class="mt-3 flex flex-wrap gap-2">
            <NButton
              v-for="item in mod.navGroup.items"
              :key="item.id"
              size="small"
              secondary
              icon-placement="right"
              @click="router.push(item.to)"
            >
              <template #icon>
                <ArrowRight class="h-3 w-3 opacity-60" />
              </template>
              <span class="inline-flex items-center gap-1.5">
                <component :is="item.icon" class="h-3.5 w-3.5" />
                {{ item.label }}
              </span>
            </NButton>
          </div>
        </div>
      </div>
    </section>

    <!-- Metric Profiles & Extension Slots -->
    <div class="grid gap-4 lg:grid-cols-2">
      <section class="bench-panel p-5">
        <div class="flex items-center gap-2">
          <Gauge class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <h2 class="font-display text-sm font-semibold text-[var(--ink-primary)]">指标元信息注册表</h2>
        </div>
        <p class="mt-1 text-xs text-[var(--ink-muted)]">
          对比引擎与 SLO 判定按 Profile 读取指标方向，后续支持扩展 HTTP / 多模态等场景
        </p>

        <div class="mt-4 space-y-3">
          <div
            v-for="profile in metricProfiles"
            :key="profile.id"
            class="rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-3.5"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-semibold text-[var(--ink-primary)]">{{ profile.name }}</span>
              <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">{{ profile.id }}</span>
            </div>
            <p class="mt-1 text-xs text-[var(--ink-secondary)]">{{ profile.description }}</p>
            <div class="mt-2.5 flex flex-wrap gap-1.5">
              <span
                v-for="metric in profile.metrics"
                :key="metric.key"
                class="inline-flex items-center gap-1 rounded-[var(--r-sm)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 py-0.5 font-mono-num text-[11px] text-[var(--ink-secondary)]"
              >
                {{ metric.label }}
                <span class="text-[10px] text-[var(--ink-muted)]">
                  ({{ metric.unit }} · {{ metric.lower_is_better ? '↓优' : '↑优' }})
                </span>
              </span>
            </div>
          </div>
        </div>
      </section>

      <section class="bench-panel p-5">
        <div class="flex items-center gap-2">
          <Puzzle class="h-4 w-4 text-[var(--accent-teal)]" />
          <h2 class="font-display text-sm font-semibold text-[var(--ink-primary)]">平台扩展插槽（Ready）</h2>
        </div>
        <p class="mt-1 text-xs text-[var(--ink-muted)]">
          已预留核心协议与注册入口，后续新功能可直接按模块接入（详见 docs/extending.md）
        </p>

        <ul class="mt-4 space-y-2.5 text-xs">
          <li class="rounded-[var(--r-md)] border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] p-3">
            <div class="font-semibold text-[var(--ink-primary)]">1. 业务域模块（BackendModule + PlatformModule）</div>
            <p class="mt-0.5 text-[var(--ink-secondary)]">
              如压测资产管理（infra）、压测任务编排（execution）、数据入库网关（ingestion）、报告与门禁（reporting）。
            </p>
          </li>
          <li class="rounded-[var(--r-md)] border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] p-3">
            <div class="font-semibold text-[var(--ink-primary)]">2. 压测执行器插件（RunnerAdapter）</div>
            <p class="mt-0.5 text-[var(--ink-secondary)]">
              统一校验、执行与取消协议，可插拔接入 perf-benchmark、vLLM bench、EvalScope 或自定义脚本。
            </p>
          </li>
          <li class="rounded-[var(--r-md)] border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] p-3">
            <div class="font-semibold text-[var(--ink-primary)]">3. 异步事件与实时流（EventBus + useEventStream）</div>
            <p class="mt-0.5 text-[var(--ink-secondary)]">
              后端事件总线已接入基线变更通知，前端已封装 SSE Composable，可直接承接实时压测日志与告警联动。
            </p>
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
