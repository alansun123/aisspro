/**
 * E2E · 多点位对比与 CSV 导出（F-002 · US-024 / US-005）
 *
 * 验收覆盖：
 * - **5 点位同屏**：对比表同时展示 5 个点位的总分 + 5 个维度分；
 * - **CSV 导出**：表头含点位名 / 总分 / 5 个维度分，行数 = 选中点数；
 *   实现口径为原生 `Blob` + `a[download]`，**不引入任何第三方依赖**；
 * - **选超过 5 个被拒**：第 6 个选择被明确拒绝并回滚（US-024 AC1 上限 5）。
 *
 * 数据准备：对比需要 ≥6 个方案，故用例先经**真实后端 API**建 6 个方案，
 * 用例结束后删除（ADMIN 删除接口），不污染共享开发库。
 *
 * 口径来源：`03_前端项目/src/views/location/PlansView.vue`、
 * `03_前端项目/src/components/location/PlanCompareTable.vue`、
 * `03_前端项目/src/utils/compare-export.ts`（F-002 实现）。
 * 本用例只驱动前端行为，**不修改前端任何文件**。
 */

/** 冻结的 5 个维度中文标签（顺序即 `DIMENSION_CODES`） */
const COMPARE_DIMENSION_LABELS = ['人流量', '客群匹配度', '租金性价比', '竞争环境', '可视性与可达性']

/** 对比上限（US-024 AC1） */
const MAX_COMPARE_PLANS = 5

/** 用例自建方案的名称前缀（便于定位与清理） */
const PLAN_NAME_PREFIX = 'QA-F002-对比'

/** 本轮自建方案数（比上限多 1，用于验证超限拒绝） */
const PLAN_COUNT = MAX_COMPARE_PLANS + 1

/** 本轮创建的方案 id（结束后清理） */
const createdPlanIds: number[] = []

/** 当前登录态令牌（从 localStorage 取，不落盘、不打印） */
let authToken = ''

/** 读取登录令牌 */
function readToken(win: Window): string {
  return win.localStorage.getItem('aisspro.token') ?? ''
}

/** 在方案列表里勾选指定名称的方案 */
function selectPlanByName(planName: string): void {
  cy.get('.plans-view .el-table')
    .eq(0)
    .find('.el-table__row')
    .contains(planName)
    .closest('.el-table__row')
    .find('.el-checkbox')
    .click()
}

/** 用例命名：test<方法名>_<场景>_<预期结果> */
describe('E2E 多点位对比与 CSV 导出（F-002 · US-024 / US-005）', () => {
  before(() => {
    cy.login('/location/plans')
    cy.window().then((win) => {
      authToken = readToken(win)
    })

    // 通过真实后端 API 建 6 个方案（对比需要 ≥5 个点，且第 6 个用于验证超限拒绝）
    cy.wrap(
      Array.from({ length: PLAN_COUNT }, (_, index) => `${PLAN_NAME_PREFIX}${index + 1}`),
      { log: false },
    ).each((planName: string) => {
      cy.request({
        method: 'POST',
        url: '/api/v1/locations',
        headers: { Authorization: `Bearer ${authToken}` },
        body: {
          name: planName,
          longitude: 121.4737,
          latitude: 31.2304,
          brand_type: '餐饮',
          budget_per_sqm: 800,
        },
      }).then((response) => {
        const id = (response.body as { data?: { id?: number } }).data?.id
        expect(id, '创建方案未返回 id').to.be.a('number')
        createdPlanIds.push(id as number)
      })
    })
  })

  after(() => {
    // 清理：删除本轮自建方案（ADMIN 删除接口）
    createdPlanIds.forEach((id) => {
      cy.request({
        method: 'DELETE',
        url: `/api/v1/locations/${id}`,
        headers: { Authorization: `Bearer ${authToken}` },
        failOnStatusCode: false,
      })
    })
    createdPlanIds.length = 0
  })

  beforeEach(() => {
    // 注意：全局守卫钩子会在每个用例前 `clearLocalStorage()`，
    // 因此登录态必须在**每个用例内**重建（不能只在 before 里登录一次）。
    cy.login('/location/plans')
    cy.get('.plans-view .el-table').eq(0).find('.el-table__row').should('have.length.greaterThan', 5)
  })

  it('test_five_plans_are_rendered_side_by_side_in_compare_table', () => {
    // 勾选 5 个方案
    for (let index = 1; index <= MAX_COMPARE_PLANS; index += 1) {
      selectPlanByName(`${PLAN_NAME_PREFIX}${index}`)
    }

    cy.contains('已选 5 / 5', { timeout: 10000 }).should('exist')

    // 对比表同屏展示 5 行
    cy.get('.plan-compare-table .el-table__row', { timeout: 10000 }).should('have.length', MAX_COMPARE_PLANS)

    // 表头含点位名 / 总分 / 5 个维度分
    cy.get('.plan-compare-table .el-table__header').should('contain.text', '点位名').and('contain.text', '总分')
    COMPARE_DIMENSION_LABELS.forEach((label) => {
      cy.get('.plan-compare-table .el-table__header').should('contain.text', label)
    })
  })

  it('test_selecting_a_sixth_plan_is_rejected_with_warning', () => {
    for (let index = 1; index <= MAX_COMPARE_PLANS; index += 1) {
      selectPlanByName(`${PLAN_NAME_PREFIX}${index}`)
    }
    cy.contains('已选 5 / 5', { timeout: 10000 }).should('exist')

    // 第 6 个选择被明确拒绝
    selectPlanByName(`${PLAN_NAME_PREFIX}${PLAN_COUNT}`)
    cy.get('.el-message', { timeout: 10000 })
      .should('contain.text', '最多同时对比 5 个方案')
      .and('contain.text', '已拒绝第 6 个选择')

    // 状态保持 5 个
    cy.contains('已选 5 / 5').should('exist')
    cy.get('.plan-compare-table .el-table__row').should('have.length', MAX_COMPARE_PLANS)
  })

  it('test_csv_export_contains_required_headers_and_one_row_per_selected_plan', () => {
    for (let index = 1; index <= MAX_COMPARE_PLANS; index += 1) {
      selectPlanByName(`${PLAN_NAME_PREFIX}${index}`)
    }
    cy.contains('已选 5 / 5', { timeout: 10000 }).should('exist')

    // 捕获原生 Blob 下载内容（前端用 `URL.createObjectURL` + `a[download]`，无第三方依赖）
    let capturedBlob: Blob | null = null
    cy.window().then((win) => {
      cy.stub(win.URL, 'createObjectURL').callsFake((blob: Blob) => {
        capturedBlob = blob
        return 'blob:qa-stub'
      })
      cy.stub(win.URL, 'revokeObjectURL').callsFake(() => undefined)
      // 阻断真实下载动作（避免产生下载文件），Blob 内容仍被捕获
      cy.stub(win.HTMLAnchorElement.prototype, 'click').callsFake(() => undefined)
    })

    cy.contains('button', '导出对比表格').click()

    cy.then(() => {
      expect(capturedBlob, '未捕获到 CSV Blob（导出未触发）').to.not.equal(null)
      return (capturedBlob as unknown as Blob).text()
    }).then((text) => {
      const content = text.replace(/^\uFEFF/, '')
      const lines = content.split(/\r?\n/).filter((line) => line.trim().length > 0)
      expect(lines.length, 'CSV 行数应等于选中点数 + 1 行表头').to.equal(MAX_COMPARE_PLANS + 1)

      const header = lines[0]
      expect(header, 'CSV 表头缺少点位名').to.contain('点位名')
      expect(header, 'CSV 表头缺少总分').to.contain('总分')
      COMPARE_DIMENSION_LABELS.forEach((label) => {
        expect(header, `CSV 表头缺少 ${label}分`).to.contain(`${label}分`)
      })

      // 每个选中点位一行
      for (let index = 1; index <= MAX_COMPARE_PLANS; index += 1) {
        expect(content, `CSV 缺少方案 ${PLAN_NAME_PREFIX}${index}`).to.contain(`${PLAN_NAME_PREFIX}${index}`)
      }
    })
  })
})
