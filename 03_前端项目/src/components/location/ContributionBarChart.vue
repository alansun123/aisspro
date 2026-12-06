<template>
  <div class="contribution-chart">
    <EChart v-if="candidate" :option="option" :height="height" />
    <div v-else class="empty-hint">暂无贡献度数据</div>
  </div>
</template>

<script setup lang="ts">
/**
 * 维度贡献度柱状图
 *
 * 柱高 = 该维度对综合分的贡献值（契约 `dimensions[].contribution`），
 * 折线 = 该维度归一化权重（契约 `dimensions[].weight`）。
 */
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import EChart from '@/components/common/EChart.vue'
import { DIMENSION_CODES, DIMENSION_LABELS, type ILocation } from '@/types/location'
import { useIsMobileViewport } from '@/utils/breakpoints'
import { wrapAxisLabel } from '@/utils/chart-labels'

interface Props {
  candidate: ILocation | null
  height?: string
}

const props = withDefaults(defineProps<Props>(), {
  height: '320px',
})

/** 窄视口（评审 #4）：收窄网格留白、缩小字号并折行 x 轴标签，避免 5 个标签互相重叠 */
const isMobile = useIsMobileViewport()

const option = computed<EChartsOption>(() => {
  const { candidate } = props
  const labels = DIMENSION_CODES.map((code) =>
    isMobile.value ? wrapAxisLabel(DIMENSION_LABELS[code], 4) : DIMENSION_LABELS[code],
  )
  if (!candidate) {
    return { tooltip: {}, xAxis: { data: labels }, yAxis: {}, series: [] }
  }
  const contributions = DIMENSION_CODES.map((code) => {
    const dimension = candidate.dimensions.find((item) => item.code === code)
    return dimension ? dimension.contribution : 0
  })
  const weights = DIMENSION_CODES.map((code) => {
    const dimension = candidate.dimensions.find((item) => item.code === code)
    return dimension ? Number((dimension.weight * 100).toFixed(1)) : 0
  })

  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['贡献值', '权重(%)'], bottom: 0 },
    grid: isMobile.value ? { left: 32, right: 32, top: 24, bottom: 60 } : { left: 48, right: 48, top: 24, bottom: 48 },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { interval: 0, fontSize: isMobile.value ? 10 : 11, lineHeight: 12 },
    },
    yAxis: [
      { type: 'value', name: '贡献值', min: 0, nameTextStyle: { fontSize: isMobile.value ? 10 : 12 } },
      {
        type: 'value',
        name: '权重(%)',
        min: 0,
        max: 100,
        splitLine: { show: false },
        nameTextStyle: { fontSize: isMobile.value ? 10 : 12 },
      },
    ],
    series: [
      {
        name: '贡献值',
        type: 'bar',
        barMaxWidth: 36,
        data: contributions,
        itemStyle: { color: '#409eff', borderRadius: [4, 4, 0, 0] },
      },
      {
        name: '权重(%)',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        data: weights,
        itemStyle: { color: '#e6a23c' },
      },
    ],
  }
})
</script>

<style scoped>
.contribution-chart {
  width: 100%;
}
</style>
