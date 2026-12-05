/**
 * 已保存方案的**本地补全信息**
 *
 * 后端 `locations` 表（冻结 9 字段）与 `SaveLocationRequest`（5 字段）均不包含
 * `radius_m / weights / evaluation_id / remark / data_source`，
 * 这些字段目前无法由后端持久化，因此由前端在保存时记录到 localStorage，
 * 仅用于本机的方案回顾、重新评估与备注展示（US-025 AC3）。
 *
 * 一旦后端在契约中开放这些字段，应改为以服务端返回为准，本文件可整体下线。
 */

import type { DataSource, IWeights, RadiusOption } from '@/types/location'

const STORAGE_KEY = 'aisspro.local-plans'

/** 方案的本地补全字段 */
export interface ILocalPlanMeta {
  /** 评估半径 */
  radius_m?: RadiusOption
  /** 评估时使用的权重（归一化后） */
  weights?: IWeights
  /** 本次评估的 evaluation_id */
  evaluation_id?: string
  /** 方案备注 */
  remark?: string
  /** 数据来源（继承评估时的候选点位） */
  data_source?: DataSource
}

function readAll(): Record<string, ILocalPlanMeta> {
  try {
    if (typeof window === 'undefined') return {}
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return {}
    const parsed: unknown = JSON.parse(raw)
    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) return {}
    return parsed as Record<string, ILocalPlanMeta>
  } catch {
    return {}
  }
}

function writeAll(map: Record<string, ILocalPlanMeta>): void {
  try {
    if (typeof window === 'undefined') return
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(map))
  } catch {
    /* 忽略存储异常（隐私模式等） */
  }
}

/** 读取全部方案的本地补全信息 */
export function readLocalPlanMeta(): Record<string, ILocalPlanMeta> {
  return readAll()
}

/** 记录单个方案的本地补全信息 */
export function writeLocalPlanMeta(id: number, meta: ILocalPlanMeta): void {
  const all = readAll()
  all[String(id)] = { ...all[String(id)], ...meta }
  writeAll(all)
}

/** 移除单个方案的本地补全信息 */
export function removeLocalPlanMeta(id: number): void {
  const all = readAll()
  delete all[String(id)]
  writeAll(all)
}

/** 取出某个方案的本地补全信息 */
export function getLocalPlanMeta(id: number): ILocalPlanMeta | undefined {
  return readAll()[String(id)]
}
