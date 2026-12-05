/**
 * 评估表单校验（纯函数，不依赖 Element Plus，便于单元测试）
 *
 * 校验规则依据：
 * - 经纬度：WGS84 合法区间
 * - 半径：仅允许看板约定的 500 / 1000 / 3000
 * - 每㎡预算：正数，上限 100000 元/㎡
 * - 权重：至少一个维度大于 0
 */

import { RADIUS_OPTIONS, type ILocationCriteria } from '@/types/location'

/** 经度范围 */
export const LONGITUDE_RANGE = { min: -180, max: 180 } as const
/** 纬度范围 */
export const LATITUDE_RANGE = { min: -90, max: 90 } as const
/** 每㎡预算范围（元） */
export const BUDGET_RANGE = { min: 1, max: 100000 } as const

/** 校验结果：字段 → 错误信息（无错误则该字段不出现在结果中） */
export type ValidationErrors = Record<string, string>

/** 校验单个经度 */
export function validateLongitude(value: number): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '经度必须是数字'
  if (value < LONGITUDE_RANGE.min || value > LONGITUDE_RANGE.max) {
    return `经度需在 ${LONGITUDE_RANGE.min} ~ ${LONGITUDE_RANGE.max} 之间`
  }
  return null
}

/** 校验单个纬度 */
export function validateLatitude(value: number): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '纬度必须是数字'
  if (value < LATITUDE_RANGE.min || value > LATITUDE_RANGE.max) {
    return `纬度需在 ${LATITUDE_RANGE.min} ~ ${LATITUDE_RANGE.max} 之间`
  }
  return null
}

/** 校验评估半径 */
export function validateRadius(value: number): string | null {
  const allowed = RADIUS_OPTIONS as readonly number[]
  if (!allowed.includes(value)) return '半径仅支持 500 / 1000 / 3000 米'
  return null
}

/** 校验每㎡预算 */
export function validateBudget(value: number): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '每㎡预算必须是数字'
  if (value < BUDGET_RANGE.min || value > BUDGET_RANGE.max) {
    return `每㎡预算需在 ${BUDGET_RANGE.min} ~ ${BUDGET_RANGE.max} 元之间`
  }
  return null
}

/** 校验原始权重：至少一个维度大于 0 */
export function validateWeightInputs(weights: Record<string, number>): string | null {
  const values = Object.values(weights)
  if (values.length === 0) return '请至少配置一个评分维度权重'
  const hasPositive = values.some((value) => typeof value === 'number' && Number.isFinite(value) && value > 0)
  if (!hasPositive) return '至少一个评分维度的权重需大于 0'
  return null
}

/**
 * 校验整张评估表单
 * @returns 有错误时返回错误映射（空对象表示通过）
 */
export function validateCriteria(criteria: ILocationCriteria): ValidationErrors {
  const errors: ValidationErrors = {}

  const longitudeError = validateLongitude(criteria.longitude)
  if (longitudeError) errors.longitude = longitudeError

  const latitudeError = validateLatitude(criteria.latitude)
  if (latitudeError) errors.latitude = latitudeError

  const radiusError = validateRadius(criteria.radius_m)
  if (radiusError) errors.radius_m = radiusError

  const budgetError = validateBudget(criteria.budget_per_sqm)
  if (budgetError) errors.budget_per_sqm = budgetError

  const weightError = validateWeightInputs(criteria.weights)
  if (weightError) errors.weights = weightError

  return errors
}

/** 表单是否通过校验 */
export function isCriteriaValid(criteria: ILocationCriteria): boolean {
  return Object.keys(validateCriteria(criteria)).length === 0
}

/** 半径候选值（供 el-radio-group 使用） */
export const RADIUS_CHOICES: number[] = [...RADIUS_OPTIONS]
