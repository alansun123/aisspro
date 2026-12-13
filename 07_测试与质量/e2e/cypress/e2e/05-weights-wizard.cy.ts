/**
 * E2E · 评分权重向导（F-003 收尾 · US-003）
 *
 * 验收覆盖（对照看板 US-003 验收口径）：
 * - **总和显示**：表单展示「原始权重总和 / 100」，偏离 100 时高亮；
 * - **原始总和 ≠ 100 不拦截**：冻结契约是「按比例归一化到 1.0」，**不是**报错 ——
 *   提交必须成功，且请求体 `weights` 归一化后总和为 1.0；
 * - **均分按钮**：5 维均为 20（原始刻度）；
 * - **智能推荐按钮**：按业态预设填值，且界面带合成数据（SYNTHETIC DATA）标注。
 *
 * 口径来源：`03_前端项目/src/components/location/CriteriaForm.vue`（F-003 实现）
 * 与 `03_前端项目/src/utils/weights.ts` / `recommended-weights.ts`。
 * 本用例只驱动前端行为，**不修改前端任何文件**。
 */

/** 冻结的 5 个维度中文标签（顺序即 `DIMENSION_CODES`） */
const WEIGHT_DIMENSION_LABELS = ['人流量', '客群匹配度', '租金性价比', '竞争环境', '可视性与可达性']

/** 「餐饮」业态的推荐权重预设（原始刻度 0–100，顺序同上） */
const RECOMMENDED_RAW_WEIGHTS_CATERING = [30, 25, 20, 15, 10]

/** 均分后的原始权重（5 维各 20） */
const EQUAL_RAW_WEIGHT = 20

/** 用例命名：test<方法名>_<场景>_<预期结果> */
describe('E2E 评分权重向导（F-003 · US-003）', () => {
  beforeEach(() => {
    cy.login('/location/evaluate')
    cy.get('.criteria-form__weights', { timeout: 20000 }).should('be.visible')
  })

  it('test_weights_total_is_displayed_with_five_dimensions', () => {
    // 原始权重总和显示（表单刻度上限 100）
    cy.get('.criteria-form__weight-sum')
      .should('be.visible')
      .and('contain.text', '总和')
      .and('contain.text', '/ 100')

    // 5 个维度，标签顺序与冻结契约一致
    cy.get('.criteria-form__weight').should('have.length', 5)
    cy.get('.criteria-form__weight-label').then(($labels) => {
      const texts = [...$labels].map((el) => el.textContent?.trim() ?? '')
      expect(texts, '权重维度标签顺序与冻结契约不一致').to.deep.equal(WEIGHT_DIMENSION_LABELS)
    })

    // 归一化后总和恒为 1.000（契约口径）
    cy.get('.criteria-form__weight-footer strong').invoke('text').should('match', /^1\.000$/)
  })

  it('test_weight_sum_not_equal_100_is_not_blocked_and_request_weights_sum_to_one', () => {
    cy.fillEvaluateForm()

    // 把「人流量」滑块 +10 → 原始总和 110（≠ 100）
    cy.get('.el-slider__button, [role="slider"]')
      .eq(0)
      .focus()
      .type('{rightarrow}{rightarrow}{rightarrow}{rightarrow}{rightarrow}{rightarrow}{rightarrow}{rightarrow}{rightarrow}{rightarrow}')

    // 总和显示随之更新并高亮偏离态
    cy.get('.criteria-form__weight-sum', { timeout: 10000 })
      .should('contain.text', '110')
      .and('have.class', 'is-deviated')

    // 提交不被拦截（**不报错**），且请求体 weights 已归一化到 1.0
    cy.intercept('POST', '**/api/v1/locations/evaluate').as('evaluate')
    cy.contains('button', '开始评估').click()
    cy.wait('@evaluate').then((interception) => {
      expect(interception.response?.statusCode, '评估请求被拦截（原始总和≠100 不应拦截）').to.equal(200)
      const weights = (interception.request.body as { weights?: Record<string, number> }).weights
      expect(weights, '评估请求体缺少 weights').to.be.an('object')
      const keys = Object.keys(weights ?? {})
      expect(keys, 'weights 必须含 5 个维度').to.have.length(5)
      const sum = Object.values(weights ?? {}).reduce((acc, value) => acc + value, 0)
      expect(sum, '归一化后权重总和必须为 1.0').to.be.closeTo(1.0, 1e-6)
    })

    // 界面无表单校验错误（不因总和≠100 报错）
    cy.get('.el-form-item__error').should('not.exist')
  })

  it('test_equal_weights_button_sets_five_dimensions_to_twenty', () => {
    cy.fillEvaluateForm()

    cy.contains('button', '均分').click()

    // 5 维原始值均为 20
    cy.get('.criteria-form__weight-value').should('have.length', 5).each(($el) => {
      expect($el.text(), '均分后各维度原始权重应为 20').to.contain(`原始 ${EQUAL_RAW_WEIGHT}`)
    })

    // 总和回到 100（不再偏离）
    cy.get('.criteria-form__weight-sum').should('contain.text', '100 / 100').and('not.have.class', 'is-deviated')
    cy.get('.criteria-form__weight-footer strong').invoke('text').should('match', /^1\.000$/)
  })

  it('test_smart_recommend_button_fills_brand_preset_and_shows_synthetic_data_notice', () => {
    // 业态取「餐饮」（表单默认选取项由 fillEvaluateForm 设定）
    cy.fillEvaluateForm()

    cy.contains('button', '智能推荐').click()

    // 按业态预设填值（餐饮：30 / 25 / 20 / 15 / 10）
    cy.get('.criteria-form__weight-value').should('have.length', 5).each(($el, index) => {
      expect($el.text(), `维度 ${WEIGHT_DIMENSION_LABELS[index]} 的推荐权重不符`).to.contain(
        `原始 ${RECOMMENDED_RAW_WEIGHTS_CATERING[index]}`,
      )
    })

    // 推荐权重总和恰为 100（预设按 100 刻度给出）
    cy.get('.criteria-form__weight-sum').should('contain.text', '100 / 100')

    // 合成数据标注必须原样呈现（不可写成「真实经营结论」）
    cy.get('.criteria-form__weights')
      .should('contain.text', '合成数据')
      .and('contain.text', 'SYNTHETIC DATA')
      .and('contain.text', '非真实经营结论')
      .and('not.contain.text', '真实经营数据统计')
  })
})
