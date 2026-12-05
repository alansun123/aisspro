/**
 * 统一响应体解包单元测试
 */
import { describe, expect, it } from 'vitest'
import { ApiError, buildApiEnvelope, isSuccessCode, isUnauthorizedCode, unwrapApiEnvelope } from '@/utils/api-envelope'
import { isIEvaluateResponse } from '@/utils/guards'

const contractResponse = {
  evaluation_id: 'uuid',
  candidates: [
    {
      location_id: 1,
      name: '候选点位A',
      longitude: 121.4737,
      latitude: 31.2304,
      total_score: 82.5,
      dimensions: [{ code: 'traffic', label: '人流量', score: 88, weight: 0.3, contribution: 26.4 }],
      risk_level: 'LOW',
      data_source: 'FIXTURE',
    },
  ],
  model_version: 'xgb-loc-v1',
  data_freshness: '2026-12-05',
}

describe('isSuccessCode', () => {
  it('仅 200 视为成功', () => {
    expect(isSuccessCode(200)).toBe(true)
    expect(isSuccessCode(4001)).toBe(false)
  })
})

describe('isUnauthorizedCode', () => {
  it('仅 401 与 3001 视为鉴权失败（3002 越权 / 3003 限流不算）', () => {
    expect(isUnauthorizedCode(401)).toBe(true)
    expect(isUnauthorizedCode(3001)).toBe(true)
    expect(isUnauthorizedCode(3002)).toBe(false)
    expect(isUnauthorizedCode(3003)).toBe(false)
    expect(isUnauthorizedCode(200)).toBe(false)
    expect(isUnauthorizedCode(4001)).toBe(false)
  })
})

describe('unwrapApiEnvelope', () => {
  it('成功时返回 data', () => {
    const body = buildApiEnvelope(contractResponse)
    const data = unwrapApiEnvelope(body, isIEvaluateResponse)
    expect(data.evaluation_id).toBe('uuid')
    expect(data.candidates).toHaveLength(1)
  })

  it('业务码非 200 时抛出 ApiError 并携带错误码与提示', () => {
    const body = { code: 4001, message: '参数校验失败', details: 'radius_m 非法' }
    expect(() => unwrapApiEnvelope(body)).toThrowError(ApiError)
    try {
      unwrapApiEnvelope(body)
    } catch (error) {
      const apiError = error as ApiError
      expect(apiError.code).toBe(4001)
      expect(apiError.message).toBe('参数校验失败')
      expect(apiError.details).toBe('radius_m 非法')
    }
  })

  it('响应体结构非法时抛出异常', () => {
    expect(() => unwrapApiEnvelope('not-json')).toThrowError(ApiError)
    expect(() => unwrapApiEnvelope(null)).toThrowError(ApiError)
    expect(() => unwrapApiEnvelope([])).toThrowError(ApiError)
  })

  it('数据不满足契约守卫时抛出异常', () => {
    const body = buildApiEnvelope({ unexpected: true })
    expect(() => unwrapApiEnvelope(body, isIEvaluateResponse)).toThrowError(/契约不一致/)
  })
})
