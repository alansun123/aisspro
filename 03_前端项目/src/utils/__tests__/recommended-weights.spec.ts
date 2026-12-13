/**
 * 业态推荐权重单元测试（US-003 AC3）
 *
 * 锁定两件事：
 * 1. 6 个冻结业态都有推荐权重，且原始刻度总和恰为 100（提交前归一化到 1.0）；
 * 2. 推荐口径标注为**业态经验预设（SYNTHETIC DATA 合成数据）**，不得被改成「真实数据」。
 */
import { describe, expect, it } from 'vitest'
import { RECOMMENDED_RAW_WEIGHTS, RECOMMENDED_WEIGHTS_SOURCE, recommendedRawWeights } from '@/utils/recommended-weights'
import { sumWeights, DEFAULT_RAW_WEIGHTS } from '@/utils/weights'
import { BRAND_TYPES, DIMENSION_CODES } from '@/types/location'

describe('业态推荐权重', () => {
  it('6 个冻结业态全部有推荐权重', () => {
    expect(Object.keys(RECOMMENDED_RAW_WEIGHTS).sort()).toEqual([...BRAND_TYPES].sort())
  })

  it.each(BRAND_TYPES)('「%s」推荐权重总和恰为 100', (brandType) => {
    expect(sumWeights(recommendedRawWeights(brandType))).toBe(100)
  })

  it.each(BRAND_TYPES)('「%s」推荐权重覆盖全部 5 个冻结维度', (brandType) => {
    const weights = recommendedRawWeights(brandType)
    DIMENSION_CODES.forEach((code) => {
      expect(typeof weights[code]).toBe('number')
      expect(weights[code]).toBeGreaterThanOrEqual(0)
      expect(weights[code]).toBeLessThanOrEqual(100)
    })
  })

  it('未知业态回落到默认权重，不抛错', () => {
    expect(recommendedRawWeights('不存在的业态')).toEqual(DEFAULT_RAW_WEIGHTS)
    expect(sumWeights(recommendedRawWeights('不存在的业态'))).toBe(100)
  })

  it('返回副本，调用方修改不污染预设表', () => {
    const first = recommendedRawWeights(BRAND_TYPES[0])
    first.traffic = 0
    expect(recommendedRawWeights(BRAND_TYPES[0]).traffic).not.toBe(0)
  })

  it('来源标注写明合成数据，不得表述为真实经营结论', () => {
    expect(RECOMMENDED_WEIGHTS_SOURCE).toContain('SYNTHETIC DATA')
    expect(RECOMMENDED_WEIGHTS_SOURCE).toContain('非真实经营结论')
    expect(RECOMMENDED_WEIGHTS_SOURCE).not.toContain('真实数据')
  })
})
