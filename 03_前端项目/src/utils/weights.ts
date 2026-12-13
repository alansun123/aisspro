/**
 * 评分权重归一化
 *
 * 看板约定：5 个评分维度的权重总和归一化到 1.0（契约 `weights` 对象）。
 * 表单里用户拖动的是「原始权重」（0–100 整数），提交前统一归一化。
 */

import { DIMENSION_CODES, type IWeights } from '@/types/location'

/**
 * 默认权重 —— **表单原始刻度（0–100 整数）**
 *
 * 表单滑块使用 0–100 的整数刻度，提交时由 `normalizeWeights` 归一化为总和 1.0 的契约值。
 */
export const DEFAULT_RAW_WEIGHTS: IWeights = {
  traffic: 30,
  population: 20,
  rent: 20,
  competition: 20,
  visibility: 10,
}

/** 默认权重 —— **归一化后（总和 1.0）**，取自看板接口 1 请求样例 */
export const DEFAULT_NORMALIZED_WEIGHTS: IWeights = {
  traffic: 0.3,
  population: 0.2,
  rent: 0.2,
  competition: 0.2,
  visibility: 0.1,
}

/** 归一化精度（小数位） */
const WEIGHT_PRECISION = 6

/** 各维度等权（原始权重全为 0 时的兜底） */
export function equalWeights(): IWeights {
  const share = Number((1 / DIMENSION_CODES.length).toFixed(WEIGHT_PRECISION))
  const weights = {} as IWeights
  DIMENSION_CODES.forEach((code) => {
    weights[code] = share
  })
  return weights
}

/**
 * 各维度等权 —— **表单原始刻度（0–100 整数）**
 *
 * 由 `equalWeights()` 等比例放大到 0–100 刻度（5 维各 20，总和 100），
 * 保证「等权」只有一个定义来源；归一化后仍是 0.2 × 5。
 */
export function equalRawWeights(): IWeights {
  const equal = equalWeights()
  const weights = {} as IWeights
  DIMENSION_CODES.forEach((code) => {
    weights[code] = Math.round(equal[code] * 100)
  })
  return weights
}

/** 权重总和 */
export function sumWeights(weights: Partial<IWeights>): number {
  return DIMENSION_CODES.reduce((sum, code) => {
    const value = weights[code]
    return sum + (typeof value === 'number' && Number.isFinite(value) ? value : 0)
  }, 0)
}

/**
 * 归一化：把原始权重按比例缩放，总和精确为 1.0。
 *
 * 规则：
 * 1. 非法值（NaN / Infinity / 负数）按 0 处理；
 * 2. 总和为 0 → 退化为等权（0.2 × 5）；
 * 3. 结果四舍五入到 6 位小数，并把舍入误差补到最后一个维度，保证总和为 1。
 */
export function normalizeWeights(weights: Partial<IWeights>): IWeights {
  const raw = DIMENSION_CODES.map((code) => {
    const value = weights[code]
    return typeof value === 'number' && Number.isFinite(value) && value > 0 ? value : 0
  })
  const total = raw.reduce((sum, value) => sum + value, 0)
  if (total <= 0) return equalWeights()

  const result = {} as IWeights
  let accumulated = 0
  DIMENSION_CODES.forEach((code, index) => {
    if (index === DIMENSION_CODES.length - 1) {
      // 最后一个维度承担舍入误差，保证总和精确为 1
      result[code] = Number((1 - accumulated).toFixed(WEIGHT_PRECISION))
      return
    }
    const share = Number((raw[index] / total).toFixed(WEIGHT_PRECISION))
    result[code] = share
    accumulated = Number((accumulated + share).toFixed(WEIGHT_PRECISION))
  })
  return result
}

/**
 * 滑块实时显示用：原始值 → 归一化后的百分比
 * 例如原始 {traffic: 60, ...} 归一化后 traffic 占 45%，显示为 45.0%
 */
export function weightRatio(weights: Partial<IWeights>, code: string): number {
  const normalized = normalizeWeights(weights)
  const value = normalized[code as keyof IWeights]
  return typeof value === 'number' ? value : 0
}

/** 复制权重对象（避免直接修改 store 中的引用） */
export function cloneWeights(weights: IWeights): IWeights {
  return { ...weights }
}
