/**
 * Axios 请求封装
 *
 * 职责：
 * 1. 解包统一响应体 `{ code, message, data }` —— 直接把 `data` 抛给调用方；
 * 2. 注入 JWT（`Authorization: Bearer <token>`）；
 * 3. 401 → 清除本地令牌并跳转登录页；
 * 4. 统一错误提示（Element Plus Message）。
 *
 * 硬性约束：接口地址与密钥一律来自 `.env`，不得硬编码；
 * 所有请求 / 响应都必须带 TypeScript 类型，禁止 `any` 兜底。
 */

import axios, { type AxiosError, type AxiosInstance, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import { ApiError, isForbiddenCode, isUnauthorizedCode, unwrapApiEnvelope } from './api-envelope'
import { triggerLoginRedirect } from './auth-redirect'
import { clearToken, getToken } from './token'

/** 请求超时（毫秒）—— 评审问题 11 性能基线：核心接口 ≤ 5s */
export const REQUEST_TIMEOUT = 15000

/**
 * 演示模式开关（Chief 裁决 2026-12-05，见 `00_项目管理/03_协同看板.md` D-004 行）：
 *
 * | `VITE_DEMO_AUTH` | 本地开发（`vite dev`） | 生产构建 / CI |
 * | ---------------- | ---------------------- | ------------- |
 * | 未设置           | **true**（默认开启）   | false         |
 * | `true`           | true                   | true          |
 * | `false`          | **false**              | **false**     |
 *
 * 规则：**显式 `false` 优先级最高**，因此 CI 与生产 compose 只需显式置 `false` 即可关闭；
 * 未设置时跟随构建模式（本地开发默认 true，生产构建默认 false）。
 *
 * 注意：演示模式用本地占位令牌绕过后端鉴权，会掩盖真实鉴权链路的问题
 * （缺陷 D-004 即曾被演示模式掩盖）。**联调与验收环境必须显式置 `VITE_DEMO_AUTH=false`**。
 */
const rawDemoAuth = import.meta.env.VITE_DEMO_AUTH

/**
 * 解析演示模式开关：显式 `false` > 显式 `true` > 跟随构建模式（DEV 开 / 生产构建关）。
 *
 * 抽成函数是为了避开 ESLint `no-nested-ternary`（嵌套三元），语义与规则表一一对应。
 */
function resolveDemoAuthEnabled(raw: string | undefined, isDev: boolean): boolean {
  if (raw === 'false') return false
  if (raw === 'true') return true
  return isDev
}

export const DEMO_AUTH_ENABLED = resolveDemoAuthEnabled(rawDemoAuth, import.meta.env.DEV)

/** 登录接口路径（该接口返回 401 属于「账号密码错误」，不是会话失效） */
const LOGIN_PATH = '/api/v1/auth/login'

/** Axios 实例 */
export const http: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: REQUEST_TIMEOUT,
  headers: {
    'Content-Type': 'application/json;charset=UTF-8',
  },
})

/* ------------------------------ 请求拦截器 ------------------------------ */

/* ------------------------------ 当前访问路径 ------------------------------ */

/** 取当前页面路径（401 跳登录时带回原路径） */
function currentPath(): string {
  return typeof window !== 'undefined' ? `${window.location.pathname}${window.location.search}` : '/'
}

/* ------------------------------ 请求拦截器 ------------------------------ */

http.interceptors.request.use(
  (config) => {
    const token = getToken()
    if (token) {
      config.headers.set('Authorization', `Bearer ${token}`)
    }
    return config
  },
  (error: AxiosError) => Promise.reject(error),
)

/* ------------------------------ 响应拦截器 ------------------------------ */

http.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const status = error.response?.status
    const original = error.config as (AxiosRequestConfig & { handledOnce?: boolean }) | undefined
    const isLoginRequest = typeof original?.url === 'string' && original.url.includes(LOGIN_PATH)

    // 401：清除本地令牌并跳转登录（同一请求只处理一次，避免并发重复跳转）
    // 登录接口返回 401 表示「账号或密码错误」，不是会话失效，不做跳转处理
    if (status === 401 && !isLoginRequest && !original?.handledOnce) {
      if (original) original.handledOnce = true
      clearToken()
      ElMessage.warning('登录状态已失效，请重新登录')
      triggerLoginRedirect(currentPath())
    }
    // 403（角色越权 FORBIDDEN 3002）：会话仍然有效，**不得清令牌、不得跳登录**，
    // 错误提示由下方 execute() 统一弹出；详见 utils/api-envelope.ts 的错误码语义。
    return Promise.reject(error)
  },
)

/* -------------------------------- 请求方法 -------------------------------- */

function notify(message: string): void {
  ElMessage.error(message)
}

/**
 * 把 axios / 业务异常统一转换为 `ApiError`，并弹出统一错误提示。
 */
function normalizeError(error: unknown): ApiError {
  if (error instanceof ApiError) return error

  if (axios.isAxiosError(error)) {
    const status = error.response?.status
    const body = error.response?.data as unknown
    const businessCode =
      typeof body === 'object' && body !== null && 'code' in body && typeof body.code === 'number'
        ? body.code
        : undefined
    const businessMessage =
      typeof body === 'object' && body !== null && 'message' in body && typeof body.message === 'string'
        ? body.message
        : undefined

    if (businessCode !== undefined && businessMessage) {
      return new ApiError(businessCode, businessMessage)
    }
    if (status !== undefined) {
      if (status === 403) {
        // 无业务码的 403：角色越权，提示用户但保留会话
        return new ApiError(status, '无权访问该资源（HTTP 403）', error.message)
      }
      return new ApiError(status, `请求失败（HTTP ${status}）`, error.message)
    }
    return new ApiError(-1, '网络异常，请检查后端服务是否已启动', error.message)
  }

  if (error instanceof Error) {
    return new ApiError(-1, error.message)
  }
  return new ApiError(-1, '未知错误')
}

/** 内部执行器：发请求 → 解包统一响应体 → 统一错误处理 */
async function execute<TData>(config: AxiosRequestConfig, guard?: (value: unknown) => value is TData): Promise<TData> {
  try {
    const response = await http.request<unknown>(config)
    const body = response.data
    if (guard) {
      return unwrapApiEnvelope(body, guard)
    }
    return unwrapApiEnvelope(body) as TData
  } catch (error) {
    const apiError = normalizeError(error)
    const isLoginRequest = typeof config.url === 'string' && config.url.includes(LOGIN_PATH)
    if (isUnauthorizedCode(apiError.code) && !isLoginRequest) {
      // 未认证 / 凭证失效（HTTP 401 / 业务码 3001）：清令牌并跳登录
      clearToken()
      triggerLoginRedirect(currentPath())
    } else if (isForbiddenCode(apiError.code)) {
      // 已认证但无权（HTTP 403 / 业务码 3002）：**保留会话**，仅提示，不跳登录
      notify(apiError.message || '无权访问该资源')
      throw apiError
    }
    notify(apiError.message)
    throw apiError
  }
}

/** GET 请求 */
export function get<TData>(
  url: string,
  config?: AxiosRequestConfig,
  guard?: (value: unknown) => value is TData,
): Promise<TData> {
  return execute<TData>({ ...config, url, method: 'GET' }, guard)
}

/** POST 请求 */
export function post<TData>(
  url: string,
  data?: unknown,
  config?: AxiosRequestConfig,
  guard?: (value: unknown) => value is TData,
): Promise<TData> {
  return execute<TData>({ ...config, url, data, method: 'POST' }, guard)
}

/** PUT 请求 */
export function put<TData>(
  url: string,
  data?: unknown,
  config?: AxiosRequestConfig,
  guard?: (value: unknown) => value is TData,
): Promise<TData> {
  return execute<TData>({ ...config, url, data, method: 'PUT' }, guard)
}

/** DELETE 请求 */
export function del<TData>(
  url: string,
  config?: AxiosRequestConfig,
  guard?: (value: unknown) => value is TData,
): Promise<TData> {
  return execute<TData>({ ...config, url, method: 'DELETE' }, guard)
}

export { ApiError }
export default http
