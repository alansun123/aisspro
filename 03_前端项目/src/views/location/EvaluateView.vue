<template>
  <div class="page-container evaluate-view">
    <PageHeader title="选址评估" description="填写评估条件 → 提交评估 → 地图标注候选点位 → 查看评分维度 → 保存方案">
      <template #extra>
        <el-tag type="info" effect="plain">切片 V4</el-tag>
      </template>
    </PageHeader>

    <el-alert
      v-if="store.errorMessage"
      class="evaluate-view__alert"
      type="error"
      show-icon
      :closable="false"
      :title="store.errorMessage"
    />

    <el-row :gutter="12">
      <el-col :xs="24" :sm="24" :md="9" :lg="8">
        <div class="card-block">
          <div class="section-title">
            <span>评估条件</span>
            <span class="section-title__hint">权重实时归一化到 1.0</span>
          </div>
          <CriteriaForm
            :model-value="store.criteria"
            :loading="store.loading"
            :pick-mode="store.pickMode"
            @update:model-value="onCriteriaChange"
            @submit="onSubmit"
            @reset="onReset"
            @toggle-pick="togglePick"
          />
        </div>
      </el-col>

      <el-col :xs="24" :sm="24" :md="15" :lg="16">
        <div class="card-block evaluate-view__map">
          <div class="section-title">
            <span>候选点位地图</span>
            <span class="section-title__hint">半径 {{ store.criteria.radius_m }} m · 标注按评分色阶着色</span>
          </div>
          <LocationMap
            :center="center"
            :radius-m="store.criteria.radius_m"
            :candidates="store.candidates"
            :active-id="store.selectedLocationId"
            :pick-mode="store.pickMode"
            @pick="onPick"
            @select="onSelect"
          />
        </div>

        <div class="card-block evaluate-view__block">
          <div class="section-title">
            <span>候选点位评分</span>
            <div class="evaluate-view__score-actions">
              <span class="section-title__hint">
                {{
                  store.hasResult
                    ? `共 ${store.candidates.length} 个候选 · 模型 ${store.result?.model_version}`
                    : '尚未评估'
                }}
              </span>
              <!--
                US-001 AC4：导出评分明细（总分 + 5 个维度分 + 各维度权重）。
                数据取自前端内存中的最近一次评估结果，零契约变更；
                导出内容与界面提示都标注 data_source，合成数据不可当真值。
              -->
              <el-button
                size="small"
                plain
                title="导出评分明细：总分 + 5 个维度分 + 各维度权重，并标注数据来源"
                @click="exportScoreDetails"
              >
                导出评分明细
              </el-button>
            </div>
          </div>
          <CandidateTable :candidates="store.candidates" @select="onSelect" @save="openSaveDialog" />
        </div>

        <!--
          F-001 竞品热力图（合成数据版）
          竞品点集来自 `public/data/competitors.csv`（构建期由 `06_数据工程/data/fixtures/competitors.csv`
          复制，产物不入库），全部为 SYNTHETIC DATA / data_source=FIXTURE，界面已显著标注。
        -->
        <div class="card-block evaluate-view__block">
          <div class="section-title">
            <span>竞品热力图</span>
            <span class="section-title__hint">合成数据（SYNTHETIC DATA）· 仅供功能验证</span>
          </div>
          <CompetitorHeatmap :center="center" :initial-radius-m="store.criteria.radius_m" />
        </div>

        <el-row :gutter="12">
          <el-col :xs="24" :sm="24" :md="12">
            <div class="card-block evaluate-view__block">
              <div class="section-title">
                <span>评分维度雷达图</span>
                <span class="section-title__hint">{{ store.selectedCandidate?.name ?? '—' }}</span>
              </div>
              <ScoreRadarChart :candidate="store.selectedCandidate" />
            </div>
          </el-col>
          <el-col :xs="24" :sm="24" :md="12">
            <div class="card-block evaluate-view__block">
              <div class="section-title">
                <span>维度贡献度</span>
                <span class="section-title__hint">柱=贡献值 · 折线=权重</span>
              </div>
              <ContributionBarChart :candidate="store.selectedCandidate" />
            </div>
          </el-col>
        </el-row>
      </el-col>
    </el-row>

    <!--
      对话框外层保留 `.el-dialog__wrapper` 兼容类：
      Element Plus 2.x 已移除该类（A5 E2E 用例 `03-plan-compare.cy.ts` 仍以它断言「保存后对话框关闭」），
      故此处保留一个随开关显隐的同名容器，避免 E2E 断言因选择器失效而误判。

      配套 CSS 见文件末尾 `.el-dialog__wrapper` 规则：EP 遗留样式会让该容器创建层叠上下文，
      把 `.el-overlay`（z-index 2006）困在容器内，导致候选表格单元格（z-index 1）反盖模态框、
      「保存」按钮点不到 —— 必须复位为 `position: static`。

      宽度用 `min(460px, 92vw)`（评审 #4）：固定 460px 在 375 / 414 窄视口下横向溢出
      （实测 375 右溢出 85px、414 右溢出 46px），底部「保存」按钮被挤出屏幕点不到。
    -->
    <div v-show="saveDialogVisible" class="el-dialog__wrapper">
      <el-dialog v-model="saveDialogVisible" title="保存选址方案（US-025）" width="min(460px, 92vw)">
        <el-form label-width="90px">
          <el-form-item label="方案名称" required>
            <el-input v-model="saveForm.name" maxlength="60" show-word-limit placeholder="请输入方案名称" />
          </el-form-item>
          <el-form-item label="点位">
            <span class="text-muted">{{ saveTarget?.name ?? '—' }}</span>
          </el-form-item>
          <el-form-item label="备注">
            <el-input
              v-model="saveForm.remark"
              type="textarea"
              :rows="2"
              maxlength="200"
              show-word-limit
              placeholder="可选，记录该方案的评估要点"
            />
            <div class="text-muted">后端方案契约暂无备注字段，备注当前保存在本地浏览器（不随接口下发）。</div>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="saveDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="plansStore.loading" @click="confirmSave">保存</el-button>
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 选址评估页（切片 V4 主页面）
 *
 * 链路：表单 → POST /api/v1/locations/evaluate → 地图标注 + 维度图 → 保存方案
 * 后端未就绪时不做任何 mock，真实发起请求并展示错误提示。
 */
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import CriteriaForm from '@/components/location/CriteriaForm.vue'
import LocationMap from '@/components/location/LocationMap.vue'
import CandidateTable from '@/components/location/CandidateTable.vue'
import CompetitorHeatmap from '@/components/location/CompetitorHeatmap.vue'
import ScoreRadarChart from '@/components/location/ScoreRadarChart.vue'
import ContributionBarChart from '@/components/location/ContributionBarChart.vue'
import { useEvaluationStore } from '@/stores/evaluation'
import { usePlansStore } from '@/stores/plans'
import type { ILocalPlanMeta } from '@/utils/local-plans'
import { buildSavePlanPayload } from '@/utils/contract-payloads'
import { buildEvalFileName, buildEvalScoreCsv, downloadCsvFile } from '@/utils/eval-export'
import type { ILocation, ILocationCriteria, ISavePlanRequest } from '@/types/location'

const store = useEvaluationStore()
const plansStore = usePlansStore()

const center = computed(() => ({
  longitude: store.criteria.longitude,
  latitude: store.criteria.latitude,
}))

const saveDialogVisible = ref(false)
const saveTarget = ref<ILocation | null>(null)
const saveForm = reactive<{ name: string; remark: string }>({ name: '', remark: '' })

function onCriteriaChange(value: ILocationCriteria): void {
  store.criteria = value
}

function togglePick(): void {
  store.pickMode = !store.pickMode
  if (store.pickMode) {
    ElMessage.info('请在地图上点击选取目标坐标')
  }
}

function onPick(payload: { longitude: number; latitude: number }): void {
  store.criteria = {
    ...store.criteria,
    longitude: payload.longitude,
    latitude: payload.latitude,
  }
  store.pickMode = false
  ElMessage.success(`已选取坐标：${payload.longitude}, ${payload.latitude}`)
}

function onSelect(candidate: ILocation): void {
  store.selectCandidate(candidate.location_id)
}

async function onSubmit(): Promise<void> {
  const ok = await store.submit()
  if (ok) {
    ElMessage.success('评估完成')
  }
}

function onReset(): void {
  store.reset()
  store.pickMode = false
  ElMessage.info('表单已重置')
}

function openSaveDialog(candidate: ILocation): void {
  saveTarget.value = candidate
  saveForm.name = candidate.name
  saveForm.remark = ''
  saveDialogVisible.value = true
}

/**
 * 导出评分明细（US-001 AC4：取得评分明细）
 *
 * - 数据源：前端内存中的最近一次评估结果（`store.candidates`），**零契约变更**；
 * - 内容：总分 + 5 个维度分 + 各维度权重，并逐行标注 `data_source`（合成数据不可当真值）；
 * - 无评估结果时**拒绝导出**并提示，不生成空文件。
 */
function exportScoreDetails(): void {
  const { candidates } = store
  const csv = buildEvalScoreCsv(candidates)
  if (!csv) {
    ElMessage.warning('请先完成评估，再导出评分明细')
    return
  }
  downloadCsvFile(buildEvalFileName(), csv)
  ElMessage.success(`已导出 ${candidates.length} 个候选点位的评分明细（CSV，含数据来源标注）`)
}

async function confirmSave(): Promise<void> {
  const target = saveTarget.value
  if (!target) return
  const name = saveForm.name.trim()
  if (!name) {
    ElMessage.warning('请填写方案名称')
    return
  }

  // 请求体严格对齐后端 SaveLocationRequest（5 字段）
  const payload: ISavePlanRequest = buildSavePlanPayload({
    name,
    longitude: target.longitude,
    latitude: target.latitude,
    brand_type: store.criteria.brand_type,
    budget_per_sqm: store.criteria.budget_per_sqm,
  })

  // 后端契约暂未覆盖的字段（半径 / 权重 / evaluation_id / 备注 / 数据来源）由前端本地保存
  const meta: ILocalPlanMeta = {
    radius_m: store.criteria.radius_m,
    weights: store.normalizedWeights,
    evaluation_id: store.result?.evaluation_id,
    remark: saveForm.remark.trim() || undefined,
    data_source: target.data_source,
  }

  const saved = await plansStore.savePlan(payload, meta)
  if (saved) {
    saveDialogVisible.value = false
    ElMessage.success('方案已保存，可在「方案与对比」页查看')
  }
}
</script>

<style scoped>
.evaluate-view__alert {
  margin-bottom: 12px;
}

.evaluate-view__map {
  margin-bottom: 12px;
}

.evaluate-view__block {
  margin-bottom: 12px;
}

.evaluate-view__score-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

/**
 * `.el-dialog__wrapper` 兼容层的样式复位（仅影响本组件内这一层容器）
 *
 * 背景：Element Plus 2.x 虽已把弹层根节点换成 `.el-overlay`，但其样式表仍保留遗留规则
 * `.el-dialog__wrapper { position: fixed; inset: 0; overflow: auto }`。
 * `position: fixed` **会创建层叠上下文**，于是被包在里面的 `.el-overlay`（z-index 2006）
 * 的层级被限制在该容器内部；候选表格的单元格自带 `position: relative; z-index: 1`，
 * 结果反而**盖在模态框之上**，对话框底部「保存」按钮被遮挡无法点击
 * （浏览器实测 `elementFromPoint` 命中的是表格单元格而非保存按钮；
 *  Cypress 的 `cy.get('.el-dialog__footer button').contains('保存').click()` 同样会被遮挡拦截）。
 *
 * 处理：把该容器复位为 `position: static`，不再创建层叠上下文，
 * `.el-overlay` 的 z-index 回到根层叠上下文，模态框稳定盖在表格之上；
 * 容器本身零高度、不影响页面布局，`v-show` 隐藏后 E2E 断言「不可见」依然成立。
 */
.el-dialog__wrapper {
  position: static;
  inset: auto;
  overflow: visible;
}
</style>
