/**
 * 统一响应体解包（纯函数，无第三方依赖，可直接单元测试）
 *
 * 契约：`{ "code":200, "message":"操作成功", "data":{...}, "pagination":{...}, "timestamp":"..." }`
 */

import { API_CODE_SUCCESS, type IApiEnvelope } from '@/types/api'
import { isRecord } from './guards'

/** 业务异常：携带后端错误码与提示 */
export class ApiError extends Error {
  readonly code: number

  readonly details?: string

  constructor(code: number, message: string, details?: string) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.details = details
  }
}

/** 业务码是否成功 */
export function isSuccessCode(code: number): boolean {
  return code === API_CODE_SUCCESS
}

/**
 * 后端权限段错误码（与 `04_后端项目` 的 `ErrorCode` 枚举逐值对齐）
 *
 * - 3001 UNAUTHORIZED：未认证或凭证已失效（HTTP 401）→ 前端清令牌并跳登录
 * - 3002 FORBIDDEN：已认证但无权访问该资源（HTTP 403）→ **仅提示，不清令牌、不跳登录**
 * - 3003 RATE_LIMIT_EXCEEDED：请求过于频繁（HTTP 429）→ 仅提示
 *
 * 缺陷（2026-12-05 随 D-003 落地发现）：此前 `isUnauthorizedCode` 把整个 3xxx 段都当成
 * 「鉴权失败」，角色越权（3002）与限流（3003）会导致用户被误登出。
 */
export const ERROR_CODE_UNAUTHORIZED = 3001
export const ERROR_CODE_FORBIDDEN = 3002
export const ERROR_CODE_RATE_LIMIT = 3003

/** 业务码是否表示「未认证 / 凭证已失效」—— 需清令牌并跳转登录 */
export function isUnauthorizedCode(code: number): boolean {
  return code === 401 || code === ERROR_CODE_UNAUTHORIZED
}

/** 业务码是否表示「已认证但无权访问」—— 会话有效，仅提示，不跳转登录 */
export function isForbiddenCode(code: number): boolean {
  return code === 403 || code === ERROR_CODE_FORBIDDEN
}

/** 业务码是否表示限流（防刷） */
export function isRateLimitCode(code: number): boolean {
  return code === 429 || code === ERROR_CODE_RATE_LIMIT
}

export function unwrapApiEnvelope<TData>(body: unknown, guard: (value: unknown) => value is TData): TData
export function unwrapApiEnvelope<TData>(body: unknown): TData
export function unwrapApiEnvelope<TData>(body: unknown, guard?: (value: unknown) => value is TData): TData {
  if (!isRecord(body)) {
    throw new ApiError(-1, '服务端返回的数据格式不正确')
  }

  const code = typeof body.code === 'number' ? body.code : -1
  const message = typeof body.message === 'string' && body.message.length > 0 ? body.message : '请求失败'
  const details = typeof body.details === 'string' ? body.details : undefined

  if (!isSuccessCode(code)) {
    throw new ApiError(code, message, details)
  }

  const { data } = body
  if (guard && !guard(data)) {
    throw new ApiError(code, '服务端返回的数据与接口契约不一致', details)
  }
  return data as TData
}

/** 构造统一响应体（测试与本地开发使用，不用于生产数据） */
export function buildApiEnvelope<TData>(data: TData, message = '操作成功'): IApiEnvelope<TData> {
  return {
    code: API_CODE_SUCCESS,
    message,
    data,
    timestamp: new Date().toISOString(),
  }
}
