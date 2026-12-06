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
        <el-button v-if="plansStore.selectedIds.length > 0" size="small" text @click="plansStore.clearSelection()">
          清空选择
        </el-button>
      </div>
      <PlanCompareChart :plans="plansStore.selectedPlans" />
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 方案列表与多方案对比（US-025 / US-024）
 */
import { computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PlanCompareChart from '@/components/location/PlanCompareChart.vue'
import { useAuthStore } from '@/stores/auth'
import { usePlansStore } from '@/stores/plans'
import type { ISavedPlan } from '@/types/location'

const plansStore = usePlansStore()
const auth = useAuthStore()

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
  plansStore.selectedIds = rows.map((row) => row.id)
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

/* 禁用态按钮的 tooltip 包裹层（禁用按钮不派发鼠标事件，需由 span 承接） */
.plans-view__remove {
  display: inline-block;
}
</style>
