/**
 * 视口断点（评审 #4：移动端适配）
 *
 * 单一来源：JS 侧（导航抽屉、图表选项）的窄视口判定与 CSS 侧媒体查询必须同口径。
 * CSS 媒体查询不支持 `var()`，无法直接引用 TS 常量，因此 CSS 里的 `max-width: 767px`
 * 由 `src/utils/__tests__/breakpoints.spec.ts` 扫描源码锁定，防止两处漂移。
 */
import { computed, onBeforeUnmount, onMounted, ref, type ComputedRef, type Ref } from 'vue'

/** 移动端断点：视口宽度 < 768px 视为窄视口（移动端） */
export const MOBILE_BREAKPOINT = 768

/** 与 `MOBILE_BREAKPOINT` 等价的 CSS 媒体查询条件 */
export const MOBILE_MEDIA_QUERY = `(max-width: ${MOBILE_BREAKPOINT - 1}px)`

/**
 * 窄视口判定（纯函数）
 *
 * 与 CSS 媒体查询同口径：`< 768px` 为窄视口，`>= 768px` 为桌面 / 平板。
 * 非有限数值（NaN / Infinity）一律按「非窄视口」处理，避免异常宽度把布局锁死在移动态。
 */
export function isMobileViewport(width: number): boolean {
  return Number.isFinite(width) && width < MOBILE_BREAKPOINT
}

/**
 * 响应式视口宽度
 *
 * 供需要随视口变化重算的组件使用（导航抽屉、图表选项）。
 * 非浏览器环境（SSR / 单测）退化为桌面宽度，不注册监听。
 */
export function useViewportWidth(): Ref<number> {
  const width = ref(typeof window === 'undefined' ? MOBILE_BREAKPOINT : window.innerWidth)
  if (typeof window === 'undefined') return width

  function onResize(): void {
    width.value = window.innerWidth
  }

  onMounted(() => {
    window.addEventListener('resize', onResize)
  })
  onBeforeUnmount(() => {
    window.removeEventListener('resize', onResize)
  })
  return width
}

/** 响应式「当前是否窄视口」 */
export function useIsMobileViewport(): ComputedRef<boolean> {
  const width = useViewportWidth()
  return computed(() => isMobileViewport(width.value))
}
