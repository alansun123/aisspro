/**
 * 选址领域类型（契约冻结版）
 *
 * 契约来源：`00_项目管理/03_协同看板.md`「契约冻结」→ 接口 1｜选址评估
 * 逐字段对齐，**不得单方面变更字段名**。
 *
 * 冻结字段清单：
 * - Request: brand_type / longitude / latitude / radius_m / budget_per_sqm / weights
 * - Response.data: evaluation_id / candidates[] / model_version / data_freshness
 * - candidate: location_id / name / longitude / latitude / total_score / dimensions[]
 *   / risk_level / data_source
 * - dimension: code / label / score / weight / contribution
 */

/* -------------------------------------------------------------------------- */
/* 枚举取值域（见看板「枚举取值域冻结」）                                        */
/* -------------------------------------------------------------------------- */

/** 待选址品牌业态 —— `locations.brand_type`，6 值（A3 枚举归口，A2 建 CHECK 约束） */
export const BRAND_TYPES = ['餐饮', '零售', '咖啡', '便利店', '服饰', '健身'] as const
export type BrandType = (typeof BRAND_TYPES)[number]

/** 风险等级 —— `location_scores.risk_level`，3 值 */
export const RISK_LEVELS = ['LOW', 'MEDIUM', 'HIGH'] as const
export type RiskLevel = (typeof RISK_LEVELS)[number]

/**
 * 数据来源标记
 * FIXTURE = SYNTHETIC DATA（合成数据，A4 固定种子生成）
 * LIVE    = 真实第三方 API 数据
 * 二者不可混淆（看板「数据真实性标记」）
 */
export const DATA_SOURCES = ['FIXTURE', 'LIVE'] as const
export type DataSource = (typeof DATA_SOURCES)[number]

/** 评估半径可选值（米） */
export const RADIUS_OPTIONS = [500, 1000, 3000] as const
export type RadiusOption = (typeof RADIUS_OPTIONS)[number]

/* -------------------------------------------------------------------------- */
/* 评分维度（5 项，权重可自定义，总和归一化到 1.0）                              */
/* -------------------------------------------------------------------------- */

/**
 * 5 个评分维度的 code —— 与契约 `weights` / `dimensions[].code` 对应
 *
 * **顺序即冻结契约顺序**（看板「评分维度（5 项）」）：
 * `traffic` 人流量 / `population` 客群匹配度 / `rent` 租金性价比 /
 * `competition` 竞争环境 / `visibility` 可视性与可达性
 *
 * 缺陷 D-005：此前前端按 `traffic / competition / rent / population / visibility` 渲染，
 * 与冻结契约、与 A3 `features.py` 的 `DIMENSIONS` 注册表均不一致。
 * 雷达图轴序、贡献度柱序、权重滑块序、方案对比雷达轴序全部以本常量派生，
 * 改动本常量即同步生效（渲染侧不再各自硬编码顺序）。
 */
export const DIMENSION_CODES = ['traffic', 'population', 'rent', 'competition', 'visibility'] as const
export type DimensionCode = (typeof DIMENSION_CODES)[number]

/** 维度中文标签（看板「评分维度（5 项）」） */
export const DIMENSION_LABELS: Record<DimensionCode, string> = {
  traffic: '人流量',
  population: '客群匹配度',
  rent: '租金性价比',
  competition: '竞争环境',
  visibility: '可视性与可达性',
}

/** 权重对象 —— 5 个维度，键为 DimensionCode（表单原始刻度或归一化值，量纲由调用方保证） */
export type IWeights = Record<DimensionCode, number>

/* -------------------------------------------------------------------------- */
/* 契约主体类型                                                                */
/* -------------------------------------------------------------------------- */

/** 单个评分维度 */
export interface IDimension {
  code: DimensionCode
  label: string
  /** 维度得分 0–100 */
  score: number
  /** 该维度权重（已归一化，总和 1.0） */
  weight: number
  /** 该维度对综合分的贡献值 */
  contribution: number
}

/** 候选点位 */
export interface ILocation {
  location_id: number
  name: string
  longitude: number
  latitude: number
  /** 综合评分 0–100 */
  total_score: number
  dimensions: IDimension[]
  risk_level: RiskLevel
  data_source: DataSource
}

/** 评估请求 */
export interface IEvaluateRequest {
  brand_type: BrandType
  longitude: number
  latitude: number
  radius_m: RadiusOption
  budget_per_sqm: number
  /** 5 个维度权重，**已归一化，总和为 1.0** */
  weights: IWeights
}

/** 评估响应体 */
export interface IEvaluateResponse {
  evaluation_id: string
  candidates: ILocation[]
  model_version: string
  data_freshness: string
}

/**
 * 选址评估条件（表单模型）
 * 与 `IEvaluateRequest` 同构，区别在于：
 * - `weights` 保存的是**表单原始权重（0–100 整数刻度）**，提交前由 `normalizeWeights` 归一化为总和 1.0；
 * - 归一化后的值才是契约 `IEvaluateRequest.weights`。
 */
export interface ILocationCriteria {
  brand_type: BrandType
  longitude: number
  latitude: number
  radius_m: RadiusOption
  budget_per_sqm: number
  /** 表单原始权重（0–100 整数），提交前归一化 */
  weights: IWeights
}

/**
 * 方案最近一次评分（后端 `LocationScoreView`，snake_case）
 *
 * 后端未在方案详情中回传 `data_source`，该字段由前端从评估时的候选点位本地记录。
 */
export interface ILatestScore {
  id: number
  location_id: number
  /** 综合评分 0–100 */
  total_score: number
  /** 五维评分分解 */
  dimensions: IDimension[]
  /** 模型版本 */
  model_version: string
  risk_level: RiskLevel
  /** 评分计算时间 */
  evaluated_at: string
}

/**
 * 已保存方案（后端 `LocationDetailResponse`，snake_case）
 *
 * - `id / name / longitude / latitude / brand_type / budget_per_sqm / created_at / updated_at / latest_score`
 *   为后端返回字段；
 * - `radius_m / weights / evaluation_id / remark / data_source` 为**后端契约暂未覆盖的字段**，
 *   由前端本地补全（见 `src/utils/local-plans.ts`），仅用于本机会话的回顾与重新评估。
 */
export interface ISavedPlan {
  id: number
  name: string
  longitude: number
  latitude: number
  brand_type: BrandType
  budget_per_sqm: number
  /** 创建时间 */
  created_at?: string
  /** 最后更新时间 */
  updated_at?: string
  /** 最近一次评分（无评分记录时为 null） */
  latest_score?: ILatestScore | null
  /** 评估半径（本地补全） */
  radius_m?: RadiusOption
  /** 评估时使用的权重（本地补全） */
  weights?: IWeights
  /** 本次评估的 evaluation_id（本地补全） */
  evaluation_id?: string
  /** 方案备注（本地补全，US-025 AC3） */
  remark?: string
  /** 数据来源（本地补全，继承评估时的候选点位） */
  data_source?: DataSource
}

/**
 * 保存方案请求体
 *
 * 严格对齐后端 `SaveLocationRequest` 的 5 个字段（后端未开启
 * `fail-on-unknown-properties`，多传字段会被静默丢弃，故不传）。
 */
export interface ISavePlanRequest {
  name: string
  longitude: number
  latitude: number
  brand_type: BrandType
  budget_per_sqm: number
}

/* -------------------------------------------------------------------------- */
/* 评分等级（US-021 AC4）                                                      */
/* -------------------------------------------------------------------------- */

export type ScoreGrade = '优' | '良' | '中' | '差'

/** 评分等级阈值：优 85-100 / 良 70-84 / 中 55-69 / 差 <55 */
export function scoreGrade(score: number): ScoreGrade {
  if (score >= 85) return '优'
  if (score >= 70) return '良'
  if (score >= 55) return '中'
  return '差'
}

/** 风险等级中文标签 */
export const RISK_LEVEL_LABELS: Record<RiskLevel, string> = {
  LOW: '低风险',
  MEDIUM: '中风险',
  HIGH: '高风险',
}

/** 数据来源中文标签 */
export const DATA_SOURCE_LABELS: Record<DataSource, string> = {
  FIXTURE: '合成数据',
  LIVE: '真实数据',
}
