/**
 * 评分维度渲染顺序回归测试（缺陷 D-005）
 *
 * 冻结契约顺序（看板「评分维度（5 项）」，与 A3 `features.py` 的 `DIMENSIONS` 注册表一致）：
 * `traffic` 人流量 / `population` 客群匹配度 / `rent` 租金性价比 /
 * `competition` 竞争环境 / `visibility` 可视性与可达性
 *
 * 前端此前按 `traffic / competition / rent / population / visibility` 渲染
 * （雷达图轴序、贡献度柱序、权重滑块序、方案对比雷达轴序），
 * 与冻结契约不一致。本文件锁定顺序，防止再次漂移。
 */
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { DIMENSION_CODES, DIMENSION_LABELS } from '@/types/location'
import { DEFAULT_NORMALIZED_WEIGHTS, DEFAULT_RAW_WEIGHTS, normalizeWeights } from '@/utils/weights'

/** 冻结契约维度顺序（字面量，作为断言基准，不从被测常量推导） */
const FROZEN_ORDER = ['traffic', 'population', 'rent', 'competition', 'visibility'] as const

/** 冻结契约维度中文标签 */
const FROZEN_LABELS: Record<(typeof FROZEN_ORDER)[number], string> = {
  traffic: '人流量',
  population: '客群匹配度',
  rent: '租金性价比',
  competition: '竞争环境',
  visibility: '可视性与可达性',
}

/** 读取组件源码（用于断言渲染顺序的唯一来源） */
function readComponent(relativePath: string): string {
  return readFileSync(fileURLToPath(new URL(relativePath, import.meta.url)), 'utf-8')
}

describe('冻结契约维度顺序', () => {
  it('DIMENSION_CODES 与冻结契约顺序一致（D-005）', () => {
    expect([...DIMENSION_CODES]).toEqual([...FROZEN_ORDER])
  })

  it('维度标签与冻结契约一致，且键序与维度序一致', () => {
    expect(DIMENSION_LABELS).toEqual(FROZEN_LABELS)
    expect(Object.keys(DIMENSION_LABELS)).toEqual([...FROZEN_ORDER])
  })

  it('默认权重对象的键序与冻结维度序一致（取值不变）', () => {
    expect(Object.keys(DEFAULT_RAW_WEIGHTS)).toEqual([...FROZEN_ORDER])
    expect(Object.keys(DEFAULT_NORMALIZED_WEIGHTS)).toEqual([...FROZEN_ORDER])
  })

  it('归一化输出保持冻结维度序', () => {
    const normalized = normalizeWeights(DEFAULT_RAW_WEIGHTS)
    expect(Object.keys(normalized)).toEqual([...FROZEN_ORDER])
  })
})

describe('渲染顺序的唯一来源', () => {
  const components = [
    '../../components/location/ScoreRadarChart.vue',
    '../../components/location/ContributionBarChart.vue',
    '../../components/location/PlanCompareChart.vue',
    '../../components/location/CriteriaForm.vue',
  ]

  it.each(components)('%s 的渲染顺序取自 DIMENSION_CODES，不硬编码维度', (relativePath) => {
    const source = readComponent(relativePath)
    expect(source, `${relativePath} 未引用 DIMENSION_CODES`).toContain('DIMENSION_CODES')
    // 硬编码痕迹：组件内出现单个维度 code 字面量（常量定义与断言除外）
    const hardcoded = ['traffic', 'population', 'rent', 'competition', 'visibility'].filter((code) =>
      new RegExp(`['"\`]${code}['"\`]`).test(source),
    )
    expect(hardcoded, `${relativePath} 硬编码了维度 code：${hardcoded.join(', ')}`).toEqual([])
  })
})
