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

/** 业务码是否表示鉴权失败（401 或 3xxx 权限段） */
export function isUnauthorizedCode(code: number): boolean {
  return code === 401 || (code >= 3000 && code < 4000)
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
