/**
 * E2E · 登录与路由守卫
 *
 * 契约来源：看板「切片链路」第一环 —— 登录 → 进入选址评估页；
 * 开发规范 7.2「所有接口必须鉴权（JWT）」。
 *
 * 覆盖：
 * - 未登录访问受保护页面被重定向到 /login 并带回 redirect；
 * - 登录成功后可进入选址评估页；
 * - 登录请求字段与后端契约一致（回归 D-004：email / username 字段名漂移）。
 */

/** 用例命名：test<方法名>_<场景>_<预期结果> */
describe('E2E 登录与路由守卫', () => {
  it('test_login_unauthenticated_redirects_to_login_with_redirect', () => {
    // 未登录访问受保护页面 → 跳转登录页并携带 redirect
    cy.visit('/location/evaluate')
    cy.location('pathname', { timeout: 20000 }).should('include', '/login')
    cy.location('search').should('include', 'redirect')
  })

  it('test_login_valid_credentials_enter_evaluate_page', () => {
    cy.login('/location/evaluate')
    cy.location('pathname').should('include', '/location/evaluate')
    cy.contains('.page-header, h1, .page-container').should('exist')
  })

  it('test_login_request_payload_uses_username_field', () => {
    // 回归断言：登录请求体必须含 username（后端 LoginRequest 契约字段）。
    // 缺陷 D-004：前端当前下发 email，与后端 username 不一致，真实登录必然 400。
    let payload: Record<string, unknown> | null = null

    cy.intercept('POST', '**/api/v1/auth/login', (req) => {
      payload = req.body as Record<string, unknown>
      req.continue()
    })

    cy.visit('/login')
    cy.get('input[placeholder="请输入邮箱"]').type(Cypress.env('username') as string)
    cy.get('input[placeholder="请输入密码"]').type(Cypress.env('password') as string, { log: false })
    cy.contains('button', '登录').click()

    cy.wait(3000)
    cy.then(() => {
      expect(payload, '未捕获到登录请求').to.not.equal(null)
      expect(
        payload as unknown as Record<string, unknown>,
        '登录请求体缺少 username 字段（后端 LoginRequest 要求 username）',
      ).to.have.property('username')
    })
  })

  it('test_login_invalid_credentials_shows_error', () => {
    cy.visit('/login')
    cy.get('input[placeholder="请输入邮箱"]').type('no_such_user_at_all')
    cy.get('input[placeholder="请输入密码"]').type('wrong-password', { log: false })
    cy.contains('button', '登录').click()
    // 失败提示（Element Plus Message）
    cy.get('.el-message', { timeout: 15000 }).should('exist')
    cy.location('pathname').should('include', '/login')
  })

  it('test_login_token_is_stored_in_localstorage', () => {
    cy.login()
    cy.window().then((win) => {
      const token = win.localStorage.getItem('aisspro.token')
      expect(token, '登录后未保存令牌').to.be.a('string').and.not.empty
    })
  })
})
