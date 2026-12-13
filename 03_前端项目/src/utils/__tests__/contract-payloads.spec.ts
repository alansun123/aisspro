/**
 * 契约请求体回归测试（缺陷 D-004）
 *
 * 锁定前后端字段名，避免再次出现「前端下发 email / 后端要求 username」这类漂移。
 *
 * D-010（公开仓库明文口令清理）：仓库内**不保存任何可用口令**，
 * 测试统一使用占位口令常量；断言强度不变（仍校验 password 原样透传）。
 */
import { describe, expect, it } from 'vitest'
import { buildLoginPayload, buildSavePlanPayload } from '@/utils/contract-payloads'
import { isISavedPlan } from '@/utils/guards'

/** 测试用占位口令（非真实凭据） */
const TEST_PASSWORD = 'test-only-placeholder'

describe('buildLoginPayload', () => {
  it('下发 username 字段（后端 LoginRequest 契约）', () => {
    const payload = buildLoginPayload('qa_tester', TEST_PASSWORD)
    expect(payload).to.have.property('username', 'qa_tester')
    expect(payload).to.have.property('password', TEST_PASSWORD)
  })

  it('不得下发 email 字段（缺陷 D-004 根因）', () => {
    const payload = buildLoginPayload('qa_tester@example.com', 'secret')
    expect(payload).to.not.have.property('email')
    expect(Object.keys(payload).sort()).toEqual(['password', 'username'])
  })

  it('去掉账号首尾空格', () => {
    expect(buildLoginPayload('  qa_tester  ', 'x').username).toBe('qa_tester')
  })
})

describe('buildSavePlanPayload', () => {
  it('只包含后端 SaveLocationRequest 的 5 个字段', () => {
    const payload = buildSavePlanPayload({
      name: '方案A',
      longitude: 121.4737,
      latitude: 31.2304,
      brand_type: '餐饮',
      budget_per_sqm: 800,
    })
    expect(Object.keys(payload).sort()).toEqual(['brand_type', 'budget_per_sqm', 'latitude', 'longitude', 'name'])
    expect(payload).to.not.have.property('radius_m')
    expect(payload).to.not.have.property('weights')
    expect(payload).to.not.have.property('evaluation_id')
    expect(payload).to.not.have.property('remark')
  })

  it('方案名去首尾空格', () => {
    const payload = buildSavePlanPayload({
      name: '  方案A  ',
      longitude: 0,
      latitude: 0,
      brand_type: '零售',
      budget_per_sqm: 100,
    })
    expect(payload.name).toBe('方案A')
  })
})

describe('后端方案详情结构守卫（LocationDetailResponse）', () => {
  const backendDetail = {
    id: 1,
    name: '候选点位A',
    longitude: 121.4737,
    latitude: 31.2304,
    brand_type: '餐饮',
    budget_per_sqm: 800,
    created_at: '2026-12-05T10:00:00+08:00',
    updated_at: '2026-12-05T10:00:00+08:00',
    latest_score: {
      id: 10,
      location_id: 1,
      total_score: 82.5,
      dimensions: [{ code: 'traffic', label: '人流量', score: 88, weight: 0.3, contribution: 26.4 }],
      model_version: 'xgb-loc-v1',
      risk_level: 'LOW',
      evaluated_at: '2026-12-05T10:00:00+08:00',
    },
  }

  it('接受后端真实返回结构（评分嵌套在 latest_score）', () => {
    expect(isISavedPlan(backendDetail)).toBe(true)
  })

  it('接受尚未评分的方案（latest_score 为 null）', () => {
    expect(isISavedPlan({ ...backendDetail, latest_score: null })).toBe(true)
  })

  it('拒绝评分结构非法的方案', () => {
    expect(
      isISavedPlan({ ...backendDetail, latest_score: { ...backendDetail.latest_score, risk_level: 'CRITICAL' } }),
    ).toBe(false)
    expect(
      isISavedPlan({ ...backendDetail, latest_score: { ...backendDetail.latest_score, total_score: '82.5' } }),
    ).toBe(false)
  })

  it('拒绝业态非冻结枚举的方案', () => {
    expect(isISavedPlan({ ...backendDetail, brand_type: '服务' })).toBe(false)
  })
})
