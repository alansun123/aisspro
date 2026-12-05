/**
 * 地理投影与评分色阶工具
 *
 * 降级占位图需要把经纬度投影到容器像素坐标，
 * 这里使用以中心点为原点的等距圆柱近似（在小半径范围内误差可忽略）。
 */

/** 每纬度对应米数（近似） */
const METERS_PER_DEGREE_LAT = 111320

/** 容器内的一个投影点 */
export interface IProjectedPoint {
  x: number
  y: number
}

/** 评分 -> 颜色（0 分红 -> 100 分绿），用于地图标注与图表配色 */
export function scoreColor(score: number): string {
  const clamped = Math.max(0, Math.min(100, Number.isFinite(score) ? score : 0))
  const hue = (clamped / 100) * 120
  return `hsl(${hue.toFixed(1)}, 68%, 45%)`
}

/**
 * 把经纬度投影到容器像素坐标
 * @param longitude 经度
 * @param latitude 纬度
 * @param center 中心点
 * @param radiusM 评估半径（米），用于确定缩放比例
 * @param width 容器宽（px）
 * @param height 容器高（px）
 */
export function projectToContainer(
  longitude: number,
  latitude: number,
  center: { longitude: number; latitude: number },
  radiusM: number,
  width: number,
  height: number,
): IProjectedPoint {
  const safeRadius = Math.max(radiusM, 1)
  const metersPerDegreeLng = METERS_PER_DEGREE_LAT * Math.cos((center.latitude * Math.PI) / 180)
  const dx = (longitude - center.longitude) * metersPerDegreeLng
  const dy = (latitude - center.latitude) * METERS_PER_DEGREE_LAT
  const scale = Math.min(width, height) / (2 * safeRadius)
  return {
    x: width / 2 + dx * scale,
    y: height / 2 - dy * scale,
  }
}

/**
 * 生成以中心点为圆心、半径为 radiusM 的圆形多边形（用于 Mapbox 的填充图层）
 */
export function buildCirclePolygon(
  center: { longitude: number; latitude: number },
  radiusM: number,
  steps = 64,
): [number, number][] {
  const metersPerDegreeLat = METERS_PER_DEGREE_LAT
  const metersPerDegreeLng = METERS_PER_DEGREE_LAT * Math.cos((center.latitude * Math.PI) / 180)
  const points: [number, number][] = []
  for (let index = 0; index <= steps; index += 1) {
    const angle = (index / steps) * Math.PI * 2
    const deltaLng = (Math.cos(angle) * radiusM) / (metersPerDegreeLng || 1)
    const deltaLat = (Math.sin(angle) * radiusM) / metersPerDegreeLat
    points.push([center.longitude + deltaLng, center.latitude + deltaLat])
  }
  return points
}
