/**
 * E2E · 窄视口验收（评审 #4 · 移动端适配 —— 产品负责人裁决「窄视口收口」）
 *
 * 契约来源：
 * * 看板评审问题 4「移动端适配」→ 2026-12-06 产品负责人裁决纳入「窄视口收口」；
 * * 前端断点单一来源 `src/utils/breakpoints.ts` 的 `MOBILE_BREAKPOINT = 768`
 *   （CSS 侧 `max-width: 767px`，由 `breakpoints.spec.ts` 扫描锁定，两处不得漂移）；
 * * 看板「切片链路」：登录 → 选址评估表单 → POST /api/v1/locations/evaluate →
 *   地图标注 + 维度图 → 保存方案 → 方案对比页。
 *
 * 验收口径见 `docs/narrow-viewport-acceptance.md`（本文件是它的可执行部分）。
 *
 * ## 范围
 * 只覆盖 **窄视口**（< 768px）下的两个目标视口：375×812、414×896；
 * 另加一组 **桌面 1440×900 防回归**（确认窄视口改动没有破坏桌面布局）。
 * **不扩适配范围**：横屏、平板（768–1024）、其它浏览器、PWA/原生壳、真实设备性能均不在本轮。
 *
 * ## 写库门控（重要）
 * A 组用例**全部只读**：`POST /api/v1/locations/evaluate` 经核对后端
 * `LocationEvaluationService` 只做 `selectPoiCandidates` / `selectCandidateFeatures`，
 * **不落库**；保存弹层只「打开并校验可点性」，**不点击保存**。
 * 因此 A 组可对着任意后端执行，**不会向共享开发库 `aisspro` 写入测试数据**。
 * B 组（真正保存方案）默认跳过，须显式 `CYPRESS_allowWrite=true` 且后端连 **QA 专用库** 才执行。
 */

/** 目标窄视口矩阵（产品负责人裁决的收口范围） */
const NARROW_VIEWPORTS = [
  { label: '375x812', width: 375, height: 812 },
  { label: '414x896', width: 414, height: 896 },
] as const

/** 桌面防回归视口 */
const DESKTOP_VIEWPORT = { label: '1440x900', width: 1440, height: 900 } as const

/** B 组写库门控：默认关闭 */
const ALLOW_WRITE = Boolean(Cypress.env('allowWrite'))

/** 建议项门控：触控目标 ≥44×44 默认只记录、不阻断 */
const STRICT_TOUCH_TARGET = Boolean(Cypress.env('strictTouchTarget'))

/** 建议项的触控目标边长（CSS px） */
const TOUCH_TARGET_MIN = 44

// ---------------------------------------------------------------------------
// 断言助手
// ---------------------------------------------------------------------------

/** 断言页面无横向溢出（横向滚动条是窄视口最常见的收口失败形态） */
function assertNoHorizontalOverflow(page: string): void {
  cy.window().then((win) => {
    const docEl = win.document.documentElement
    const body = win.document.body
    const inner = win.innerWidth
    expect(
      docEl.scrollWidth,
      `${page} 出现横向溢出：documentElement.scrollWidth=${docEl.scrollWidth} > innerWidth=${inner}`,
    ).to.be.at.most(inner)
    expect(
      body.scrollWidth,
      `${page} 出现横向溢出：body.scrollWidth=${body.scrollWidth} > innerWidth=${inner}`,
    ).to.be.at.most(inner)
  })
}

/**
 * 断言元素在视口内可见且**中心点顶层元素就是它自己**（未被遮挡）。
 *
 * 这是 D-006 的回归防线：保存弹层曾被候选表格单元格反盖，按钮可见但点不到。
 */
function assertVisibleAndNotObscured(selector: string, label: string): void {
  cy.get(selector).first().scrollIntoView().should('be.visible')
  cy.get(selector)
    .first()
    .then(($el) => {
      const el = $el[0]
      const rect = el.getBoundingClientRect()
      cy.window().then((win) => {
        expect(rect.width, `${label} 宽度为 0`).to.be.greaterThan(0)
        expect(rect.height, `${label} 高度为 0`).to.be.greaterThan(0)
        expect(rect.left, `${label} 左侧越出视口（left=${rect.left}）`).to.be.at.least(0)
        expect(
          rect.right,
          `${label} 右侧越出视口（right=${rect.right} > innerWidth=${win.innerWidth}）`,
        ).to.be.at.most(win.innerWidth)

        const centerX = rect.left + rect.width / 2
        const centerY = rect.top + rect.height / 2
        const top = win.document.elementFromPoint(centerX, centerY)
        expect(top, `${label} 中心点没有命中任何元素`).to.not.equal(null)
        const hit = top === el || el.contains(top)
        expect(
          hit,
          `${label} 被遮挡：中心点顶层元素是 <${top?.tagName.toLowerCase()} class="${
            top?.className ?? ''
          }">`,
        ).to.equal(true)
      })
    })
}

/** 断言元素渲染宽度不超过视口宽度（地图 / 图表容器不得撑破页面） */
function assertFitsViewportWidth(selector: string, label: string): void {
  cy.get(selector)
    .first()
    .should('be.visible')
    .then(($el) => {
      const rect = $el[0].getBoundingClientRect()
      cy.window().then((win) => {
        expect(
          rect.width,
          `${label} 宽度 ${rect.width} 超过视口 ${win.innerWidth}`,
        ).to.be.at.most(win.innerWidth)
        expect(rect.left, `${label} 左侧越出视口`).to.be.at.least(0)
      })
    })
}

/**
 * 触发一次评估并**等到候选行真正渲染**（只读，不落库）。
 *
 * 注意：不复用 `cy.waitForEvaluation()` —— 该命令只等 `.candidate-table` 容器存在，
 * 而空表也会渲染该容器，会在评估响应回来之前就放行（实测基线中出现过「暂无候选点位」仍继续断言）。
 * 本助手改为等**真实数据行**，并对候选数量做下限断言。
 */
function submitEvaluation(): void {
  cy.fillEvaluateForm()
  cy.contains('button', '开始评估').click()
  cy.get('.candidate-table .el-table__row', { timeout: 30000 }).should(
    'have.length.greaterThan',
    0,
  )
}

// ---------------------------------------------------------------------------
// A 组 · 只读验收（可对着任意后端执行）
// ---------------------------------------------------------------------------

NARROW_VIEWPORTS.forEach((vp) => {
  describe(`E2E 窄视口验收 · ${vp.label}`, () => {
    beforeEach(() => {
      cy.viewport(vp.width, vp.height)
    })

    it('test_narrow_login_page_has_no_overflow_and_login_button_is_clickable', () => {
      cy.visit('/login')
      assertNoHorizontalOverflow('/login')
      assertVisibleAndNotObscured('button:contains("登录")', '登录按钮')
    })

    it('test_narrow_header_replaces_nav_with_drawer_and_drawer_can_navigate', () => {
      cy.login('/location/evaluate')

      // 窄视口下顶部导航不再渲染，改为菜单按钮 + 抽屉
      cy.get('.app-header__nav').should('not.exist')
      assertVisibleAndNotObscured('.app-header__menu-btn', '导航菜单按钮')

      cy.get('.app-header__menu-btn').click()
      cy.get('.el-drawer', { timeout: 15000 }).should('be.visible')
      cy.get('.app-drawer__nav-item').should('have.length.greaterThan', 1)

      cy.contains('.app-drawer__nav-item', '方案与对比').click()
      cy.location('pathname', { timeout: 20000 }).should('include', '/location/plans')
    })

    it('test_narrow_evaluate_page_has_no_horizontal_overflow', () => {
      cy.login('/location/evaluate')
      assertNoHorizontalOverflow('/location/evaluate')
      // 表单首屏必须完整可见（窄视口下不得需要横向滚动才能看到提交按钮）
      assertVisibleAndNotObscured('.criteria-form__actions button', '开始评估按钮')
    })

    it('test_narrow_evaluate_submit_returns_candidates', () => {
      cy.login('/location/evaluate')
      cy.intercept('POST', '**/api/v1/locations/evaluate').as('evaluate')
      submitEvaluation()

      cy.wait('@evaluate').then((interception) => {
        const body = interception.response?.body as {
          code: number
          data?: { candidates?: unknown[] }
        }
        expect(body.code, '评估接口未返回业务码 200').to.equal(200)
        expect(
          body.data?.candidates ?? [],
          '窄视口下评估未返回任何候选点位',
        ).to.have.length.greaterThan(0)
      })
      cy.get('.candidate-table').should('be.visible')
      assertNoHorizontalOverflow('/location/evaluate（评估后）')
    })

    it('test_narrow_map_and_charts_fit_within_viewport', () => {
      cy.login('/location/evaluate')
      submitEvaluation()

      // 候选标注必须真的渲染出来（占位示意图同样要出标注）
      cy.get('.location-map__marker, .mapboxgl-marker', { timeout: 30000 }).should(
        'have.length.greaterThan',
        0,
      )
      assertFitsViewportWidth('.location-map', '候选点位地图')
      cy.get('.radar-chart .echart', { timeout: 30000 }).should('be.visible')
      assertFitsViewportWidth('.radar-chart .echart', '评分维度雷达图')
      assertNoHorizontalOverflow('/location/evaluate（地图与图表）')
    })

    it('test_narrow_candidate_table_scrolls_inside_its_container', () => {
      cy.login('/location/evaluate')
      submitEvaluation()

      // 表格自身允许横向滚动，但**不得**把页面撑出横向滚动条。
      //
      // 口径说明（Element Plus 2.9）：`.el-table__body-wrapper` 的 CSS 是
      // `overflow: hidden`（见 theme-chalk/el-table.css），真正的横向滚动发生在内层
      // `.el-scrollbar__wrap`；EP 在内容宽度超出容器时会给根节点加 `el-table--scrollable-x`。
      // 因此**不能**断言 `.el-table__body-wrapper` 的 overflow-x —— 那是 EP 的既定设计，
      // 断言它会把正常实现误判为缺陷（本轮基线首次运行即因此误报，已更正）。
      cy.get('.candidate-table').should('be.visible')
      cy.get('.candidate-table').should('have.class', 'el-table--scrollable-x')
      // 行内两个操作按钮必须仍可点（窄视口曾把按钮挤成上下两行）
      assertVisibleAndNotObscured('.candidate-table__actions button', '候选行操作按钮')
      assertNoHorizontalOverflow('/location/evaluate（候选表格）')
    })

    it('test_narrow_save_dialog_is_fully_visible_and_save_button_is_not_obscured', () => {
      cy.login('/location/evaluate')
      submitEvaluation()

      // 打开保存弹层（**不点击保存**，避免写库）
      cy.get('.candidate-table__actions button:contains("保存方案")').first().click()
      cy.get('.el-dialog', { timeout: 15000 }).should('be.visible')

      // 弹层必须完整落在视口内（D-006 回归：曾被候选表格反盖）
      assertFitsViewportWidth('.el-dialog', '保存方案弹层')
      assertVisibleAndNotObscured('.el-dialog__footer button:contains("保存")', '弹层「保存」按钮')
      assertNoHorizontalOverflow('/location/evaluate（保存弹层打开）')
    })

    it('test_narrow_plans_page_has_no_horizontal_overflow', () => {
      cy.login('/location/plans')
      cy.get('.plans-view').should('be.visible')
      assertNoHorizontalOverflow('/location/plans')
    })
  })
})

// ---------------------------------------------------------------------------
// 桌面防回归（确认窄视口收口没有破坏桌面布局）
// ---------------------------------------------------------------------------

describe(`E2E 桌面防回归 · ${DESKTOP_VIEWPORT.label}`, () => {
  beforeEach(() => {
    cy.viewport(DESKTOP_VIEWPORT.width, DESKTOP_VIEWPORT.height)
  })

  it('test_desktop_header_shows_nav_and_hides_menu_button', () => {
    cy.login('/location/evaluate')
    cy.get('.app-header__nav').should('be.visible')
    cy.get('.app-header__menu-btn').should('not.exist')
    assertNoHorizontalOverflow('/location/evaluate（桌面）')
  })

  it('test_desktop_save_dialog_is_not_obscured', () => {
    cy.login('/location/evaluate')
    submitEvaluation()
    cy.get('.candidate-table__actions button:contains("保存方案")').first().click()
    cy.get('.el-dialog', { timeout: 15000 }).should('be.visible')
    assertVisibleAndNotObscured('.el-dialog__footer button:contains("保存")', '弹层「保存」按钮（桌面）')
  })
})

// ---------------------------------------------------------------------------
// 建议项（默认跳过，不阻断本轮收口）
// ---------------------------------------------------------------------------

NARROW_VIEWPORTS.forEach((vp) => {
  describe(`建议项 · 触控目标 ≥${TOUCH_TARGET_MIN}px · ${vp.label}`, () => {
    beforeEach(() => {
      cy.viewport(vp.width, vp.height)
    })

    it('test_narrow_primary_actions_meet_touch_target_size', function () {
      if (!STRICT_TOUCH_TARGET) {
        this.skip()
      }
      cy.login('/location/evaluate')
      const selectors = [
        { selector: '.criteria-form__actions button', label: '开始评估按钮' },
        { selector: '.app-header__menu-btn', label: '导航菜单按钮' },
      ]
      selectors.forEach(({ selector, label }) => {
        cy.get(selector)
          .first()
          .then(($el) => {
            const rect = $el[0].getBoundingClientRect()
            expect(rect.width, `${label} 宽度 ${rect.width} < ${TOUCH_TARGET_MIN}`).to.be.at.least(
              TOUCH_TARGET_MIN,
            )
            expect(rect.height, `${label} 高度 ${rect.height} < ${TOUCH_TARGET_MIN}`).to.be.at.least(
              TOUCH_TARGET_MIN,
            )
          })
      })
    })
  })
})

// ---------------------------------------------------------------------------
// B 组 · 写库用例（默认跳过）
// ---------------------------------------------------------------------------

NARROW_VIEWPORTS.forEach((vp) => {
  describe(`B 组写库 · ${vp.label}`, () => {
    beforeEach(() => {
      cy.viewport(vp.width, vp.height)
    })

    it('test_narrow_save_plan_succeeds_and_is_listed', function () {
      if (!ALLOW_WRITE) {
        this.skip()
      }
      const planName = `QA-窄视口-${vp.label}-${Date.now()}`

      cy.login('/location/evaluate')
      submitEvaluation()
      cy.get('.candidate-table__actions button:contains("保存方案")').first().click()
      cy.get('.el-dialog', { timeout: 15000 }).should('be.visible')
      cy.get('.el-dialog input[placeholder="请输入方案名称"]').clear().type(planName)
      cy.contains('.el-dialog__footer button', '保存').click()

      // 保存后弹层关闭，方案出现在列表
      cy.get('.el-dialog', { timeout: 20000 }).should('not.be.visible')
      cy.visit('/location/plans')
      cy.get('.plans-view').should('contain.text', planName)
      assertNoHorizontalOverflow('/location/plans（保存后）')
    })
  })
})
