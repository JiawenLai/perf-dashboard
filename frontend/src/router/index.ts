import { createRouter, createWebHistory } from 'vue-router'
import BaselineView from '@/features/baselines/BaselineView.vue'
import CompareView from '@/features/compare/CompareView.vue'
import RunDetailView from '@/features/runs/RunDetailView.vue'
import RunsListView from '@/features/runs/RunsListView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'runs',
      component: RunsListView,
    },
    {
      path: '/runs/:runId',
      name: 'run-detail',
      component: RunDetailView,
    },
    {
      path: '/baselines',
      name: 'baselines',
      component: BaselineView,
    },
    {
      path: '/compare',
      name: 'compare',
      component: CompareView,
    },
  ],
})
