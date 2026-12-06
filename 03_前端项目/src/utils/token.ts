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

/**
 * 解析 JWT 载荷中的 `roles` 声明（后端 `JwtService.CLAIM_ROLES = "roles"`）
 *
 * 角色取值 `ADMIN` / `USER`（D-003 裁决：JWT 角色声明 + `@PreAuthorize`）。
 * 令牌是**唯一事实来源**，因此角色直接由令牌派生，不额外落存储。
 *
 * @returns 角色数组；令牌不是合法 JWT / 无 roles 声明 / 解析失败时返回空数组
 */
export function readTokenRoles(token: string | null = getToken()): string[] {
  if (!token || isDemoToken(token)) return []
  const parts = token.split('.')
  if (parts.length !== 3) return []
  const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/')
  const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=')
  try {
    // JWT 载荷是 base64url(UTF-8(JSON))：先还原字节再按 UTF-8 解码，
    // 直接 atob 会得到含中文时的乱码字符串
    const bytes = Uint8Array.from(atob(padded), (char) => char.charCodeAt(0))
    const parsed: unknown = JSON.parse(new TextDecoder().decode(bytes))
    if (!parsed || typeof parsed !== 'object') return []
    const claim = (parsed as { roles?: unknown }).roles
    if (!Array.isArray(claim)) return []
    return claim.filter((role): role is string => typeof role === 'string')
  } catch {
    return []
  }
}

/** 是否具备管理员角色（`DELETE /api/v1/locations/{id}` 仅 ADMIN 可用，D-003 裁决） */
export function hasAdminRole(token: string | null = getToken()): boolean {
  return readTokenRoles(token).some((role) => role.toUpperCase() === 'ADMIN')
}
