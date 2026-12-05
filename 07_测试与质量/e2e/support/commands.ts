/**
 * Cypress 自定义命令（A5 QA）
 *
 * 约定：命令只做「页面操作」，断言留在用例里，
 * 便于失败时直接看出是操作失败还是断言失败。
 */

declare global {
  // eslint-disable-next-line @typescript-eslint/no-namespace
  namespace Cypress {
    interface Chainable {
      /** 登录并进入指定页面（默认首页） */
      login(path?: string): Chainable<void>
      /** 填写选址评估表单并提交 */
      fillEvaluateForm(): Chainable<void>
      /** 等待评估结果渲染完成（候选点位出现） */
      waitForEvaluation(): Chainable<void>
      /** 保存当前选中的候选点位为方案 */
      saveCurrentPlan(planName: string): Chainable<void>
    }
  }
}

const {
  username,
  password,
  brandType,
  longitude,
  latitude,
  radiusM,
  budgetPerSqm,
} = Cypress.env() as {
  username: string
  password: string
  brandType: string
  longitude: number
  latitude: number
  radiusM: number
  budgetPerSqm: number
}

Cypress.Commands.add('login', (path = '/') => {
  cy.visit('/login')
  cy.get('input[placeholder="请输入邮箱"]').should('be.visible').type(username)
  cy.get('input[placeholder="请输入密码"]').should('be.visible').type(password, { log: false })
  cy.contains('button', '登录').click()
  // 登录成功后应离开登录页
  cy.location('pathname', { timeout: 20000 }).should('not.include', '/login')
  if (path !== '/') {
    cy.visit(path)
  }
})

Cypress.Commands.add('fillEvaluateForm', () => {
  cy.visit('/location/evaluate')
  cy.get('.criteria-form').should('be.visible')

  // 品牌业态（冻结枚举 6 值之一）
  cy.get('.criteria-form .el-select').first().click()
  cy.get('.el-select-dropdown__item').contains(brandType).click()

  // 目标坐标
  cy.get('input[placeholder="经度"]').clear().type(String(longitude))
  cy.get('input[placeholder="纬度"]').clear().type(String(latitude))

  // 评估半径
  cy.get('.criteria-form .el-radio-button__inner').contains(`${radiusM} m`).click()

  // 每㎡预算
  cy.get('input[placeholder="每㎡预算"]').clear().type(String(budgetPerSqm))
})

Cypress.Commands.add('waitForEvaluation', () => {
  // 候选点位表格出现数据
  cy.get('.candidate-table, .el-table__row', { timeout: 30000 }).should('exist')
})

Cypress.Commands.add('saveCurrentPlan', (planName: string) => {
  cy.contains('button', '保存').click()
  cy.get('input[placeholder="请输入方案名称"]').clear().type(planName)
  cy.get('.el-dialog__footer button').contains('保存').click()
  // 对话框关闭即保存成功
  cy.get('.el-dialog__wrapper', { timeout: 20000 }).should('not.be.visible')
})

export {}
