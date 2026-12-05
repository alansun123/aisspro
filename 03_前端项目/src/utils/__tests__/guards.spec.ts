/**
 * 契约类型守卫单元测试
 *
 * 守卫的样本数据直接取自 `00_项目管理/03_协同看板.md`「契约冻结」的接口 1 示例。
 */
import { describe, expect, it } from 'vitest'
import {
  isBrandType,
  isDataSource,
  isDimensionCode,
  isIEvaluateRequest,
  isIEvaluateResponse,
  isILocation,
  isISavedPlan,
  isISavedPlanArray,
  isRadiusOption,
  isRecord,
  isRiskLevel,
  isWeights,
} from '@/utils/guards'
import { scoreGrade } from '@/types/location'

const contractCandidate = {
  location_id: 1,
  name: '候选点位A',
  longitude: 121.4737,
  latitude: 31.2304,
  total_score: 82.5,
  dimensions: [{ code: 'traffic', label: '人流量', score: 88.0, weight: 0.3, contribution: 26.4 }],
  risk_level: 'LOW',
  data_source: 'FIXTURE',
}

const contractResponse = {
  evaluation_id: 'uuid',
  candidates: [contractCandidate],
  model_version: 'xgb-loc-v1',
  data_freshness: '2026-12-05',
}

const contractRequest = {
  brand_type: '餐饮',
  longitude: 121.4737,
  latitude: 31.2304,
  radius_m: 500,
  budget_per_sqm: 800,
  weights: { traffic: 0.3, competition: 0.2, rent: 0.2, population: 0.2, visibility: 0.1 },
}

describe('基础守卫', () => {
  it('isRecord 排除 null 与数组', () => {
    expect(isRecord({ a: 1 })).toBe(true)
    expect(isRecord(null)).toBe(false)
    expect(isRecord([])).toBe(false)
    expect(isRecord('x')).toBe(false)
  })
})

describe('枚举守卫', () => {
  it('brand_type 接受冻结的 6 个业态', () => {
    const types = ['餐饮', '零售', '咖啡', '便利店', '服饰', '健身']
    types.forEach((type) => expect(isBrandType(type)).toBe(true))
    expect(isBrandType('服务')).toBe(false)
    expect(isBrandType(1)).toBe(false)
  })

  it('risk_level 仅接受 LOW / MEDIUM / HIGH', () => {
    expect(isRiskLevel('LOW')).toBe(true)
    expect(isRiskLevel('MEDIUM')).toBe(true)
    expect(isRiskLevel('HIGH')).toBe(true)
    expect(isRiskLevel('CRITICAL')).toBe(false)
  })

  it('data_source 仅接受 FIXTURE / LIVE', () => {
    expect(isDataSource('FIXTURE')).toBe(true)
    expect(isDataSource('LIVE')).toBe(true)
    expect(isDataSource('AMAP')).toBe(false)
  })

  it('radius 仅接受 500 / 1000 / 3000', () => {
    expect(isRadiusOption(500)).toBe(true)
    expect(isRadiusOption(1000)).toBe(true)
    expect(isRadiusOption(3000)).toBe(true)
    expect(isRadiusOption(800)).toBe(false)
  })

  it('dimension code 仅接受 5 个维度', () => {
    expect(isDimensionCode('traffic')).toBe(true)
    expect(isDimensionCode('visibility')).toBe(true)
    expect(isDimensionCode('weather')).toBe(false)
  })
})

describe('复合守卫', () => {
  it('isWeights 要求 5 个维度齐全且非负', () => {
    expect(isWeights(contractRequest.weights)).toBe(true)
    expect(isWeights({ traffic: 0.3 })).toBe(false)
    expect(isWeights({ ...contractRequest.weights, rent: -1 })).toBe(false)
  })

  it('isILocation 接受契约样例', () => {
    expect(isILocation(contractCandidate)).toBe(true)
  })

  it('isILocation 拒绝字段缺失或类型错误', () => {
    expect(isILocation({ ...contractCandidate, total_score: '82.5' })).toBe(false)
    expect(isILocation({ ...contractCandidate, risk_level: 'UNKNOWN' })).toBe(false)
    expect(isILocation({ ...contractCandidate, data_source: 'AMAP' })).toBe(false)
    expect(isILocation({ ...contractCandidate, dimensions: [{ code: 'unknown' }] })).toBe(false)
  })

  it('isIEvaluateResponse 接受契约样例', () => {
    expect(isIEvaluateResponse(contractResponse)).toBe(true)
  })

  it('isIEvaluateResponse 拒绝不完整响应', () => {
    expect(isIEvaluateResponse({ ...contractResponse, model_version: '' })).toBe(false)
    expect(isIEvaluateResponse({ ...contractResponse, candidates: 'oops' })).toBe(false)
  })

  it('isIEvaluateRequest 接受契约样例', () => {
    expect(isIEvaluateRequest(contractRequest)).toBe(true)
    expect(isIEvaluateRequest({ ...contractRequest, radius_m: 200 })).toBe(false)
    expect(isIEvaluateRequest({ ...contractRequest, brand_type: '服务' })).toBe(false)
  })

  it('isISavedPlan 接受最小必需字段', () => {
    const plan = {
      id: 1,
      name: '方案A',
      longitude: 121.4737,
      latitude: 31.2304,
      brand_type: '餐饮',
      budget_per_sqm: 800,
      is_deleted: false,
      created_at: '2026-12-05T00:00:00Z',
      updated_at: '2026-12-05T00:00:00Z',
    }
    expect(isISavedPlan(plan)).toBe(true)
    expect(isISavedPlan({ ...plan, brand_type: '服务' })).toBe(false)
    expect(isISavedPlan({ ...plan, dimensions: contractCandidate.dimensions })).toBe(true)
    expect(isISavedPlanArray([plan])).toBe(true)
    expect(isISavedPlanArray([plan, { ...plan, id: 'x' }])).toBe(false)
  })
})

describe('scoreGrade', () => {
  it('按 US-021 AC4 的阈值划分等级', () => {
    expect(scoreGrade(100)).toBe('优')
    expect(scoreGrade(85)).toBe('优')
    expect(scoreGrade(84.9)).toBe('良')
    expect(scoreGrade(70)).toBe('良')
    expect(scoreGrade(69.9)).toBe('中')
    expect(scoreGrade(55)).toBe('中')
    expect(scoreGrade(54.9)).toBe('差')
    expect(scoreGrade(0)).toBe('差')
  })
})
