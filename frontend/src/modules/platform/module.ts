import { LayoutDashboard } from 'lucide-vue-next'
import type { PlatformModule } from '@/core/registry/types'

export const platformModule: PlatformModule = {
  id: 'platform',
  name: '平台工作台',
  description: '当前版本压测概览、近期轮次与告警',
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
        description: '查看当前版本压测统计、近期轮次与监控状态',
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
        subtitle: '当前版本压测概览',
      },
    },
  ],
}
