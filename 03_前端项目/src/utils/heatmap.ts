/**
 * 竞品热力图计算（纯函数模块）
 *
 * 数据来源：`06_数据工程/data/fixtures/competitors.csv`（**SYNTHETIC DATA 合成数据**，
 * 全部 `data_source=FIXTURE`，由数据工程侧固定种子生成）。
 * 本模块只负责「解析 + 网格化计算」，**无第三方依赖、无 DOM 依赖**，可单元测试。
 *
 * 口径要点：
 * - 半径外的竞品点**不计入**任何网格（边界点按「含边界」处理）；
 * - 权重（客流 / 口碑 / 评论量）**归一化到 1.0** 后参与打分，全 0 时退化为等权;
 * - 输出强度 `intensity` 取值 0~1，`0` 表示该网格无覆盖;
 * - 合成数据不可当真值，界面须标注 SYNTHETIC DATA 与 `data_source=FIXTURE`。
 */

/** 地球平均半径（米），用于球面距离计算 */
export const EARTH_RADIUS_M = 6371008.8

/** 每纬度一度对应的米数（近似） */
const METERS_PER_DEGREE_LAT = 111320

/** 默认网格边数（网格数 = gridSize × gridSize） */
export const DEFAULT_GRID_SIZE = 12

/** 单格累计权重达到该值即视为满强度（强度封顶 1.0） */
export const CELL_MASS_CAPACITY = 3

/** 最小 / 最大半径（米） */
export const MIN_RADIUS_M = 200
export const MAX_RADIUS_M = 3000

/** 经纬度点 */
export interface IGeoPoint {
  longitude: number
  latitude: number
}

/** 竞品点（与 `competitors.csv` 列一一对应） */
export interface ICompetitorPoint extends IGeoPoint {
  key: string
  brandName: string
  brandType: string
  storeName: string
  category: string
  rating: number
  reviewCount: number
  estimatedDailyTraffic: number
  avgOrderValueYuan: number
  businessAreaSqm: number
  source: string
  dataSource: string
  snapshotDate: string
}

/** 热力权重（三项） */
export interface IHeatmapWeights {
  /** 日均客流权重 */
  traffic: number
  /** 口碑评分权重 */
  reputation: number
  /** 评论量权重 */
  reviews: number
}

/** 网格化热力单元 */
export interface IHeatmapCell {
  /** 行号（0 起，自南向北） */
  row: number
  /** 列号（0 起，自西向东） */
  col: number
  /** 单元中心经度 */
  longitude: number
  /** 单元中心纬度 */
  latitude: number
  /** 强度 0~1 */
  intensity: number
  /** 累计权重（未封顶，用于解释强度来源） */
  mass: number
  /** 覆盖门店数 */
  storeCount: number
  /** 品牌构成：品牌类型 → 门店数 */
  brandComposition: Record<string, number>
  /** 覆盖门店的日均客流合计 */
  totalDailyTraffic: number
  /** 覆盖门店的平均评分（无覆盖时为 null） */
  avgRating: number | null
  /** 覆盖门店的评论量合计 */
  totalReviewCount: number
}

/** 网格几何 */
export interface IHeatmapGrid {
  gridSize: number
  minLongitude: number
  maxLongitude: number
  minLatitude: number
  maxLatitude: number
  cellSizeLongitude: number
  cellSizeLatitude: number
}

/** 构建热力网格的选项 */
export interface IHeatmapOptions {
  center: IGeoPoint
  radiusM: number
  weights: IHeatmapWeights
  gridSize?: number
}

/* -------------------------------------------------------------------------- */
/* 距离与权重                                                                    */
/* -------------------------------------------------------------------------- */

/** 两点球面距离（米，哈弗辛公式） */
export function distanceMeters(a: IGeoPoint, b: IGeoPoint): number {
  const toRad = (value: number): number => (value * Math.PI) / 180
  const lat1 = toRad(a.latitude)
  const lat2 = toRad(b.latitude)
  const dLat = lat2 - lat1
  const dLon = toRad(b.longitude - a.longitude)
  const h =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) * Math.sin(dLon / 2)
  return 2 * EARTH_RADIUS_M * Math.asin(Math.min(1, Math.sqrt(h)))
}

/**
 * 权重归一化到总和 1.0
 *
 * - 负数 / 非有限值按 0 处理；
 * - 三项全 0（无法构成偏好的极端输入）时退化为等权（各 1/3）；
 * - 结果保留 6 位小数，末项补差，保证总和恰为 1.0。
 */
export function normalizeHeatmapWeights(weights: IHeatmapWeights): IHeatmapWeights {
  const clean = (value: number): number =>
    typeof value === 'number' && Number.isFinite(value) && value > 0 ? value : 0
  const raw = [clean(weights.traffic), clean(weights.reputation), clean(weights.reviews)]
  const total = raw.reduce((sum, value) => sum + value, 0)
  if (total <= 0) {
    // 末项补差，保证三项之和恰为 1.0
    const share = Number((1 / 3).toFixed(6))
    return { traffic: share, reputation: share, reviews: Number((1 - share * 2).toFixed(6)) }
  }
  const result: number[] = []
  let accumulated = 0
  raw.forEach((value, index) => {
    if (index === raw.length - 1) {
      result.push(Number((1 - accumulated).toFixed(6)))
      return
    }
    const share = Number((value / total).toFixed(6))
    result.push(share)
    accumulated = Number((accumulated + share).toFixed(6))
  })
  return { traffic: result[0], reputation: result[1], reviews: result[2] }
}

/* -------------------------------------------------------------------------- */
/* CSV 解析                                                                     */
/* -------------------------------------------------------------------------- */

/** CSV 行解析（支持引号包裹、字段内逗号与转义引号、CRLF） */
export function parseCsvRows(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let field = ''
  let inQuotes = false

  for (let index = 0; index < text.length; index += 1) {
    const char = text[index]
    if (inQuotes) {
      if (char === '"') {
        if (text[index + 1] === '"') {
          field += '"'
          index += 1
        } else {
          inQuotes = false
        }
      } else {
        field += char
      }
    } else if (char === '"') {
      inQuotes = true
    } else if (char === ',') {
      row.push(field)
      field = ''
    } else if (char === '\n') {
      row.push(field)
      rows.push(row)
      row = []
      field = ''
    } else if (char !== '\r') {
      field += char
    }
  }
  if (field.length > 0 || row.length > 0) {
    row.push(field)
    rows.push(row)
  }
  return rows
}

/**
 * 解析竞品 CSV
 *
 * - 跳过 `#` 开头的注释行（文件首行的 SYNTHETIC DATA 声明即此类）；
 * - 表头按**列名**映射，不依赖列顺序；
 * - 关键字段（key / 经纬度）缺失或非法的行直接丢弃。
 */
export function parseCompetitorCsv(text: string): ICompetitorPoint[] {
  const rows = parseCsvRows(text).filter(
    (row) => row.length > 1 && row[0].trim() !== '' && !row[0].trim().startsWith('#'),
  )
  const headerIndex = rows.findIndex((row) => row[0].trim() === 'competitor_key')
  if (headerIndex < 0) return []

  const header = rows[headerIndex].map((cell) => cell.trim())
  const columnIndex = new Map<string, number>()
  header.forEach((name, index) => columnIndex.set(name, index))

  const textOf = (row: string[], name: string): string => {
    const index = columnIndex.get(name)
    return index === undefined ? '' : (row[index] ?? '').trim()
  }
  const numberOf = (row: string[], name: string): number => {
    const parsed = Number(textOf(row, name))
    return Number.isFinite(parsed) ? parsed : 0
  }
  /** 严格数值解析：字段缺失或非法时返回 null（用于丢弃整行） */
  const requiredNumberOf = (row: string[], name: string): number | null => {
    const raw = textOf(row, name)
    if (raw === '') return null
    const parsed = Number(raw)
    return Number.isFinite(parsed) ? parsed : null
  }

  const points: ICompetitorPoint[] = []
  rows.slice(headerIndex + 1).forEach((row) => {
    const key = textOf(row, 'competitor_key')
    if (!key) return
    const longitude = requiredNumberOf(row, 'longitude')
    const latitude = requiredNumberOf(row, 'latitude')
    if (longitude === null || latitude === null) return
    points.push({
      key,
      brandName: textOf(row, 'brand_name'),
      brandType: textOf(row, 'brand_type'),
      storeName: textOf(row, 'store_name'),
      category: textOf(row, 'category'),
      longitude,
      latitude,
      rating: numberOf(row, 'rating'),
      reviewCount: numberOf(row, 'review_count'),
      estimatedDailyTraffic: numberOf(row, 'estimated_daily_traffic'),
      avgOrderValueYuan: numberOf(row, 'avg_order_value_yuan'),
      businessAreaSqm: numberOf(row, 'business_area_sqm'),
      source: textOf(row, 'source'),
      dataSource: textOf(row, 'data_source'),
      snapshotDate: textOf(row, 'snapshot_date'),
    })
  })
  return points
}

/**
 * 判断 CSV 是否带 SYNTHETIC DATA 声明
 *
 * 界面上的「合成数据」标注由**文件自身的声明**驱动，避免写死。
 */
export function hasSyntheticDeclaration(text: string): boolean {
  const firstLine = text.split(/\r?\n/).find((line) => line.trim().length > 0) ?? ''
  return firstLine.trim().startsWith('#') && firstLine.includes('SYNTHETIC DATA')
}

/* -------------------------------------------------------------------------- */
/* 网格化                                                                        */
/* -------------------------------------------------------------------------- */

/** 构造网格几何：以圆心为中心、边长 2×半径的正方形网格 */
export function buildHeatmapGrid(center: IGeoPoint, radiusM: number, gridSize = DEFAULT_GRID_SIZE): IHeatmapGrid {
  const size = Math.max(1, Math.floor(gridSize))
  const halfLat = radiusM / METERS_PER_DEGREE_LAT
  const cosLat = Math.max(0.01, Math.cos((center.latitude * Math.PI) / 180))
  const halfLng = radiusM / (METERS_PER_DEGREE_LAT * cosLat)
  const minLatitude = center.latitude - halfLat
  const maxLatitude = center.latitude + halfLat
  const minLongitude = center.longitude - halfLng
  const maxLongitude = center.longitude + halfLng
  return {
    gridSize: size,
    minLongitude,
    maxLongitude,
    minLatitude,
    maxLatitude,
    cellSizeLongitude: (maxLongitude - minLongitude) / size,
    cellSizeLatitude: (maxLatitude - minLatitude) / size,
  }
}

/** 半径过滤：**半径外（含边界外）的点不计入** */
export function pointsWithinRadius(points: ICompetitorPoint[], center: IGeoPoint, radiusM: number): ICompetitorPoint[] {
  if (radiusM <= 0) return []
  return points.filter((point) => distanceMeters(center, point) <= radiusM)
}

/** 归一化到 0~1（全部相等时取 0.5，避免整片满强度） */
function minMaxScore(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return 0
  if (max <= min) return 0.5
  return (value - min) / (max - min)
}

/**
 * 生成网格化热力单元
 *
 * 打分口径（各分量先在半径内数据集上归一化，再按权重线性组合）：
 * - 客流分量：日均客流 min-max 归一化；
 * - 口碑分量：评分 / 5（裁剪到 0~1）；
 * - 评论量分量：log1p(评论数) 的 min-max 归一化（抑制长尾）。
 *
 * 单元强度 = min(1, 累计权重 / CELL_MASS_CAPACITY)；只返回有覆盖的单元。
 */
export function buildHeatmapCells(points: ICompetitorPoint[], options: IHeatmapOptions): IHeatmapCell[] {
  const { center, radiusM } = options
  const grid = buildHeatmapGrid(center, radiusM, options.gridSize ?? DEFAULT_GRID_SIZE)
  const weights = normalizeHeatmapWeights(options.weights)
  const covered = pointsWithinRadius(points, center, radiusM)
  if (covered.length === 0) return []

  const trafficValues = covered.map((point) => point.estimatedDailyTraffic)
  const trafficMin = Math.min(...trafficValues)
  const trafficMax = Math.max(...trafficValues)
  const logReviews = covered.map((point) => Math.log1p(Math.max(0, point.reviewCount)))
  const reviewsMin = Math.min(...logReviews)
  const reviewsMax = Math.max(...logReviews)

  const cells = new Map<string, IHeatmapCell>()

  covered.forEach((point, index) => {
    const trafficScore = minMaxScore(point.estimatedDailyTraffic, trafficMin, trafficMax)
    const reputationScore = Math.min(1, Math.max(0, point.rating / 5))
    const reviewsScore = minMaxScore(logReviews[index], reviewsMin, reviewsMax)
    const pointScore =
      weights.traffic * trafficScore + weights.reputation * reputationScore + weights.reviews * reviewsScore

    const col = Math.min(
      grid.gridSize - 1,
      Math.max(0, Math.floor((point.longitude - grid.minLongitude) / grid.cellSizeLongitude)),
    )
    const row = Math.min(
      grid.gridSize - 1,
      Math.max(0, Math.floor((point.latitude - grid.minLatitude) / grid.cellSizeLatitude)),
    )
    const id = `${row}-${col}`
    const existing = cells.get(id)
    if (!existing) {
      cells.set(id, {
        row,
        col,
        longitude: grid.minLongitude + (col + 0.5) * grid.cellSizeLongitude,
        latitude: grid.minLatitude + (row + 0.5) * grid.cellSizeLatitude,
        intensity: 0,
        mass: 0,
        storeCount: 0,
        brandComposition: {},
        totalDailyTraffic: 0,
        avgRating: null,
        totalReviewCount: 0,
      })
    }
    const cell = cells.get(id) as IHeatmapCell
    cell.mass += pointScore
    cell.storeCount += 1
    cell.brandComposition[point.brandType] = (cell.brandComposition[point.brandType] ?? 0) + 1
    cell.totalDailyTraffic += point.estimatedDailyTraffic
    cell.totalReviewCount += point.reviewCount
    cell.avgRating =
      cell.avgRating === null ? point.rating : (cell.avgRating * (cell.storeCount - 1) + point.rating) / cell.storeCount
  })

  return Array.from(cells.values()).map((cell) => ({
    ...cell,
    intensity: Math.min(1, cell.mass / CELL_MASS_CAPACITY),
  }))
}

/** 热力配色：低强度冷色 → 高强度暖色，返回 `r, g, b` 三元组 */
export function heatColorRgb(intensity: number): [number, number, number] {
  const value = Math.min(1, Math.max(0, intensity))
  const r = Math.round(59 + value * (196 - 59))
  const g = Math.round(130 - value * 74)
  const b = Math.round(246 - value * 214)
  return [r, g, b]
}
