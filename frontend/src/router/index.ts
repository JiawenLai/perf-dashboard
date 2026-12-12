import { createRouter, createWebHistory } from 'vue-router'
import CompareView from '@/features/compare/CompareView.vue'
import ExplorerView from '@/features/explorer/ExplorerView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'explorer',
      component: ExplorerView,
    },
    {
      path: '/compare',
      name: 'compare',
      component: CompareView,
    },
  ],
})
