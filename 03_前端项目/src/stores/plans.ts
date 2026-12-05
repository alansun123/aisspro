/**
 * 已保存方案 Store（US-025 保存 / 收藏，US-024 多方案对比）
 */

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { locationApi, type IPlanQuery } from '@/api/location'
import { readLocalPlanMeta, removeLocalPlanMeta, writeLocalPlanMeta, type ILocalPlanMeta } from '@/utils/local-plans'
import type { ISavedPlan, ISavePlanRequest } from '@/types/location'

/** 对比方案数量上限（US-024 AC1：选择 2-5 个方案） */
export const MAX_COMPARE_PLANS = 5

/** 把本地补全字段（后端契约暂未覆盖）合并进方案 */
function withLocalMeta(plan: ISavedPlan): ISavedPlan {
  const meta = readLocalPlanMeta()[String(plan.id)]
  if (!meta) return plan
  return {
    ...plan,
    radius_m: plan.radius_m ?? meta.radius_m,
    weights: plan.weights ?? meta.weights,
    evaluation_id: plan.evaluation_id ?? meta.evaluation_id,
    remark: plan.remark ?? meta.remark,
    data_source: plan.data_source ?? meta.data_source,
  }
}

export const usePlansStore = defineStore('plans', () => {
  const plans = ref<ISavedPlan[]>([])
  const loading = ref(false)
  const errorMessage = ref('')
  const selectedIds = ref<number[]>([])

  /** 已选中的对比方案 */
  const selectedPlans = computed<ISavedPlan[]>(() => plans.value.filter((plan) => selectedIds.value.includes(plan.id)))

  /** 拉取方案列表 */
  async function fetchPlans(query: IPlanQuery = {}): Promise<void> {
    loading.value = true
    errorMessage.value = ''
    try {
      const list = await locationApi.listPlans(query)
      plans.value = list.map(withLocalMeta)
      selectedIds.value = selectedIds.value.filter((id) => plans.value.some((plan) => plan.id === id))
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '方案列表加载失败'
    } finally {
      loading.value = false
    }
  }

  /**
   * 保存方案
   *
   * `payload` 只含后端 `SaveLocationRequest` 的 5 个字段；
   * `meta` 为后端契约暂未覆盖的字段（半径 / 权重 / evaluation_id / 备注 / 数据来源），
   * 由前端本地保存，供回顾与重新评估使用。
   */
  async function savePlan(payload: ISavePlanRequest, meta?: ILocalPlanMeta): Promise<ISavedPlan | null> {
    loading.value = true
    errorMessage.value = ''
    try {
      const saved = await locationApi.savePlan(payload)
      if (meta) writeLocalPlanMeta(saved.id, meta)
      const merged = withLocalMeta(saved)
      plans.value = [merged, ...plans.value.filter((plan) => plan.id !== merged.id)]
      return merged
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '方案保存失败'
      return null
    } finally {
      loading.value = false
    }
  }

  /** 取消收藏（逻辑删除） */
  async function removePlan(id: number): Promise<boolean> {
    loading.value = true
    errorMessage.value = ''
    try {
      await locationApi.deletePlan(id)
      plans.value = plans.value.filter((plan) => plan.id !== id)
      selectedIds.value = selectedIds.value.filter((selectedId) => selectedId !== id)
      removeLocalPlanMeta(id)
      return true
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '方案删除失败'
      return false
    } finally {
      loading.value = false
    }
  }

  /** 切换对比选择 */
  function toggleSelection(id: number): void {
    if (selectedIds.value.includes(id)) {
      selectedIds.value = selectedIds.value.filter((selectedId) => selectedId !== id)
      return
    }
    if (selectedIds.value.length >= MAX_COMPARE_PLANS) return
    selectedIds.value = [...selectedIds.value, id]
  }

  /** 清空对比选择 */
  function clearSelection(): void {
    selectedIds.value = []
  }

  return {
    plans,
    loading,
    errorMessage,
    selectedIds,
    selectedPlans,
    fetchPlans,
    savePlan,
    removePlan,
    toggleSelection,
    clearSelection,
  }
})
