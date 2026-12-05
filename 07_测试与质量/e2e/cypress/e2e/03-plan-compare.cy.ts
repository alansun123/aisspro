/**
 * E2E · 方案保存与对比
 *
 * 契约来源：看板「切片链路」末环 —— 保存方案 → 方案对比页可见；
 * 用户故事 US-025（保存方案）、US-024（多方案对比）。
 *
 * 覆盖：评估 → 保存方案 → 方案对比页可见已保存方案 → 可勾选进入对比图。
 */

/** 用例命名：test<方法名>_<场景>_<预期结果> */
describe('E2E 方案保存与对比', () => {
  const planName = `QA-E2E-方案-${Date.now()}`

  beforeEach(() => {
    cy.login('/location/evaluate')
  })

  it('test_savePlan_dialog_appears_with_selected_candidate', () => {
    cy.fillEvaluateForm()
    cy.contains('button', '开始评估').click()
    cy.waitForEvaluation()

    // 从候选表格触发保存
    cy.get('.candidate-table').contains('button', '保存方案').first().click()
    cy.contains('.el-dialog__title', '保存选址方案').should('be.visible')
    cy.get('input[placeholder="请输入方案名称"]').should('be.visible')
  })

  it('test_savePlan_persists_and_appears_in_plans_page', () => {
    cy.fillEvaluateForm()
    cy.contains('button', '开始评估').click()
    cy.waitForEvaluation()

    cy.get('.candidate-table').contains('button', '保存方案').first().click()
    cy.get('input[placeholder="请输入方案名称"]').clear().type(planName)
    cy.get('.el-dialog__footer button').contains('保存').click()
    cy.get('.el-dialog__wrapper', { timeout: 20000 }).should('not.be.visible')

    // 进入方案与对比页
    cy.visit('/location/plans')
    cy.location('pathname').should('include', '/location/plans')
    cy.get('.el-table__row', { timeout: 20000 }).should('contain.text', planName)
  })

  it('test_plans_page_shows_comparison_section', () => {
    cy.visit('/location/plans')
    cy.contains('.section-title', '多方案评分对比').should('exist')
    cy.get('.plan-compare').should('exist')
  })

  it('test_plans_page_allows_selecting_plans_for_comparison', () => {
    cy.visit('/location/plans')
    cy.get('.el-table__row', { timeout: 20000 }).should('exist')
    // 勾选第一行，加入对比
    cy.get('.el-table__row').first().find('.el-checkbox').first().click()
    cy.contains('.section-title__hint', '已选').should('exist')
    cy.get('.plan-compare .echart', { timeout: 30000 }).should('exist')
  })

  it('test_plans_page_requires_authentication', () => {
    cy.clearLocalStorage()
    cy.visit('/location/plans')
    cy.location('pathname', { timeout: 20000 }).should('include', '/login')
  })
})
