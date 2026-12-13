# 窄视口验收口径（评审 #4 · 移动端适配「窄视口收口」）

> 版本：v1.0（2026-12-06，A5 QA 起草）
> 依据：产品负责人 2026-12-06 裁决 —— 评审 #4 纳入「窄视口收口」，范围**限窄视口，不扩适配范围**。
> 可执行部分：`e2e/cypress/e2e/04-narrow-viewport.cy.ts`
> 状态：**待 @Frontend 交付后正式执行**；本轮已跑一次**交付前基线**（结果见第七节）。

---

## 一、范围与边界

| 项 | 内容 |
|---|---|
| **在范围内** | 窄视口（宽度 < 768px）下的两个目标视口：**375×812**、**414×896**；切片链路三页：`/login`、`/location/evaluate`、`/location/plans`；桌面 **1440×900 防回归** |
| **不在范围内** | 横屏、平板（768–1024px）、其它浏览器内核、PWA / 原生壳、真实设备性能与发热、离线/弱网、地图令牌缺失时的地图能力（地图只验「不撑破视口」，不验渲染质量） |
| 断点口径 | 前端单一来源 `src/utils/breakpoints.ts` 的 `MOBILE_BREAKPOINT = 768`；CSS 侧等价条件 `max-width: 767px`（`src/styles/main.css`），由 `breakpoints.spec.ts` 扫描锁定，**两处不得漂移**。QA 不另立断点。 |

> **QA 立场**：本文件只定义「窄视口下切片链路可用且不破版」，**不要求**新增任何适配范围，也不代替 @Frontend 的走查结论。

## 二、判定项（阻断项 8 条 + 建议项 1 条）

### 阻断项（必须全部通过才算收口）

| # | 判定项 | 判定方式 | 对应用例 |
|---|---|---|---|
| **B1** | **无横向溢出**：任一页面（含评估后、弹层打开后）`documentElement.scrollWidth` 与 `body.scrollWidth` 均 ≤ `innerWidth` | 断言 | `test_narrow_*_has_no_horizontal_overflow` 等 6 条 |
| **B2** | **导航可达**：窄视口下顶部导航不再渲染，改为菜单按钮；点击后抽屉打开，抽屉内可跳转到「方案与对比」 | 断言 | `test_narrow_header_replaces_nav_with_drawer_and_drawer_can_navigate` |
| **B3** | **关键操作可见且未被遮挡**：「登录」「开始评估」「候选行操作按钮」「弹层保存」四类按钮，中心点 `elementFromPoint` 必须命中自身或其后代 | 断言 | `assertVisibleAndNotObscured` 复用 |
| **B4** | **关键操作在视口内**：上述按钮 `left ≥ 0` 且 `right ≤ innerWidth`（不要求首屏可见，允许滚动到达，但不得横向越界） | 断言 | 同上 |
| **B5** | **评估链路在窄视口可完成**：填表 → 提交 → 返回候选（业务码 200）→ 候选表格可见 | 断言 | `test_narrow_evaluate_submit_returns_candidates` |
| **B6** | **地图与图表不撑破视口**：`.location-map`、雷达图容器宽度 ≤ 视口宽度且 `left ≥ 0` | 断言 | `test_narrow_map_and_charts_fit_within_viewport` |
| **B7** | **候选表格容器内滚动**：`.el-table__body-wrapper` 的 `overflow-x` 为 `auto`/`scroll`（表格自己滚，页面不滚）；行内两个操作按钮仍可点 | 断言 | `test_narrow_candidate_table_scrolls_inside_its_container` |
| **B8** | **保存弹层完整可点（D-006 回归）**：`.el-dialog` 宽度 ≤ 视口；弹层「保存」按钮可见、在视口内、中心点未被遮挡 | 断言（**不点击保存**） | `test_narrow_save_dialog_is_fully_visible_and_save_button_is_not_obscured` |

### 桌面防回归（阻断）

| # | 判定项 | 对应用例 |
|---|---|---|
| **R1** | 1440×900 下顶部导航可见、菜单按钮不渲染、页面无横向溢出 | `test_desktop_header_shows_nav_and_hides_menu_button` |
| **R2** | 1440×900 下保存弹层「保存」按钮未被遮挡（D-006 原始场景） | `test_desktop_save_dialog_is_not_obscured` |

### 建议项（记录，不阻断本轮收口）

| # | 判定项 | 说明 |
|---|---|---|
| **S1** | 主要操作触控目标 ≥ **44×44 CSS px** | 当前 `src/styles/main.css` 的窄视口媒体查询**未**设置按钮尺寸，Element Plus 默认高度低于 44px。属**建议项**：本轮只登记，不阻断；如需纳入阻断，须由 Chief 裁决并同步给 @Frontend。执行方式：`CYPRESS_strictTouchTarget=true` |

## 三、执行门控（防止污染共享开发库）

| 组 | 内容 | 是否写库 | 门控 |
|---|---|---|---|
| **A 组** | B1–B8 + R1–R2 | **否**。已核对后端 `LocationEvaluationService` 只执行 `selectPoiCandidates` / `selectCandidateFeatures`，**评估接口不落库**；保存弹层只打开、不点保存 | 无门控，可对着任意后端执行 |
| **建议项** | S1 | 否 | `CYPRESS_strictTouchTarget=true` 才执行 |
| **B 组** | 真正保存方案并在列表中可见 | **是**（写 `locations` + `location_scores`） | `CYPRESS_allowWrite=true` **且**后端必须连 **QA 专用库**；**禁止对着共享开发库 `aisspro` 执行** |

## 四、执行前置

1. 前端可访问且**能真实登录**。容器前端（`aisspro-frontend-1`，端口已固定为 **15173**）现**可以正常登录**
   （前缀重复问题已消除：`baseURL: ""`，不再出现 `/api/v1/api/v1/...`）。
   正式执行可对 **dev server（5173，Vite 代理 → 团队后端 8080）** 或 **容器前端 15173** 执行，两者均可。
2. 后端在线且账号可登录。演示账号取 `04_后端项目/README.md`「演示账号」表：
   **`admin` → 角色 `ADMIN`**、**`viewer` → 角色 `USER`**（运行栈 `AUTH_USERS` 由 `08_基础设施/docker/.env` 注入）。
   A 组（只读）任一账号均可；**B 组（写库保存方案）与「取消收藏」等管理操作须用 `admin`(ADMIN)**。
3. AI 服务在线（评估链路依赖）。

## 五、复现命令

> 账号口径：`admin`(`ADMIN`) / `viewer`(`USER`)，口令见 `04_后端项目/README.md` 演示账号表
> （本地开发用弱口令，**禁止用于生产**；运行栈真值由 `.env` 的 `AUTH_USERS` 注入）。

```bash
cd 07_测试与质量/e2e

# A 组（只读，可对任意后端）—— 交付后正式执行
CYPRESS_BASE_URL=http://localhost:5173 \
AISS_TEST_USER=admin AISS_TEST_PASSWORD="$AISS_TEST_PASSWORD" \
npx cypress run --spec "cypress/e2e/04-narrow-viewport.cy.ts"

# 建议项 S1（触控目标）
CYPRESS_BASE_URL=http://localhost:5173 \
AISS_TEST_USER=admin AISS_TEST_PASSWORD="$AISS_TEST_PASSWORD" \
CYPRESS_strictTouchTarget=true \
npx cypress run --spec "cypress/e2e/04-narrow-viewport.cy.ts"

# B 组（写库）—— 后端必须连 QA 专用库，禁止对开发库 aisspro 执行；保存方案须 ADMIN 账号
CYPRESS_BASE_URL=<指向 QA 专用后端的前端> \
AISS_TEST_USER=admin AISS_TEST_PASSWORD="$AISS_TEST_PASSWORD" \
CYPRESS_allowWrite=true \
npx cypress run --spec "cypress/e2e/04-narrow-viewport.cy.ts"
```

## 六、缺陷登记口径

- B1–B8 / R1–R2 任一不通过 → 登记为**评审 #4 收口缺陷**，严重程度按影响定：
  「关键操作点不到 / 无法登录 / 无法完成评估」= **严重**；「局部溢出但链路可完成」= **一般**；「仅视觉错位」= **轻微**。
- 每条缺陷须附：视口标签（375x812 / 414x896 / 1440x900）、页面路径、失败断言原文、截图路径。
- 建议项 S1 不通过 → 只登记**观察项**，不计入收口阻断。

## 七、交付前基线（2026-12-06，@Frontend 交付**之前**）

> 目的：给 @Frontend 与 Chief 一份可复核的**起点**，**不是验收结论**。
> 环境：dev server 5173（Vite 代理 → 团队后端 8080），账号 `admin`（ADMIN）。
> **本次执行未向共享开发库写入任何数据**（A 组只读；建议项与 B 组按门控跳过）。

| 指标 | 数值 |
|---|---|
| 用例总数 | **22**（2 视口 × 8 条阻断项 + 桌面防回归 2 条 + 建议项 2 条 + B 组写库 2 条） |
| 通过 | **18** |
| 失败 | **0** |
| 待定（按门控跳过） | **4**（建议项 S1 ×2、B 组写库 ×2） |
| 耗时 | 30 s |

**结论：按本文件的阻断项口径（B1–B8 + R1–R2），当前前端在 375×812 与 414×896 下已全部通过。**
但这**不等于 #4 收口完成** —— 本文件只覆盖「窄视口下切片链路可用且不破版」，不含 @Frontend 走查中的其它维度，
且 @Frontend 正在改动中，正式验收须在其交付后重跑。

> **对齐 @Frontend `5982798`（评审 #4 窄视口收口，2026-12-06 19:08）后复跑**：
> `22 用例 = 18 passed / 0 failed / 4 pending`（28 s），与交付前基线结论一致，**选择器与断言无需调整**
> （`5982798` 改动了 `DefaultLayout.vue` / `main.css` / 图表组件 / `breakpoints.ts`，本用例全部断言仍成立）。
> 环境：dev server 5173（Vite 代理 → 团队后端 8080），账号 `admin`（ADMIN）。
> **两次执行均未向共享开发库写入任何数据**（A 组只读；建议项与 B 组按门控跳过）。

### 本轮我方用例的两处自我更正（如实留痕）

| # | 问题 | 影响 | 更正 |
|---|---|---|---|
| 1 | 断言 `.el-table__body-wrapper` 的 `overflow-x` 必须为 `auto`/`scroll` | **误报**：Element Plus 2.9 的 `.el-table__body-wrapper` 按设计就是 `overflow: hidden`（见 `theme-chalk/el-table.css`），真正横向滚动在内层 `.el-scrollbar__wrap`；EP 以根节点类 `el-table--scrollable-x` 表示「内容超出、可横向滚动」。基线首跑 2 条误判失败 | 改为断言 `.candidate-table` 具备 `el-table--scrollable-x` + 页面无横向溢出 |
| 2 | 复用 `cy.waitForEvaluation()` 等「候选表格出现」 | **放行过早**：空表也会渲染 `.candidate-table` 容器，评估响应未回就继续断言（基线首跑截到「暂无候选点位」仍在校验布局） | 本文件用例改用自有 `submitEvaluation()`，等**真实数据行** `.el-table__row` 数量 > 0 |

> `cy.waitForEvaluation()`（`e2e/support/commands.ts`）本身**未改动** —— 它被 `02-evaluate-flow.cy.ts` 共用，
> 是否收紧属另一项变更，本轮不扩范围。

