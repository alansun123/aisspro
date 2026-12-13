<template>
  <div class="page-container plans-view">
    <PageHeader title="方案与对比" description="保存的选址方案（US-025）与多方案评分对比（US-024）">
      <template #extra>
        <el-button :loading="plansStore.loading" @click="refresh">刷新</el-button>
      </template>
    </PageHeader>

    <el-alert
      v-if="!canRemove"
      class="plans-view__alert"
      type="info"
      show-icon
      :closable="false"
      title="取消收藏为破坏性操作：后端已将删除端点收敛为管理员（ADMIN）角色，当前账号不可执行；列表查看与多方案对比不受影响。"
    />

    <el-alert
      v-if="plansStore.errorMessage"
      class="plans-view__alert"
      type="error"
      show-icon
      :closable="false"
      :title="plansStore.errorMessage"
    />

    <div class="card-block">
      <div class="section-title">
        <span>已保存方案</span>
        <span class="section-title__hint">
          已选 {{ plansStore.selectedIds.length }} / 5 个方案用于对比（US-024 AC1）
        </span>
      </div>

      <el-table
        ref="tableRef"
        :data="plansStore.plans"
        size="small"
        border
        :empty-text="'暂无已保存方案'"
        @selection-change="onSelectionChange"
      >
        <el-table-column type="selection" width="46" />
        <el-table-column prop="name" label="方案名称" min-width="140" show-overflow-tooltip />
        <el-table-column prop="brand_type" label="业态" width="90" align="center" />
        <el-table-column label="坐标" width="180">
          <template #default="{ row }">
            <span class="text-muted">{{ row.longitude }}, {{ row.latitude }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="budget_per_sqm" label="预算(元/㎡)" width="120" align="center" />
        <el-table-column label="综合评分" width="120" align="center">
          <template #default="{ row }">
            <span v-if="row.latest_score">{{ Number(row.latest_score.total_score).toFixed(1) }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="风险等级" width="100" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.latest_score" size="small" effect="plain">{{ row.latest_score.risk_level }}</el-tag>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="数据来源" width="100" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.data_source" size="small" effect="plain" type="info">
              {{ row.data_source === 'FIXTURE' ? '合成数据' : '真实数据' }}
            </el-tag>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="备注" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.remark">{{ row.remark }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="110" align="center">
          <template #default="{ row }">
            <el-tooltip :disabled="canRemove" content="取消收藏需管理员（ADMIN）角色" placement="top">
              <span class="plans-view__remove">
                <el-button size="small" text type="danger" :disabled="!canRemove" @click="remove(row)">
                  取消收藏
                </el-button>
              </span>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="card-block plans-view__compare">
      <div class="section-title">
        <span>多方案评分对比</span>
        <div class="plans-view__compare-actions">
          <el-button v-if="plansStore.selectedIds.length > 0" size="small" text @click="plansStore.clearSelection()">
            清空选择
          </el-button>
          <el-button
            size="small"
            type="primary"
            plain
            :disabled="plansStore.selectedIds.length === 0"
            @click="exportCompareCsv"
          >
            导出对比表格
          </el-button>
        </div>
      </div>

      <div class="plans-view__source-note">{{ compareDataSourceNote }}</div>

      <PlanCompareTable :plans="plansStore.selectedPlans" />
      <PlanCompareChart :plans="plansStore.selectedPlans" />
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 方案列表与多方案对比（US-025 / US-024 / US-005）
 */
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { TableInstance } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PlanCompareChart from '@/components/location/PlanCompareChart.vue'
import PlanCompareTable from '@/components/location/PlanCompareTable.vue'
import { useAuthStore } from '@/stores/auth'
import { MAX_COMPARE_PLANS, usePlansStore } from '@/stores/plans'
import { buildCompareCsv, buildCompareFileName, buildCompareRows, downloadCsvFile } from '@/utils/compare-export'
import type { ISavedPlan } from '@/types/location'

const plansStore = usePlansStore()
const auth = useAuthStore()

/** 方案列表表格实例（超限时需要回滚勾选） */
const tableRef = ref<TableInstance>()

/**
 * 是否可执行「取消收藏」
 *
 * 后端 `DELETE /api/v1/locations/{id}` 仅 ADMIN 可用（D-003 裁决：本期无归属模型，
 * 破坏性删除收敛到管理员，USER 调用返回 403 / 3002）。
 *
 * 前端据 JWT 的 `roles` 声明判定，**fail-open**：
 * - 明确是 `USER` → 禁用按钮并给出说明，避免必然失败的请求；
 * - `ADMIN` / 演示会话 → 放行；
 * - 角色解析不出来（旧令牌 / 解析异常，`roles` 为空）→ 仍然放行，由服务端裁决，
 *   避免把管理员误锁在门外。
 */
const canRemove = computed(() => auth.isAdmin || auth.isDemo || auth.roles.length === 0)

onMounted(() => {
  void plansStore.fetchPlans()
})

function refresh(): void {
  void plansStore.fetchPlans()
}

function onSelectionChange(rows: ISavedPlan[]): void {
  if (rows.length > MAX_COMPARE_PLANS) {
    // 超限：明确拒绝并回滚多余勾选（US-024 AC1：对比上限 5 个）
    const excess = rows.slice(MAX_COMPARE_PLANS)
    excess.forEach((row) => {
      tableRef.value?.toggleRowSelection(row, false)
    })
    ElMessage.warning(`最多同时对比 ${MAX_COMPARE_PLANS} 个方案（US-024 AC1），已拒绝第 ${rows.length} 个选择`)
  }
  plansStore.selectedIds = rows.slice(0, MAX_COMPARE_PLANS).map((row) => row.id)
}

/**
 * 对比区数据来源标注
 *
 * 合成数据（SYNTHETIC DATA）与真实数据不可混淆（看板「数据真实性标记」），
 * 入口处必须明示，避免把合成数据评分当成真实经营结论。
 */
const compareDataSourceNote = computed(() => {
  const sources = new Set(plansStore.selectedPlans.map((plan) => plan.data_source ?? 'FIXTURE'))
  if (sources.size === 0 || (sources.size === 1 && sources.has('FIXTURE'))) {
    return '数据来源：data_source=FIXTURE · SYNTHETIC DATA（合成数据）。评分由合成数据生成，仅用于功能验证，不可对标真实经营结论。'
  }
  if (sources.has('FIXTURE') && sources.has('LIVE')) {
    return '数据来源：所选方案混合了 data_source=FIXTURE（合成数据）与 LIVE（真实数据），请按数据来源分别解读评分。'
  }
  return '数据来源：data_source=LIVE（真实数据）。评分基于真实第三方数据。'
})

/** 导出对比表格为 CSV（原生 Blob + a[download]，无第三方依赖） */
function exportCompareCsv(): void {
  const rows = buildCompareRows(plansStore.selectedPlans)
  if (rows.length === 0) {
    ElMessage.warning('请先勾选要对比的方案')
    return
  }
  downloadCsvFile(buildCompareFileName(), buildCompareCsv(rows))
  ElMessage.success(`已导出 ${rows.length} 个方案的对比表格（CSV）`)
}

async function remove(plan: ISavedPlan): Promise<void> {
  try {
    await ElMessageBox.confirm(`确认取消收藏方案「${plan.name}」？`, '提示', {
      type: 'warning',
      confirmButtonText: '确认取消',
      cancelButtonText: '再想想',
    })
  } catch {
    return
  }
  const ok = await plansStore.removePlan(plan.id)
  if (ok) {
    ElMessage.success('已取消收藏')
  }
}
</script>

<style scoped>
.plans-view__alert {
  margin-bottom: 12px;
}

.plans-view__compare {
  margin-top: 12px;
}

.plans-view__compare-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.plans-view__source-note {
  margin-bottom: 8px;
  font-size: 12px;
  color: #909399;
}

/* 禁用态按钮的 tooltip 包裹层（禁用按钮不派发鼠标事件，需由 span 承接） */
.plans-view__remove {
  display: inline-block;
}
</style>
