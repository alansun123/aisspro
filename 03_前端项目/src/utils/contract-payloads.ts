/**
 * 契约请求体构造（防字段名漂移）
 *
 * 缺陷 D-004：前端登录请求下发 `email`，后端 `LoginRequest` 要求 `username`，
 * 前后端字段名漂移导致真实登录必然 400 / 业务码 4001。
 *
 * 这里把请求体构造收敛到**纯函数**中，并由单元测试锁定字段名，
 * 避免同类漂移在迭代中再次发生。
 */

import type { BrandType, ISavePlanRequest } from '@/types/location'

/** 登录请求体 —— 后端 `LoginRequest { username, password }` */
export interface ILoginPayload {
  username: string
  password: string
}

/**
 * 构造登录请求体
 *
 * 用户输入的是邮箱（占位符「请输入邮箱」），但后端契约字段名为 `username`，
 * 因此把用户输入的账号作为 `username` 下发。
 */
export function buildLoginPayload(account: string, password: string): ILoginPayload {
  return { username: account.trim(), password }
}

/** 保存方案请求体所需的参数 */
export interface ISavePlanPayloadInput {
  name: string
  longitude: number
  latitude: number
  brand_type: BrandType
  budget_per_sqm: number
}

/**
 * 构造保存方案请求体
 *
 * 严格对齐后端 `SaveLocationRequest` 的 5 个字段；
 * 后端未开启 `fail-on-unknown-properties`，多传字段会被静默丢弃，
 * 因此 `radius_m / weights / evaluation_id / remark` 等字段**不随请求下发**，
 * 由前端本地保存（见 `utils/local-plans.ts`）。
 */
export function buildSavePlanPayload(input: ISavePlanPayloadInput): ISavePlanRequest {
  return {
    name: input.name.trim(),
    longitude: input.longitude,
    latitude: input.latitude,
    brand_type: input.brand_type,
    budget_per_sqm: input.budget_per_sqm,
  }
}
