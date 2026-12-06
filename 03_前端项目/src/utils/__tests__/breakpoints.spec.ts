/**
 * 视口断点回归测试（评审 #4：移动端适配）
 *
 * 锁定两件事：
 * 1. JS 侧窄视口判定口径（`< 768px`）；
 * 2. CSS 侧媒体查询与 JS 侧同口径 —— CSS 无法引用 TS 常量，
 *    故此处扫描 `src/` 全部样式源码，防止「CSS 写 767、JS 写 768」再次漂移。
 */
import { readdirSync, readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { MOBILE_BREAKPOINT, MOBILE_MEDIA_QUERY, isMobileViewport } from '@/utils/breakpoints'

/** `src/` 目录（本文件位于 `src/utils/__tests__/`） */
const SRC_DIR = resolve(dirname(fileURLToPath(import.meta.url)), '../..')

/** 递归读取 src 下全部 .css / .vue 源码 */
function readStyleSources(): { path: string; source: string }[] {
  const entries = readdirSync(SRC_DIR, { recursive: true, encoding: 'utf-8' })
  return entries
    .filter((entry) => entry.endsWith('.css') || entry.endsWith('.vue'))
    .map((entry) => ({
      path: entry,
      source: readFileSync(join(SRC_DIR, entry), 'utf-8'),
    }))
}

describe('窄视口判定', () => {
  it('断点常量与媒体查询字符串同口径', () => {
    expect(MOBILE_BREAKPOINT).toBe(768)
    expect(MOBILE_MEDIA_QUERY).toBe('(max-width: 767px)')
  })

  it.each([320, 360, 375, 414, 767])('宽度 %dpx 判定为窄视口', (width) => {
    expect(isMobileViewport(width)).toBe(true)
  })

  it.each([768, 820, 1024, 1280, 1440, 1920])('宽度 %dpx 判定为非窄视口', (width) => {
    expect(isMobileViewport(width)).toBe(false)
  })

  it.each([Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY])(
    '异常宽度 %s 不判定为窄视口（不把布局锁死在移动态）',
    (width) => {
      expect(isMobileViewport(width)).toBe(false)
    },
  )
})

describe('CSS 媒体查询与 JS 断点同口径', () => {
  const sources = readStyleSources()

  it('扫描到样式源码（防止扫描逻辑失效导致假绿）', () => {
    expect(sources.length).toBeGreaterThan(0)
    const withMedia = sources.filter((item) => item.source.includes('@media'))
    expect(withMedia.length).toBeGreaterThan(0)
  })

  it('全部 max-width 媒体查询均为 MOBILE_BREAKPOINT - 1', () => {
    const found = sources.flatMap((item) =>
      [...item.source.matchAll(/@media[^{]*max-width:\s*(\d+)px/g)].map((match) => ({
        path: item.path,
        value: Number(match[1]),
      })),
    )
    expect(found.length).toBeGreaterThan(0)
    const drifted = found.filter((item) => item.value !== MOBILE_BREAKPOINT - 1)
    expect(drifted, `媒体查询与断点常量漂移：${JSON.stringify(drifted)}`).toEqual([])
  })

  it('全部 min-width 媒体查询均为 MOBILE_BREAKPOINT', () => {
    const found = sources.flatMap((item) =>
      [...item.source.matchAll(/@media[^{]*min-width:\s*(\d+)px/g)].map((match) => ({
        path: item.path,
        value: Number(match[1]),
      })),
    )
    const drifted = found.filter((item) => item.value !== MOBILE_BREAKPOINT)
    expect(drifted, `媒体查询与断点常量漂移：${JSON.stringify(drifted)}`).toEqual([])
  })
})

describe('视口判定不重复定义', () => {
  const sources = readStyleSources()

  it('组件不再本地硬编码断点数值', () => {
    const hardcoded = sources
      .filter((item) => item.path.endsWith('.vue'))
      .filter((item) => /MOBILE_BREAKPOINT\s*=\s*\d+/.test(item.source))
      .map((item) => item.path)
    expect(hardcoded, `以下组件本地硬编码了断点：${hardcoded.join(', ')}`).toEqual([])
  })

  it('按视口分支的组件统一引用 @/utils/breakpoints', () => {
    const consumers = sources
      .filter((item) => item.path.endsWith('.vue'))
      .filter((item) => item.source.includes('useIsMobileViewport'))
      .map((item) => item.path)
    expect(consumers.length).toBeGreaterThan(0)
    consumers.forEach((path) => {
      const source = sources.find((item) => item.path === path)?.source ?? ''
      expect(source, `${path} 未从 @/utils/breakpoints 引入`).toContain("from '@/utils/breakpoints'")
    })
  })
})
