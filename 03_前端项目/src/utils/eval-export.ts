/**
 * 评分结果导出（US-001 AC4：取得评分明细）
 *
 * 数据来源：**最近一次评估结果**（前端内存中的 `IEvaluateResponse`），
 * 零契约变更、不新增后端接口、不新增 npm 依赖。
 *
 * 导出内容：点位名 / 总分 / 风险等级 / 5 个维度分 / 5 个维度权重(%) / 数据来源，
 * 维度顺序取冻结契约序（`DIMENSION_CODES`：traffic → population → rent → competition → visibility）。
 *
 * 数据真实性：每行都带 `data_source`（FIXTURE → SYNTHETIC DATA 合成数据 / LIVE → 真实数据），
 * 合成数据不可当真值（看板「数据真实性标记」）。
 *
 * 下载复用 F-002 已交付的原生 `Blob` + `a[download]` 实现（`utils/compare-export.ts`）。
 */
import { DIMENSION_CODES, DIMENSION_LABELS, RISK_LEVEL_LABELS, type DataSource, type ILocation } from '@/types/location'
import { downloadCsvFile, escapeCsvField } from '@/utils/compare-export'

/** 导出行（由候选点位派生） */
export interface IEvalExportRow {
  /** 点位名 */
  name: string
  /** 综合评分 */
  totalScore: number
  /** 风险等级中文 */
  riskLevel: string
  /** 5 个维度得分（冻结维度序） */
  scores: number[]
  /** 5 个维度权重（百分比） */
  weights: number[]
  /** 数据来源单元格文案 */
  dataSource: string
}

/** 数据来源单元格文案：合成数据必须显式标注（SYNTHETIC DATA） */
export function formatDataSourceCell(source: DataSource | undefined): string {
  return source === 'LIVE' ? 'LIVE / 真实数据' : 'FIXTURE / SYNTHETIC DATA（合成数据）'
}

function round1(value: number): number {
  return Number(value.toFixed(1))
}

/**
 * 由候选点位派生导出行
 *
 * 权重口径：评估响应里 `dimensions[].weight` 为**已归一化值（总和 1.0）**，统一按百分比输出。
 */
export function buildEvalExportRows(candidates: ILocation[]): IEvalExportRow[] {
  return candidates.map((candidate) => {
    const scores: number[] = []
    const weights: number[] = []
    DIMENSION_CODES.forEach((code) => {
      const dimension = candidate.dimensions.find((item) => item.code === code)
      scores.push(dimension ? round1(dimension.score) : 0)
      weights.push(dimension ? round1(dimension.weight * 100) : 0)
    })
    return {
      name: candidate.name,
      totalScore: round1(candidate.total_score),
      riskLevel: RISK_LEVEL_LABELS[candidate.risk_level],
      scores,
      weights,
      dataSource: formatDataSourceCell(candidate.data_source),
    }
  })
}

/**
 * 生成评分明细 CSV
 *
 * @returns CSV 文本；**无评估结果（候选为空）时返回 null** —— 调用方据此拒绝导出
 */
export function buildEvalScoreCsv(candidates: ILocation[]): string | null {
  if (candidates.length === 0) return null

  const header = [
    '点位名',
    '总分',
    '风险等级',
    ...DIMENSION_CODES.map((code) => `${DIMENSION_LABELS[code]}分`),
    ...DIMENSION_CODES.map((code) => `${DIMENSION_LABELS[code]}权重(%)`),
    '数据来源',
  ]
  const lines = [header.map(escapeCsvField).join(',')]

  buildEvalExportRows(candidates).forEach((row) => {
    const cells = [
      row.name,
      String(row.totalScore),
      row.riskLevel,
      ...row.scores.map((value) => String(value)),
      ...row.weights.map((value) => String(value)),
      row.dataSource,
    ]
    lines.push(cells.map(escapeCsvField).join(','))
  })

  return lines.join('\r\n')
}

/** 导出文件名（与 F-002 同风格：`aisspro-<用途>-<时间戳>.csv`） */
export function buildEvalFileName(now: Date = new Date()): string {
  const pad = (value: number): string => String(value).padStart(2, '0')
  const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`
  return `aisspro-评分明细-${stamp}.csv`
}

export { downloadCsvFile }
