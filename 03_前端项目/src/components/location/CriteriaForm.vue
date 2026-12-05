<template>
  <el-form
    ref="formRef"
    class="criteria-form"
    label-position="top"
    :model="modelValue"
    :rules="rules"
    :disabled="loading"
    novalidate
    @submit.prevent="onSubmit"
  >
    <el-form-item label="品牌业态" prop="brand_type">
      <el-select v-model="brandType" class="criteria-form__control" placeholder="请选择业态">
        <el-option v-for="type in BRAND_TYPES" :key="type" :label="type" :value="type" />
      </el-select>
      <div class="text-muted">取值域与看板冻结契约一致（餐饮 / 零售 / 咖啡 / 便利店 / 服饰 / 健身）</div>
    </el-form-item>

    <el-form-item label="目标坐标" prop="longitude">
      <div class="criteria-form__coord">
        <el-input-number
          class="criteria-form__control"
          :model-value="modelValue.longitude"
          :precision="6"
          :step="0.0001"
          :min="-180"
          :max="180"
          controls-position="right"
          placeholder="经度"
          @update:model-value="(value: number | undefined) => patch({ longitude: value ?? modelValue.longitude })"
        />
        <el-input-number
          class="criteria-form__control"
          :model-value="modelValue.latitude"
          :precision="6"
          :step="0.0001"
          :min="-90"
          :max="90"
          controls-position="right"
          placeholder="纬度"
          @update:model-value="(value: number | undefined) => patch({ latitude: value ?? modelValue.latitude })"
        />
      </div>
      <el-button
        class="criteria-form__pick"
        :type="pickMode ? 'warning' : 'default'"
        size="small"
        @click="emit('toggle-pick')"
      >
        {{ pickMode ? '正在地图选点…点击地图完成' : '在地图上选点' }}
      </el-button>
    </el-form-item>

    <el-form-item label="评估半径" prop="radius_m">
      <el-radio-group :model-value="modelValue.radius_m" @update:model-value="onRadiusChange">
        <el-radio-button v-for="radius in RADIUS_CHOICES" :key="radius" :value="radius">
          {{ radius }} m
        </el-radio-button>
      </el-radio-group>
    </el-form-item>

    <el-form-item label="每㎡预算（元/㎡）" prop="budget_per_sqm">
      <el-input-number
        class="criteria-form__control"
        :model-value="modelValue.budget_per_sqm"
        :min="1"
        :max="100000"
        :step="50"
        controls-position="right"
        @update:model-value="
          (value: number | undefined) => patch({ budget_per_sqm: value ?? modelValue.budget_per_sqm })
        "
      />
    </el-form-item>

    <el-form-item label="评分维度权重" prop="weights">
      <div class="criteria-form__weights">
        <div v-for="code in DIMENSION_CODES" :key="code" class="criteria-form__weight">
          <div class="criteria-form__weight-head">
            <span class="criteria-form__weight-label">{{ DIMENSION_LABELS[code] }}</span>
            <span class="criteria-form__weight-value">
              {{ (normalized[code] * 100).toFixed(1) }}%
              <span class="text-muted">（原始 {{ modelValue.weights[code] }}）</span>
            </span>
          </div>
          <el-slider
            :model-value="modelValue.weights[code]"
            :min="0"
            :max="100"
            :step="1"
            :show-tooltip="false"
            @update:model-value="(value: number | number[]) => setWeight(code, Array.isArray(value) ? value[0] : value)"
          />
        </div>
        <div class="criteria-form__weight-footer">
          <span
            >归一化后总和：<strong>{{ normalizedTotal }}</strong></span
          >
          <el-button size="small" text type="primary" @click="resetWeights">重置默认权重</el-button>
        </div>
      </div>
    </el-form-item>

    <div class="criteria-form__actions">
      <el-button type="primary" native-type="submit" :loading="loading">开始评估</el-button>
      <el-button :disabled="loading" @click="emit('reset')">重置表单</el-button>
    </div>
  </el-form>
</template>

<script setup lang="ts">
/**
 * 评估条件表单
 *
 * 权重滑块保存的是原始值（0–100），归一化结果实时展示在右侧，
 * 提交时由 store 组装为契约要求的 `weights`（总和 1.0）。
 */
import { computed, ref } from 'vue'
import type { FormInstance, FormRules } from 'element-plus'
import {
  BRAND_TYPES,
  DIMENSION_CODES,
  DIMENSION_LABELS,
  type DimensionCode,
  type ILocationCriteria,
} from '@/types/location'
import { DEFAULT_RAW_WEIGHTS, normalizeWeights } from '@/utils/weights'
import {
  RADIUS_CHOICES,
  validateBudget,
  validateLatitude,
  validateLongitude,
  validateWeightInputs,
} from '@/utils/validation'

interface Props {
  modelValue: ILocationCriteria
  loading: boolean
  pickMode: boolean
}

const props = defineProps<Props>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: ILocationCriteria): void
  (e: 'submit'): void
  (e: 'reset'): void
  (e: 'toggle-pick'): void
}>()

const formRef = ref<FormInstance>()

const normalized = computed(() => normalizeWeights(props.modelValue.weights))
const normalizedTotal = computed(() =>
  Object.values(normalized.value)
    .reduce((sum, value) => sum + value, 0)
    .toFixed(3),
)

const rules: FormRules<ILocationCriteria> = {
  brand_type: [{ required: true, message: '请选择品牌业态', trigger: 'change' }],
  longitude: [
    {
      validator: (_rule, value: unknown, callback) => {
        const error = validateLongitude(Number(value))
        callback(error ? new Error(error) : undefined)
      },
      trigger: 'change',
    },
  ],
  latitude: [
    {
      validator: (_rule, value: unknown, callback) => {
        const error = validateLatitude(Number(value))
        callback(error ? new Error(error) : undefined)
      },
      trigger: 'change',
    },
  ],
  radius_m: [
    {
      validator: (_rule, value: unknown, callback) => {
        const allowed = RADIUS_CHOICES
        callback(allowed.includes(value as number) ? undefined : new Error('半径仅支持 500 / 1000 / 3000 米'))
      },
      trigger: 'change',
    },
  ],
  budget_per_sqm: [
    {
      validator: (_rule, value: unknown, callback) => {
        const error = validateBudget(Number(value))
        callback(error ? new Error(error) : undefined)
      },
      trigger: 'change',
    },
  ],
  weights: [
    {
      validator: (_rule, value: unknown, callback) => {
        const error = validateWeightInputs(value as Record<string, number>)
        callback(error ? new Error(error) : undefined)
      },
      trigger: 'change',
    },
  ],
}

function patch(partial: Partial<ILocationCriteria>): void {
  emit('update:modelValue', { ...props.modelValue, ...partial })
}

const brandType = computed({
  get: () => props.modelValue.brand_type,
  set: (value: ILocationCriteria['brand_type']) => patch({ brand_type: value }),
})

function setWeight(code: DimensionCode, value: number | undefined): void {
  patch({ weights: { ...props.modelValue.weights, [code]: value ?? 0 } })
}

function resetWeights(): void {
  patch({ weights: { ...DEFAULT_RAW_WEIGHTS } })
}

function onRadiusChange(value: unknown): void {
  patch({ radius_m: value as ILocationCriteria['radius_m'] })
}

async function onSubmit(): Promise<void> {
  if (!formRef.value) {
    emit('submit')
    return
  }
  const valid = await formRef.value.validate().catch(() => false)
  if (valid) emit('submit')
}
</script>

<style scoped>
.criteria-form__control {
  width: 100%;
}

.criteria-form__coord {
  display: flex;
  gap: 8px;
  width: 100%;
}

.criteria-form__pick {
  margin-top: 6px;
}

.criteria-form__weights {
  width: 100%;
}

.criteria-form__weight {
  margin-bottom: 4px;
}

.criteria-form__weight-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
}

.criteria-form__weight-label {
  font-weight: 500;
}

.criteria-form__weight-value {
  color: #409eff;
  font-variant-numeric: tabular-nums;
}

.criteria-form__weight-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 4px;
  border-top: 1px dashed #ebeef5;
  font-size: 12px;
  color: #606266;
}

.criteria-form__actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
}

@media (max-width: 767px) {
  .criteria-form__coord {
    flex-direction: column;
  }
}
</style>
