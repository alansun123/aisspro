/**
 * Cypress 配置（A5 QA · 切片 V5 端到端）
 *
 * 契约来源：`00_项目管理/03_协同看板.md`「契约冻结」——
 * 切片链路：登录 → 选址评估表单 → POST /api/v1/locations/evaluate →
 * 地图标注 + 维度图 → 保存方案 → 方案对比页。
 *
 * 端到端用例走**真实后端与真实数据库**，不做接口 mock：
 * mock 只能验证前端渲染，无法覆盖「前后端字段是否对得上」这一核心风险，
 * 而这正是本切片最需要被锁住的东西。
 *
 * 前置条件（见 docs/runbook.md）：
 *   1. 后端 http://localhost:8080 在线，且 AUTH_USERS 含测试账号；
 *   2. AI 评分服务 http://localhost:8000 在线；
 *   3. 前端 dev server http://localhost:5173 在线（VITE_API_BASE_URL 指向后端）。
 *
 * 鉴权守卫（2026-12-06 新增，与 pytest 侧口径一致）：
 *   后端不在线 → 全部用例 skip；
 *   后端在线但 AUTH_USERS 未配置测试账号 → 仅标题带 `@no-auth` 的用例执行，其余 skip。
 *   **skip 不 fail**：环境未就绪不记成产品缺陷，也不伪造通过。
 */
import { defineConfig } from 'cypress'
import { PROBE_TASK, ProbeResult } from './support/guard'

export default defineConfig({
  e2e: {
    // 前端 dev server 地址（可用 CYPRESS_BASE_URL 覆盖）
    baseUrl: process.env.CYPRESS_BASE_URL || 'http://localhost:5173',
    specPattern: 'cypress/e2e/**/*.cy.ts',
    supportFile: 'support/e2e.ts',
    fixturesFolder: 'cypress/fixtures',
    viewportWidth: 1440,
    viewportHeight: 900,
    defaultCommandTimeout: 15000,
    requestTimeout: 30000,
    responseTimeout: 30000,
    video: false,
    screenshotOnRunFailure: true,
    retries: { runMode: 1, openMode: 0 },
    env: {
      // 测试账号：默认用运行态 AUTH_USERS 中的演示账号 admin(ADMIN) / viewer(USER)。
      // 2026-12-07 站会裁决：**不**把 qa_tester / qa_tester_b / qa_admin 配进运行态 AUTH_USERS ——
      // 它们的默认口令是公开仓库里的明文，配进去等于把公开口令变成真实可用凭据。
      // **口令只从环境变量读，绝不内置任何明文**：未提供时留空 → 守卫登录探测失败 →
      // 判「账号未配置」→ 依赖登录态的用例 skip（不 fail、不伪造通过）。
      username: process.env.AISS_TEST_USER || 'admin',
      password: process.env.AISS_TEST_PASSWORD || '',
      // 后端地址（守卫直接探测后端；须与前端 VITE_API_BASE_URL 指向同一实例）
      apiBaseUrl: process.env.AISS_BASE_URL || 'http://localhost:8080',
      // 评估参数（冻结契约示例值）
      brandType: '餐饮',
      longitude: 121.4737,
      latitude: 31.2304,
      radiusM: 500,
      budgetPerSqm: 800,
    },

    /**
     * Node 侧任务：探测后端可达性与测试账号配置状态。
     *
     * 为什么用 `cy.task` 而不是 `cy.request`：
     * `cy.request` 在网络不通时会**抛错**，导致 `before` 钩子失败 → 整片用例 error；
     * 而「后端没起」属于**环境未就绪**，应当 skip 而非 fail。
     * 任务体内自行捕获所有异常并返回判定结论，守卫只按结论 skip。
     */
    setupNodeEvents(on) {
      on('task', {
        [PROBE_TASK]: async (credentials: {
          username: string
          password: string
          apiBaseUrl: string
        }): Promise<ProbeResult> => {
          const { username, password, apiBaseUrl } = credentials
          const base = apiBaseUrl.replace(/\/+$/, '')

          const conclude = (result: ProbeResult): ProbeResult => {
            // 终端可见（task 在 Node 侧执行），便于 CI 日志里直接看到判定结论
            // eslint-disable-next-line no-console
            console.log(`[E2E 鉴权守卫] ${result.reason}`)
            return result
          }

          // 1) 后端健康探测（/actuator/health 已在 SecurityConfig 的放行清单内）
          try {
            const health = await fetch(`${base}/actuator/health`, {
              signal: AbortSignal.timeout(5000),
            })
            if (health.status >= 500) {
              return conclude({
                backendReachable: false,
                accountConfigured: false,
                reason: `后端健康检查返回 HTTP ${health.status}（依赖可能不可用）`,
              })
            }
          } catch (error) {
            return conclude({
              backendReachable: false,
              accountConfigured: false,
              reason: `后端不可达（${base}）：${(error as Error).message}`,
            })
          }

          // 2) 登录探测 —— 拿到 token 才算「测试账号已配置」
          try {
            const response = await fetch(`${base}/api/v1/auth/login`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ username, password }),
              signal: AbortSignal.timeout(10000),
            })
            const raw = await response.text()
            let body: { code?: number; message?: string; data?: { token?: string } } | null = null
            try {
              body = JSON.parse(raw)
            } catch {
              body = null
            }
            if (body?.data?.token) {
              return conclude({
                backendReachable: true,
                accountConfigured: true,
                reason: `后端在线，测试账号 ${username} 已配置`,
              })
            }
            const code = body?.code ?? '未知'
            return conclude({
              backendReachable: true,
              accountConfigured: false,
              reason:
                `登录未成功（HTTP ${response.status}，业务码 ${code}），账号 ${username}：` +
                `请确认运行态 AUTH_USERS 含该账号，并通过环境变量 AISS_TEST_PASSWORD 提供口令` +
                `（本配置不内置任何明文口令）`,
            })
          } catch (error) {
            return conclude({
              backendReachable: true,
              accountConfigured: false,
              reason: `登录探测异常：${(error as Error).message}`,
            })
          }
        },
      })
    },
  },
})
