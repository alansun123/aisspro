/**
 * 统一响应体与分页类型
 *
 * 契约来源：`00_项目管理/03_协同看板.md`「契约冻结」→ 统一响应体
 * `{ "code":200, "message":"操作成功", "data":{...}, "pagination":{...}, "timestamp":"ISO8601" }`
 *
 * 错误码分段：1xxx 系统 / 2xxx 业务 / 3xxx 权限 / 4xxx 参数 / 5xxx API
 */

/** 分页信息 */
export interface IPagination {
  page: number
  size: number
  total: number
}

/** 统一响应体 */
export interface IApiEnvelope<TData> {
  code: number
  message: string
  data: TData
  pagination?: IPagination
  timestamp?: string
}

/** 错误响应体（错误码 4xxx 参数错误等） */
export interface IApiErrorBody {
  code: number
  message: string
  details?: string
}

/** 成功业务码 */
export const API_CODE_SUCCESS = 200

/** 鉴权失败业务码 */
export const API_CODE_UNAUTHORIZED = 401
