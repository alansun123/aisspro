/**
 * 权重归一化单元测试
 *
 * 契约要求：提交给后端的 5 维权重总和必须为 1.0。
 */
import { describe, expect, it } from 'vitest'
import {
  DEFAULT_NORMALIZED_WEIGHTS,
  DEFAULT_RAW_WEIGHTS,
  cloneWeights,
  equalRawWeights,
  equalWeights,
  normalizeWeights,
  sumWeights,
  weightRatio,
} from '@/utils/weights'
import { DIMENSION_CODES, type IWeights } from '@/types/location'

describe('normalizeWeights', () => {
  it('默认权重归一化后总和为 1', () => {
    const normalized = normalizeWeights(DEFAULT_NORMALIZED_WEIGHTS)
    expect(sumWeights(normalized)).toBeCloseTo(1, 6)
    expect(normalized.traffic).toBeCloseTo(0.3, 6)
    expect(normalized.visibility).toBeCloseTo(0.1, 6)
  })

  it('表单原始刻度（0–100 整数）归一化后与契约默认值一致', () => {
    const normalized = normalizeWeights(DEFAULT_RAW_WEIGHTS)
    expect(sumWeights(normalized)).toBeCloseTo(1, 6)
    expect(normalized).toEqual(normalizeWeights(DEFAULT_NORMALIZED_WEIGHTS))
    expect(normalized.traffic).toBeCloseTo(0.3, 6)
    expect(normalized.visibility).toBeCloseTo(0.1, 6)
  })

  it('原始权重成比例放大时保持相对比例', () => {
    const normalized = normalizeWeights({
      traffic: 60,
      competition: 40,
      rent: 40,
      population: 40,
      visibility: 20,
    })
    expect(normalized.traffic).toBeCloseTo(0.3, 6)
    expect(normalized.competition).toBeCloseTo(0.2, 6)
    expect(normalized.visibility).toBeCloseTo(0.1, 6)
    expect(sumWeights(normalized)).toBeCloseTo(1, 6)
  })

  it('原始权重全为 0 时退化为等权', () => {
    const normalized = normalizeWeights({
      traffic: 0,
      competition: 0,
      rent: 0,
      population: 0,
      visibility: 0,
    })
    expect(normalized).toEqual(equalWeights())
    DIMENSION_CODES.forEach((code) => {
      expect(normalized[code]).toBeCloseTo(0.2, 6)
    })
    expect(sumWeights(normalized)).toBeCloseTo(1, 6)
  })

  it('忽略非法值（负数 / NaN / Infinity）', () => {
    const normalized = normalizeWeights({
      traffic: Number.NaN,
      competition: -10,
      rent: Number.POSITIVE_INFINITY,
      population: 50,
      visibility: 50,
    })
    expect(normalized.population).toBeCloseTo(0.5, 6)
    expect(normalized.visibility).toBeCloseTo(0.5, 6)
    expect(sumWeights(normalized)).toBeCloseTo(1, 6)
  })

  it('缺少的维度按 0 处理', () => {
    const normalized = normalizeWeights({ traffic: 10 } as Partial<IWeights>)
    expect(normalized.traffic).toBeCloseTo(1, 6)
    expect(sumWeights(normalized)).toBeCloseTo(1, 6)
  })

  it('不修改入参对象', () => {
    const source: IWeights = { traffic: 1, competition: 1, rent: 1, population: 1, visibility: 1 }
    const snapshot = { ...source }
    normalizeWeights(source)
    expect(source).toEqual(snapshot)
  })

  it('任意输入组合归一化后总和恒为 1', () => {
    const cases: Partial<IWeights>[] = [
      { traffic: 1 },
      { traffic: 0.0001, visibility: 0.9999 },
      { traffic: 33, competition: 33, rent: 33, population: 33, visibility: 33 },
      { traffic: 7, competition: 0, rent: 0, population: 0, visibility: 0 },
    ]
    cases.forEach((weights) => {
      expect(sumWeights(normalizeWeights(weights))).toBeCloseTo(1, 6)
    })
  })
})

describe('sumWeights', () => {
  it('累加全部维度', () => {
    expect(sumWeights(DEFAULT_NORMALIZED_WEIGHTS)).toBeCloseTo(1, 6)
  })

  it('忽略非数字值', () => {
    const weights = { traffic: 1, competition: Number.NaN } as unknown as IWeights
    expect(sumWeights(weights)).toBe(1)
  })
})

describe('weightRatio', () => {
  it('返回归一化后的占比', () => {
    expect(
      weightRatio({ traffic: 30, competition: 20, rent: 20, population: 20, visibility: 10 }, 'traffic'),
    ).toBeCloseTo(0.3, 6)
  })
})

describe('cloneWeights', () => {
  it('返回独立副本', () => {
    const source = cloneWeights(DEFAULT_NORMALIZED_WEIGHTS)
    source.traffic = 0.9
    expect(DEFAULT_NORMALIZED_WEIGHTS.traffic).toBe(0.3)
  })
})

describe('equalRawWeights（表单原始刻度等权）', () => {
  it('5 维各 20，总和 100', () => {
    const raw = equalRawWeights()
    DIMENSION_CODES.forEach((code) => {
      expect(raw[code]).toBe(20)
    })
    expect(sumWeights(raw)).toBe(100)
  })

  it('归一化后与 equalWeights() 一致', () => {
    expect(normalizeWeights(equalRawWeights())).toEqual(equalWeights())
  })

  it('返回独立副本（不污染调用方状态）', () => {
    const raw = equalRawWeights()
    raw.traffic = 99
    expect(equalRawWeights().traffic).toBe(20)
  })
})

describe('原始权重总和 ≠ 100 不拦截（契约：归一化而非报错）', () => {
  it('总和 110 时归一化后仍为 1.0', () => {
    const normalized = normalizeWeights({
      traffic: 30,
      population: 20,
      rent: 20,
      competition: 30,
      visibility: 10,
    })
    expect(sumWeights({ traffic: 30, population: 20, rent: 20, competition: 30, visibility: 10 })).toBe(110)
    expect(sumWeights(normalized)).toBeCloseTo(1, 6)
  })
})
