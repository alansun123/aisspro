/**
 * 权限段错误码语义回归测试（随 D-003「JWT 角色声明 + @PreAuthorize」落地）
 *
 * 后端 `ErrorCode` 枚举（`04_后端项目`）：
 * - 3001 UNAUTHORIZED（HTTP 401）：未认证或凭证已失效
 * - 3002 FORBIDDEN（HTTP 403）：已认证但无权访问该资源
 * - 3003 RATE_LIMIT_EXCEEDED（HTTP 429）：请求过于频繁
 *
 * 前端必须区分「会话失效」与「权限不足」：
 * 3001 → 清令牌 + 跳 `/login?redirect=`；3002 / 3003 → 保留会话，仅提示。
 * 否则角色越权会把已登录用户误登出。
 */
import { describe, expect, it } from 'vitest'
import {
  ERROR_CODE_FORBIDDEN,
  ERROR_CODE_RATE_LIMIT,
  ERROR_CODE_UNAUTHORIZED,
  isForbiddenCode,
  isRateLimitCode,
  isUnauthorizedCode,
} from '@/utils/api-envelope'

describe('权限段错误码常量', () => {
  it('与后端 ErrorCode 枚举逐值对齐', () => {
    expect(ERROR_CODE_UNAUTHORIZED).toBe(3001)
    expect(ERROR_CODE_FORBIDDEN).toBe(3002)
    expect(ERROR_CODE_RATE_LIMIT).toBe(3003)
  })
})

describe('isUnauthorizedCode（会话失效 → 清令牌 + 跳登录）', () => {
  it('只认 HTTP 401 与业务码 3001', () => {
    expect(isUnauthorizedCode(401)).toBe(true)
    expect(isUnauthorizedCode(3001)).toBe(true)
  })

  it('角色越权（3002）与限流（3003）不算会话失效', () => {
    expect(isUnauthorizedCode(3002)).toBe(false)
    expect(isUnauthorizedCode(3003)).toBe(false)
    expect(isUnauthorizedCode(403)).toBe(false)
    expect(isUnauthorizedCode(429)).toBe(false)
  })

  it('非权限段错误码不算会话失效', () => {
    expect(isUnauthorizedCode(200)).toBe(false)
    expect(isUnauthorizedCode(2001)).toBe(false)
    expect(isUnauthorizedCode(4001)).toBe(false)
    expect(isUnauthorizedCode(5001)).toBe(false)
  })
})

describe('isForbiddenCode（角色越权 → 仅提示，保留会话）', () => {
  it('认 HTTP 403 与业务码 3002', () => {
    expect(isForbiddenCode(403)).toBe(true)
    expect(isForbiddenCode(3002)).toBe(true)
  })

  it('不与未认证 / 限流混淆', () => {
    expect(isForbiddenCode(401)).toBe(false)
    expect(isForbiddenCode(3001)).toBe(false)
    expect(isForbiddenCode(3003)).toBe(false)
  })
})

describe('isRateLimitCode（限流 → 仅提示，保留会话）', () => {
  it('认 HTTP 429 与业务码 3003', () => {
    expect(isRateLimitCode(429)).toBe(true)
    expect(isRateLimitCode(3003)).toBe(true)
  })

  it('不与未认证 / 越权混淆', () => {
    expect(isRateLimitCode(401)).toBe(false)
    expect(isRateLimitCode(3001)).toBe(false)
    expect(isRateLimitCode(3002)).toBe(false)
  })
})

describe('三段互斥性', () => {
  it('任一错误码最多命中一个语义分支', () => {
    const codes = [200, 401, 403, 429, 2001, 3001, 3002, 3003, 4001, 5001]
    codes.forEach((code) => {
      const hits = [isUnauthorizedCode(code), isForbiddenCode(code), isRateLimitCode(code)].filter(Boolean).length
      expect(hits, `错误码 ${code} 命中了 ${hits} 个分支`).toBeLessThanOrEqual(1)
    })
  })
})
