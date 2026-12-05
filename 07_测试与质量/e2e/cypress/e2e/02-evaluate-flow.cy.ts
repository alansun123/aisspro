/**
 * E2E · 选址评估主流程
 *
 * 契约来源：看板「切片定义」——
 * > 用户在「选址评估」页输入业态 + 坐标 + 预算 → 后端拉取点位/POI/人口数据 →
 *   AI 服务输出 0–100 分与维度分解 → 前端在地图上标注候选点位并渲染评分维度图。
 *
 * 覆盖链路：填表单 → 提交 → 地图出现候选点位标注 → 评分维度图渲染。
 * 全程走真实后端与真实数据库，不做接口 mock。
 */

/** 用例命名：test<方法名>_<场景>_<预期结果> */
describe('E2E 选址评估主流程', () => {
  beforeEach(() => {
    cy.login('/location/evaluate')
  })

  it('test_evaluate_form_defaults_match_frozen_contract', () => {
    cy.get('.criteria-form').should('be.visible')
    // 半径单选组为冻结的三个取值
    cy.get('.criteria-form .el-radio-button__inner').should('have.length', 3)
    cy.get('.criteria-form').contains('归一化后总和').should('exist')
    // 权重区展示 5 个维度
    cy.get('.criteria-form__weight').should('have.length', 5)
  })

  it('test_evaluate_submit_returns_candidates_with_five_dimensions', () => {
    cy.fillEvaluateForm()
    cy.intercept('POST', '**/api/v1/locations/evaluate').as('evaluate')
    cy.contains('button', '开始评估').click()

    cy.wait('@evaluate').then((interception) => {
      const body = interception.response?.body as {
        code: number
        data?: {
          candidates?: Array<{
            location_id: number
            total_score: number
            risk_level: string
            data_source: string
            dimensions?: Array<{ code: string }>
          }>
          model_version?: string
        }
      }
      expect(body.code, '评估接口未返回业务码 200').to.equal(200)
      expect(body.data?.candidates, '未返回候选点位').to.have.length.greaterThan(0)

      const candidate = body.data?.candidates?.[0]
      expect(candidate?.dimensions, '候选点位缺少维度分解').to.have.length(5)
      expect(candidate?.total_score).to.be.within(0, 100)
      expect(candidate?.risk_level).to.be.oneOf(['LOW', 'MEDIUM', 'HIGH'])
      expect(candidate?.data_source, 'data_source 必须标注 FIXTURE 或 LIVE').to.be.oneOf([
        'FIXTURE',
        'LIVE',
      ])
    })
  })

  it('test_evaluate_map_shows_candidate_markers', () => {
    cy.fillEvaluateForm()
    cy.contains('button', '开始评估').click()
    cy.waitForEvaluation()

    // 地图标注：Mapbox 真实地图或未配置令牌时的占位示意图
    cy.get('.location-map__marker, .mapboxgl-marker', { timeout: 30000 }).should(
      'have.length.greaterThan',
      0,
    )
    // 标注带评分提示
    cy.get('.location-map__marker').first().should('have.attr', 'title')
  })

  it('test_evaluate_score_radar_chart_renders', () => {
    cy.fillEvaluateForm()
    cy.contains('button', '开始评估').click()
    cy.waitForEvaluation()

    // 评分维度图渲染：ECharts 容器存在且已生成画布 / SVG
    cy.contains('.section-title', '评分维度雷达图').should('exist')
    cy.get('.radar-chart .echart', { timeout: 30000 }).should('be.visible')
    cy.get('.radar-chart .echart canvas, .radar-chart .echart svg', { timeout: 30000 }).should(
      'exist',
    )
  })

  it('test_evaluate_contribution_chart_renders', () => {
    cy.fillEvaluateForm()
    cy.contains('button', '开始评估').click()
    cy.waitForEvaluation()

    cy.contains('.section-title', '维度贡献度').should('exist')
    cy.get('.echart', { timeout: 30000 }).should('have.length.greaterThan', 1)
  })

  it('test_evaluate_candidate_table_shows_scores_and_source', () => {
    cy.fillEvaluateForm()
    cy.contains('button', '开始评估').click()
    cy.waitForEvaluation()

    cy.get('.candidate-table').should('be.visible')
    cy.get('.candidate-table__score').first().should('exist')
    // 数据来源列必须展示（FIXTURE 显示为「合成数据」）
    cy.get('.candidate-table').should('contain.text', '合成数据')
  })

  it('test_evaluate_invalid_budget_shows_validation_error', () => {
    cy.visit('/location/evaluate')
    cy.get('input[placeholder="每㎡预算"]').clear().type('0')
    cy.contains('button', '开始评估').click()
    // 表单校验拦截，不应发出评估请求
    cy.get('.el-form-item__error').should('exist')
  })
})
