<template>
  <div class="radar-chart">
    <EChart v-if="candidate" :option="option" :height="height" />
    <div v-else class="empty-hint">暂无可展示的评分维度数据</div>
  </div>
</template>

<script setup lang="ts">
/**
 * 评分维度雷达图（US-022 AC4：维度得分以雷达图形式展示）
 */
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import EChart from '@/components/common/EChart.vue'
import { DIMENSION_CODES, DIMENSION_LABELS, type ILocation } from '@/types/location'
import { scoreColor } from '@/utils/geo'

interface Props {
  candidate: ILocation | null
  height?: string
}

const props = withDefaults(defineProps<Props>(), {
  height: '320px',
})

const option = computed<EChartsOption>(() => {
  const { candidate } = props
  const indicator = DIMENSION_CODES.map((code) => ({ name: DIMENSION_LABELS[code], max: 100 }))
  if (!candidate) {
    return { tooltip: {}, radar: { indicator }, series: [] }
  }
  const values = DIMENSION_CODES.map((code) => {
    const dimension = candidate.dimensions.find((item) => item.code === code)
    return dimension ? dimension.score : 0
  })
  const color = scoreColor(candidate.total_score)
  return {
    tooltip: {},
    legend: { data: [candidate.name], bottom: 0 },
    radar: {
      indicator,
      radius: '65%',
      splitArea: { areaStyle: { color: ['#fafcff', '#f2f7ff'] } },
    },
    series: [
      {
        type: 'radar',
        name: candidate.name,
        data: [
          {
            value: values,
            name: candidate.name,
            areaStyle: { color: 'rgba(64, 158, 255, 0.25)' },
            itemStyle: { color },
          },
        ],
      },
    ],
  }
})
</script>

<style scoped>
.radar-chart {
  width: 100%;
}
</style>
