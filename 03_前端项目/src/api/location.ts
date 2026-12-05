/**
 * 选址相关接口封装
 *
 * 契约来源：`00_项目管理/03_协同看板.md`「契约冻结」→ 接口 1｜选址评估
 * 路径统一走 `/api/v1/*`，不在此处硬编码域名（由 vite 代理 / VITE_API_BASE_URL 决定）。
 */

import { del, get, post } from '@/utils/request'
import { isIEvaluateResponse, isISavedPlan, isISavedPlanArray } from '@/utils/guards'
import type { IEvaluateRequest, IEvaluateResponse, ISavedPlan, ISavePlanRequest } from '@/types/location'

/** 后端统一前缀 */
export const API_PREFIX = '/api/v1'

/** 方案列表查询参数 */
export interface IPlanQuery {
  page?: number
  size?: number
  keyword?: string
}

export const locationApi = {
  /**
   * 发起选址评估
   * POST /api/v1/locations/evaluate
   */
  async evaluate(payload: IEvaluateRequest): Promise<IEvaluateResponse> {
    return post<IEvaluateResponse>(`${API_PREFIX}/locations/evaluate`, payload, undefined, isIEvaluateResponse)
  },

  /**
   * 保存选址方案（US-025）
   * POST /api/v1/locations
   *
   * 请求体严格对齐后端 `SaveLocationRequest`（5 字段）；
   * 响应为后端 `LocationDetailResponse`（评分嵌套在 `latest_score`）。
   */
  async savePlan(payload: ISavePlanRequest): Promise<ISavedPlan> {
    return post<ISavedPlan>(`${API_PREFIX}/locations`, payload, undefined, isISavedPlan)
  },

  /**
   * 方案列表（US-025）
   * GET /api/v1/locations
   *
   * 后端已实现（@Backend）：分页参数 `page` / `size` / `keyword`，
   * 响应 `data` 为 `LocationDetailResponse[]`（评分内嵌在 `latest_score`），分页信息在统一响应体的 `pagination`。
   */
  async listPlans(query: IPlanQuery = {}): Promise<ISavedPlan[]> {
    return get<ISavedPlan[]>(
      `${API_PREFIX}/locations`,
      { params: { page: query.page ?? 1, size: query.size ?? 20, keyword: query.keyword } },
      isISavedPlanArray,
    )
  },

  /**
   * 方案详情
   * GET /api/v1/locations/{id}
   */
  async getPlan(id: number): Promise<ISavedPlan> {
    return get<ISavedPlan>(`${API_PREFIX}/locations/${id}`, undefined, isISavedPlan)
  },

  /**
   * 取消收藏 / 逻辑删除方案
   * DELETE /api/v1/locations/{id}
   *
   * 后端已实现（@Backend）：逻辑删除（`is_deleted=true`），返回删除前的方案快照。
   * **仅 ADMIN 可用**（D-003 裁决：本期无归属模型，破坏性删除收敛到管理员）；
   * USER 调用返回 HTTP 403 / 业务码 3002，请求层按「权限不足」处理（保留会话，仅提示）。
   */
  async deletePlan(id: number): Promise<void> {
    await del<unknown>(`${API_PREFIX}/locations/${id}`)
  },
}
