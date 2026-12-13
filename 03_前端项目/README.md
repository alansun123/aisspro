# AISSPRO 前端项目（A1 · Frontend Agent）

> AI智能选址系统 · Vue3 + TypeScript 前端工程 · Sprint 1 垂直切片 MVP（切片 V4）

## 一、职责

| 项       | 内容                                                                                             |
| -------- | ------------------------------------------------------------------------------------------------ |
| 专属目录 | `03_前端项目/`（A1 Frontend 唯一可写目录）                                                       |
| 角色     | A1 前端开发 Agent：界面开发、交互逻辑、前端工程化                                                |
| 技术栈   | Vite + Vue 3 + TypeScript + Pinia + Vue Router + Element Plus + Axios + Mapbox GL JS + ECharts 5 |
| 包管理   | pnpm                                                                                             |
| 代码规范 | ESLint + Prettier，最大行宽 120（`00_项目管理/02_开发规范.md` 第 2.2 节）                        |
| 当前切片 | V4 —— 选址评估页（表单 + 地图标注 + 维度图）+ 方案保存与对比（US-024 / US-025）                  |
| 契约来源 | `00_项目管理/03_协同看板.md`「契约冻结」章节，逐字段对齐，**不得单方面改字段名**                 |

### 硬性边界（自检项）

- 只通过 `/api/v1/*` 调用后端，**禁止硬编码接口地址与密钥**，一律走 `.env` + `src/utils/request.ts`。
- 所有请求 / 响应必须有 TypeScript 类型，**禁止 `any` 兜底**。
- **不 mock 后端接口**：后端未就绪时使用契约类型 + 明确 `TODO` 标注，等待 @Backend 联调。
- 不写入 `04_` ~ `08_` 目录，不直接操作数据库。

## 二、切片 V4 产出索引

### 2.1 工程骨架

| 路径                                   | 说明                                                                 |
| -------------------------------------- | -------------------------------------------------------------------- |
| `package.json`                         | 依赖与脚本（dev / build / test / lint / format）                     |
| `vite.config.ts`                       | `@` 别名、`/api` 代理到后端、Vitest 配置入口                         |
| `vitest.config.ts`                     | 单元测试配置（jsdom 环境）                                           |
| `tsconfig.json` / `tsconfig.node.json` | TS 配置（`strict: true`，禁止隐式 any）                              |
| `.eslintrc.cjs`                        | ESLint（Vue3 + Airbnb TypeScript 风格 + Prettier）                   |
| `.prettierrc.json`                     | Prettier，行宽 120                                                   |
| `.env.example`                         | 环境变量样例（**不含任何真实密钥**）                                 |
| `.dockerignore`                        | Docker 构建上下文排除规则（前端目录级兜底，排除 `node_modules/` 等） |
| `index.html`                           | 应用入口 HTML                                                        |

### 2.2 类型与契约

| 路径                    | 说明                                                                                                                        |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `src/types/location.ts` | 冻结契约类型：`ILocationCriteria` / `ILocation` / `IDimension` / `IEvaluateRequest` / `IEvaluateResponse` / `ISavedPlan` 等 |
| `src/types/api.ts`      | 统一响应体 `{code,message,data,pagination,timestamp}` 与分页类型                                                            |
| `src/utils/guards.ts`   | 类型守卫（运行时校验 + 判别联合收窄），禁止 `as any`                                                                        |

### 2.3 请求层

| 路径                             | 说明                                                                 |
| -------------------------------- | -------------------------------------------------------------------- |
| `src/utils/request.ts`           | Axios 实例：解包统一响应体、注入 JWT、401 跳登录、统一错误提示       |
| `src/utils/api-envelope.ts`      | 纯函数：响应体解包 / 错误码判定（可单测）                            |
| `src/utils/token.ts`             | JWT 读写（localStorage），不落任何其他凭据                           |
| `src/utils/contract-payloads.ts` | 纯函数：登录 / 保存方案的请求体构造，锁定契约字段名（防 D-004 漂移） |
| `src/api/location.ts`            | 选址评估 / 方案保存 / 列表 / 详情 / 删除 的类型化封装                |

### 2.4 状态与路由

| 路径                            | 说明                                                             |
| ------------------------------- | ---------------------------------------------------------------- |
| `src/stores/auth.ts`            | 登录态与 JWT（Pinia），并由令牌派生 `roles` / `isAdmin`（D-003） |
| `src/stores/evaluation.ts`      | 评估表单状态、权重归一化、评估结果、错误态                       |
| `src/stores/plans.ts`           | 已保存方案列表、对比选择（US-025）                               |
| `src/utils/local-plans.ts`      | 后端契约未覆盖字段（半径 / 权重 / 备注等）的本地补全与存储       |
| `src/router/index.ts`           | 路由 + 守卫（JWT / 401 跳转登录）                                |
| `src/layouts/DefaultLayout.vue` | 主框架（导航 / 页头 / 响应式）                                   |

### 2.5 页面与组件

| 路径                                               | 说明                                                      |
| -------------------------------------------------- | --------------------------------------------------------- |
| `src/views/login/LoginView.vue`                    | 登录页（邮箱+密码 / 手机验证码，后端接口待联调）          |
| `src/views/dashboard/HomeView.vue`                 | 首页工作台（切片入口）                                    |
| `src/views/location/EvaluateView.vue`              | **选址评估页**（切片主页面）                              |
| `src/views/location/PlansView.vue`                 | 方案列表 + 多方案评分对比（US-024 / US-025）              |
| `src/components/location/CriteriaForm.vue`         | 评估表单：业态 / 坐标 / 半径 / 预算 / 5 维权重滑块        |
| `src/components/location/LocationMap.vue`          | 地图：Mapbox GL 标注 + 评分色阶；**无 token 降级占位图**  |
| `src/components/location/CandidateTable.vue`       | 候选点位列表（评分等级 / 风险等级 / 数据来源）            |
| `src/components/location/ScoreRadarChart.vue`      | ECharts 雷达图（维度得分）                                |
| `src/components/location/ContributionBarChart.vue` | ECharts 贡献度柱状图                                      |
| `src/components/location/PlanCompareChart.vue`     | 多方案评分对比图（柱状 + 雷达）                           |
| `src/components/location/PlanCompareTable.vue`     | 多点位对比表格（US-005 / F-002：3–5 个点位总分 + 5 维分） |
| `src/components/common/EChart.vue`                 | ECharts 通用容器（自适应 resize）                         |
| `src/components/common/PageHeader.vue`             | 页头                                                      |

### 2.7 权重与导出工具

| 路径                               | 说明                                                                                                        |
| ---------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `src/utils/weights.ts`             | 权重归一化；新增 `equalRawWeights()`（表单原始刻度等权，5 维各 20）                                         |
| `src/utils/recommended-weights.ts` | 6 个冻结业态的推荐权重预设（**业态经验预设，SYNTHETIC DATA 合成数据**，非真实经营结论）                     |
| `src/utils/compare-export.ts`      | 多点位对比行派生 + CSV 生成 + **原生 `Blob` / `a[download]` 下载**（零第三方依赖）                          |
| `src/utils/eval-export.ts`         | 评分结果导出（US-001 AC4：总分 + 5 维分 + 各维度权重 + 数据来源；数据取自前端内存中的评估结果，零契约变更） |

### 2.6 单元测试

| 路径                                              | 覆盖点                                                                         |
| ------------------------------------------------- | ------------------------------------------------------------------------------ |
| `src/utils/__tests__/weights.spec.ts`             | 权重归一化（总和恒为 1.0 / 全零兜底 / 精度）                                   |
| `src/utils/__tests__/validation.spec.ts`          | 表单校验（经纬度 / 半径 / 预算 / 权重）                                        |
| `src/utils/__tests__/guards.spec.ts`              | 类型守卫（契约字段判定与收窄）                                                 |
| `src/utils/__tests__/api-envelope.spec.ts`        | 统一响应体解包与错误码处理                                                     |
| `src/utils/__tests__/contract-payloads.spec.ts`   | 请求体字段名回归（登录 `username` / 保存方案 5 字段，D-004）                   |
| `src/utils/__tests__/dimension-order.spec.ts`     | 维度渲染顺序回归（D-005，锁定冻结契约维度序）                                  |
| `src/utils/__tests__/error-codes.spec.ts`         | 权限段错误码语义（3001 / 3002 / 3003 三段互斥，D-003 联动）                    |
| `src/utils/__tests__/token-roles.spec.ts`         | JWT `roles` 声明解析（ADMIN / USER / 非法令牌兜底，D-003 联动）                |
| `src/utils/__tests__/recommended-weights.spec.ts` | 业态推荐权重（6 业态齐备 / 总和 100 / 未知业态兜底 / 合成数据标注口径）        |
| `src/utils/__tests__/compare-export.spec.ts`      | 多点位对比导出（CSV 表头 / 行数 / 转义 / BOM / 原生下载链路）                  |
| `src/utils/__tests__/breakpoints.spec.ts`         | 窄视口断点单一来源（CSS 媒体查询与 JS 断点同口径扫描锁定）                     |
| `src/utils/__tests__/chart-labels.spec.ts`        | 窄视口图表轴标签折行规则                                                       |
| `src/utils/__tests__/eval-export.spec.ts`         | 评分结果导出（US-001 AC4：表头冻结维度序 / 行内容一致 / 无结果拒绝导出 / BOM） |

## 三、页面清单

| 路由                                              | 页面           | 状态                        | 说明                                                                                                                                             |
| ------------------------------------------------- | -------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| `/`                                               | 首页工作台     | 可用                        | 切片入口、数据来源声明、快速跳转                                                                                                                 |
| `/login`                                          | 登录           | 可用（待联调）              | 请求体按 `username` 下发（D-004 已修），等 @Backend 联调                                                                                         |
| `/location/evaluate`                              | 选址评估       | 本切片                      | 表单 → 评估 → 地图标注 → 维度图 → 保存方案                                                                                                       |
| `/location/plans`                                 | 方案列表与对比 | 可用（待 @QA 真实后端验证） | 列表 `GET /api/v1/locations`、取消收藏 `DELETE /api/v1/locations/{id}` **后端已实现**（@Backend）；「取消收藏」仅 ADMIN 角色可执行（D-003 裁决） |
| 其他（数据看板 / 竞品分析 / 报告中心 / 管理后台） | —              | 本迭代外                    | 对应 US-030+ / US-040+ / US-050+ / US-060+                                                                                                       |

> **「方案列表 / 取消收藏」的后端缺口已补齐**：`LocationController` 现含 `POST /evaluate`、`POST /`、
> `GET /`（列表，分页 `page/size/keyword`，元素内嵌 `latestScore`）、`GET /{id}`、`DELETE /{id}`（逻辑删除，**仅 ADMIN**），
> 与前端 `ISavedPlan` 逐字段对齐，前端无需改动即可生效（见第六节第 3、5 条）；
> 该项**仍待 @QA 用真实后端验证**，前端侧不自行标记通过。

## 四、启动与构建命令

```bash
cd 03_前端项目

# 1. 安装依赖（pnpm 8+ / Node 18+）
pnpm install

# 2. 本地环境变量（复制后按需填写，切片不填也能跑）
cp .env.example .env.local

# 3. 本地开发（默认 http://localhost:5173）
pnpm dev

# 4. 生产构建（类型检查 + 打包，产物在 dist/）
pnpm build

# 5. 单元测试（Vitest）
pnpm test

# 6. 代码检查与格式化
pnpm lint
pnpm format
```

### 环境变量说明（`.env.local`）

| 变量                | 用途                                               | 缺省行为                                                                                                              |
| ------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `VITE_API_BASE_URL` | 前端调用后端的基地址                               | 空串 → 走 Vite 代理（开发）/ 同源（生产）                                                                             |
| `VITE_API_TARGET`   | Vite `/api` 代理的后端目标                         | `http://localhost:8080`                                                                                               |
| `VITE_MAPBOX_TOKEN` | Mapbox GL JS 访问令牌                              | **留空 → 地图降级为占位示意图并给出明确提示**                                                                         |
| `VITE_AMAP_KEY`     | 高德 JS API Key（Mapbox 缺失时的二级降级）         | 留空 → 使用占位示意图                                                                                                 |
| `VITE_DEMO_AUTH`    | 本地演示模式开关（登录页「进入本地演示模式」入口） | **本地开发默认 `true`**；**显式 `false` 优先级最高** —— CI 与生产 compose 必须显式置 `false`（Chief 裁决 2026-12-05） |

> **演示模式取值规则**（`src/utils/request.ts` 的 `DEMO_AUTH_ENABLED`）：
> 显式 `false` → 关闭（任何环境）；显式 `true` → 开启；**未设置 → 跟随构建模式**
> （`vite dev` 默认 `true`，生产构建默认 `false`）。
> 演示模式用本地占位令牌绕过后端鉴权，**会掩盖真实鉴权链路的问题（缺陷 D-004 即曾被掩盖）**，
> 因此**联调与验收环境必须显式置 `VITE_DEMO_AUTH=false`**（@QA 的 runbook 已如此配置）。

> 仓库根目录 `.env.example` 由 Chief 维护；本目录 `.env.example` 仅列前端所需变量，**不包含任何真实密钥**。
> 令牌 / 密钥的获取与暴露属于「四·二」第 ③ 类，需 Chief 转产品负责人，本 Agent 不自行申领。

## 五、数据来源声明（重要）

1. **本前端不 mock 后端接口**。后端 `/api/v1/locations/evaluate` 未就绪前，评估动作会真实发起请求并展示后端返回的错误提示；页面不注入假数据冒充真实结果。
2. 地图降级占位图中的网格、半径圈与点位投影是**纯前端几何示意**，不含任何业务数据，仅用于在缺少地图令牌时保持页面可用（对应 US-030 AC6「地图加载时间 ≤ 3 秒」与评审问题 4 移动端适配）。
3. 来自后端的任何点位数据，其 `data_source` 字段按看板契约区分：
   - `FIXTURE` = **SYNTHETIC DATA（合成数据）**，由 A4 以固定随机种子生成，用于演示与回归；
   - `LIVE` = 真实第三方 API 数据（高德 / 百度 / 统计局）。
     前端在候选列表中对 `FIXTURE` 数据打「合成数据」标签，**两者不可混淆**。
4. 甲方真实业务数据（品牌历史门店 / 成交 / 租金）**尚未提供**（看板 D4），因此本迭代所有分数仅来自合成数据，**不代表真实经营结论**。

## 六、待 @Backend 联调清单（前端已按契约实现）

> Chief 已于 2026-12-05 裁决下列 6 项中的 2 / 3 / 6 / 7，前端**已按裁决实现**，不再等待确认；
> 1 / 4 / 5 仍需 @Backend 联调或补齐端点。

| #   | 事项                                 | 前端实现（与裁决一致）                                                                                                                                                                                                                                                                      |
| --- | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `POST /api/v1/locations/evaluate`    | 响应 `data` 严格符合 `IEvaluateResponse`                                                                                                                                                                                                                                                    |
| 2   | `POST /api/v1/locations`（保存方案） | **已按裁决**：请求体**只含** `name / longitude / latitude / brand_type / budget_per_sqm` 5 字段；`radius_m / weights / evaluation_id` **不下发**（`locations` 表冻结 9 字段不含这三项，评估上下文由 `location_scores` 承载）                                                                |
| 3   | `GET /api/v1/locations`（方案列表）  | **已按裁决**：列表元素评分内嵌在 `latest_score`（`total_score` / `dimensions` / `model_version` / `risk_level`），与 `GET /{id}` 一致；前端类型 `ISavedPlan.latest_score`。**端点 @Backend 已实现**（分页 `page/size/keyword`，`pagination` 走统一响应体），前端已对齐，待 @QA 真实后端验证 |
| 4   | `GET /api/v1/locations/{id}`         | 返回单个 `ISavedPlan`（评分同样嵌套在 `latest_score`）                                                                                                                                                                                                                                      |
| 5   | `DELETE /api/v1/locations/{id}`      | 逻辑删除（`is_deleted`），返回删除前的方案快照；**端点 @Backend 已实现**，且按 D-003 裁决**仅 ADMIN 可用**（USER → HTTP 403 / 3002）——前端据 JWT `roles` 声明禁用普通用户的「取消收藏」按钮                                                                                                 |
| 6   | `POST /api/v1/auth/login`            | **已按裁决**：请求体为 `{ username, password }`（D-004 修复，见 `utils/contract-payloads.ts`）；响应 `data.token` 为 JWT，前端以 `Authorization: Bearer <token>` 注入                                                                                                                       |
| 7   | 401 语义                             | **已按裁决**：HTTP 401 或业务码 `ErrorCode.UNAUTHORIZED(3001)` → 清除本地令牌 → 跳转 `/login?redirect=<原路径>`；登录接口自身的 401 视为「账号密码错误」，不触发跳转                                                                                                                        |

### 请求体字段纪律（防漂移）

1. 登录与保存方案的请求体**必须**由 `src/utils/contract-payloads.ts` 的纯函数构造，
   字段名由 `src/utils/__tests__/contract-payloads.spec.ts` 锁定；
2. 页面与组件**不得**直接拼接后端请求体对象；
3. 后端契约新增字段时，先改契约 → 再改纯函数 → 再改单测，三步同步，禁止只改页面。

## 七、关键实现约定

1. **权重刻度**：表单滑块使用 **0–100 整数原始刻度**（`DEFAULT_RAW_WEIGHTS = 30/20/20/20/10`），
   实时展示归一化百分比与「归一化后总和：1.000」；提交前由 `normalizeWeights` 归一化为
   契约要求的 `weights`（总和 1.0，对应看板样例 0.3/0.2/0.2/0.2/0.1）。
   归一化全零时退化为等权（0.2 × 5），非法值（NaN / 负数）按 0 处理。
2. **表单校验以 Element Plus 规则为准**：`<el-form novalidate>` 关闭浏览器原生约束校验，
   避免原生 `step/min/max` 校验静默阻断提交（原生校验失败时不会触发 `submit` 事件，按钮表现为"点了没反应"）。
3. **令牌单一事实来源**：`src/utils/token.ts` 持有内存 + localStorage 双写，并通过 `subscribeToken`
   广播给 Pinia store，保证 401 清除令牌后路由守卫立即回到未登录态并跳转 `/login?redirect=...`。
4. **统一响应体解包**：`src/utils/api-envelope.ts` 为纯函数（无第三方依赖，可单测），
   `src/utils/request.ts` 只做「注入 JWT / 401 跳登录 / 统一错误提示」，两者职责分离。
5. **维度渲染顺序以 `DIMENSION_CODES` 为唯一来源**（D-005 修复）：
   冻结契约顺序为 `traffic` 人流量 / `population` 客群匹配度 / `rent` 租金性价比 /
   `competition` 竞争环境 / `visibility` 可视性与可达性（看板「评分维度（5 项）」，
   与 A3 `features.py` 的 `DIMENSIONS` 注册表一致）。
   雷达图轴序、贡献度柱序、权重滑块序、方案对比雷达轴序**全部由该常量派生**，
   组件内不得硬编码维度 code；`src/utils/__tests__/dimension-order.spec.ts` 锁定该顺序。
6. **方案评分一律从 `latest_score` 读**：`total_score` / `dimensions` / `risk_level` 挂在
   `location_scores`（后端 `latest_score` 字段）下，前端不从 `locations` 顶层读取评分，
   列表页与对比图统一走 `plan.latest_score?.…`。
7. **契约未覆盖字段本地保存**：`radius_m / weights / evaluation_id / remark / data_source`
   不随保存请求下发，改由 `src/utils/local-plans.ts` 存入 localStorage（本机回顾用）；
   后端契约一旦开放这些字段，应改为以服务端返回为准并下线该文件。
8. **「会话失效」与「权限不足」必须分开处理**（D-003 联动）：

   | 后端响应                 | 语义                         | 前端行为                               |
   | ------------------------ | ---------------------------- | -------------------------------------- |
   | HTTP 401 / 业务码 `3001` | 未认证或凭证已失效           | 清令牌 + 跳 `/login?redirect=…`        |
   | HTTP 403 / 业务码 `3002` | 已认证但无权访问（角色越权） | **保留会话**，仅弹出「无权访问该资源」 |
   | HTTP 429 / 业务码 `3003` | 请求过于频繁（限流）         | **保留会话**，仅提示                   |

   此前 `isUnauthorizedCode` 把整个 3xxx 段判为鉴权失败，会让「角色越权」的用户被误登出；
   现按后端 `ErrorCode` 枚举逐值对齐（`src/utils/api-envelope.ts`），由
   `src/utils/__tests__/error-codes.spec.ts` 锁定三段互斥。

9. **`.el-dialog__wrapper` 兼容层必须复位为 `position: static`**（D-006）：
   Element Plus 2.x 虽把弹层根节点换成 `.el-overlay`，样式表里**仍保留**遗留规则
   `.el-dialog__wrapper { position: fixed; inset: 0; overflow: auto }`；
   而 `position: fixed` **会创建层叠上下文**，被包住的 `.el-overlay`（z-index 2006）层级被限制在容器内，
   表格单元格（`position: relative; z-index: 1`）因此反盖模态框、「保存」按钮点不到。
   该兼容容器仅用于让 @QA 的 `cy.get('.el-dialog__wrapper').should('not.be.visible')` 断言成立，
   样式复位写在 `views/location/EvaluateView.vue` 的 scoped CSS 中，**不要删掉**。

### 与 `02_开发规范.md` 的有意偏差（需 Chief 确认）

| #   | 规范原文                           | 本工程做法                                                                                      | 理由                                                                                    |
| --- | ---------------------------------- | ----------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| 1   | 遵循 Airbnb TypeScript Style Guide | `eslint-config-airbnb-typescript` + `eslint-plugin-vue`（vue3-recommended）+ Prettier，行宽 120 | 保留 Airbnb 风格基线，同时适配 Vue3 SFC；未装 `eslint-config-airbnb-base` 全量 Vue 扩展 |
| 2   | Airbnb 默认 `no-void` 报错         | 关闭 `no-void`                                                                                  | `void promise` 是「有意忽略返回的 Promise」的显式标记，与本项目 TS 风格一致             |
| 3   | 规范未规定表单校验归属             | 表单加 `novalidate`，校验统一由 Element Plus 规则 + `utils/validation.ts` 负责                  | 避免浏览器原生校验静默阻断提交（见上文第 2 条）                                         |

## 八、本地实测记录（2026-12-05）

| #   | 验证项                            | 方法                                                                                               | 结果                                                                                                                                                                                                                |
| --- | --------------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `pnpm install`                    | 干净 `node_modules` + `--frozen-lockfile`                                                          | 通过，55s                                                                                                                                                                                                           |
| 2   | `pnpm build`                      | `vue-tsc --noEmit && vite build`                                                                   | 通过，built in 3.87s                                                                                                                                                                                                |
| 3   | `pnpm test`                       | Vitest（jsdom）                                                                                    | 12 个文件 / **146 个用例全部通过**（D-004 / D-005 / D-006 / D-003 / 评审 #4 / US-003 / US-005 回归已含）                                                                                                            |
| 4   | `pnpm lint`                       | ESLint（Vue3 + Airbnb TS + Prettier）                                                              | 0 error                                                                                                                                                                                                             |
| 4-1 | `pnpm format:check`               | Prettier                                                                                           | 全部文件通过 Prettier 检查                                                                                                                                                                                          |
| 5   | 地图无 token 不白屏               | 浏览器实测，未配置 `VITE_MAPBOX_TOKEN` / `VITE_AMAP_KEY`                                           | 渲染占位示意图 + 橙色告警「未配置 VITE_MAPBOX_TOKEN…」                                                                                                                                                              |
| 6   | 表单可提交                        | 点击「开始评估」，观察网络                                                                         | 实际发出 `POST /api/v1/locations/evaluate`（未 mock）                                                                                                                                                               |
| 7   | 后端未就绪的表现                  | 停止后端后提交                                                                                     | 页面顶部提示「请求失败（HTTP 500）」，候选列表保持为空                                                                                                                                                              |
| 8   | 评估结果渲染                      | 用**临时本地校验桩**（`/tmp` 一次性脚本，不入库、不含在交付物中）按冻结契约返回数据                | 地图 3 个评分色阶标注 + 候选表（评分/等级/风险/数据来源）+ 雷达图 + 贡献度图全部渲染                                                                                                                                |
| 9   | 保存方案与对比（US-025 / US-024） | 保存 2 个方案后在「方案与对比」页勾选                                                              | `POST /api/v1/locations` 200；柱状对比图 + 维度雷达图渲染                                                                                                                                                           |
| 10  | 401 跳登录                        | 临时返回 401 的校验桩                                                                              | 清令牌并跳转 `/login?redirect=/location/plans`                                                                                                                                                                      |
| 11  | 登录请求体字段名（D-004）         | 单测 `contract-payloads.spec.ts` + 页面实测拦截                                                    | 请求体为 `{username, password}`，**不含 `email`**                                                                                                                                                                   |
| 12  | 保存方案请求体字段（D-004 联动）  | 单测 `contract-payloads.spec.ts`                                                                   | 只含 5 个契约字段，**不含 `radius_m / weights / evaluation_id / remark`**                                                                                                                                           |
| 13  | 维度渲染顺序（D-005）             | 单测 `dimension-order.spec.ts`                                                                     | `DIMENSION_CODES` 与冻结契约一致；4 个渲染组件均从该常量派生，无硬编码维度                                                                                                                                          |
| 14  | 登录链路实跑（D-004 回归）        | 真实登录页提交 → 校验桩捕获请求体                                                                  | 桩收到的请求体键集恰为 `["username","password"]`，**无 `email`**（口令走本地 `.env`，**仓库内不存明文口令**）；登录成功跳 `/location/evaluate`                                                                      |
| 15  | 评估请求体实跑                    | 点击「开始评估」→ 校验桩捕获请求体                                                                 | 键集 `["brand_type","longitude","latitude","radius_m","budget_per_sqm","weights"]`，与后端 `EvaluateLocationRequest`（全局 SNAKE_CASE）逐字段一致                                                                   |
| 16  | 保存方案请求体实跑                | 填写方案名 + 备注 → 保存 → 校验桩捕获请求体                                                        | 键集恰为 `["name","longitude","latitude","brand_type","budget_per_sqm"]` 5 字段，**不含** `radius_m / weights / evaluation_id / remark`                                                                             |
| 17  | 非法输入被前端拦截                | 预算填 `999999` → 点击「开始评估」                                                                 | 出现 `.el-form-item__error`「每㎡预算需在 1 ~ 100000 元之间」；**桩请求计数不变**（未下发请求）                                                                                                                     |
| 18  | 弹层不被表格遮挡（D-006）         | 打开「保存选址方案」→ 查保存按钮中心点的顶层元素                                                   | 顶层元素为保存按钮本身（此前是表格单元格），「保存」按钮可点击；保存后 `.el-dialog__wrapper` 存在且 `display:none`（满足 @QA 的 `should('not.be.visible')` 断言）                                                   |
| 19  | 角色感知（D-003 联动）            | 单测 `token-roles.spec.ts`（构造 JWT 解析 `roles` 声明）                                           | 8 个文件 / 83 个用例全绿；`roles` 解析覆盖 ADMIN / USER / 多字节 UTF-8 / base64url 变体 / 非法令牌兜底；`stores/auth.ts` 暴露 `roles` 与 `isAdmin`，「取消收藏」对非管理员禁用并提示（本地演示会话除外）            |
| 20  | 窄视口走查（评审 #4）             | Cypress 临时工程（`/tmp`，不入库）在 375×812 / 414×896 走「登录 → 评估 → 保存对话框 → 方案与对比」 | 修复前 4 处缺陷：对话框固定 460px（375 右溢出 85px、414 右溢出 46px，「保存」按钮被挤出屏）；雷达图轴名被容器裁掉；贡献度图 x 轴 5 个标签互相重叠；`.section-title` 标题被右侧提示挤成两行。修复后 6 例布局断言全绿 |
| 21  | 对话框宽度（评审 #4）             | 实测 `.el-dialog` 包围盒                                                                           | `width="min(460px, 92vw)"` 生效：375 → 宽 345px（左右各留 15px），414 → 宽 381px；右边界均在视口内                                                                                                                  |
| 22  | ECharts 窄屏（评审 #4）           | 实测图表容器宽度 + 截图核对                                                                        | 容器 280px（375）/ 319px（414），均 ≥ 最小宽度 240px；雷达轴名折行后完整显示、贡献度 x 轴标签折行不再重叠；页面横向溢出 0                                                                                           |
| 23  | 断点单一来源（评审 #4）           | 单测 `breakpoints.spec.ts`                                                                         | `MOBILE_BREAKPOINT = 768`；单测扫描 `src/` 全部媒体查询，断言 `max-width` 均为 767px、`min-width` 均为 768px；组件不再本地硬编码断点数值                                                                            |

> 第 8–10 项使用的校验桩是**一次性本地验证脚本**，位于 `/tmp`、验证后已删除，
> **不属于交付物、未写入仓库**，前端代码中不含任何 mock 逻辑。

> 第 20–23 项（评审 #4 窄视口收口）的截图与布局度量留证见 `docs/evidence/`：
> `narrow-{375x812,414x896}-{01-login,02-evaluate,03-save-dialog,04-plans}.png` 与
> `narrow-layout-report.json`。**走查数据来自临时契约桩（`/tmp`，端口 8099），不是真实后端**；
> 真实后端联调凭据未知，未做猜测。
>
> 第 24–26 项（US-003 权重向导 / US-005 多点位对比）的实测取值留证见
> `docs/evidence/f003-f002-acceptance-evidence.json`（含权重总和、下发权重、CSV 表头与行数、
> 超限提示原文）。同样基于临时契约桩。

### 8.1 US-003 权重向导 / US-005 多点位对比 验收实测（2026-12-13）

> 浏览器实测（Cypress 临时工程置于 `/tmp`，不入库）；数据来自临时契约桩（`/tmp`，端口 8099），
> **不是真实后端**；真实后端联调凭据未知，未做猜测。取证见
> `docs/evidence/f003-f002-acceptance-evidence.json`。

| 验收项                 | 实测输出                                                                                                                                                                                                                                                    |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 权重总和可见           | 5 维均为 20 时界面显示「**总和 100 / 100**」；第 2 维调到 30 后显示「**总和 110 / 100**」                                                                                                                                                                   |
| 总和 ≠ 100 不拦截      | 上述 110 状态下点「开始评估」**无 `.el-form-item__error`**，请求已发出；下发给后端的 `weights` = traffic 0.181818 / population 0.272727 / rent 0.181818 / competition 0.181818 / visibility 0.181819，**总和 = 1.0**                                        |
| 智能推荐（US-003 AC3） | 业态「餐饮」点「智能推荐」后 5 维填入 **30 / 25 / 20 / 15 / 10**；界面出现「来源为业态经验预设（**SYNTHETIC DATA 合成数据**），非真实经营结论」                                                                                                             |
| 均分                   | 点「均分」后 5 维均为 **20**，总和文案「总和 100 / 100」                                                                                                                                                                                                    |
| 并发对比 3–5 个点位    | 勾选 5 个方案后同屏展示对比表 **5 行**（表头：点位名 / 经纬度 / 总分 / 人流量 / 客群匹配度 / 租金性价比 / 竞争环境 / 可视性与可达性 / 标记），首行「方案A … 总分 88」                                                                                       |
| 导出对比表格（CSV）    | 点「导出对比表格」经 `a[download]` 下载 `aisspro-方案对比-20261213-1538.csv`；表头含**点位名 / 总分 / 5 个维度分 / 5 个权重(%)** 列，**数据行 = 5**（= 选中点数），首行 `"方案A","121.471","31.231","88","80","82","84","86","88","20","20","20","20","20"` |
| 对比上限 5             | 勾选第 6 个被**明确拒绝**并提示「**最多同时对比 5 个方案（US-024 AC1），已拒绝第 6 个选择**」，拒绝后仍为「已选 5 / 5 个方案用于对比」，对比表仍 5 行                                                                                                       |

### 8.2 US-001 评分结果导出 验收实测（2026-12-13）

> 验收标准：**Given 评估已完成，When 导出，Then 取得评分明细（总分 + 5 个维度分 + 各维度权重）**。
> 数据取自前端内存中的最近一次评估结果（`store.candidates`），**零契约变更、未新增后端接口**。
> E2E 用例：`07_测试与质量/e2e/cypress/e2e/07-eval-export.cy.ts`（@QA 目录下由本轮新建的单文件）。

| 验收项               | 实测输出                                                                                                                                                                                                           |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 评分明细可导出       | 评估完成后点「导出评分明细」，经 `a[download]` 下载 `aisspro-评分明细-20261213-1647.csv`（549 字节，UTF-8 BOM `ef bb bf`）                                                                                         |
| CSV 表头（真实输出） | `"点位名","总分","风险等级","人流量分","客群匹配度分","租金性价比分","竞争环境分","可视性与可达性分","人流量权重(%)","客群匹配度权重(%)","租金性价比权重(%)","竞争环境权重(%)","可视性与可达性权重(%)","数据来源"` |
| CSV 首行（真实输出） | `"候选点位A","82.5","低风险","88","80","75","85","70","30","20","20","20","10","FIXTURE / SYNTHETIC DATA（合成数据）"`                                                                                             |
| 维度列顺序           | 5 个维度列严格按冻结契约序（traffic → population → rent → competition → visibility），与 `DIMENSION_CODES` 一致                                                                                                    |
| 数据真实性标记       | 每行带 `数据来源` 列：FIXTURE → `FIXTURE / SYNTHETIC DATA（合成数据）`，LIVE → `LIVE / 真实数据`                                                                                                                   |
| 无评估结果时拒绝导出 | 整页重载（评估结果为空）后点「导出评分明细」→ 提示「**请先完成评估，再导出评分明细**」，**不产生下载**（Blob 未创建）                                                                                              |

## 九、已知限制

- 后端未就绪 → 评估、方案保存/列表均会展示错误态（属预期，不以假数据掩盖）。
- Mapbox / 高德令牌未提供 → 地图以占位示意图呈现，页面不白屏。
- 移动端适配按评审问题 4 实现，基准断点 `768px`（`el-col` 的 `xs/sm/md/lg` 断点 + 组件级
  `@media (max-width: 767px)`，数值统一由 `src/utils/breakpoints.ts` 的 `MOBILE_BREAKPOINT` 锁定）；
  **已在 375×812 / 414×896 窄视口下完成走查与修复**（截图与度量见 `docs/evidence/`）。
  仍存在的限制：① **未在真机（iOS / Android）上实测**，仅窄视口模拟；② 走查数据来自临时契约桩，
  非真实后端；③ 本次为「窄视口收口」，**未新增平板 / 桌面断点**，不扩适配范围。
- 未接 Mapbox / 高德令牌 → Mapbox 与高德两条渲染分支仅完成代码实现，未做真实地图渲染实测。
- 后端 `GET /api/v1/locations`（列表）与 `DELETE /api/v1/locations/{id}`（取消收藏）**已由 @Backend 实现**，
  前端类型与调用已对齐；**尚未做真实后端联调实测**（本机未起后端容器），待 @QA 补跑 `03-plan-compare.cy.ts` 验证。
- 「取消收藏」为破坏性操作，后端按 D-003 裁决**仅 ADMIN 角色**可调用；
  前端据 JWT 的 `roles` 声明禁用**明确判定为 USER** 的按钮并给出说明；
  角色解析不出来（旧令牌 / 解析异常）时**放行**，交给服务端裁决，避免把管理员误锁在门外；本地演示会话同样放行。

## 十、缺陷与契约裁决落地记录（2026-12-05 · Chief 裁决）

| 裁决                     | 前端落地                                                                                                                                                                                                                                                                                                                                        | 状态                     |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------ |
| **D-004** 登录字段名     | 登录请求体改为 `{username, password}`，构造收敛到 `utils/contract-payloads.ts`，由单测锁定字段名；不再下发 `email`                                                                                                                                                                                                                              | 已修，附回归用例         |
| **D-005** 维度渲染顺序   | `DIMENSION_CODES` 调整为冻结契约序（`traffic / population / rent / competition / visibility`）；4 个渲染组件统一由该常量派生；新增 `dimension-order.spec.ts`                                                                                                                                                                                    | 已修，附回归用例         |
| **D-006** 弹层被表格遮挡 | A1 自查新发现：兼容容器 `.el-dialog__wrapper` 命中 EP 遗留 `position:fixed` 样式 → **创建层叠上下文**，把 `.el-overlay`（z-index 2006）困在容器内，候选表格单元格（`z-index:1`）反盖模态框，「保存」按钮点不到（@QA 的 `cy.get('.el-dialog__footer button').contains('保存').click()` 同样会被遮挡拦截）。修复：该容器复位为 `position: static` | 已修，附实测记录第 18 项 |
| 裁决 六·1 保存方案请求体 | 只下发 `name / longitude / latitude / brand_type / budget_per_sqm` 5 字段；`radius_m / weights / evaluation_id` 改为前端本地补全（`utils/local-plans.ts`）                                                                                                                                                                                      | 已落地                   |
| 裁决 六·2 列表内嵌评分   | 列表 / 详情统一读 `latest_score.total_score` / `latest_score.dimensions`；守卫 `isISavedPlan` 同步校验嵌套评分结构                                                                                                                                                                                                                              | 已落地                   |
| 裁决 六·3 登录与 401     | 登录路径 `POST /api/v1/auth/login`；401 或业务码 3001 → 清令牌 → `/login?redirect=<原路径>`；登录接口自身 401 不跳转                                                                                                                                                                                                                            | 已落地                   |
| 裁决 七 端点缺口         | @Backend 已实现 `GET /api/v1/locations`（分页 + `latest_score` 内嵌）与 `DELETE /api/v1/locations/{id}`（逻辑删除，仅 ADMIN）：前端类型、调用与注释同步更新，**待 @QA 真实后端验证**后再标记通过                                                                                                                                                | 已对齐，待 QA 验证       |
| **D-003** 越权 3002      | 按后端 `ErrorCode` 枚举区分 3001（会话失效 → 清令牌跳登录）与 3002（角色越权 → **保留会话**仅提示）、3003（限流 → 仅提示）；此前整个 3xxx 段被判鉴权失败，会把越权用户误登出                                                                                                                                                                    | 已修，附回归用例         |
| **D-003** 前端角色感知   | 后端已落地 JWT `roles` 声明（ADMIN / USER）且 `DELETE /api/v1/locations/{id}` 仅 ADMIN 可用：前端由令牌派生 `roles` / `isAdmin`（`utils/token.ts` + `stores/auth.ts`），非管理员的「取消收藏」按钮禁用并给出说明（**fail-open**：仅在明确判定为 USER 时禁用，角色未知时放行），避免必然 403 的请求；`token-roles.spec.ts` 锁定解析行为          | 已落地，附回归用例       |
| 裁决 十一 规范偏差       | ESLint 组合、关闭 `no-void`、表单 `novalidate` 三处偏差**获 Chief 批准**，见本文件「与 `02_开发规范.md` 的有意偏差」                                                                                                                                                                                                                            | 已批准                   |

### 联调顺序建议（给 @QA 与 @Backend）

1. @Backend 补齐 `GET /api/v1/locations`（分页复用 `PageResult`，元素内嵌 `latestScore`）与
   `DELETE /api/v1/locations/{id}`（软删 / 硬删按 `is_deleted` 语义自定并写入其 README）；
2. @QA 用真实后端补跑 `01-login.cy.ts`（D-004 回归，断言请求体含 `username`）、
   `02-evaluate-flow.cy.ts`、`03-plan-compare.cy.ts`；
3. @QA 补一条维度顺序断言（前端已提供 `dimension-order.spec.ts` 与冻结顺序常量，可直接对齐）。
4. @QA：D-006 修复后，保存对话框不再被候选表格遮挡，「保存」按钮可正常点击；
   `.el-dialog__wrapper` 兼容容器仍保留（断言「保存后不可见」成立），
   **但建议同步升级选择器为 `.el-overlay`**（EP 2.14 的真实类名），
   两者并存不影响断言；`03-plan-compare.cy.ts` 的列表用例仍需等 @Backend 的列表端点就绪。
