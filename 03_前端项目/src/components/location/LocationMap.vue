<template>
  <div class="location-map-wrapper">
    <div class="location-map">
      <div ref="mapContainer" class="location-map__canvas"></div>

      <!-- 占位示意图：未配置地图令牌时保证页面可用（评审问题 4 / 验收标准） -->
      <div v-if="usePlaceholder" class="location-map__placeholder">
        <div class="location-map__grid"></div>
        <div class="location-map__ring" :style="ringStyle"></div>
        <div class="location-map__center" :style="centerStyle"></div>
        <button
          v-for="item in projectedCandidates"
          :key="item.candidate.location_id"
          type="button"
          class="location-map__marker"
          :class="{ 'is-active': item.candidate.location_id === activeId }"
          :style="{ left: `${item.x}px`, top: `${item.y}px`, background: scoreColor(item.candidate.total_score) }"
          :title="`${item.candidate.name} · ${item.candidate.total_score} 分`"
          @click="emit('select', item.candidate)"
        >
          {{ item.index + 1 }}
        </button>
        <div class="location-map__tip">占位示意图 · 仅示意点位相对位置，非真实地图</div>
      </div>
    </div>

    <el-alert
      v-if="degradedReason"
      class="location-map__alert"
      type="warning"
      :closable="false"
      show-icon
      :title="degradedReason"
    />
  </div>
</template>

<script setup lang="ts">
/**
 * 选址地图
 *
 * - 配置 `VITE_MAPBOX_TOKEN` → 使用 Mapbox GL JS，标注候选点位并按评分色阶着色；
 * - 未配置 Mapbox 但配置 `VITE_AMAP_KEY` → 降级为高德底图；
 * - 两者都未配置 → 降级为占位示意图（页面不白屏，并有明确提示）。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { GeoJSONSource, Map as MapboxMap, Marker as MapboxMarker } from 'mapbox-gl'
import type { ILocation } from '@/types/location'
import type { IAmapMap, IAmapMarker, IAmapNamespace } from '@/types/amap'
import { buildCirclePolygon, projectToContainer, scoreColor } from '@/utils/geo'
import { loadAmap } from '@/utils/amap-loader'

interface Props {
  /** 中心点 */
  center: { longitude: number; latitude: number }
  /** 评估半径（米） */
  radiusM: number
  /** 候选点位 */
  candidates: ILocation[]
  /** 当前选中的候选点位 id */
  activeId?: number | null
  /** 地图选点模式 */
  pickMode?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  activeId: null,
  pickMode: false,
})

const emit = defineEmits<{
  (e: 'pick', payload: { longitude: number; latitude: number }): void
  (e: 'select', candidate: ILocation): void
}>()

const mapContainer = ref<HTMLDivElement | null>(null)
const usePlaceholder = ref(true)
const degradedReason = ref('')
const containerSize = ref({ width: 0, height: 0 })

const mapboxToken = import.meta.env.VITE_MAPBOX_TOKEN ?? ''
const amapKey = import.meta.env.VITE_AMAP_KEY ?? ''

let mapbox: MapboxMap | null = null
let mapboxMarkers: MapboxMarker[] = []
let mapboxNamespace: typeof import('mapbox-gl').default | null = null
let amapMap: IAmapMap | null = null
let amapMarkers: IAmapMarker[] = []
let amapCircle: { destroy(): void } | null = null
let amapNamespace: IAmapNamespace | null = null
let resizeObserver: ResizeObserver | null = null

/* ------------------------------ 占位图投影 ------------------------------ */

const ringStyle = computed(() => {
  const size = Math.min(containerSize.value.width, containerSize.value.height)
  return { width: `${size}px`, height: `${size}px`, left: '50%', top: '50%' }
})

const centerStyle = computed(() => ({ left: '50%', top: '50%' }))

const projectedCandidates = computed(() => {
  const { width, height } = containerSize.value
  if (!width || !height) return []
  return props.candidates.map((candidate, index) => {
    const point = projectToContainer(
      candidate.longitude,
      candidate.latitude,
      props.center,
      props.radiusM,
      width,
      height,
    )
    return { candidate, index, x: point.x, y: point.y }
  })
})

function updateSize(): void {
  const element = mapContainer.value
  if (!element) return
  containerSize.value = { width: element.clientWidth, height: element.clientHeight }
}

/* ------------------------------ Mapbox 渲染 ------------------------------ */

function renderMapboxRadius(): void {
  const map = mapbox
  if (!map) return
  const polygon = buildCirclePolygon(props.center, props.radiusM)
  const data = {
    type: 'Feature' as const,
    properties: {},
    geometry: { type: 'Polygon' as const, coordinates: [polygon] },
  }

  const existing = map.getSource('eval-radius')
  if (existing && 'setData' in existing) {
    ;(existing as GeoJSONSource).setData(data)
    return
  }
  map.addSource('eval-radius', { type: 'geojson', data })
  map.addLayer({
    id: 'eval-radius-fill',
    type: 'fill',
    source: 'eval-radius',
    paint: { 'fill-color': '#409eff', 'fill-opacity': 0.12 },
  })
  map.addLayer({
    id: 'eval-radius-line',
    type: 'line',
    source: 'eval-radius',
    paint: { 'line-color': '#409eff', 'line-width': 1.5, 'line-dasharray': [2, 2] },
  })
}

function renderMapboxMarkers(): void {
  const map = mapbox
  const namespace = mapboxNamespace
  if (!map || !namespace) return
  mapboxMarkers.forEach((marker) => marker.remove())
  mapboxMarkers = []

  props.candidates.forEach((candidate, index) => {
    const element = document.createElement('button')
    element.type = 'button'
    element.className = 'mapbox-candidate-marker'
    element.style.backgroundColor = scoreColor(candidate.total_score)
    element.textContent = String(index + 1)
    element.title = `${candidate.name} · ${candidate.total_score} 分`
    element.addEventListener('click', (event) => {
      event.stopPropagation()
      emit('select', candidate)
    })
    const marker = new namespace.Marker({ element }).setLngLat([candidate.longitude, candidate.latitude]).addTo(map)
    mapboxMarkers.push(marker)
  })
}

async function initMapbox(): Promise<void> {
  const container = mapContainer.value
  if (!container) throw new Error('地图容器不存在')

  const module = await import('mapbox-gl')
  const mapboxgl = module.default
  mapboxNamespace = mapboxgl
  mapboxgl.accessToken = mapboxToken

  const map = new mapboxgl.Map({
    container,
    style: 'mapbox://styles/mapbox/light-v11',
    center: [props.center.longitude, props.center.latitude],
    zoom: 13,
    attributionControl: false,
  })

  await new Promise<void>((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error('Mapbox 加载超时')), 15000)
    map.on('load', () => {
      window.clearTimeout(timer)
      resolve()
    })
    map.on('error', (event) => {
      const message = event.error?.message ?? '未知错误'
      window.clearTimeout(timer)
      reject(new Error(`Mapbox 加载失败：${message}`))
    })
  })

  mapbox = map
  map.on('click', (event) => {
    if (!props.pickMode) return
    emit('pick', {
      longitude: Number(event.lngLat.lng.toFixed(6)),
      latitude: Number(event.lngLat.lat.toFixed(6)),
    })
  })
  renderMapboxRadius()
  renderMapboxMarkers()
}

/* ------------------------------- 高德渲染 ------------------------------- */

function renderAmapMarkers(): void {
  const map = amapMap
  const namespace = amapNamespace
  if (!map || !namespace) return
  amapMarkers.forEach((marker) => marker.destroy())
  amapMarkers = []

  props.candidates.forEach((candidate, index) => {
    const marker = new namespace.Marker({
      position: [candidate.longitude, candidate.latitude],
      map,
      title: `${candidate.name} · ${candidate.total_score} 分`,
      content: `<div class="amap-candidate-marker" style="background:${scoreColor(candidate.total_score)}">${index + 1}</div>`,
    })
    amapMarkers.push(marker)
  })
}

async function initAmap(): Promise<void> {
  const container = mapContainer.value
  if (!container) throw new Error('地图容器不存在')

  const namespace = await loadAmap(amapKey)
  amapNamespace = namespace

  const map = new namespace.Map(container, {
    zoom: 13,
    center: [props.center.longitude, props.center.latitude],
    viewMode: '2D',
  })
  amapMap = map

  map.on('click', (event) => {
    if (!props.pickMode) return
    emit('pick', {
      longitude: Number(event.lnglat.lng.toFixed(6)),
      latitude: Number(event.lnglat.lat.toFixed(6)),
    })
  })

  amapCircle = new namespace.Circle({
    center: [props.center.longitude, props.center.latitude],
    radius: props.radiusM,
    map,
    strokeColor: '#409eff',
    fillColor: '#409eff',
    fillOpacity: 0.12,
    strokeWeight: 1.5,
  })
  renderAmapMarkers()
}

/* ------------------------------- 初始化 ------------------------------- */

async function initMap(): Promise<void> {
  const failures: string[] = []

  if (mapboxToken) {
    try {
      await initMapbox()
      usePlaceholder.value = false
      degradedReason.value = ''
      return
    } catch {
      failures.push('Mapbox GL 初始化失败')
    }
  }

  if (amapKey) {
    try {
      await initAmap()
      usePlaceholder.value = false
      degradedReason.value = failures.length > 0 ? failures.join('；') : ''
      return
    } catch {
      failures.push('高德地图初始化失败')
    }
  }

  usePlaceholder.value = true
  degradedReason.value =
    failures.length > 0
      ? `${failures.join('；')}，已降级为占位示意图（仅示意点位相对位置，非真实地图）`
      : '未配置 VITE_MAPBOX_TOKEN / VITE_AMAP_KEY：地图已降级为占位示意图（仅示意点位相对位置，非真实地图）'
}

onMounted(() => {
  updateSize()
  if (typeof ResizeObserver !== 'undefined' && mapContainer.value) {
    resizeObserver = new ResizeObserver(() => updateSize())
    resizeObserver.observe(mapContainer.value)
  }
  void initMap()
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
  mapboxMarkers.forEach((marker) => marker.remove())
  mapboxMarkers = []
  amapMarkers.forEach((marker) => marker.destroy())
  amapMarkers = []
  amapCircle?.destroy()
  amapCircle = null
  mapbox?.remove()
  mapbox = null
  amapMap?.destroy()
  amapMap = null
})

/* -------------------------------- 联动 -------------------------------- */

watch(
  () => props.center,
  (center) => {
    if (mapbox) {
      mapbox.setCenter([center.longitude, center.latitude])
      renderMapboxRadius()
    }
    if (amapMap) {
      amapMap.setCenter([center.longitude, center.latitude])
    }
  },
  { deep: true },
)

watch(
  () => props.radiusM,
  () => {
    renderMapboxRadius()
  },
)

watch(
  () => props.candidates,
  () => {
    renderMapboxMarkers()
    renderAmapMarkers()
  },
  { deep: true },
)

watch(
  () => props.pickMode,
  (mode) => {
    if (mapContainer.value) {
      mapContainer.value.style.cursor = mode ? 'crosshair' : ''
    }
  },
)
</script>

<style scoped>
.location-map-wrapper {
  width: 100%;
}

.location-map__alert {
  margin-top: 8px;
}
</style>
