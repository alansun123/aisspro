/**
 * 图表轴标签折行回归测试（评审 #4：窄视口）
 *
 * 窄视口下 5 个中文维度标签横排会重叠（贡献度柱图 x 轴）或被裁（雷达图轴名），
 * 此处锁定折行规则：行数最少、行宽尽量均衡、已折行不二次处理。
 */
import { describe, expect, it } from 'vitest'
import { wrapAxisLabel } from '@/utils/chart-labels'

describe('wrapAxisLabel', () => {
  it('不超过 maxChars 时不折行', () => {
    expect(wrapAxisLabel('人流量', 4)).toBe('人流量')
    expect(wrapAxisLabel('竞争环境', 4)).toBe('竞争环境')
  })

  it('按均衡行宽折成两行（雷达图 maxChars=5）', () => {
    expect(wrapAxisLabel('可视性与可达性', 5)).toBe('可视性与\n可达性')
    expect(wrapAxisLabel('客群匹配度', 5)).toBe('客群匹配度')
  })

  it('按均衡行宽折成两行（柱图 maxChars=4）', () => {
    expect(wrapAxisLabel('客群匹配度', 4)).toBe('客群匹\n配度')
    expect(wrapAxisLabel('租金性价比', 4)).toBe('租金性\n价比')
    expect(wrapAxisLabel('可视性与可达性', 4)).toBe('可视性与\n可达性')
  })

  it('折行后每行都不超过 maxChars', () => {
    const labels = ['人流量', '客群匹配度', '租金性价比', '竞争环境', '可视性与可达性']
    labels.forEach((label) => {
      ;[3, 4, 5].forEach((maxChars) => {
        const wrapped = wrapAxisLabel(label, maxChars)
        wrapped.split('\n').forEach((line) => {
          expect(Array.from(line).length, `${label} / maxChars=${maxChars} → ${wrapped}`).toBeLessThanOrEqual(maxChars)
        })
      })
    })
  })

  it('折行不丢字、不改字', () => {
    const label = '可视性与可达性'
    expect(wrapAxisLabel(label, 4).replace(/\n/g, '')).toBe(label)
  })

  it('已含换行的标签原样返回', () => {
    expect(wrapAxisLabel('可视性与\n可达性', 4)).toBe('可视性与\n可达性')
  })

  it.each([0, -1, 1.5, Number.NaN])('非法 maxChars=%s 时原样返回', (maxChars) => {
    expect(wrapAxisLabel('可视性与可达性', maxChars)).toBe('可视性与可达性')
  })

  it('空标签原样返回', () => {
    expect(wrapAxisLabel('', 4)).toBe('')
  })
})
