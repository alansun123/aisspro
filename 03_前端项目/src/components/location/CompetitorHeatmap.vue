<template>
  <div class="competitor-heatmap">
    <!--
      数据真实性横幅（F-001）
      竞品点集来自 `06_数据工程/data/fixtures/competitors.csv`（SYNTHETIC DATA 合成数据，
      全部 data_source=FIXTURE），**不得作为真实经营结论**。
    -->
    <div class="competitor-heatmap__banner">
      <el-tag type="warning" effect="dark" size="small">SYNTHETIC DATA（合成数据）</el-tag>
      <span class="competitor-heatmap__banner-text">
        data_source=FIXTURE · 竞品点集由数据工程侧固定种子生成，<strong>不可作为真实经营结论</strong>
      </span>
    </div>

    <!-- 控制区：半径滑块 + 三项权重 -->
    <div class="competitor-heatmap__controls">
      <div class="competitor-heatmap__radius">
        <div class="competitor-heatmap__control-head">
          <span class="competitor-heatmap__control-label">分析半径</span>
          <span class="competitor-heatmap__control-value">{{ radiusM }} m</span>
        </div>
        <el-slider
          v-model="radiusM"
          :min="MIN_RADIUS_M"
          :max="MAX_RADIUS_M"
          :step="100"
          :disabled="loading"
          show-input
          :show-input-controls="false"
          size="small"
        />
      </div>

      <div class="competitor-heatmap__weights">
        <div class="competitor-heatmap__control-head">
          <span class="competitor-heatmap__control-label">热力权重（归一化到 1.0）</span>
          <span class="competitor-heatmap__control-value">原始总和 {{ rawWeightSum }} / 100</span>
        </div>
        <div class="competitor-heatmap__weight-grid">
          <div v-for="field in WEIGHT_FIELDS" :key="field.key" class="competitor-heatmap__weight">
            <span class="competitor-heatmap__weight-label">{{ field.label }}</span>
            <el-input-number
              class="competitor-heatmap__weight-input"
              :model-value="rawWeights[field.key]"
              :min="0"
              :max="100"
              :step="5"
              size="small"
              controls-position="right"
              @update:model-value="(value: number | undefined) => setRawWeight(field.key, value)"
            />
            <span class="competitor-heatmap__weight-normalized">
              {{ (normalizedWeights[field.key] * 100).toFixed(1) }}%
            </span>
          </div>
        </div>
        <div class="text-muted">
          三项原始权重之和不等于 100 不影响使用，渲染时统一按比例归一化到 1.0；全 0 时退化为等权。
        </div>
      </div>
    </div>

    <!-- 热力画布 -->
    <div class="competitor-heatmap__canvas-wrap">
      <canvas ref="canvasRef" class="competitor-heatmap__canvas" @mousemove="onCanvasMove" @mouseleave="clearHover" />
      <div v-if="loading" class="competitor-heatmap__mask">竞品数据加载中…</div>
      <div v-else-if="!cells.length" class="competitor-heatmap__mask competitor-heatmap__mask--empty">
        当前半径内没有竞品点
      </div>
    </div>

    <!-- 图例 -->
    <div class="competitor-heatmap__legend">
      <span class="competitor-heatmap__legend-label">强度（0 → 1）</span>
      <span class="competitor-heatmap__legend-bar"></span>
      <span class="competitor-heatmap__legend-scale">
        <span>0</span>
        <span>1</span>
      </span>
    </div>

    <!-- 统计摘要 -->
    <div class="competitor-heatmap__summary">
      <el-tag size="small" type="info" effect="plain">半径内竞品 {{ coveredCount }} 家</el-tag>
      <el-tag size="small" type="info" effect="plain">命中网格 {{ cells.length }} 个</el-tag>
      <el-tag size="small" type="info" effect="plain">最高强度 {{ maxIntensity.toFixed(2) }}</el-tag>
      <el-tag size="small" type="info" effect="plain">日均客流合计 {{ totalTraffic }}</el-tag>
      <el-tag v-if="hoveredCell" size="small" type="warning" effect="plain">
        悬停格：{{ hoveredCell.storeCount }} 家 · 强度 {{ hoveredCell.intensity.toFixed(2) }}
      </el-tag>
    </div>

    <!-- 品牌构成 -->
    <div v-if="brandSummary.length" class="competitor-heatmap__brands">
      <span class="competitor-heatmap__brands-label">半径内品牌构成：</span>
      <el-tag v-for="item in brandSummary" :key="item.name" size="small" effect="plain">
        {{ item.name }} × {{ item.count }}
      </el-tag>
    </div>

    <!-- 数据未就绪 / 降级提示 -->
    <el-alert
      v-if="degradedReason"
      class="competitor-heatmap__alert"
      type="warning"
      show-icon
      :closable="false"
      :title="degradedReason"
    />

    <div class="competitor-heatmap__footnote">
      合成数据（SYNTHETIC DATA / data_source=FIXTURE）仅用于功能验证，强度数值不代表真实客流竞争强度。
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 竞品热力图（F-001，合成数据版）
 *
 * - 数据：`06_数据工程/data/fixtures/competitors.csv` → 构建期复制到 `public/data/competitors.csv`
 *   （产物不入库），前端运行时 fetch 该文件；文件缺失时降级为「数据未就绪」提示，不伪造任何数据。
 * - 计算：全部逻辑在 `@/utils/heatmap`（纯函数，可单测）；本组件只负责取数、交互与渲染。
 * - 渲染：canvas（devicePixelRatio 适配 + ResizeObserver 重绘），**不引入任何新依赖**。
 * - 口径：半径外的竞品点不计入；权重（客流 / 口碑 / 评论量）归一化到 1.0 后参与打分。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  MAX_RADIUS_M,
  MIN_RADIUS_M,
  buildHeatmapCells,
  buildHeatmapGrid,
  hasSyntheticDeclaration,
  heatColorRgb,
  normalizeHeatmapWeights,
  parseCompetitorCsv,
  type ICompetitorPoint,
  type IHeatmapCell,
  type IHeatmapWeights,
} from '@/utils/heatmap'

interface Props {
  /** 分析圆心 */
  center: { longitude: number; latitude: number }
  /** 初始半径（米） */
  initialRadiusM?: number
}

interface IWeightField {
  key: keyof IHeatmapWeights
  label: string
}

const props = withDefaults(defineProps<Props>(), {
  initialRadiusM: 1000,
})

/** 权重项（客流 / 口碑 / 评论量） */
const WEIGHT_FIELDS: IWeightField[] = [
  { key: 'traffic', label: '客流' },
  { key: 'reputation', label: '口碑' },
  { key: 'reviews', label: '评论量' },
]

/** 竞品 CSV 的静态路径（构建期复制到 public/data，构建产物不入库） */
const COMPETITOR_CSV_URL = `${import.meta.env.BASE_URL}data/competitors.csv`

const canvasRef = ref<HTMLCanvasElement | null>(null)
const loading = ref(true)
const degradedReason = ref('')
const points = ref<ICompetitorPoint[]>([])
const fileDeclaration = ref('')

const radiusM = ref(Math.min(MAX_RADIUS_M, Math.max(MIN_RADIUS_M, props.initialRadiusM)))
const rawWeights = ref<IHeatmapWeights>({ traffic: 40, reputation: 30, reviews: 30 })
const hoveredCell = ref<IHeatmapCell | null>(null)

let resizeObserver: ResizeObserver | null = null

/* --------------------------------- 数据 ---------------------------------- */

async function loadCompetitors(): Promise<void> {
  loading.value = true
  degradedReason.value = ''
  try {
    const response = await fetch(COMPETITOR_CSV_URL, { cache: 'no-cache' })
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }
    const text = await response.text()
    fileDeclaration.value = hasSyntheticDeclaration(text) ? 'SYNTHETIC DATA（合成数据）' : '未声明'
    const parsed = parseCompetitorCsv(text)
    if (parsed.length === 0) {
      points.value = []
      degradedReason.value = '竞品数据未就绪：public/data/competitors.csv 无有效记录，请先运行 npm run copy:competitors'
      return
    }
    points.value = parsed
  } catch (error: unknown) {
    points.value = []
    const message = error instanceof Error ? error.message : String(error)
    degradedReason.value = `竞品数据未就绪：${message}（请先运行 npm run copy:competitors，本视图使用 SYNTHETIC DATA / data_source=FIXTURE）`
  } finally {
    loading.value = false
  }
}

/* --------------------------------- 计算 ---------------------------------- */

const normalizedWeights = computed(() => normalizeHeatmapWeights(rawWeights.value))

const rawWeightSum = computed(() => WEIGHT_FIELDS.reduce((sum, field) => sum + (rawWeights.value[field.key] || 0), 0))

const grid = computed(() => buildHeatmapGrid(props.center, radiusM.value))

const cells = computed<IHeatmapCell[]>(() =>
  buildHeatmapCells(points.value, {
    center: props.center,
    radiusM: radiusM.value,
    weights: normalizedWeights.value,
  }),
)

const cellIndex = computed(() => {
  const map = new Map<string, IHeatmapCell>()
  cells.value.forEach((cell) => map.set(`${cell.row}-${cell.col}`, cell))
  return map
})

const coveredCount = computed(() => cells.value.reduce((sum, cell) => sum + cell.storeCount, 0))

const maxIntensity = computed(() => cells.value.reduce((max, cell) => Math.max(max, cell.intensity), 0))

const totalTraffic = computed(() => cells.value.reduce((sum, cell) => sum + cell.totalDailyTraffic, 0))

const brandSummary = computed(() => {
  const counter = new Map<string, number>()
  cells.value.forEach((cell) => {
    Object.entries(cell.brandComposition).forEach(([brand, count]) => {
      counter.set(brand, (counter.get(brand) ?? 0) + count)
    })
  })
  return Array.from(counter.entries())
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 8)
})

/* --------------------------------- 渲染 ---------------------------------- */

function draw(): void {
  const canvas = canvasRef.value
  if (!canvas) return
  const width = canvas.clientWidth
  const height = canvas.clientHeight
  if (!width || !height) return

  const ratio = window.devicePixelRatio || 1
  const targetWidth = Math.round(width * ratio)
  const targetHeight = Math.round(height * ratio)
  if (canvas.width !== targetWidth || canvas.height !== targetHeight) {
    canvas.width = targetWidth
    canvas.height = targetHeight
  }

  const context = canvas.getContext('2d')
  if (!context) return
  context.setTransform(ratio, 0, 0, ratio, 0, 0)
  context.clearRect(0, 0, width, height)

  // 底色
  context.fillStyle = '#f5f7fa'
  context.fillRect(0, 0, width, height)

  const gridInfo = grid.value
  const cellWidth = width / gridInfo.gridSize
  const cellHeight = height / gridInfo.gridSize

  // 热力格（row 自南向北，屏幕 y 轴自上向下，故行号需翻转）
  cells.value.forEach((cell) => {
    const [r, g, b] = heatColorRgb(cell.intensity)
    const alpha = 0.25 + cell.intensity * 0.6
    context.fillStyle = `rgba(${r}, ${g}, ${b}, ${alpha.toFixed(3)})`
    const left = cell.col * cellWidth
    const top = (gridInfo.gridSize - 1 - cell.row) * cellHeight
    context.fillRect(left, top, cellWidth, cellHeight)
  })

  // 半径圈（网格边长 = 2 × 半径，故半径像素 = 画布宽高的一半）
  context.strokeStyle = '#409eff'
  context.lineWidth = 1.5
  context.setLineDash([4, 4])
  context.beginPath()
  context.arc(width / 2, height / 2, Math.min(width, height) / 2, 0, Math.PI * 2)
  context.stroke()
  context.setLineDash([])

  // 圆心
  context.fillStyle = '#303133'
  context.beginPath()
  context.arc(width / 2, height / 2, 4, 0, Math.PI * 2)
  context.fill()

  // 悬停高亮
  const hover = hoveredCell.value
  if (hover) {
    context.strokeStyle = '#303133'
    context.lineWidth = 2
    context.strokeRect(hover.col * cellWidth, (gridInfo.gridSize - 1 - hover.row) * cellHeight, cellWidth, cellHeight)
  }
}

function onCanvasMove(event: MouseEvent): void {
  const canvas = canvasRef.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  const gridInfo = grid.value
  const x = event.clientX - rect.left
  const y = event.clientY - rect.top
  const longitude = gridInfo.minLongitude + (x / rect.width) * (gridInfo.maxLongitude - gridInfo.minLongitude)
  const latitude = gridInfo.maxLatitude - (y / rect.height) * (gridInfo.maxLatitude - gridInfo.minLatitude)
  const col = Math.min(
    gridInfo.gridSize - 1,
    Math.max(0, Math.floor((longitude - gridInfo.minLongitude) / gridInfo.cellSizeLongitude)),
  )
  const row = Math.min(
    gridInfo.gridSize - 1,
    Math.max(0, Math.floor((latitude - gridInfo.minLatitude) / gridInfo.cellSizeLatitude)),
  )
  hoveredCell.value = cellIndex.value.get(`${row}-${col}`) ?? null
}

function clearHover(): void {
  hoveredCell.value = null
}

/* --------------------------------- 交互 ---------------------------------- */

function setRawWeight(key: keyof IHeatmapWeights, value: number | undefined): void {
  const safe = typeof value === 'number' && Number.isFinite(value) ? Math.round(value) : 0
  rawWeights.value = { ...rawWeights.value, [key]: Math.min(100, Math.max(0, safe)) }
}

/* --------------------------------- 生命周期 -------------------------------- */

onMounted(() => {
  void loadCompetitors()
  if (typeof ResizeObserver !== 'undefined' && canvasRef.value) {
    resizeObserver = new ResizeObserver(() => draw())
    resizeObserver.observe(canvasRef.value)
  }
  draw()
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
})

watch([cells, radiusM, hoveredCell], () => {
  draw()
})

watch(
  () => props.center,
  () => {
    clearHover()
    draw()
  },
  { deep: true },
)

/** 外部半径变化（例如评估表单切换半径）时同步到滑块，用户仍可在此基础上微调 */
watch(
  () => props.initialRadiusM,
  (value) => {
    radiusM.value = Math.min(MAX_RADIUS_M, Math.max(MIN_RADIUS_M, Math.round(value)))
  },
)
</script>

<style scoped>
.competitor-heatmap {
  width: 100%;
}

.competitor-heatmap__banner {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 8px 10px;
  margin-bottom: 12px;
  border: 1px solid #e6a23c;
  border-radius: 4px;
  background: #fdf6ec;
}

.competitor-heatmap__banner-text {
  font-size: 13px;
  color: #7d5b21;
}

.competitor-heatmap__controls {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-bottom: 12px;
}

.competitor-heatmap__radius {
  flex: 1 1 280px;
  min-width: 240px;
}

.competitor-heatmap__weights {
  flex: 1 1 360px;
  min-width: 280px;
}

.competitor-heatmap__control-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.competitor-heatmap__control-label {
  font-size: 13px;
  font-weight: 600;
}

.competitor-heatmap__control-value {
  font-size: 12px;
  color: #909399;
}

.competitor-heatmap__weight-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 6px;
}

.competitor-heatmap__weight {
  display: flex;
  align-items: center;
  gap: 6px;
}

.competitor-heatmap__weight-label {
  font-size: 13px;
}

.competitor-heatmap__weight-input {
  width: 110px;
}

.competitor-heatmap__weight-normalized {
  font-size: 12px;
  color: #409eff;
  min-width: 48px;
}

.competitor-heatmap__canvas-wrap {
  position: relative;
  width: 100%;
  max-width: 520px;
  aspect-ratio: 1 / 1;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  overflow: hidden;
}

.competitor-heatmap__canvas {
  display: block;
  width: 100%;
  height: 100%;
}

.competitor-heatmap__mask {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  color: #909399;
  background: rgba(255, 255, 255, 0.72);
}

.competitor-heatmap__legend {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 8px 0;
}

.competitor-heatmap__legend-label,
.competitor-heatmap__legend-scale {
  font-size: 12px;
  color: #909399;
}

.competitor-heatmap__legend-bar {
  width: 160px;
  height: 10px;
  border-radius: 5px;
  background: linear-gradient(to right, rgb(59, 130, 246), rgb(196, 56, 32));
}

.competitor-heatmap__legend-scale {
  display: flex;
  gap: 138px;
}

.competitor-heatmap__summary {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.competitor-heatmap__brands {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
}

.competitor-heatmap__brands-label {
  font-size: 12px;
  color: #909399;
}

.competitor-heatmap__alert {
  margin-bottom: 8px;
}

.competitor-heatmap__footnote {
  font-size: 12px;
  color: #909399;
}
</style>
