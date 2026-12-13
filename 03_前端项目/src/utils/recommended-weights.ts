/**
 * 业态推荐权重（US-003 AC3「提供智能推荐权重」）
 *
 * **口径声明（必须原样呈现在界面上）**：下表是一组**业态经验预设**，
 * 来源为合成数据（SYNTHETIC DATA），不是真实经营数据的统计结果，
 * **不可作为甲方经营结论或承诺**。用户可自由改写各维权重，
 * 提交时由 `normalizeWeights` 归一化到总和 1.0（总和 ≠ 100 不报错）。
 *
 * 取值为**表单原始刻度（0–100 整数）**，每组总和恰为 100。
 */
import { DIMENSION_CODES, type BrandType, type DimensionCode, type IWeights } from '@/types/location'
import { DEFAULT_RAW_WEIGHTS } from '@/utils/weights'

/** 推荐权重的来源标注（界面需原样展示，不得改写为「真实数据」） */
export const RECOMMENDED_WEIGHTS_SOURCE = '业态经验预设（SYNTHETIC DATA 合成数据），非真实经营结论'

/** 6 个冻结业态的推荐权重（原始刻度 0–100，总和 100，键序为冻结维度序） */
export const RECOMMENDED_RAW_WEIGHTS: Record<BrandType, IWeights> = {
  餐饮: { traffic: 30, population: 25, rent: 20, competition: 15, visibility: 10 },
  零售: { traffic: 20, population: 30, rent: 15, competition: 10, visibility: 25 },
  咖啡: { traffic: 25, population: 20, rent: 20, competition: 10, visibility: 25 },
  便利店: { traffic: 30, population: 25, rent: 20, competition: 20, visibility: 5 },
  服饰: { traffic: 25, population: 20, rent: 15, competition: 10, visibility: 30 },
  健身: { traffic: 20, population: 25, rent: 20, competition: 20, visibility: 15 },
}

/** 某一维度的推荐权重（按冻结维度序读取，缺项按 0 处理） */
function pick(weights: IWeights, code: DimensionCode): number {
  const value = weights[code]
  return typeof value === 'number' && Number.isFinite(value) ? value : 0
}

/**
 * 取某业态的推荐权重
 *
 * 未知业态（不在 6 个冻结取值域内）回落到默认权重，不抛错。
 */
export function recommendedRawWeights(brandType: BrandType | string): IWeights {
  const preset = RECOMMENDED_RAW_WEIGHTS[brandType as BrandType]
  if (!preset) return { ...DEFAULT_RAW_WEIGHTS }
  const weights = {} as IWeights
  DIMENSION_CODES.forEach((code) => {
    weights[code] = pick(preset, code)
  })
  return weights
}
