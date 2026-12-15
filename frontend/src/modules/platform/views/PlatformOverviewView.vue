<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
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

const { health, platformInfo, loading, refreshPlatformState } = usePlatformStore()

const activeFrontendModules = computed(() =>
  registeredModules.filter((m) => m.id !== 'platform'),
)

const metricProfiles = computed(() => platformInfo.value?.metric_profiles ?? [])
const runners = computed(() => platformInfo.value?.runners ?? [])
const backendModules = computed(() => platformInfo.value?.modules ?? [])
</script>

<template>
  <div class="space-y-5">
    <!-- Hero Summary -->
    <section class="verdict-banner p-5 sm:p-6">
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div class="space-y-1.5">
          <div class="inline-flex items-center gap-2 rounded-full bg-[var(--accent-cobalt-soft)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--accent-cobalt)]">
            <Blocks class="h-3.5 w-3.5" />
            模块化性能测试平台架构
          </div>
          <h1 class="font-display text-xl font-bold tracking-tight text-[var(--ink-primary)] sm:text-2xl">
            {{ platformInfo?.platform_name ?? 'PerfBench Platform' }}
          </h1>
          <p class="max-w-2xl text-xs leading-relaxed text-[var(--ink-secondary)] sm:text-sm">
            后端采用 FastAPI 模块化单体（Core + Modules + EventBus + MetricRegistry + RunnerAdapter），前端采用微内核 Shell 与模块注册机制，后续扩展压测执行、用例资产、CI 门禁与监控模块均可即插即用。
          </p>
        </div>

        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-hairline)] bg-white px-3 py-2 text-xs font-medium text-[var(--ink-secondary)] transition hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)]"
          :disabled="loading"
          @click="refreshPlatformState"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" />
          刷新状态
        </button>
      </div>

      <!-- Platform KPIs -->
      <div class="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div class="rounded-xl border border-[var(--border-hairline)] bg-white/90 p-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Database class="h-3.5 w-3.5" />
            结果库状态
          </div>
          <div class="mt-1.5 flex items-baseline gap-2">
            <span
              class="font-mono-num text-lg font-bold"
              :class="health?.mongodb_connected ? 'text-[var(--status-pass)]' : 'text-[var(--status-fail)]'"
            >
              {{ health?.mongodb_connected ? 'Online' : 'Offline' }}
            </span>
            <span class="font-mono-num text-xs text-[var(--ink-muted)]">
              {{ health?.counts.perf_latency ?? 0 }} 条记录
            </span>
          </div>
        </div>

        <div class="rounded-xl border border-[var(--border-hairline)] bg-white/90 p-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Server class="h-3.5 w-3.5" />
            后端已挂载模块
          </div>
          <div class="mt-1.5 flex items-baseline gap-2">
            <span class="font-mono-num text-lg font-bold text-[var(--ink-primary)]">
              {{ backendModules.length }}
            </span>
            <span class="text-xs text-[var(--ink-muted)]">
              v{{ platformInfo?.version ?? '0.2.0' }}
            </span>
          </div>
        </div>

        <div class="rounded-xl border border-[var(--border-hairline)] bg-white/90 p-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Gauge class="h-3.5 w-3.5" />
            指标 Profile 体系
          </div>
          <div class="mt-1.5 flex items-baseline gap-2">
            <span class="font-mono-num text-lg font-bold text-[var(--ink-primary)]">
              {{ metricProfiles.length }}
            </span>
            <span class="text-xs text-[var(--ink-muted)]">已注册</span>
          </div>
        </div>

        <div class="rounded-xl border border-[var(--border-hairline)] bg-white/90 p-3.5">
          <div class="flex items-center gap-1.5 text-[11px] text-[var(--ink-muted)]">
            <Cpu class="h-3.5 w-3.5" />
            压测执行器插件
          </div>
          <div class="mt-1.5 flex items-baseline gap-2">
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
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-sm font-semibold text-[var(--ink-primary)]">已加载功能模块</h2>
          <p class="mt-0.5 text-xs text-[var(--ink-muted)]">
            通过前端模块注册中心与后端 ModuleRegistry 自动装配
          </p>
        </div>
      </div>

      <div class="mt-4 grid gap-4 md:grid-cols-2">
        <div
          v-for="mod in activeFrontendModules"
          :key="mod.id"
          class="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)]/50 p-4"
        >
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <span class="font-display text-sm font-semibold text-[var(--ink-primary)]">
                {{ mod.name }}
              </span>
              <span class="rounded-md bg-[var(--status-pass-soft)] px-2 py-0.5 font-mono-num text-[10px] font-semibold uppercase text-[var(--status-pass)]">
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
            <RouterLink
              v-for="item in mod.navGroup.items"
              :key="item.id"
              :to="item.to"
              class="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-white px-2.5 py-1.5 text-xs font-medium text-[var(--ink-primary)] transition hover:border-[var(--accent-cobalt)]/40 hover:text-[var(--accent-cobalt)]"
            >
              <component :is="item.icon" class="h-3.5 w-3.5" />
              {{ item.label }}
              <ArrowRight class="h-3 w-3 opacity-60" />
            </RouterLink>
          </div>
        </div>
      </div>
    </section>

    <!-- Metric Profiles & Extension Slots -->
    <div class="grid gap-5 lg:grid-cols-2">
      <section class="bench-panel p-5">
        <div class="flex items-center gap-2">
          <Gauge class="h-4 w-4 text-[var(--accent-cobalt)]" />
          <h2 class="text-sm font-semibold text-[var(--ink-primary)]">指标元信息注册表</h2>
        </div>
        <p class="mt-1 text-xs text-[var(--ink-muted)]">
          对比引擎与 SLO 判定按 Profile 读取指标方向，后续支持扩展 HTTP / 多模态等场景
        </p>

        <div class="mt-4 space-y-3">
          <div
            v-for="profile in metricProfiles"
            :key="profile.id"
            class="rounded-xl border border-[var(--border-hairline)] p-3.5"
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
                class="inline-flex items-center gap-1 rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 font-mono-num text-[11px] text-[var(--ink-secondary)]"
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
          <Puzzle class="h-4 w-4 text-[var(--accent-violet)]" />
          <h2 class="text-sm font-semibold text-[var(--ink-primary)]">平台扩展插槽（Ready）</h2>
        </div>
        <p class="mt-1 text-xs text-[var(--ink-muted)]">
          已预留核心协议与注册入口，后续新功能可直接按模块接入（详见 docs/extending.md）
        </p>

        <ul class="mt-4 space-y-2.5 text-xs">
          <li class="rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-canvas)]/40 p-3">
            <div class="font-semibold text-[var(--ink-primary)]">1. 业务域模块（BackendModule + PlatformModule）</div>
            <p class="mt-0.5 text-[var(--ink-secondary)]">
              如测试资产管理（assets）、压测任务编排（execution）、数据入库网关（ingestion）、报告与门禁（reporting）。
            </p>
          </li>
          <li class="rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-canvas)]/40 p-3">
            <div class="font-semibold text-[var(--ink-primary)]">2. 压测执行器插件（RunnerAdapter）</div>
            <p class="mt-0.5 text-[var(--ink-secondary)]">
              统一校验、执行与取消协议，可插拔接入 vLLM bench、EvalScope、Locust、k6 或自定义脚本。
            </p>
          </li>
          <li class="rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-canvas)]/40 p-3">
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
