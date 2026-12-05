/**
 * 运行时类型守卫
 *
 * 用途：Axios 拦截器拿到的响应体本质是 `unknown`，
 * 用守卫收窄到契约类型，**全程不出现 `any` 兜底**。
 *
 * 守卫逻辑与 `00_项目管理/03_协同看板.md`「契约冻结」逐字段对齐。
 */

import {
  BRAND_TYPES,
  DATA_SOURCES,
  DIMENSION_CODES,
  RISK_LEVELS,
  RADIUS_OPTIONS,
  type BrandType,
  type DataSource,
  type DimensionCode,
  type IDimension,
  type IEvaluateRequest,
  type IEvaluateResponse,
  type ILocation,
  type ISavedPlan,
  type IWeights,
  type RadiusOption,
  type RiskLevel,
} from '@/types/location'

/** 是否为普通对象（排除 null / 数组 / Date） */
export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/** 是否为有限数字 */
export function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

/** 是否为非空字符串 */
export function isNonEmptyString(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0
}

/** 品牌业态守卫 */
export function isBrandType(value: unknown): value is BrandType {
  return typeof value === 'string' && (BRAND_TYPES as readonly string[]).includes(value)
}

/** 风险等级守卫 */
export function isRiskLevel(value: unknown): value is RiskLevel {
  return typeof value === 'string' && (RISK_LEVELS as readonly string[]).includes(value)
}

/** 数据来源守卫 */
export function isDataSource(value: unknown): value is DataSource {
  return typeof value === 'string' && (DATA_SOURCES as readonly string[]).includes(value)
}

/** 半径守卫 */
export function isRadiusOption(value: unknown): value is RadiusOption {
  return typeof value === 'number' && (RADIUS_OPTIONS as readonly number[]).includes(value)
}

/** 维度 code 守卫 */
export function isDimensionCode(value: unknown): value is DimensionCode {
  return typeof value === 'string' && (DIMENSION_CODES as readonly string[]).includes(value)
}

/** 权重对象守卫：5 个维度齐全且均为有限非负数 */
export function isWeights(value: unknown): value is IWeights {
  if (!isRecord(value)) return false
  return DIMENSION_CODES.every((code) => {
    const item = value[code]
    return isFiniteNumber(item) && item >= 0
  })
}

/** 单个维度守卫 */
export function isIDimension(value: unknown): value is IDimension {
  if (!isRecord(value)) return false
  return (
    isDimensionCode(value.code) &&
    isNonEmptyString(value.label) &&
    isFiniteNumber(value.score) &&
    isFiniteNumber(value.weight) &&
    isFiniteNumber(value.contribution)
  )
}

/** 候选点位守卫 */
export function isILocation(value: unknown): value is ILocation {
  if (!isRecord(value)) return false
  return (
    isFiniteNumber(value.location_id) &&
    isNonEmptyString(value.name) &&
    isFiniteNumber(value.longitude) &&
    isFiniteNumber(value.latitude) &&
    isFiniteNumber(value.total_score) &&
    Array.isArray(value.dimensions) &&
    value.dimensions.every(isIDimension) &&
    isRiskLevel(value.risk_level) &&
    isDataSource(value.data_source)
  )
}

/** 评估响应守卫 */
export function isIEvaluateResponse(value: unknown): value is IEvaluateResponse {
  if (!isRecord(value)) return false
  return (
    isNonEmptyString(value.evaluation_id) &&
    Array.isArray(value.candidates) &&
    value.candidates.every(isILocation) &&
    isNonEmptyString(value.model_version) &&
    isNonEmptyString(value.data_freshness)
  )
}

/** 评估请求守卫 */
export function isIEvaluateRequest(value: unknown): value is IEvaluateRequest {
  if (!isRecord(value)) return false
  return (
    isBrandType(value.brand_type) &&
    isFiniteNumber(value.longitude) &&
    isFiniteNumber(value.latitude) &&
    isRadiusOption(value.radius_m) &&
    isFiniteNumber(value.budget_per_sqm) &&
    isWeights(value.weights)
  )
}

/** 已保存方案守卫 */
export function isISavedPlan(value: unknown): value is ISavedPlan {
  if (!isRecord(value)) return false
  const baseOk =
    isFiniteNumber(value.id) &&
    isNonEmptyString(value.name) &&
    isFiniteNumber(value.longitude) &&
    isFiniteNumber(value.latitude) &&
    isBrandType(value.brand_type) &&
    isFiniteNumber(value.budget_per_sqm)
  if (!baseOk) return false
  if (value.dimensions !== undefined && !Array.isArray(value.dimensions)) return false
  if (value.dimensions !== undefined && !value.dimensions.every(isIDimension)) return false
  if (value.total_score !== undefined && !isFiniteNumber(value.total_score)) return false
  if (value.risk_level !== undefined && !isRiskLevel(value.risk_level)) return false
  if (value.data_source !== undefined && !isDataSource(value.data_source)) return false
  return true
}

/** 已保存方案数组守卫 */
export function isISavedPlanArray(value: unknown): value is ISavedPlan[] {
  return Array.isArray(value) && value.every(isISavedPlan)
}
