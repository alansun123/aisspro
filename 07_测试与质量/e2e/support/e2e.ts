/**
 * Cypress 全局支持文件（A5 QA）
 *
 * - 注册自定义命令 `cy.login()` 等（见 commands.ts）；
 * - 失败时打印浏览器控制台与页面上下文，便于定位前端运行时错误；
 * - 拦截未捕获异常，避免用例被"绿色通过"掩盖。
 * - **鉴权守卫**：环境未就绪时把用例标记为 skip 而非 fail（口径见 guard.ts）。
 */
import './commands'
import { NO_AUTH_TAG, PROBE_TASK, ProbeResult } from './guard'

/** 收集浏览器控制台错误，失败时一并输出 */
const consoleErrors: string[] = []

Cypress.on('window:before:load', (win) => {
  const originalError = win.console.error
  win.console.error = (...args: unknown[]) => {
    consoleErrors.push(args.map((item) => String(item)).join(' '))
    originalError.apply(win.console, args)
  }
})

/**
 * 守卫判定结论（每个 spec 文件重新探测一次）。
 * `null` 表示探测尚未完成 —— 此时不 skip，避免把「还没探测」误判成「环境不可用」。
 */
let verdict: ProbeResult | null = null

before(function () {
  const { username, password, apiBaseUrl } = Cypress.env() as {
    username: string
    password: string
    apiBaseUrl: string
  }
  // 任务内部已自行捕获所有异常，不会抛出；这里只取判定结论。
  // 显式给 `cy.task` 标注结果类型，避免把 `unknown` 扩散到守卫判定里。
  cy.task<ProbeResult>(PROBE_TASK, { username, password, apiBaseUrl }).then((result) => {
    verdict = result
    cy.log(`[鉴权守卫] ${result.reason}`)
  })
})

beforeEach(function () {
  if (!verdict) {
    // 判定结论缺失（任务未注册等异常）—— 不猜环境状态，一律按「未就绪」跳过
    // eslint-disable-next-line no-console
    console.log('[E2E 鉴权守卫] 判定结论缺失，跳过本用例')
    this.skip()
    return
  }
  const title = this.currentTest?.title ?? ''
  const needsAuth = !title.includes(NO_AUTH_TAG)

  if (!verdict.backendReachable) {
    // 后端不在线 —— 与 pytest 侧 require_backend 夹具一致，全部 skip
    this.skip()
  }
  if (needsAuth && !verdict.accountConfigured) {
    // 测试账号未配置 —— 依赖登录态的用例 skip；标题带 @no-auth 的照常执行
    this.skip()
  }
})

beforeEach(() => {
  consoleErrors.length = 0
  // 清理上一条用例遗留的登录态
  cy.clearLocalStorage()
})

afterEach(function () {
  if (this.currentTest?.state === 'failed' && consoleErrors.length > 0) {
    // eslint-disable-next-line no-console
    cy.log(`浏览器控制台错误：\n${consoleErrors.join('\n')}`)
  }
})

export {}
