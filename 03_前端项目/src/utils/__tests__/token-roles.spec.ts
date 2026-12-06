/**
 * JWT 角色声明解析回归测试（D-003 联动）
 *
 * 后端 `JwtService.CLAIM_ROLES = "roles"`，取值 `ADMIN` / `USER`；
 * `DELETE /api/v1/locations/{id}` 仅 ADMIN 可用（破坏性删除收敛到管理员），
 * 前端据令牌中的 `roles` 声明判定「取消收藏」是否可执行，
 * 避免对普通用户发出必然 403 的请求。
 *
 * 令牌是角色声明的唯一事实来源（不额外落存储），故此处直接以构造的 JWT 做断言。
 */
import { describe, expect, it } from 'vitest'
import { hasAdminRole, readTokenRoles } from '@/utils/token'

/** UTF-8 → base64url（与后端 jjwt 的编码方式一致） */
function base64Url(value: string): string {
  const bytes = new TextEncoder().encode(value)
  let binary = ''
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte)
  })
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

/** 构造一个形如 `header.payload.signature` 的 JWT（签名部分不参与解析） */
function makeJwt(payload: Record<string, unknown>): string {
  return `${base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))}.${base64Url(JSON.stringify(payload))}.c2lnbmF0dXJl`
}

describe('readTokenRoles', () => {
  it('解析出 ADMIN 角色', () => {
    const token = makeJwt({ sub: 'admin', roles: ['ADMIN'] })
    expect(readTokenRoles(token)).toEqual(['ADMIN'])
  })

  it('解析出 USER 角色', () => {
    const token = makeJwt({ sub: 'qa_tester', roles: ['USER'] })
    expect(readTokenRoles(token)).toEqual(['USER'])
  })

  it('兼容载荷中的多字节 UTF-8 字符（如中文用户名）', () => {
    const token = makeJwt({ sub: '测试用户', roles: ['ADMIN'] })
    expect(readTokenRoles(token)).toEqual(['ADMIN'])
  })

  it('兼容 base64url 中以 - / _ 替代 + / 的变体', () => {
    // 'ûÿ' 的 UTF-8 字节使 base64 出现 '/'，编码为 base64url 后为 '_'
    const token = makeJwt({ sub: 'ûÿ', roles: ['ADMIN'] })
    expect(token).toContain('_')
    expect(readTokenRoles(token)).toEqual(['ADMIN'])
  })

  it('无 roles 声明时返回空数组', () => {
    expect(readTokenRoles(makeJwt({ sub: 'nobody' }))).toEqual([])
  })

  it('roles 不是数组时返回空数组', () => {
    expect(readTokenRoles(makeJwt({ roles: 'ADMIN' }))).toEqual([])
  })

  it('roles 中混入非字符串元素时只保留字符串', () => {
    expect(readTokenRoles(makeJwt({ roles: ['ADMIN', 42, null] }))).toEqual(['ADMIN'])
  })

  it('令牌格式非法时返回空数组而不是抛错', () => {
    expect(readTokenRoles('not-a-jwt')).toEqual([])
    expect(readTokenRoles('')).toEqual([])
    expect(readTokenRoles(null)).toEqual([])
  })

  it('载荷不是合法 JSON 时返回空数组', () => {
    expect(readTokenRoles('aGVsbG8.!!!not-base64!!!.sig')).toEqual([])
  })

  it('本地演示令牌不解析角色', () => {
    expect(readTokenRoles('demo-local-session')).toEqual([])
  })
})

describe('hasAdminRole', () => {
  it('ADMIN 判定为 true', () => {
    expect(hasAdminRole(makeJwt({ roles: ['ADMIN'] }))).toBe(true)
  })

  it('USER 判定为 false', () => {
    expect(hasAdminRole(makeJwt({ roles: ['USER'] }))).toBe(false)
  })

  it('大小写不敏感', () => {
    expect(hasAdminRole(makeJwt({ roles: ['admin'] }))).toBe(true)
  })

  it('无角色声明时判定为 false', () => {
    expect(hasAdminRole(makeJwt({ sub: 'nobody' }))).toBe(false)
  })
})
