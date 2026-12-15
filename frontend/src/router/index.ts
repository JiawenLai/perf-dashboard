import { createRouter, createWebHistory } from 'vue-router'
import { collectModuleRoutes } from '@/core/registry'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    ...collectModuleRoutes(),
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    },
  ],
})
