// @vitest-environment jsdom
/**
 * 多方案对比导出单元测试（US-005 · F-002）
 *
 * 锁定：
 * - CSV 表头含点位名 / 总分 / 5 个维度分 / 权重列；
 * - 数据行数 = 选中方案数；
 * - 导出走原生 `Blob` + `a[download]`，不引入第三方依赖。
 */
import { afterEach, describe, expect, it } from 'vitest'
import {
  buildCompareCsv,
  buildCompareFileName,
  buildCompareRows,
  downloadCsvFile,
  type ICompareRow,
} from '@/utils/compare-export'
import { DIMENSION_CODES, DIMENSION_LABELS, type ISavedPlan } from '@/types/location'

/** 构造一个带评分分解的已保存方案 */
function makePlan(id: number, name: string, total: number, base: number): ISavedPlan {
  return {
    id,
    name,
    longitude: 121.47 + id / 1000,
    latitude: 31.23 + id / 1000,
    brand_type: '餐饮',
    budget_per_sqm: 800,
    latest_score: {
      id: id * 10,
      location_id: id,
      total_score: total,
      dimensions: DIMENSION_CODES.map((code, index) => ({
        code,
        label: DIMENSION_LABELS[code],
        score: base + index,
        weight: 0.2,
        contribution: (base + index) * 0.2,
      })),
      model_version: 'xgb-loc-v1',
      risk_level: 'LOW',
      evaluated_at: '2026-12-13T00:00:00Z',
    },
  }
}

const plans: ISavedPlan[] = [
  makePlan(1, '候选点位A', 88, 80),
  makePlan(2, '候选点位B', 66, 60),
  makePlan(3, '候选点位C', 77, 70),
  makePlan(4, '候选点位D', 55, 50),
  makePlan(5, '候选点位E', 71, 65),
]

describe('buildCompareRows', () => {
  it('每个方案一行，维度顺序取冻结契约序', () => {
    const rows = buildCompareRows(plans)
    expect(rows).toHaveLength(5)
    DIMENSION_CODES.forEach((code) => {
      expect(Object.keys(rows[0].scores)).toEqual([...DIMENSION_CODES])
      expect(rows[0].scores[code]).toBeTypeOf('number')
    })
  })

  it('总分与维度分取自评分分解，权重按百分比输出', () => {
    const rows = buildCompareRows(plans)
    expect(rows[0].totalScore).toBe(88)
    expect(rows[0].scores.traffic).toBe(80)
    expect(rows[0].weights.traffic).toBe(20)
  })

  it('标记最优 / 最差', () => {
    const rows = buildCompareRows(plans)
    expect(rows[0].marker).toBe('最优')
    expect(rows[3].marker).toBe('最差')
    expect(rows[2].marker).toBeNull()
  })

  it('无评分记录的方案总分与维度分为 null', () => {
    const rows = buildCompareRows([{ ...plans[0], latest_score: null }])
    expect(rows[0].totalScore).toBeNull()
    expect(rows[0].scores.traffic).toBeNull()
    expect(rows[0].marker).toBeNull()
  })
})

describe('buildCompareCsv', () => {
  const csv = buildCompareCsv(buildCompareRows(plans))
  const lines = csv.split('\r\n')

  it('表头含点位名 / 总分 / 5 个维度分 / 权重列', () => {
    expect(lines[0]).toContain('点位名')
    expect(lines[0]).toContain('总分')
    DIMENSION_CODES.forEach((code) => {
      expect(lines[0]).toContain(`${DIMENSION_LABELS[code]}分`)
      expect(lines[0]).toContain(`${DIMENSION_LABELS[code]}权重(%)`)
    })
  })

  it('数据行数 = 选中方案数', () => {
    expect(lines).toHaveLength(plans.length + 1)
    expect(lines[1]).toContain('候选点位A')
    expect(lines[5]).toContain('候选点位E')
  })

  it('行内含总分与 5 个维度分', () => {
    const cells = lines[1].split(',')
    expect(cells[0]).toBe('"候选点位A"')
    expect(cells[3]).toBe('"88"')
    expect(cells[4]).toBe('"80"')
  })

  it('名称中的逗号与引号被正确转义', () => {
    const tricky: ICompareRow[] = [
      {
        id: 1,
        name: '点位,含"引号"',
        longitude: 1,
        latitude: 2,
        totalScore: 50,
        scores: { traffic: 1, population: 2, rent: 3, competition: 4, visibility: 5 },
        weights: { traffic: 20, population: 20, rent: 20, competition: 20, visibility: 20 },
        marker: null,
      },
    ]
    const row = buildCompareCsv(tricky).split('\r\n')[1]
    expect(row).toContain('"点位,含""引号"""')
  })

  it('未选中任何方案时只有表头', () => {
    expect(buildCompareCsv([]).split('\r\n')).toHaveLength(1)
  })
})

describe('buildCompareFileName', () => {
  it('含时间戳且以 .csv 结尾', () => {
    const name = buildCompareFileName(new Date(2026, 11, 13, 9, 5))
    expect(name).toBe('aisspro-方案对比-20261213-0905.csv')
  })
})

describe('downloadCsvFile（原生 Blob + a[download]）', () => {
  const originalCreate = URL.createObjectURL
  const originalRevoke = URL.revokeObjectURL
  afterEach(() => {
    URL.createObjectURL = originalCreate
    URL.revokeObjectURL = originalRevoke
  })

  it('创建 a[download]、触发点击并释放 object URL', () => {
    let captured: Blob | null = null
    URL.createObjectURL = (blob: Blob): string => {
      captured = blob
      return 'blob:mock'
    }
    URL.revokeObjectURL = (): void => undefined

    const clicks: string[] = []
    const originalClick = HTMLAnchorElement.prototype.click
    HTMLAnchorElement.prototype.click = function click(this: HTMLAnchorElement): void {
      clicks.push(this.download)
    }

    try {
      downloadCsvFile('对比.csv', '"a","b"')
    } finally {
      HTMLAnchorElement.prototype.click = originalClick
    }

    expect(clicks).toEqual(['对比.csv'])
    expect(captured).not.toBeNull()
  })

  it('CSV 内容带 UTF-8 BOM，Excel 打开中文不乱码', async () => {
    let captured: Blob | null = null
    URL.createObjectURL = (blob: Blob): string => {
      captured = blob
      return 'blob:mock'
    }
    URL.revokeObjectURL = (): void => undefined
    const originalClick = HTMLAnchorElement.prototype.click
    HTMLAnchorElement.prototype.click = (): void => undefined

    try {
      downloadCsvFile('对比.csv', '点位名\n候选点位A')
    } finally {
      HTMLAnchorElement.prototype.click = originalClick
    }

    // readAsText 会吃掉 BOM，这里按原始字节校验 EF BB BF
    const bytes = await new Promise<Uint8Array>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(new Uint8Array(reader.result as ArrayBuffer))
      reader.onerror = () => reject(new Error('读取 Blob 失败'))
      reader.readAsArrayBuffer(captured as unknown as Blob)
    })
    expect(Array.from(bytes.slice(0, 3))).toEqual([0xef, 0xbb, 0xbf])
    expect(new TextDecoder().decode(bytes)).toContain('点位名')
  })
})
