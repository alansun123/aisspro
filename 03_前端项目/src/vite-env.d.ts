/// <reference types="vite/client" />

/**
 * 前端环境变量类型声明
 * 变量一律来自 .env，禁止在代码里硬编码地址与密钥。
 */
interface ImportMetaEnv {
  /** 后端调用基地址，留空表示走同源 / Vite 代理 */
  readonly VITE_API_BASE_URL?: string
  /** Vite 开发代理目标 */
  readonly VITE_API_TARGET?: string
  /** Mapbox GL JS 令牌，留空则地图降级 */
  readonly VITE_MAPBOX_TOKEN?: string
  /** 高德 JS API Key（Mapbox 缺失时的二级降级） */
  readonly VITE_AMAP_KEY?: string
  /** 本地演示模式开关 */
  readonly VITE_DEMO_AUTH?: string
  /** 应用标题 */
  readonly VITE_APP_TITLE?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
