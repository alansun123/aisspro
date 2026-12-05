/**
 * 已保存方案 Store（US-025 保存 / 收藏，US-024 多方案对比）
 */

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { locationApi, type IPlanQuery } from '@/api/location'
import type { ISavedPlan, ISavePlanRequest } from '@/types/location'

/** 对比方案数量上限（US-024 AC1：选择 2-5 个方案） */
export const MAX_COMPARE_PLANS = 5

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
      plans.value = await locationApi.listPlans(query)
      selectedIds.value = selectedIds.value.filter((id) => plans.value.some((plan) => plan.id === id))
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '方案列表加载失败'
    } finally {
      loading.value = false
    }
  }

  /** 保存方案 */
  async function savePlan(payload: ISavePlanRequest): Promise<ISavedPlan | null> {
    loading.value = true
    errorMessage.value = ''
    try {
      const saved = await locationApi.savePlan(payload)
      plans.value = [saved, ...plans.value]
      return saved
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
