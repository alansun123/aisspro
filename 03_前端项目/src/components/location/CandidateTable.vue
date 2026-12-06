<template>
  <el-table
    class="candidate-table"
    :data="candidates"
    size="small"
    border
    highlight-current-row
    :empty-text="'暂无候选点位'"
    @row-click="onRowClick"
  >
    <el-table-column type="index" label="#" width="48" />
    <el-table-column prop="name" label="候选点位" min-width="140" show-overflow-tooltip />
    <el-table-column label="综合评分" width="150">
      <template #default="{ row }">
        <div class="candidate-table__score">
          <el-progress
            :percentage="Number(row.total_score.toFixed(1))"
            :stroke-width="10"
            :color="scoreColor(row.total_score)"
          />
        </div>
      </template>
    </el-table-column>
    <el-table-column label="等级" width="80" align="center">
      <template #default="{ row }">
        <el-tag :type="gradeTagType(row.total_score)" size="small" effect="plain">
          {{ scoreGrade(row.total_score) }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column label="风险等级" width="100" align="center">
      <template #default="{ row }">
        <el-tag :type="riskTagType(row.risk_level)" size="small">
          {{ riskLabel(row.risk_level) }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column label="数据来源" width="110" align="center">
      <template #default="{ row }">
        <el-tag :type="row.data_source === 'FIXTURE' ? 'info' : 'success'" size="small" effect="plain">
          {{ dataSourceLabel(row.data_source) }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column label="操作" width="180" align="center">
      <template #default="{ row }">
        <!-- 两个文字按钮固定同一行（评审 #4：窄视口下 150px 列宽会把按钮挤成上下两行） -->
        <span class="candidate-table__actions">
          <el-button size="small" text type="primary" @click.stop="emit('select', row)">查看维度</el-button>
          <el-button size="small" text type="success" @click.stop="emit('save', row)">保存方案</el-button>
        </span>
      </template>
    </el-table-column>
  </el-table>
</template>

<script setup lang="ts">
/**
 * 候选点位列表（US-021 评分等级 / 数据真实性标记）
 */
import { RISK_LEVEL_LABELS, DATA_SOURCE_LABELS, scoreGrade, type ILocation, type RiskLevel } from '@/types/location'
import { scoreColor } from '@/utils/geo'

interface Props {
  candidates: ILocation[]
}

defineProps<Props>()

const emit = defineEmits<{
  (e: 'select', candidate: ILocation): void
  (e: 'save', candidate: ILocation): void
}>()

function riskLabel(level: RiskLevel): string {
  return RISK_LEVEL_LABELS[level]
}

function dataSourceLabel(source: 'FIXTURE' | 'LIVE'): string {
  return DATA_SOURCE_LABELS[source]
}

function gradeTagType(score: number): 'success' | 'warning' | 'info' | 'danger' {
  if (score >= 85) return 'success'
  if (score >= 70) return 'warning'
  if (score >= 55) return 'info'
  return 'danger'
}

function riskTagType(level: RiskLevel): 'success' | 'warning' | 'danger' {
  if (level === 'LOW') return 'success'
  if (level === 'MEDIUM') return 'warning'
  return 'danger'
}

function onRowClick(row: ILocation): void {
  emit('select', row)
}
</script>

<style scoped>
.candidate-table__score {
  width: 100%;
}

.candidate-table__actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}

.candidate-table__actions .el-button + .el-button {
  margin-left: 0;
}
</style>
