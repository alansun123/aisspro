<template>
  <!--
    外层滚动容器（评审 #4：窄视口）：容器过窄时不再继续压缩图表，
    由 `.echart` 的 min-width 兜住可读下限，超出部分改为容器内横向滚动，
    避免把页面本身撑出横向溢出。
  -->
  <div class="echart-scroll">
    <div ref="chartRef" class="echart" :style="{ height }"></div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

interface Props {
  /** ECharts 配置项 */
  option: EChartsOption
  /** 图表高度 */
  height?: string
}

const props = withDefaults(defineProps<Props>(), {
  height: '320px',
})

const chartRef = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

function render(): void {
  if (!chart) return
  chart.setOption(props.option, true)
}

onMounted(() => {
  if (!chartRef.value) return
  chart = echarts.init(chartRef.value)
  render()
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => chart?.resize())
    observer.observe(chartRef.value)
  }
})

watch(() => props.option, render, { deep: true })

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.echart-scroll {
  width: 100%;
  overflow-x: auto;
}

.echart {
  width: 100%;
  /* 图表可读下限：窄于该宽度时改为容器内横向滚动，而不是继续压缩 */
  min-width: 240px;
}
</style>
