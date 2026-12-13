<template>
  <div class="plan-compare-table">
    <el-table
      :data="rows"
      size="small"
      border
      class="plan-compare-table__table"
      :empty-text="'请先在上方勾选方案进行对比（最多 5 个）'"
    >
      <el-table-column prop="name" label="点位名" min-width="120" show-overflow-tooltip />
      <el-table-column label="经纬度" min-width="140">
        <template #default="{ row }">
          <span class="text-muted">{{ row.longitude }}, {{ row.latitude }}</span>
        </template>
      </el-table-column>
      <el-table-column label="总分" width="88" align="center">
        <template #default="{ row }">
          <span v-if="row.totalScore !== null">{{ row.totalScore.toFixed(1) }}</span>
          <span v-else class="text-muted">—</span>
        </template>
      </el-table-column>
      <el-table-column
        v-for="code in DIMENSION_CODES"
        :key="code"
        :label="DIMENSION_LABELS[code]"
        width="96"
        align="center"
      >
        <template #default="{ row }">
          <span v-if="row.scores[code] !== null">{{ row.scores[code].toFixed(1) }}</span>
          <span v-else class="text-muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="标记" width="84" align="center">
        <template #default="{ row }">
          <el-tag v-if="row.marker === '最优'" type="success" size="small" effect="plain">最优</el-tag>
          <el-tag v-else-if="row.marker === '最差'" type="danger" size="small" effect="plain">最差</el-tag>
          <span v-else class="text-muted">—</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
/**
 * 多方案对比表格（US-024 / US-005 · F-002）
 *
 * 同屏展示 3–5 个点位的**总分 + 5 个维度分**，与 CSV 导出同源
 * （数据由 `utils/compare-export.ts` 的 `buildCompareRows` 派生）。
 */
import { computed } from 'vue'
import { DIMENSION_CODES, DIMENSION_LABELS, type ISavedPlan } from '@/types/location'
import { buildCompareRows } from '@/utils/compare-export'

interface Props {
  /** 已勾选待对比的方案（最多 5 个） */
  plans: ISavedPlan[]
}

const props = defineProps<Props>()

/** 对比行（总分 + 5 维分 + 最优/最差标记） */
const rows = computed(() => buildCompareRows(props.plans))
</script>

<style scoped>
.plan-compare-table {
  width: 100%;
  margin-bottom: 12px;
}
</style>
