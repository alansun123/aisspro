/**
 * 多方案对比导出（US-005 · F-002）
 *
 * 实现口径：
 * - **只用原生 `Blob` + `a[download]`**，不引入任何第三方依赖（jsPDF / xlsx 一律不加）；
 * - CSV 列：点位名 / 经度 / 纬度 / 总分 / 5 个维度得分 / 5 个维度权重(%)；
 * - 维度顺序取冻结契约序（`DIMENSION_CODES`），不另立顺序；
 * - 导出内容只含本机已有的方案数据，不含任何凭据。
 */
import { DIMENSION_CODES, DIMENSION_LABELS, type DimensionCode, type ISavedPlan } from '@/types/location'

/** 对比行标记：最优 / 最差（仅在有评分的方案中判定） */
export type CompareMarker = '最优' | '最差' | null

/** 一行对比数据（由已保存方案派生） */
export interface ICompareRow {
  id: number
  name: string
  longitude: number
  latitude: number
  /** 综合评分（无评分记录时为 null） */
  totalScore: number | null
  /** 5 个维度得分 */
  scores: Record<DimensionCode, number | null>
  /** 5 个维度权重（百分比） */
  weights: Record<DimensionCode, number | null>
  marker: CompareMarker
}

function round1(value: number): number {
  return Number(value.toFixed(1))
}

/**
 * 由已保存方案派生对比行
 *
 * 权重口径：优先用评分分解里的归一化权重（`dimensions[].weight`，总和 1.0），
 * 缺失时回落到本地补全的 `plan.weights`（同为归一化值），统一按百分比输出。
 */
export function buildCompareRows(plans: ISavedPlan[]): ICompareRow[] {
  const scored = plans.filter((plan) => typeof plan.latest_score?.total_score === 'number')
  const totals = scored.map((plan) => Number(plan.latest_score?.total_score ?? 0))
  const maxTotal = totals.length > 0 ? Math.max(...totals) : 0
  const minTotal = totals.length > 0 ? Math.min(...totals) : 0

  return plans.map((plan) => {
    const dimensions = plan.latest_score?.dimensions ?? []
    const scores = {} as Record<DimensionCode, number | null>
    const weights = {} as Record<DimensionCode, number | null>
    DIMENSION_CODES.forEach((code) => {
      const dimension = dimensions.find((item) => item.code === code)
      scores[code] = dimension ? round1(dimension.score) : null
      if (dimension) {
        weights[code] = round1(dimension.weight * 100)
        return
      }
      const local = plan.weights?.[code]
      weights[code] = typeof local === 'number' && Number.isFinite(local) ? round1(local * 100) : null
    })

    const total = plan.latest_score?.total_score
    const totalScore = typeof total === 'number' ? round1(total) : null
    let marker: CompareMarker = null
    if (totalScore !== null && totals.length > 1) {
      if (totalScore === maxTotal) marker = '最优'
      else if (totalScore === minTotal) marker = '最差'
    }

    return {
      id: plan.id,
      name: plan.name,
      longitude: plan.longitude,
      latitude: plan.latitude,
      totalScore,
      scores,
      weights,
      marker,
    }
  })
}

/**
 * CSV 单元格转义：统一加引号，内部引号翻倍
 *
 * 导出为同目录其它模块复用（US-001 评分明细导出），行为不变。
 */
export function escapeCsvField(value: string): string {
  return `"${value.replace(/"/g, '""')}"`
}

/** 生成对比表格 CSV（不含 BOM，便于单测断言；BOM 由下载时补） */
export function buildCompareCsv(rows: ICompareRow[]): string {
  const header = [
    '点位名',
    '经度',
    '纬度',
    '总分',
    ...DIMENSION_CODES.map((code) => `${DIMENSION_LABELS[code]}分`),
    ...DIMENSION_CODES.map((code) => `${DIMENSION_LABELS[code]}权重(%)`),
  ]
  const lines = [header.map(escapeCsvField).join(',')]
  rows.forEach((row) => {
    const cells = [
      row.name,
      String(row.longitude),
      String(row.latitude),
      row.totalScore === null ? '' : String(row.totalScore),
      ...DIMENSION_CODES.map((code) => (row.scores[code] === null ? '' : String(row.scores[code]))),
      ...DIMENSION_CODES.map((code) => (row.weights[code] === null ? '' : String(row.weights[code]))),
    ]
    lines.push(cells.map(escapeCsvField).join(','))
  })
  return lines.join('\r\n')
}

/** 生成导出文件名（含时间戳，便于区分多次导出） */
export function buildCompareFileName(now: Date = new Date()): string {
  const pad = (value: number): string => String(value).padStart(2, '0')
  const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`
  return `aisspro-方案对比-${stamp}.csv`
}

/**
 * 触发浏览器下载 CSV 文件（原生 `Blob` + `a[download]`）
 *
 * 开头补 UTF-8 BOM，保证 Excel 打开中文表头不乱码。
 */
export function downloadCsvFile(filename: string, csv: string): void {
  if (typeof document === 'undefined') return
  const blob = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.style.display = 'none'
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}
