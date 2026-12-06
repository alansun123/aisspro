/**
 * E2E 鉴权守卫 · 共享类型与常量（A5 QA）
 *
 * 守卫的目的：**环境未就绪 → skip，而非 fail**。
 * 账号未配置是环境问题，不是产品缺陷；记成 fail 会污染缺陷台账，记成 pass 则是伪造通过。
 *
 * 判定口径与 pytest 侧严格一致：
 * * pytest `require_backend` 夹具：后端不在线 → skip；
 * * pytest `auth_token` 夹具：登录未成功（账号未配置）→ skip；
 * * Cypress 侧：同样两级跳过，只有**显式标记 `@no-auth`** 的用例免于账号检查。
 */

/** 后端可达性 + 测试账号配置状态的判定结果。 */
export interface ProbeResult {
  /** 后端是否在线（`/actuator/health` 可达且非 5xx）。 */
  backendReachable: boolean
  /** 测试账号是否已配置（登录成功并拿到 token）。 */
  accountConfigured: boolean
  /** 判定理由 —— 会打印到 Cypress 命令日志与终端，供失败定位。 */
  reason: string
}

/** 免于「测试账号已配置」检查的用例标记（写在 Mocha 用例标题末尾）。 */
export const NO_AUTH_TAG = '@no-auth'

/** 探测任务的注册名（Node 侧 `cy.task`）。 */
export const PROBE_TASK = 'probeAuth'
