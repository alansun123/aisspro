/**
 * 401 跳登录的解耦通道
 *
 * `request.ts` 需要在 401 时跳转登录，但直接 import router 会产生循环依赖
 * （router -> stores -> api -> request）。因此由 router 在初始化时注册跳转实现。
 */

export type LoginRedirector = (redirectPath: string) => void

let redirector: LoginRedirector | null = null

/** 注册登录跳转实现（由 router/index.ts 调用） */
export function registerLoginRedirector(fn: LoginRedirector): void {
  redirector = fn
}

/** 触发登录跳转 */
export function triggerLoginRedirect(currentPath: string): void {
  if (redirector) {
    redirector(currentPath)
    return
  }
  // 兜底：极端情况下（router 尚未初始化）直接改写地址栏
  if (typeof window !== 'undefined') {
    window.location.assign(`/login?redirect=${encodeURIComponent(currentPath)}`)
  }
}
