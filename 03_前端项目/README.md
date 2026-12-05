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

| 路径                                   | 说明                                               |
| -------------------------------------- | -------------------------------------------------- |
| `package.json`                         | 依赖与脚本（dev / build / test / lint / format）   |
| `vite.config.ts`                       | `@` 别名、`/api` 代理到后端、Vitest 配置入口       |
| `vitest.config.ts`                     | 单元测试配置（jsdom 环境）                         |
| `tsconfig.json` / `tsconfig.node.json` | TS 配置（`strict: true`，禁止隐式 any）            |
| `.eslintrc.cjs`                        | ESLint（Vue3 + Airbnb TypeScript 风格 + Prettier） |
| `.prettierrc.json`                     | Prettier，行宽 120                                 |
| `.env.example`                         | 环境变量样例（**不含任何真实密钥**）               |
| `index.html`                           | 应用入口 HTML                                      |

### 2.2 类型与契约

| 路径                    | 说明                                                                                                                        |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `src/types/location.ts` | 冻结契约类型：`ILocationCriteria` / `ILocation` / `IDimension` / `IEvaluateRequest` / `IEvaluateResponse` / `ISavedPlan` 等 |
| `src/types/api.ts`      | 统一响应体 `{code,message,data,pagination,timestamp}` 与分页类型                                                            |
| `src/utils/guards.ts`   | 类型守卫（运行时校验 + 判别联合收窄），禁止 `as any`                                                                        |

### 2.3 请求层

| 路径                        | 说明                                                           |
| --------------------------- | -------------------------------------------------------------- |
| `src/utils/request.ts`      | Axios 实例：解包统一响应体、注入 JWT、401 跳登录、统一错误提示 |
| `src/utils/api-envelope.ts` | 纯函数：响应体解包 / 错误码判定（可单测）                      |
| `src/utils/token.ts`        | JWT 读写（localStorage），不落任何其他凭据                     |
| `src/api/location.ts`       | 选址评估 / 方案保存 / 列表 / 详情 / 删除 的类型化封装          |

### 2.4 状态与路由

| 路径                            | 说明                                       |
| ------------------------------- | ------------------------------------------ |
| `src/stores/auth.ts`            | 登录态与 JWT（Pinia）                      |
| `src/stores/evaluation.ts`      | 评估表单状态、权重归一化、评估结果、错误态 |
| `src/stores/plans.ts`           | 已保存方案列表、对比选择（US-025）         |
| `src/router/index.ts`           | 路由 + 守卫（JWT / 401 跳转登录）          |
| `src/layouts/DefaultLayout.vue` | 主框架（导航 / 页头 / 响应式）             |

### 2.5 页面与组件

| 路径                                               | 说明                                                     |
| -------------------------------------------------- | -------------------------------------------------------- |
| `src/views/login/LoginView.vue`                    | 登录页（邮箱+密码 / 手机验证码，后端接口待联调）         |
| `src/views/dashboard/HomeView.vue`                 | 首页工作台（切片入口）                                   |
| `src/views/location/EvaluateView.vue`              | **选址评估页**（切片主页面）                             |
| `src/views/location/PlansView.vue`                 | 方案列表 + 多方案评分对比（US-024 / US-025）             |
| `src/components/location/CriteriaForm.vue`         | 评估表单：业态 / 坐标 / 半径 / 预算 / 5 维权重滑块       |
| `src/components/location/LocationMap.vue`          | 地图：Mapbox GL 标注 + 评分色阶；**无 token 降级占位图** |
| `src/components/location/CandidateTable.vue`       | 候选点位列表（评分等级 / 风险等级 / 数据来源）           |
| `src/components/location/ScoreRadarChart.vue`      | ECharts 雷达图（维度得分）                               |
| `src/components/location/ContributionBarChart.vue` | ECharts 贡献度柱状图                                     |
| `src/components/location/PlanCompareChart.vue`     | 多方案评分对比图（柱状 + 雷达）                          |
| `src/components/common/EChart.vue`                 | ECharts 通用容器（自适应 resize）                        |
| `src/components/common/PageHeader.vue`             | 页头                                                     |

### 2.6 单元测试

| 路径                                       | 覆盖点                                       |
| ------------------------------------------ | -------------------------------------------- |
| `src/utils/__tests__/weights.spec.ts`      | 权重归一化（总和恒为 1.0 / 全零兜底 / 精度） |
| `src/utils/__tests__/validation.spec.ts`   | 表单校验（经纬度 / 半径 / 预算 / 权重）      |
| `src/utils/__tests__/guards.spec.ts`       | 类型守卫（契约字段判定与收窄）               |
| `src/utils/__tests__/api-envelope.spec.ts` | 统一响应体解包与错误码处理                   |

## 三、页面清单

| 路由                                              | 页面           | 状态     | 说明                                                   |
| ------------------------------------------------- | -------------- | -------- | ------------------------------------------------------ |
| `/`                                               | 首页工作台     | 可用     | 切片入口、数据来源声明、快速跳转                       |
| `/login`                                          | 登录           | 可用     | 表单已就绪，接口 `/api/v1/auth/login` 等 @Backend 联调 |
| `/location/evaluate`                              | 选址评估       | 本切片   | 表单 → 评估 → 地图标注 → 维度图 → 保存方案             |
| `/location/plans`                                 | 方案列表与对比 | 本切片   | 保存方案列表、2–5 个方案评分对比、取消收藏             |
| 其他（数据看板 / 竞品分析 / 报告中心 / 管理后台） | —              | 本迭代外 | 对应 US-030+ / US-040+ / US-050+ / US-060+             |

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

| 变量                | 用途                                       | 缺省行为                                          |
| ------------------- | ------------------------------------------ | ------------------------------------------------- |
| `VITE_API_BASE_URL` | 前端调用后端的基地址                       | 空串 → 走 Vite 代理（开发）/ 同源（生产）         |
| `VITE_API_TARGET`   | Vite `/api` 代理的后端目标                 | `http://localhost:8080`                           |
| `VITE_MAPBOX_TOKEN` | Mapbox GL JS 访问令牌                      | **留空 → 地图降级为占位示意图并给出明确提示**     |
| `VITE_AMAP_KEY`     | 高德 JS API Key（Mapbox 缺失时的二级降级） | 留空 → 使用占位示意图                             |
| `VITE_DEMO_AUTH`    | 本地演示模式开关                           | `false`；置 `true` 可用本地演示令牌进入受保护页面 |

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

## 六、待 @Backend 联调清单（前端已按契约实现，等待确认）

| #   | 事项                                 | 前端期望                                                                                                                                                                               |
| --- | ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `POST /api/v1/locations/evaluate`    | 响应 `data` 严格符合 `IEvaluateResponse`                                                                                                                                               |
| 2   | `POST /api/v1/locations`（保存方案） | 请求体含 `name / longitude / latitude / brand_type / budget_per_sqm`，`radius_m / weights / evaluation_id` 为**可选扩展字段，请确认是否接受**（`locations` 表冻结 9 字段中不含这三项） |
| 3   | `GET /api/v1/locations`（方案列表）  | `data` 为 `ISavedPlan[]`，`pagination` 按统一响应体返回；**请确认列表是否内嵌 `total_score / dimensions`**                                                                             |
| 4   | `GET /api/v1/locations/{id}`         | 返回单个 `ISavedPlan`                                                                                                                                                                  |
| 5   | `DELETE /api/v1/locations/{id}`      | 逻辑删除（`is_deleted`），返回统一响应体                                                                                                                                               |
| 6   | `POST /api/v1/auth/login`            | 返回 JWT；前端以 `Authorization: Bearer <token>` 注入                                                                                                                                  |
| 7   | 401 语义                             | 后端返回 401 时前端清除本地令牌并跳转 `/login?redirect=...`                                                                                                                            |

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

### 与 `02_开发规范.md` 的有意偏差（需 Chief 确认）

| #   | 规范原文                           | 本工程做法                                                                                      | 理由                                                                                    |
| --- | ---------------------------------- | ----------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| 1   | 遵循 Airbnb TypeScript Style Guide | `eslint-config-airbnb-typescript` + `eslint-plugin-vue`（vue3-recommended）+ Prettier，行宽 120 | 保留 Airbnb 风格基线，同时适配 Vue3 SFC；未装 `eslint-config-airbnb-base` 全量 Vue 扩展 |
| 2   | Airbnb 默认 `no-void` 报错         | 关闭 `no-void`                                                                                  | `void promise` 是「有意忽略返回的 Promise」的显式标记，与本项目 TS 风格一致             |
| 3   | 规范未规定表单校验归属             | 表单加 `novalidate`，校验统一由 Element Plus 规则 + `utils/validation.ts` 负责                  | 避免浏览器原生校验静默阻断提交（见上文第 2 条）                                         |

## 八、本地实测记录（2026-12-05）

| #   | 验证项                            | 方法                                                                                | 结果                                                                                 |
| --- | --------------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| 1   | `pnpm install`                    | 干净 `node_modules` + `--frozen-lockfile`                                           | 通过，55s                                                                            |
| 2   | `pnpm build`                      | `vue-tsc --noEmit && vite build`                                                    | 通过，2286 modules，3.99s                                                            |
| 3   | `pnpm test`                       | Vitest（jsdom）                                                                     | 4 个文件 / **43 个用例全部通过**                                                     |
| 4   | `pnpm lint`                       | ESLint（Vue3 + Airbnb TS + Prettier）                                               | 0 error                                                                              |
| 5   | 地图无 token 不白屏               | 浏览器实测，未配置 `VITE_MAPBOX_TOKEN` / `VITE_AMAP_KEY`                            | 渲染占位示意图 + 橙色告警「未配置 VITE_MAPBOX_TOKEN…」                               |
| 6   | 表单可提交                        | 点击「开始评估」，观察网络                                                          | 实际发出 `POST /api/v1/locations/evaluate`（未 mock）                                |
| 7   | 后端未就绪的表现                  | 停止后端后提交                                                                      | 页面顶部提示「请求失败（HTTP 500）」，候选列表保持为空                               |
| 8   | 评估结果渲染                      | 用**临时本地校验桩**（`/tmp` 一次性脚本，不入库、不含在交付物中）按冻结契约返回数据 | 地图 3 个评分色阶标注 + 候选表（评分/等级/风险/数据来源）+ 雷达图 + 贡献度图全部渲染 |
| 9   | 保存方案与对比（US-025 / US-024） | 保存 2 个方案后在「方案与对比」页勾选                                               | `POST /api/v1/locations` 200；柱状对比图 + 维度雷达图渲染                            |
| 10  | 401 跳登录                        | 临时返回 401 的校验桩                                                               | 清令牌并跳转 `/login?redirect=/location/plans`                                       |

> 第 8–10 项使用的校验桩是**一次性本地验证脚本**，位于 `/tmp`、验证后已删除，
> **不属于交付物、未写入仓库**，前端代码中不含任何 mock 逻辑。

## 九、已知限制

- 后端未就绪 → 评估、方案保存/列表均会展示错误态（属预期，不以假数据掩盖）。
- Mapbox / 高德令牌未提供 → 地图以占位示意图呈现，页面不白屏。
- 移动端适配按评审问题 4 实现，基准断点 `768px`（`el-col` 的 `xs/sm/md/lg` 断点 + 组件级
  `@media (max-width: 767px)`）；**受浏览器面板宽度限制，<768px 的实机视觉效果尚未实测**，
  需 QA 在真机或窄视口下复核。
- 未接 Mapbox / 高德令牌 → Mapbox 与高德两条渲染分支仅完成代码实现，未做真实地图渲染实测。
