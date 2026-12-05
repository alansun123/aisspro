/**
 * 选址评估 Store
 *
 * 职责：表单状态（原始权重）→ 归一化 → 调用评估接口 → 暴露候选点位与维度数据。
 *
 * 注意：`criteria.weights` 保存的是**表单原始权重**（滑块值 0–100），
 * 提交时由 `normalizedWeights` 归一化为总和 1.0 后才符合契约。
 */

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { locationApi } from '@/api/location'
import { normalizeWeights, DEFAULT_RAW_WEIGHTS, cloneWeights } from '@/utils/weights'
import { validateCriteria, type ValidationErrors } from '@/utils/validation'
import type { IEvaluateRequest, IEvaluateResponse, ILocation, ILocationCriteria } from '@/types/location'

/** 默认坐标：上海市人民广场 */
const DEFAULT_LONGITUDE = 121.4737
const DEFAULT_LATITUDE = 31.2304

export const useEvaluationStore = defineStore('evaluation', () => {
  const criteria = ref<ILocationCriteria>({
    brand_type: '餐饮',
    longitude: DEFAULT_LONGITUDE,
    latitude: DEFAULT_LATITUDE,
    radius_m: 1000,
    budget_per_sqm: 800,
    weights: cloneWeights(DEFAULT_RAW_WEIGHTS),
  })

  const result = ref<IEvaluateResponse | null>(null)
  const loading = ref(false)
  const errorMessage = ref('')
  const validationErrors = ref<ValidationErrors>({})
  const selectedLocationId = ref<number | null>(null)
  /** 地图选点模式 */
  const pickMode = ref(false)

  /** 归一化后的权重（总和恒为 1.0） */
  const normalizedWeights = computed(() => normalizeWeights(criteria.value.weights))

  /** 候选点位 */
  const candidates = computed<ILocation[]>(() => result.value?.candidates ?? [])

  /** 当前选中的候选点位（默认取第一名） */
  const selectedCandidate = computed<ILocation | null>(() => {
    if (candidates.value.length === 0) return null
    return candidates.value.find((item) => item.location_id === selectedLocationId.value) ?? candidates.value[0]
  })

  /** 是否已有评估结果 */
  const hasResult = computed(() => result.value !== null)

  /** 组装契约请求体（权重已归一化） */
  function buildRequest(): IEvaluateRequest {
    return {
      brand_type: criteria.value.brand_type,
      longitude: criteria.value.longitude,
      latitude: criteria.value.latitude,
      radius_m: criteria.value.radius_m,
      budget_per_sqm: criteria.value.budget_per_sqm,
      weights: normalizedWeights.value,
    }
  }

  /** 提交评估 */
  async function submit(): Promise<boolean> {
    const errors = validateCriteria(criteria.value)
    validationErrors.value = errors
    if (Object.keys(errors).length > 0) {
      errorMessage.value = '表单校验未通过，请检查输入'
      return false
    }

    loading.value = true
    errorMessage.value = ''
    try {
      const response = await locationApi.evaluate(buildRequest())
      result.value = response
      selectedLocationId.value = response.candidates.length > 0 ? response.candidates[0].location_id : null
      return true
    } catch (error) {
      result.value = null
      selectedLocationId.value = null
      errorMessage.value = error instanceof Error ? error.message : '评估请求失败'
      return false
    } finally {
      loading.value = false
    }
  }

  /** 选中候选点位 */
  function selectCandidate(locationId: number): void {
    selectedLocationId.value = locationId
  }

  /** 重置表单为默认值 */
  function reset(): void {
    criteria.value = {
      brand_type: '餐饮',
      longitude: DEFAULT_LONGITUDE,
      latitude: DEFAULT_LATITUDE,
      radius_m: 1000,
      budget_per_sqm: 800,
      weights: cloneWeights(DEFAULT_RAW_WEIGHTS),
    }
    validationErrors.value = {}
    errorMessage.value = ''
  }

  return {
    criteria,
    result,
    loading,
    errorMessage,
    validationErrors,
    selectedLocationId,
    pickMode,
    normalizedWeights,
    candidates,
    selectedCandidate,
    hasResult,
    buildRequest,
    submit,
    selectCandidate,
    reset,
  }
})
