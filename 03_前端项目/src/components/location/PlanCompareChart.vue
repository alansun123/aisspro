<template>
  <div class="plan-compare">
    <div class="plan-compare__block">
      <div class="section-title">
        <span>综合评分对比</span>
        <span class="section-title__hint">最优方案与最差方案已高亮（US-024 AC5）</span>
      </div>
      <EChart :option="barOption" height="320px" />
    </div>

    <div class="plan-compare__block">
      <div class="section-title">
        <span>维度得分对比</span>
        <span class="section-title__hint">仅展示包含维度分解的方案</span>
      </div>
      <EChart v-if="radarSeries.length > 0" :option="radarOption" height="340px" />
      <div v-else class="empty-hint">所选方案暂未返回维度分解数据</div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 多方案评分对比（US-024）
 * - 柱状图：各方案综合评分差异，最优 / 最差高亮
 * - 雷达图：各方案在 5 个评分维度上的得分对比
 */
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import EChart from '@/components/common/EChart.vue'
import { DIMENSION_CODES, DIMENSION_LABELS, type ISavedPlan } from '@/types/location'
import { scoreColor } from '@/utils/geo'
import { useIsMobileViewport } from '@/utils/breakpoints'
import { wrapAxisLabel } from '@/utils/chart-labels'

interface Props {
  plans: ISavedPlan[]
}

const props = defineProps<Props>()

/** 窄视口（评审 #4）：柱图收窄留白并旋转轴标签，雷达图缩小半径并折行轴名 */
const isMobile = useIsMobileViewport()

/** 有评分的方案（评分嵌套在后端 `latest_score` 中） */
const scoredPlans = computed(() => props.plans.filter((plan) => typeof plan.latest_score?.total_score === 'number'))

/** 最优 / 最差方案标签 */
function scoreLabel(score: number, isBest: boolean, isWorst: boolean): string {
  if (isBest) return `${score}（最优）`
  if (isWorst) return `${score}（最差）`
  return `${score}`
}

/** 最优 / 最差方案高亮描边 */
function scoreBorderColor(isBest: boolean, isWorst: boolean): string {
  if (isBest) return '#67c23a'
  if (isWorst) return '#f56c6c'
  return 'transparent'
}

const barOption = computed<EChartsOption>(() => {
  const plans = scoredPlans.value
  const names = plans.map((plan) => plan.name)
  const scores = plans.map((plan) => Number((plan.latest_score?.total_score ?? 0).toFixed(1)))
  const maxScore = scores.length > 0 ? Math.max(...scores) : 0
  const minScore = scores.length > 0 ? Math.min(...scores) : 0

  const data = plans.map((_plan, index) => {
    const score = scores[index]
    const isBest = scores.length > 1 && score === maxScore
    const isWorst = scores.length > 1 && score === minScore
    return {
      value: score,
      itemStyle: {
        color: scoreColor(score),
        borderColor: scoreBorderColor(isBest, isWorst),
        borderWidth: isBest || isWorst ? 3 : 0,
      },
      label: {
        show: true,
        position: 'top' as const,
        formatter: scoreLabel(score, isBest, isWorst),
      },
    }
  })

  let rotate = 0
  if (isMobile.value) {
    rotate = 30
  } else if (names.length > 3) {
    rotate = 20
  }

  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: isMobile.value ? { left: 34, right: 12, top: 32, bottom: 72 } : { left: 48, right: 24, top: 32, bottom: 64 },
    xAxis: {
      type: 'category',
      data: names,
      axisLabel: {
        interval: 0,
        rotate,
        fontSize: isMobile.value ? 10 : 11,
        lineHeight: 12,
      },
    },
    yAxis: {
      type: 'value',
      name: '综合评分',
      min: 0,
      max: 100,
      nameTextStyle: { fontSize: isMobile.value ? 10 : 12 },
    },
    series: [
      {
        name: '综合评分',
        type: 'bar',
        barMaxWidth: 48,
        data,
      },
    ],
  }
})

const radarSeries = computed(() =>
  props.plans
    .filter((plan) => Array.isArray(plan.latest_score?.dimensions) && plan.latest_score!.dimensions.length > 0)
    .map((plan) => {
      const values = DIMENSION_CODES.map((code) => {
        const dimension = plan.latest_score?.dimensions?.find((item) => item.code === code)
        return dimension ? dimension.score : 0
      })
      return {
        name: plan.name,
        value: values,
      }
    }),
)

const radarOption = computed<EChartsOption>(() => ({
  tooltip: {},
  legend: { data: radarSeries.value.map((item) => item.name), bottom: 0 },
  radar: {
    indicator: DIMENSION_CODES.map((code) => ({
      name: isMobile.value ? wrapAxisLabel(DIMENSION_LABELS[code], 5) : DIMENSION_LABELS[code],
      max: 100,
    })),
    radius: isMobile.value ? '55%' : '65%',
    ...(isMobile.value ? { axisName: { fontSize: 10, lineHeight: 12 } } : {}),
    splitArea: { areaStyle: { color: ['#fafcff', '#f2f7ff'] } },
  },
  series: [
    {
      type: 'radar',
      data: radarSeries.value,
    },
  ],
}))
</script>

<style scoped>
.plan-compare__block {
  margin-bottom: 16px;
}
</style>
