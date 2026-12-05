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
 */
import { defineConfig } from 'cypress'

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
      // 测试账号（与后端 AUTH_USERS 一致）
      username: process.env.AISS_TEST_USER || 'qa_tester',
      password: process.env.AISS_TEST_PASSWORD || 'Qa@Test2026',
      // 评估参数（冻结契约示例值）
      brandType: '餐饮',
      longitude: 121.4737,
      latitude: 31.2304,
      radiusM: 500,
      budgetPerSqm: 800,
    },
  },
})
