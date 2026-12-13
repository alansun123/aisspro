// @vitest-environment jsdom
/**
 * 评分结果导出单元测试（US-001 AC4：取得评分明细）
 *
 * 锁定：
 * - 表头字段顺序按冻结维度序（traffic → population → rent → competition → visibility）；
 * - 行内容与评估结果一致（总分 / 5 个维度分 / 各维度权重 / 数据来源）；
 * - 无评估结果时拒绝导出（返回 null，不生成空文件）；
 * - 中文表头下载时带 UTF-8 BOM。
 */
import { afterEach, describe, expect, it } from 'vitest'
import { buildEvalExportRows, buildEvalFileName, buildEvalScoreCsv, formatDataSourceCell } from '@/utils/eval-export'
import { DIMENSION_CODES, DIMENSION_LABELS, type ILocation } from '@/types/location'

/** 构造一个带评分分解的候选点位（与评估响应结构一致） */
function makeCandidate(overrides: Partial<ILocation> = {}): ILocation {
  return {
    location_id: 1,
    name: '候选点位A',
    longitude: 121.4747,
    latitude: 31.2314,
    total_score: 82.5,
    dimensions: [
      { code: 'traffic', label: DIMENSION_LABELS.traffic, score: 88, weight: 0.3, contribution: 26.4 },
      { code: 'population', label: DIMENSION_LABELS.population, score: 80, weight: 0.2, contribution: 16 },
      { code: 'rent', label: DIMENSION_LABELS.rent, score: 75, weight: 0.2, contribution: 15 },
      { code: 'competition', label: DIMENSION_LABELS.competition, score: 85, weight: 0.2, contribution: 17 },
      { code: 'visibility', label: DIMENSION_LABELS.visibility, score: 70, weight: 0.1, contribution: 7 },
    ],
    risk_level: 'LOW',
    data_source: 'FIXTURE',
    ...overrides,
  }
}

function parseCsv(csv: string): string[][] {
  return csv.split('\r\n').map((line) => line.split('","').map((cell) => cell.replace(/^"|"$/g, '')))
}

describe('buildEvalExportRows', () => {
  it('行内容与评估结果一致：总分 / 5 维分 / 权重百分比 / 风险等级', () => {
    const [row] = buildEvalExportRows([makeCandidate()])
    expect(row.name).toBe('候选点位A')
    expect(row.totalScore).toBe(82.5)
    expect(row.riskLevel).toBe('低风险')
    expect(row.scores).toEqual([88, 80, 75, 85, 70])
    // dimensions[].weight 为归一化值（总和 1.0），导出为百分比
    expect(row.weights).toEqual([30, 20, 20, 20, 10])
  })

  it('逐行标注数据来源：FIXTURE 必须写明 SYNTHETIC DATA', () => {
    const [row] = buildEvalExportRows([makeCandidate()])
    expect(row.dataSource).toContain('FIXTURE')
    expect(row.dataSource).toContain('SYNTHETIC DATA')
    expect(formatDataSourceCell('LIVE')).toContain('LIVE')
    expect(formatDataSourceCell('FIXTURE')).toContain('SYNTHETIC DATA')
  })
})

describe('buildEvalScoreCsv', () => {
  it('表头字段顺序按冻结维度序', () => {
    const header = parseCsv(buildEvalScoreCsv([makeCandidate()]) as string)[0]
    expect(header[0]).toBe('点位名')
    expect(header[1]).toBe('总分')
    expect(header[2]).toBe('风险等级')
    DIMENSION_CODES.forEach((code, index) => {
      expect(header[3 + index]).toBe(`${DIMENSION_LABELS[code]}分`)
      expect(header[8 + index]).toBe(`${DIMENSION_LABELS[code]}权重(%)`)
    })
    expect(header[13]).toBe('数据来源')
    // 维度列在表头中的相对顺序与冻结序一致
    const scoreColumns = DIMENSION_CODES.map((code) => header.indexOf(`${DIMENSION_LABELS[code]}分`))
    expect(scoreColumns).toEqual([...scoreColumns].sort((a, b) => a - b))
  })

  it('数据行与评估结果一致', () => {
    const rows = parseCsv(
      buildEvalScoreCsv([
        makeCandidate(),
        makeCandidate({ location_id: 2, name: '候选点位B', total_score: 71.2 }),
      ]) as string,
    )
    expect(rows).toHaveLength(3)
    expect(rows[1][0]).toBe('候选点位A')
    expect(rows[1][1]).toBe('82.5')
    expect(rows[1][2]).toBe('低风险')
    expect(rows[1][3]).toBe('88')
    expect(rows[1][8]).toBe('30')
    expect(rows[1][13]).toContain('SYNTHETIC DATA')
    expect(rows[2][0]).toBe('候选点位B')
    expect(rows[2][1]).toBe('71.2')
  })

  it('无评估结果时拒绝导出（返回 null，不生成空文件）', () => {
    expect(buildEvalScoreCsv([])).toBeNull()
  })

  it('导出行数 = 候选数 + 表头', () => {
    const candidates = [makeCandidate(), makeCandidate({ location_id: 2 }), makeCandidate({ location_id: 3 })]
    const csv = buildEvalScoreCsv(candidates) as string
    expect(csv.split('\r\n')).toHaveLength(4)
  })

  it('名称中的逗号与引号被正确转义', () => {
    const csv = buildEvalScoreCsv([makeCandidate({ name: '点位,含"引号"' })]) as string
    expect(csv).toContain('"点位,含""引号"""')
  })

  it('导出内容不含任何凭据字段（口令 / token / 密钥）', () => {
    const csv = buildEvalScoreCsv([makeCandidate()]) as string
    expect(csv).to.not.match(/password|token|secret/i)
  })
})

describe('buildEvalFileName', () => {
  it('与 F-002 同风格：aisspro-<用途>-<时间戳>.csv', () => {
    expect(buildEvalFileName(new Date(2026, 11, 13, 16, 25))).toBe('aisspro-评分明细-20261213-1625.csv')
  })
})

describe('下载时补 UTF-8 BOM', () => {
  const originalCreate = URL.createObjectURL
  const originalRevoke = URL.revokeObjectURL
  afterEach(() => {
    URL.createObjectURL = originalCreate
    URL.revokeObjectURL = originalRevoke
  })

  it('中文表头的 CSV 以 EF BB BF 开头', async () => {
    let captured: Blob | null = null
    URL.createObjectURL = (blob: Blob): string => {
      captured = blob
      return 'blob:mock'
    }
    URL.revokeObjectURL = (): void => undefined
    const originalClick = HTMLAnchorElement.prototype.click
    HTMLAnchorElement.prototype.click = (): void => undefined

    const { downloadCsvFile } = await import('@/utils/eval-export')
    try {
      downloadCsvFile('评分明细.csv', buildEvalScoreCsv([makeCandidate()]) as string)
    } finally {
      HTMLAnchorElement.prototype.click = originalClick
    }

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
