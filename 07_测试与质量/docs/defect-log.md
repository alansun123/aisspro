# AISSPRO 缺陷台账 · A5 QA

> 维护人：**A5 QA** ｜ 切片 V5 ｜ 最后更新：2026-12-05（第二轮复核）
> 缺陷状态与看板「一、本迭代任务看板」「三、评审问题跟踪」同步。
> **所有缺陷均已用可执行用例复现**，未复现的不登记。

### 本轮变更（2026-12-05 第二轮复核）

| 缺陷 | 变更 | 依据 |
|---|---|---|
| **D-001** | 待修 → **已关闭** | A3 提交 `d4ddb05`；AI 服务实测返回 `model_version=xgb-loc-v1`，与冻结契约一致；`test_score_model_version_matches_frozen_contract` 由 xfail(strict) 转 **passed** |
| **D-002** | 待修 → **已关闭** | A4 提交 `1d5d5ac`；`bd09_to_wgs84` 境外坐标原样返回；`test_out_of_china_bd09_to_wgs84_is_not_offset` 由 xfail(strict) 转 **passed** |
| **D-004** | 补充**文本化证据** | 6 张 Cypress 失败截图逐张核验（无 JWT / 无公司名 / 无合同信息），按《README.md》第八节口径改为文本留证，二进制不入库 |
| 汇总 | 未关闭缺陷 **5 → 3** | D-004（致命·阻断）、D-003（严重·阻断·待决策）、D-005（轻微） |

## 状态图例

| 维度 | 取值 |
|---|---|
| 严重程度 | 致命 / 严重 / 一般 / 轻微 |
| 阻断验收 | 是（未关闭不得进入验收）/ 否 |
| 状态 | 待修 / 修复中 / 待验证 / **已关闭**（修复已实测验证并回归通过） |

---

## 缺陷汇总

| 编号 | 标题 | 严重程度 | 阻断验收 | 责任人 | 状态 |
|---|---|---|---|---|---|
| D-001 | AI 模型版本号与冻结契约不一致 | 一般 | ~~是~~ → 已解除 | @AIEngineer | **已关闭**（2026-12-05） |
| D-002 | `bd09_to_wgs84` 未复用境外保护，与模块文档不一致 | 轻微 | 否 | @DataEngineer | **已关闭**（2026-12-05） |
| D-003 | 无归属模型，资源级越权（3002）不可实现 | 严重 | **是** | Chief 裁决 → @Backend | 待决策 |
| D-004 | 登录请求字段名不一致（前端 `email` vs 后端 `username`） | **致命** | **是** | @Frontend + @Backend | 待修 |
| D-005 | 前端维度渲染顺序与冻结契约顺序不一致 | 轻微 | 否 | @Frontend | 待修 |

> **未关闭缺陷 3 个**：D-004（致命 · 阻断验收）、D-003（严重 · 阻断验收 · 待决策）、D-005（轻微）。
> **未关闭的阻断验收缺陷 2 个**：D-003、D-004。
> 本轮关闭 2 个（D-001、D-002），均由责任方提交修复后**实测回归通过**才置为已关闭。

---

## D-001 · AI 模型版本号与冻结契约不一致

| 项 | 内容 |
|---|---|
| 严重程度 | 一般 ｜ 阻断验收：~~是~~ → **已解除**（2026-12-05 修复并回归通过） |
| 责任人 | **@AIEngineer**（A3），同步知会 @Backend（A2） |
| 状态 | **已关闭**（2026-12-05） |

### 现象

看板「契约冻结」接口 2 规定响应含 `"model_version": "xgb-loc-v1"`；
A2 的 `aisspro.ai.expected-model-version` 默认值同样为 `xgb-loc-v1`。

但 A3 实际返回的是 `xgboost-loc-v1`。

### 根因

`05_AI模型项目/models/train.py:504` 用算法名拼装版本号：

```python
model_version = f"{winner_key}-loc-v1"   # winner_key = "xgboost" → "xgboost-loc-v1"
```

该值写入 `models/artifacts/metadata.json` 与 `metrics.json`；
`scoring.py` 运行时以**产物中的版本号**为准（`bundle.model_version`），
因此 `config.py:52` 的默认值 `xgb-loc-v1` 实际从未生效。

### 复现（实测）

```bash
curl -s http://localhost:8000/api/v1/ai/score -H 'Content-Type: application/json' \
  -d '{"candidates":[{"location_id":1,"longitude":121.4737,"latitude":31.2304,
       "poi_count":42,"rent_per_sqm":760,"population_density":18300}],
       "brand_type":"餐饮"}'
# → {"model_version":"xgboost-loc-v1", ...}
```

对应用例：`contract/test_ai_service_contract.py::test_score_model_version_matches_frozen_contract`
（当前标记 `xfail(strict=True)`，修复后自动转 XPASS 并提示移除标记）

### 影响

- 契约字段值不符，A2 会持续打出 `expectedModelVersion` 不匹配的告警噪声；
- `location_scores.model_version` 落库值与看板口径不一致，**回溯与灰度对账会错位**；
- 属「契约一致性缺陷」，按本目录 `docs/test-plan.md` 第 7.2 节退出标准，**阻断验收**。

### 建议

统一版本号来源，二选一：

- **方案 A（推荐）**：`train.py` 改为从 `aisspro_ai.config.MODEL_VERSION` 取值，
  版本号只保留一个来源；
- **方案 B**：A3 保持 `xgboost-loc-v1`，A2 把 `expected-model-version` 改为该值，
  **并**由 Chief 在看板登记一次契约变更（变更原因 + 影响面）。

> 无论选哪个，**看板「契约冻结」的 `model_version` 值都要同步更新**，不能两边不一致。

### 修复与验证（2026-12-05，A3 已修 → 已关闭）

| 项 | 实测结果 |
|---|---|
| 修复提交 | A3 `d4ddb05 fix(ai): 统一模型版本号来源，修复缺陷 D-001（契约一致性）` |
| 实现 | `train.py` 改为 `model_version = MODEL_VERSION`（唯一来源），并校验与胜出算法自洽（`MODEL_VERSION_ALGORITHM`） |
| 产物 | `models/artifacts/metadata.json` → `"model_version": "xgb-loc-v1"`、`"algorithm": "xgboost"` |
| 在线实测 | `POST http://localhost:8000/api/v1/ai/score` → `{"model_version":"xgb-loc-v1", ...}`，与冻结契约值一致 |
| 用例 | `contract/test_ai_service_contract.py::test_score_model_version_matches_frozen_contract` 去掉 `xfail(strict=True)` 后 **passed**（严格 xfail 在缺陷修复后会以 XPASS(strict) 报失败，必须移除标记） |

> 看板「契约冻结」的 `model_version` 仍为 `xgb-loc-v1`，**契约语义未被单方面变更**。

---

## D-002 · `bd09_to_wgs84` 未复用境外保护

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否 |
| 责任人 | **@DataEngineer**（A4） |
| 状态 | **已关闭**（2026-12-05） |

### 现象

`06_数据工程/src/coords.py` 模块文档声明「**中国境外坐标不做偏移，直接原样返回**」。
`wgs84_to_gcj02` / `gcj02_to_wgs84` 确实实现了该保护，
但 `bd09_to_gcj02` **未做境外判断**，导致 `bd09_to_wgs84` 对境外坐标仍施加 BD-09 偏移。

### 实测（偏差）

| 坐标 | 输入 | 输出 | 偏移 |
|---|---|---|---|
| 纽约 | (−74.0060, 40.7128) | (−74.012467, 40.706819) | 0.0088° ≈ **980 米** |
| 伦敦 | (−0.1276, 51.5072) | (−0.133986, 51.501182) | 0.0088° ≈ 975 米 |
| 东京 | (139.6917, 35.6895) | (139.685288, 35.683093) | 0.0091° ≈ 1000 米 |

同时 `wgs84_to_bd09` 与 `bd09_to_wgs84` 的行为**不对称**：
前者对境外坐标原样返回，后者会偏移。

### 复现（实测）

```python
from src.coords import bd09_to_wgs84
bd09_to_wgs84(-74.0060, 40.7128)
# → (-74.012467, 40.706819)   期望 (-74.0060, 40.7128)
```

对应用例：`contract/test_coords_transform.py::test_out_of_china_bd09_to_wgs84_is_not_offset`
（修复前标记 `xfail(strict=True)`；**2026-12-05 修复后已移除标记，现为 passed**）

### 影响

**本项目实际影响低** —— 业务 POI 全部位于中国境内，境外分支不会触发。
但作为对外的坐标工具模块，行为与自身文档不符且往返不对称，属实现瑕疵。

### 建议

在 `bd09_to_gcj02`（或 `bd09_to_wgs84` 入口）补 `out_of_china` 判断，
与 `wgs84_to_gcj02` 保持一致；补齐对称往返用例。

### 修复与验证（2026-12-05，A4 已修 → 已关闭）

| 项 | 实测结果 |
|---|---|
| 修复提交 | A4 `1d5d5ac fix(data): 修正 BD-09 坐标转换对境外坐标施加偏移的问题 (D-002)` |
| 实现 | `bd09_to_wgs84` 复用境外保护，境外坐标原样返回（与 `wgs84_to_bd09` 互为镜像） |
| 用例 | `contract/test_coords_transform.py::test_out_of_china_bd09_to_wgs84_is_not_offset` 去掉 `xfail(strict=True)` 后 **passed** |

---

## D-003 · 无归属模型，资源级越权（3002）不可实现

| 项 | 内容 |
|---|---|
| 严重程度 | 严重 ｜ 阻断验收：**是**（需 Chief 决策） |
| 责任人 | **Chief 裁决** → 执行方 @Backend |
| 状态 | 待决策 |

### 现象

看板错误码分段定义了 `3002 无权访问该资源`（已认证但无权），本迭代任务亦要求覆盖「越权（3xxx）」。
但当前实现下 **3002 无任何可触发路径**：

1. 冻结的 `locations` 表 9 个字段中**没有归属人字段**（`id / name / longitude / latitude /
   brand_type / budget_per_sqm / is_deleted / created_at / updated_at`），
   方案无归属概念，**无法判断「他人资源」**；
2. `SecurityConfig` 仅配置 `anyRequest().authenticated()`，**无任何基于角色或归属的授权规则**；
   全仓库无 `@PreAuthorize` / `hasRole` / `hasAuthority`；
3. `AuthService` 给所有登录用户固定角色 `USER`，无差异化角色。

因此当前可达的权限错误只有 **3001（未认证）** 与 **3003（限流）**。

### 复现

```bash
grep -rn "PreAuthorize\|hasRole\|hasAuthority" 04_后端项目/src/main/java/   # 无输出
grep -rn "owner\|created_by\|user_id" 04_后端项目/src/main/java/com/xiangmeng/locationsystem/location/  # 无输出
```

对应用例：`security/test_access_control.py::test_cross_user_resource_access_returns_3002`
（当前标记 `xfail(strict=True)`，缺口关闭后自动转 XPASS）

### 需要 Chief 决策（三选一）

| 方案 | 做法 | 代价 / 影响 |
|---|---|---|
| **A** | `locations` 增加归属人字段（如 `owner_username`），方案查询按归属过滤 | **变更冻结契约**（表结构），需看板登记变更原因与影响面；A4 的 schema JSON 与 A2 的 Flyway 同步变更 |
| **B** | 引入角色化接口（ADMIN / USER）并用 `@PreAuthorize` 守卫 | 不动表结构；需产品负责人明确角色清单与可访问的接口范围 |
| **C** | 明确本迭代**不交付**资源级越权控制，把 3002 标记为「契约预留，本迭代不启用」并记录风险 | 零成本；但需在验收材料中明示该风险由甲方知悉 |

> **QA 立场**：3002 已在冻结契约的错误码分段中对外承诺，
> 三个方案中至少要选一个并明确记录；否则「3xxx 权限错误」这一契约面实际只有 3001 生效。
> 方案 A 涉及**冻结契约变更**，需 Chief 按看板「四·二」流程处理。

---

## D-004 · 登录请求字段名不一致（致命）

| 项 | 内容 |
|---|---|
| 严重程度 | **致命** ｜ 阻断验收：**是** |
| 责任人 | **@Frontend**（A1）主责，**@Backend**（A2）会签 |
| 状态 | 待修 |

### 现象

前端登录表单把账号称作「邮箱」，请求体下发 `email`：

```ts
// 03_前端项目/src/views/login/LoginView.vue
await login({ email: passwordForm.email, password: passwordForm.password }, ...)
```

后端 `LoginRequest` 要求字段名为 `username` 且 `@NotBlank`：

```java
// 04_后端项目/.../security/LoginRequest.java
public record LoginRequest(
        @NotBlank(message = "username 不能为空") String username,
        @NotBlank(message = "password 不能为空") String password) {}
```

Jackson 绑定后 `username = null` → `@NotBlank` 校验失败 →
`GlobalExceptionHandler` 返回 **HTTP 400 / 业务码 4001**。

**结论：前端当前无法通过真实后端完成登录，切片入口链路是断的。**

### 复现（实测，Cypress E2E 运行证据）

```
AssertionError: 登录请求体缺少 username 字段（后端 LoginRequest 要求 username）:
  expected { Object (email, password) } to have property 'username'
```

对应用例：`e2e/cypress/e2e/01-login.cy.ts::test_login_request_payload_uses_username_field`
（真实浏览器抓包证据，非静态推断）

### 为什么此前没被发现

前端默认开启**本地演示模式**（`VITE_DEMO_AUTH !== 'false'`），
登录页提供「进入本地演示模式」按钮绕过鉴权，
且页面文案仍写着「登录接口待 @Backend 联调」——
**演示模式掩盖了真实登录的失败**。演示模式下后续业务请求会带
`demo-local-session` 假令牌，被后端拒绝，因此演示链路也无法真正跑通评估。

### 影响

- 切片链路第一环（登录）不可用 → **整个垂直切片无法端到端演示**；
- 这是典型的「契约字段名漂移」，正是 QA 存在的意义所在。

### 建议（二选一，需 Chief 拍板后 A1/A2 对齐）

| 方案 | 做法 | 备注 |
|---|---|---|
| **A（推荐）** | 前端把请求体字段改为 `username`；表单标签「邮箱」改为「账号」（或保留邮箱但作为 `username` 传入） | 后端契约与看板无需变更，改动面最小 |
| **B** | 后端 `LoginRequest` 同时接受 `username` 与 `email`（`@JsonAlias("email")`） | 后端需放宽，但契约语义变模糊；且看板错误码/审计记录仍以 `username` 为准 |

> 无论选哪个，**必须同步关闭或收窄前端演示模式**：
> `VITE_DEMO_AUTH=false` 应成为联调环境默认，避免再次掩盖真实链路问题。

### 证据留存（文本化留证，2026-12-05 口径）

> 依据《README.md》第八节「测试产物与证据留存策略」：**失败以「可复现用例 + 文本证据条目」留证，
> 二进制截图不入库**。

**运行快照**

| 项 | 值 |
|---|---|
| 前端 dev server | `http://localhost:5173`（Vite / Electron 118 / 1440×900） |
| 后端 | `http://localhost:8080` 运行期未启动 → `POST /api/v1/auth/login` 返回 500 |
| 被测规格 | `e2e/cypress/e2e/01-login.cy.ts`（`E2E 登录与路由守卫`，5 个用例） |
| 失败面 | 3 个用例失败 × Cypress 重试 2 次 = **6 张失败截图** |

**逐用例断言失败信息**

| 用例 | 断言失败信息 | 判定 |
|---|---|---|
| `test_login_valid_credentials_enter_evaluate_page` | `expected /login to not include /login`（伴随 `(xhr) POST 500 /api/v1/auth/login`） | 登录未成功，未跳转评估页 |
| `test_login_request_payload_uses_username_field` | `登录请求体缺少 username 字段（后端 LoginRequest 要求 username）`；`expected { Object (email, password) } to have property 'username'` | **契约字段名漂移（核心证据）** |
| `test_login_token_is_stored_in_localstorage` | `登录后未保存令牌` | 令牌未签发、未写入 `aisspro.token` |
| `test_login_invalid_credentials_shows_error` | — | 通过（错误提示可见，仍停留 `/login`） |
| `test_login_unauthenticated_redirects_to_login_with_redirect` | — | 通过（未登录访问受保护页重定向并带 `redirect`） |

**页面状态（截图的文字化描述）**：账号框 `placeholder="请输入邮箱"`（值 `qa_tester`）、密码框掩码显示；
提示条「**后端鉴权接口尚未就绪 —— 可使用本地演示模式进入系统（不调用后端鉴权接口、不产生任何真实业务数据）**」；
页脚 `TODO(frontend→backend): 登录接口 POST /api/v1/auth/login 待 @Backend 联调`。

**截图留存与内容核验**

1. 6 张 PNG（≈3.2 MB）已随提交 `c079b57` 移出索引，现仅存于历史提交 `57004d9`；
   `e2e/.gitignore` 第 8 行 `cypress/screenshots/` 持续将其挡在索引外（`git check-ignore -v` 可复核）。
2. **逐张内容核验**：仅含本地登录页、测试账号 `qa_tester`、密码掩码、断言高亮与 `POST 500` 报错；
   **不含 JWT / token 明文 / 公司名称 / 合同金额 / 个人信息** → 不构成公开范围问题，
   **不做历史重写**（需二次 force-push，收益不抵风险）。
3. 6 张 PNG 保留在本机 `e2e/cypress/screenshots/01-login.cy.ts/` 下供排查，**不随仓库分发**。
4. 复现命令：`cd e2e && npm install && npx cypress run --spec "cypress/e2e/01-login.cy.ts"`
   （需先起前端 5173 与后端 8080）。

---

## D-005 · 前端维度渲染顺序与冻结契约顺序不一致

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否 |
| 责任人 | **@Frontend**（A1） |
| 状态 | 待修 |

### 现象

| 来源 | 维度顺序 |
|---|---|
| 看板「评分维度（5 项）」 | traffic → population → rent → competition → visibility |
| A3 `features.DIMENSIONS` / `/api/v1/ai/dimensions` 实测返回 | traffic → population → rent → competition → visibility |
| 前端 `types/location.ts` `DIMENSION_CODES` | traffic → **competition** → rent → **population** → visibility |

### 影响评估

**不影响数据正确性**：`ScoreRadarChart.vue` 与 `ContributionBarChart.vue` 均以
`candidate.dimensions.find(item => item.code === code)` **按 code 映射**，
坐标轴标签与数值一一对应正确，不会出现「标签对不上值」。

仅影响**视觉顺序**：雷达图与贡献度柱状图的轴/柱顺序与后端返回顺序、
与 AI 维度注册表不一致；跨端对照或截图验收时容易被误认为数据错乱。

### 建议

前端改为以 `DIMENSION_CODES` 顺序**对齐冻结契约**，
或直接消费 A3 的 `/api/v1/ai/dimensions`（该接口本就是为「避免前端硬编码维度编码」而提供）。

---

## 配置提示（非缺陷，供联调参考）

| 项 | 说明 |
|---|---|
| PostGIS 端口 | 本机 PostGIS 容器映射在 **55432**，而后端 `application.yml` 默认 `POSTGRES_PORT:5432`。启动后端须显式指定 `POSTGRES_PORT=55432`，否则连不上库 |
| 压测隔离库 | 压测会写库，后端须以 `POSTGRES_DB=aisspro_qa_test` 启动，避免污染开发库 `aisspro` |
| 限流与压测 | 后端默认限流 120 次/分钟/用户，压测 500 次请求会触发 3003；压测前须调高阈值 |
