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
import { ApiError, isUnauthorizedCode, unwrapApiEnvelope } from './api-envelope'
import { triggerLoginRedirect } from './auth-redirect'
import { clearToken, getToken } from './token'

/** 请求超时（毫秒）—— 评审问题 11 性能基线：核心接口 ≤ 5s */
export const REQUEST_TIMEOUT = 15000

/**
 * 演示模式开关：默认开启本地演示入口（仅前端行为，不调用后端鉴权接口），
 * 正式部署时在 `.env` 中设置 `VITE_DEMO_AUTH=false` 关闭。
 */
export const DEMO_AUTH_ENABLED = import.meta.env.VITE_DEMO_AUTH !== 'false'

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

    // 401：清除本地令牌并跳转登录（同一请求只处理一次，避免并发重复跳转）
    if (status === 401 && !original?.handledOnce) {
      if (original) original.handledOnce = true
      clearToken()
      ElMessage.warning('登录状态已失效，请重新登录')
      triggerLoginRedirect(currentPath())
    }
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
    if (isUnauthorizedCode(apiError.code)) {
      clearToken()
      triggerLoginRedirect(currentPath())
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
