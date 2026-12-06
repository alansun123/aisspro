/**
 * 登录态 Store
 *
 * 令牌只保存在 localStorage + 内存（见 utils/token.ts），不落任何其他凭据。
 * 通过 `subscribeToken` 与 utils/token.ts 保持同步，
 * 保证 401 清除令牌后路由守卫立即回到未登录态。
 */

import { computed, onScopeDispose, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  clearToken,
  getToken,
  hasAdminRole,
  isDemoToken,
  readTokenRoles,
  setToken,
  subscribeToken,
} from '@/utils/token'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(getToken())
  const isAuthenticated = computed(() => Boolean(token.value))
  /** 是否为本地演示会话（仅本地调试用） */
  const isDemo = computed(() => isDemoToken(token.value))
  /** 当前令牌携带的角色（后端 JWT `roles` 声明，取值 ADMIN / USER） */
  const roles = computed<string[]>(() => readTokenRoles(token.value))
  /** 是否具备管理员角色 —— 破坏性操作（取消收藏）后端已收敛为 ADMIN-only */
  const isAdmin = computed(() => hasAdminRole(token.value))

  // 令牌被 request 层清除（如 401）时同步登录态
  const stopWatching = subscribeToken((value) => {
    token.value = value
  })
  onScopeDispose(stopWatching)

  function setAuthToken(value: string): void {
    token.value = value
    setToken(value)
  }

  function logout(): void {
    token.value = null
    clearToken()
  }

  /** 进入本地演示会话（不调用后端鉴权接口） */
  function enableDemoSession(): void {
    setAuthToken('demo-local-session')
  }

  return { token, isAuthenticated, isDemo, roles, isAdmin, setAuthToken, logout, enableDemoSession }
})
