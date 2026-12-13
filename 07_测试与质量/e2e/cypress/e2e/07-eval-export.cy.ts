/**
 * E2E · 评分结果导出（US-001 AC4：取得评分明细）
 *
 * 验收覆盖：
 * - **评分明细可导出**：评估完成后一键导出 CSV，内容含**总分 + 5 个维度分 + 各维度权重**；
 * - **维度顺序**：CSV 表头的 5 个维度列按冻结契约序（`traffic → population → rent →
 *   competition → visibility`，见 `DIMENSION_CODES`）；
 * - **数据真实性标记**：每行带 `data_source`（FIXTURE → SYNTHETIC DATA 合成数据 / LIVE → 真实数据）；
 * - **无结果不导出**：尚未完成评估时点击导出被拒绝，不产生下载文件。
 *
 * 口径来源：`03_前端项目/src/utils/eval-export.ts`、`03_前端项目/src/views/location/EvaluateView.vue`。
 * 实现口径为原生 `Blob` + `a[download]`，**不引入任何第三方依赖**。
 * 本用例只驱动前端行为，**不修改前端任何文件**。
 */

/** 冻结的 5 个维度中文标签（顺序即 `DIMENSION_CODES`） */
const EVAL_DIMENSION_LABELS = ['人流量', '客群匹配度', '租金性价比', '竞争环境', '可视性与可达性']

describe('US-001 评分结果导出', () => {
  beforeEach(() => {
    cy.login('/location/evaluate')
    cy.fillEvaluateForm()
    cy.contains('button', '开始评估').click()
    cy.waitForEvaluation()
  })

  it('导出评分明细 CSV：总分 + 5 个维度分 + 各维度权重 + 数据来源', () => {
    cy.contains('button', '导出评分明细').should('be.visible')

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

    cy.contains('button', '导出评分明细').click()

    cy.then(() => {
      expect(capturedBlob, '未捕获到 CSV Blob（导出未触发）').to.not.equal(null)
      return (capturedBlob as unknown as Blob).text()
    }).then((text) => {
      const content = text.replace(/^﻿/, '')
      const lines = content.split(/\r?\n/).filter((line) => line.trim().length > 0)
      const header = lines[0]

      expect(header, 'CSV 表头缺少点位名').to.contain('点位名')
      expect(header, 'CSV 表头缺少总分').to.contain('总分')
      expect(header, 'CSV 表头缺少数据来源').to.contain('数据来源')
      EVAL_DIMENSION_LABELS.forEach((label) => {
        expect(header, `CSV 表头缺少 ${label}分`).to.contain(`${label}分`)
        expect(header, `CSV 表头缺少 ${label}权重(%)`).to.contain(`${label}权重(%)`)
      })

      // 5 个维度列的顺序必须与冻结维度序一致
      const scoreIndexes = EVAL_DIMENSION_LABELS.map((label) => header.indexOf(`${label}分`))
      expect(scoreIndexes, '维度列顺序与冻结契约序不一致').to.deep.equal(
        [...scoreIndexes].sort((a, b) => a - b),
      )

      // 数据行数 = 候选点位行数（+ 1 行表头）
      cy.get('.candidate-table .el-table__row').its('length').then((count) => {
        expect(lines.length, 'CSV 行数应等于候选点位数 + 1 行表头').to.equal(count + 1)
      })

      // 首行须含数据来源标注（合成数据必须显式标注 SYNTHETIC DATA）
      expect(lines[1], '数据行缺少数据来源标注').to.match(/SYNTHETIC DATA|FIXTURE|LIVE/)
    })
  })

  it('未完成评估时导出被拒绝（不产生下载）', () => {
    // 整页重新加载 → 评估结果为空
    cy.visit('/location/evaluate')
    cy.get('.candidate-table').should('exist')

    let capturedBlob: Blob | null = null
    cy.window().then((win) => {
      cy.stub(win.URL, 'createObjectURL').callsFake((blob: Blob) => {
        capturedBlob = blob
        return 'blob:qa-stub'
      })
      cy.stub(win.URL, 'revokeObjectURL').callsFake(() => undefined)
      cy.stub(win.HTMLAnchorElement.prototype, 'click').callsFake(() => undefined)
    })

    cy.contains('button', '导出评分明细').click()

    cy.get('.el-message').should('contain.text', '请先完成评估')
    cy.then(() => {
      expect(capturedBlob, '未完成评估时不应产生下载').to.equal(null)
    })
  })
})
