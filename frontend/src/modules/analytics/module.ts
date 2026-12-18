import { defineAsyncComponent } from 'vue'
import { BookmarkCheck, GitCompareArrows, Layers } from 'lucide-vue-next'
import type { PlatformModule } from '@/core/registry/types'

export const analyticsModule: PlatformModule = {
  id: 'analytics',
  name: '性能看板与基线分析',
  description: '压测轮次列表、单轮指标下钻、版本基线归档及多组曲线对比 Verdict 分析',
  order: 20,
  status: 'active',
  overview: defineAsyncComponent(() => import('./features/overview/AnalyticsOverview.vue')),
  navGroup: {
    id: 'analytics',
    label: '性能分析看板',
    items: [
      {
        id: 'runs',
        label: '测试轮次',
        to: '/',
        icon: Layers,
        description: '浏览压测轮次、下钻轮次报告与标注基线',
        matchRouteNames: ['runs', 'run-detail', 'benchmark-detail'],
      },
      {
        id: 'baselines',
        label: '基线版本',
        to: '/baselines',
        icon: BookmarkCheck,
        description: '查看各版本基线档案与跨版本演进趋势',
        matchRouteNames: ['baselines'],
      },
      {
        id: 'compare',
        label: '轮次对比',
        to: '/compare',
        icon: GitCompareArrows,
        description: '两轮压测（A vs B）全场景多指标对比与逐档明细',
        matchRouteNames: ['compare'],
      },
    ],
  },
  routes: [
    {
      path: '/',
      name: 'runs',
      component: () => import('@/modules/analytics/features/runs/RunsListView.vue'),
      meta: {
        moduleId: 'analytics',
        title: '测试轮次',
        subtitle: '压测轮次总览与版本基线管理',
      },
    },
    {
      path: '/runs/:runId',
      name: 'run-detail',
      component: () => import('@/modules/analytics/features/runs/RunDetailView.vue'),
      meta: {
        moduleId: 'analytics',
        title: '轮次详情',
        subtitle: '单轮压测 SLO 概览、全量明细与趋势分析',
      },
    },
    {
      path: '/runs/:runId/benchmarks/:benchmarkId',
      name: 'benchmark-detail',
      component: () => import('@/modules/analytics/features/runs/BenchmarkDetailView.vue'),
      meta: {
        moduleId: 'analytics',
        title: '并发档位详情',
        subtitle: '单工况点 ACG 两段耗时、10s 时序与单请求 16 点微秒生命周期',
      },
    },
    {
      path: '/baselines',
      name: 'baselines',
      component: () => import('@/modules/analytics/features/baselines/BaselineView.vue'),
      meta: {
        moduleId: 'analytics',
        title: '基线版本',
        subtitle: '官方单节点 / 3节点集群基线档案与跨版本演进',
      },
    },
    {
      path: '/compare',
      name: 'compare',
      component: () => import('@/modules/analytics/features/compare/CompareView.vue'),
      meta: {
        moduleId: 'analytics',
        title: '轮次对比',
        subtitle: '两轮压测（基准 A vs 目标 B）全场景多指标对比与逐档分析',
      },
    },
  ],
}
