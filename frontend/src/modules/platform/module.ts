import { LayoutDashboard } from 'lucide-vue-next'
import type { PlatformModule } from '@/core/registry/types'

export const platformModule: PlatformModule = {
  id: 'platform',
  name: '平台工作台',
  description: '平台运行状态、已加载模块总览、指标体系与扩展插槽状态',
  order: 10,
  status: 'active',
  navGroup: {
    id: 'platform',
    label: '平台概览',
    items: [
      {
        id: 'platform-overview',
        label: '平台工作台',
        to: '/platform',
        icon: LayoutDashboard,
        description: '查看平台能力注册表、健康状态与模块入口',
        matchRouteNames: ['platform-overview'],
      },
    ],
  },
  routes: [
    {
      path: '/platform',
      name: 'platform-overview',
      component: () => import('@/modules/platform/views/PlatformOverviewView.vue'),
      meta: {
        moduleId: 'platform',
        title: '平台工作台',
        subtitle: '模块化性能测试平台运行总览与扩展能力',
      },
    },
  ],
}
