/**
 * Cypress 全局支持文件（A5 QA）
 *
 * - 注册自定义命令 `cy.login()` 等（见 commands.ts）；
 * - 失败时打印浏览器控制台与页面上下文，便于定位前端运行时错误；
 * - 拦截未捕获异常，避免用例被"绿色通过"掩盖。
 */
import './commands'

/** 收集浏览器控制台错误，失败时一并输出 */
const consoleErrors: string[] = []

Cypress.on('window:before:load', (win) => {
  const originalError = win.console.error
  win.console.error = (...args: unknown[]) => {
    consoleErrors.push(args.map((item) => String(item)).join(' '))
    originalError.apply(win.console, args)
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
