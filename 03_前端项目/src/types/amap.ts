/**
 * 高德地图（AMap 2.0）最小类型定义
 *
 * 仅声明本项目实际使用到的能力，避免引入 `any`。
 * 高德 JS API 通过 script 标签动态加载（需要 `VITE_AMAP_KEY`）。
 */

export interface IAmapLngLat {
  lng: number
  lat: number
}

export interface IAmapMapEvent {
  lnglat: IAmapLngLat
}

export interface IAmapMarkerOptions {
  position: [number, number]
  map: IAmapMap
  title?: string
  content?: string
  offset?: { x: number; y: number }
}

export interface IAmapMarker {
  setPosition(position: [number, number]): void
  setContent(content: string): void
  destroy(): void
  on(event: string, handler: () => void): void
}

export interface IAmapMap {
  on(event: string, handler: (event: IAmapMapEvent) => void): void
  destroy(): void
  setZoom(zoom: number): void
  getZoom(): number
  setCenter(position: [number, number]): void
}

export interface IAmapNamespace {
  Map: new (container: HTMLElement | string, options: Record<string, unknown>) => IAmapMap
  Marker: new (options: IAmapMarkerOptions) => IAmapMarker
  Circle: new (options: {
    center: [number, number]
    radius: number
    map: IAmapMap
    strokeColor: string
    fillColor: string
    fillOpacity: number
    strokeWeight: number
  }) => { destroy(): void }
}
