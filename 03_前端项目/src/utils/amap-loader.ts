/**
 * 高德地图 JS API 动态加载器
 *
 * 仅在 `VITE_AMAP_KEY` 已配置时使用；未配置时地图降级为占位示意图。
 */

import type { IAmapNamespace } from '@/types/amap'

let amapPromise: Promise<IAmapNamespace> | null = null

function resolveAmap(): IAmapNamespace {
  const candidate = (window as unknown as { AMap?: IAmapNamespace }).AMap
  if (!candidate) {
    throw new Error('高德地图脚本已加载但未暴露 AMap 命名空间')
  }
  return candidate
}

/** 动态加载高德地图 JS API（同一页面只加载一次） */
export function loadAmap(key: string): Promise<IAmapNamespace> {
  if (amapPromise) return amapPromise

  amapPromise = new Promise<IAmapNamespace>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = `https://webapi.amap.com/maps?v=2.0&key=${encodeURIComponent(key)}`
    script.async = true
    script.onload = () => {
      try {
        resolve(resolveAmap())
      } catch (error) {
        reject(error instanceof Error ? error : new Error('高德地图初始化失败'))
      }
    }
    script.onerror = () => {
      reject(new Error('高德地图脚本加载失败，请检查 VITE_AMAP_KEY 与网络'))
    }
    document.head.appendChild(script)
  }).catch((error: unknown) => {
    amapPromise = null
    throw error instanceof Error ? error : new Error('高德地图脚本加载失败')
  })

  return amapPromise
}
