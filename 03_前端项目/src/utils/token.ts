/**
 * JWT 令牌读写
 *
 * 只在前端本地保存访问令牌，不落任何其他凭据（密钥类问题属看板「四·二」第 ③ 类）。
 *
 * 本模块是令牌的**唯一事实来源**：内存 + localStorage 双写，
 * 并通过 `subscribeToken` 把变更广播给 Pinia store，
 * 避免出现「storage 已清空、store 仍是登录态」导致 401 后跳不回登录页的问题。
 */

const TOKEN_KEY = 'aisspro.token'
const DEMO_TOKEN_PREFIX = 'demo-'

type TokenListener = (token: string | null) => void

const listeners = new Set<TokenListener>()

function readStoredToken(): string | null {
  try {
    return typeof window !== 'undefined' ? window.localStorage.getItem(TOKEN_KEY) : null
  } catch {
    return null
  }
}

/** 当前令牌（内存态，模块加载时从 localStorage 恢复） */
let currentToken: string | null = readStoredToken()

/** 读取令牌 */
export function getToken(): string | null {
  return currentToken
}

/** 写入令牌 */
export function setToken(token: string): void {
  currentToken = token
  try {
    if (typeof window !== 'undefined') window.localStorage.setItem(TOKEN_KEY, token)
  } catch {
    /* 忽略存储异常（隐私模式等），不影响主流程 */
  }
  listeners.forEach((listener) => listener(token))
}

/** 清除令牌 */
export function clearToken(): void {
  currentToken = null
  try {
    if (typeof window !== 'undefined') window.localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* ignore */
  }
  listeners.forEach((listener) => listener(null))
}

/**
 * 订阅令牌变化
 * @returns 取消订阅函数
 */
export function subscribeToken(listener: TokenListener): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/** 是否为本地演示令牌（仅用于本地调试，不代表真实鉴权） */
export function isDemoToken(token: string | null = getToken()): boolean {
  return typeof token === 'string' && token.startsWith(DEMO_TOKEN_PREFIX)
}
