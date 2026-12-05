/**
 * 路由与守卫
 *
 * - 受保护路由需携带 JWT（本地存储），否则跳转 `/login?redirect=...`
 * - 401 由 `utils/request.ts` 触发，通过 `registerLoginRedirector` 回调跳登录
 */

import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { registerLoginRedirector } from '@/utils/auth-redirect'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    component: () => import('@/layouts/DefaultLayout.vue'),
    children: [
      {
        path: '',
        name: 'home',
        component: () => import('@/views/dashboard/HomeView.vue'),
        meta: { title: '首页', requiresAuth: false },
      },
      {
        path: 'location/evaluate',
        name: 'location-evaluate',
        component: () => import('@/views/location/EvaluateView.vue'),
        meta: { title: '选址评估', requiresAuth: true },
      },
      {
        path: 'location/plans',
        name: 'location-plans',
        component: () => import('@/views/location/PlansView.vue'),
        meta: { title: '方案与对比', requiresAuth: true },
      },
    ],
  },
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/login/LoginView.vue'),
    meta: { title: '登录', requiresAuth: false },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/error/NotFoundView.vue'),
    meta: { title: '页面不存在', requiresAuth: false },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.name === 'login' && auth.isAuthenticated) {
    return { name: 'home' }
  }
  return true
})

router.afterEach((to) => {
  const title = (to.meta.title as string | undefined) ?? ''
  document.title = title ? `${title} · AISSPRO AI智能选址系统` : 'AISSPRO AI智能选址系统'
})

// 401 时由 request 层调用，跳转登录并带上原路径
registerLoginRedirector((redirectPath) => {
  const current = router.currentRoute.value
  if (current.name === 'login') return
  void router.push({ name: 'login', query: { redirect: redirectPath } })
})

export default router
