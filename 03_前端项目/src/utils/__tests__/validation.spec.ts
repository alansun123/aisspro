/**
 * 评估表单校验单元测试
 */
import { describe, expect, it } from 'vitest'
import {
  isCriteriaValid,
  validateBudget,
  validateCriteria,
  validateLatitude,
  validateLongitude,
  validateRadius,
  validateWeightInputs,
} from '@/utils/validation'
import { DEFAULT_RAW_WEIGHTS } from '@/utils/weights'
import type { ILocationCriteria } from '@/types/location'

function baseCriteria(): ILocationCriteria {
  return {
    brand_type: '餐饮',
    longitude: 121.4737,
    latitude: 31.2304,
    radius_m: 500,
    budget_per_sqm: 800,
    weights: { ...DEFAULT_RAW_WEIGHTS },
  }
}

describe('validateLongitude', () => {
  it('接受合法经度', () => {
    expect(validateLongitude(121.4737)).toBeNull()
    expect(validateLongitude(-180)).toBeNull()
    expect(validateLongitude(180)).toBeNull()
  })

  it('拒绝越界与非数字', () => {
    expect(validateLongitude(181)).not.toBeNull()
    expect(validateLongitude(-181)).not.toBeNull()
    expect(validateLongitude(Number.NaN)).not.toBeNull()
  })
})

describe('validateLatitude', () => {
  it('接受合法纬度', () => {
    expect(validateLatitude(31.2304)).toBeNull()
    expect(validateLatitude(90)).toBeNull()
    expect(validateLatitude(-90)).toBeNull()
  })

  it('拒绝越界与非数字', () => {
    expect(validateLatitude(91)).not.toBeNull()
    expect(validateLatitude(Number.POSITIVE_INFINITY)).not.toBeNull()
  })
})

describe('validateRadius', () => {
  it('仅接受 500 / 1000 / 3000', () => {
    expect(validateRadius(500)).toBeNull()
    expect(validateRadius(1000)).toBeNull()
    expect(validateRadius(3000)).toBeNull()
    expect(validateRadius(200)).not.toBeNull()
    expect(validateRadius(0)).not.toBeNull()
  })
})

describe('validateBudget', () => {
  it('接受正数预算', () => {
    expect(validateBudget(800)).toBeNull()
    expect(validateBudget(1)).toBeNull()
  })

  it('拒绝 0、负数与超上限', () => {
    expect(validateBudget(0)).not.toBeNull()
    expect(validateBudget(-1)).not.toBeNull()
    expect(validateBudget(100001)).not.toBeNull()
  })
})

describe('validateWeightInputs', () => {
  it('至少一个维度大于 0 才通过', () => {
    expect(validateWeightInputs({ traffic: 10, competition: 0 })).toBeNull()
    expect(validateWeightInputs({ traffic: 0, competition: 0 })).not.toBeNull()
    expect(validateWeightInputs({})).not.toBeNull()
  })
})

describe('validateCriteria', () => {
  it('合法条件返回空错误映射', () => {
    expect(validateCriteria(baseCriteria())).toEqual({})
    expect(isCriteriaValid(baseCriteria())).toBe(true)
  })

  it('按字段返回错误信息', () => {
    const criteria = baseCriteria()
    criteria.longitude = 999
    criteria.latitude = 999
    criteria.radius_m = 200 as ILocationCriteria['radius_m']
    criteria.budget_per_sqm = 0
    criteria.weights = { traffic: 0, competition: 0, rent: 0, population: 0, visibility: 0 }

    const errors = validateCriteria(criteria)
    expect(Object.keys(errors).sort()).toEqual(
      ['budget_per_sqm', 'latitude', 'longitude', 'radius_m', 'weights'].sort(),
    )
    expect(isCriteriaValid(criteria)).toBe(false)
  })

  it('单一字段非法即整体不通过', () => {
    const criteria = baseCriteria()
    criteria.budget_per_sqm = -5
    expect(isCriteriaValid(criteria)).toBe(false)
  })
})
