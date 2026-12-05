# AISSPRO 缺陷台账 · A5 QA

> 维护人：**A5 QA** ｜ 切片 V5 ｜ 最后更新：2026-12-05（第三轮复核）
> 缺陷状态与看板「一、本迭代任务看板」「三、评审问题跟踪」同步。
> **所有缺陷均已用可执行用例复现**，未复现的不登记。

### 本轮变更（2026-12-05 第三轮复核）

| 缺陷 | 本轮变更 | 当前状态 | 依据 |
|---|---|---|---|
| **D-001** | （第二轮已关闭） | **已关闭** | A3 提交 `d4ddb05`；AI 服务实测 `model_version=xgb-loc-v1`；`test_score_model_version_matches_frozen_contract` 由 xfail(strict) 转 **passed** |
| **D-002** | **事实更正**（原描述有误，见下）+ 修复落点更正为 BD-09 层的一对底层函数 | **已关闭** | A4 主动提出更正并给出复算数据；QA 独立复现旧实现：`old_wgs84_to_bd09(纽约) = -73.999492, 40.718856`，与 A4 报告的 −73.999492 偏差 5.86e-08 → **A4 正确，原缺陷描述有误**，本台账据此更正 |
| **D-003** | 待决策 → **已裁决并部分落地** | **部分关闭**（角色型 3002 已落地待验证；资源级归属本期不交付） | 产品负责人 2026-12-05 裁决采用**方案 B**（JWT `roles` 声明 + `@PreAuthorize`，不新增角色表、不改冻结表结构，越权统一抛 `ErrorCode.FORBIDDEN(3002)`）；A2 已实现 `AuthProperties` 角色解析、`JwtService` `roles` 声明、`LocationService.delete` 的 `@PreAuthorize("hasRole('ADMIN')")`、`RestAccessDeniedHandler` → 3002；QA 已补角色型 3002 断言 |
| **D-004** | 待修 → **前端已修** | **待验证**（前端侧已实测通过，后端 8080 未运行导致登录链路无法端到端验证） | `LoginView.vue` 请求体已由 `email` 改为 `username`；**E2E 实测**：`test_login_request_payload_uses_username_field` 由失败转为**通过**（上一轮 2 passed / 3 failed → 本轮 3 passed / 2 failed），剩余 2 例失败均因后端未运行拿不到 token |
| **D-005** | 待修 → 前端已改 → **已关闭** | **已关闭** | 前端 `DIMENSION_CODES` 实测已为 `traffic → population → rent → competition → visibility`；新增自动回归断言 `contract/test_frontend_contract_alignment.py`（顺序断言，2 用例实测通过），静态比对已升级为**可执行门禁** |
| **D-006** | **新增登记**（@Frontend 自查发现并已修） | **待验证** | 兼容容器 `.el-dialog__wrapper` 命中 EP 遗留 `position:fixed` 样式创建层叠上下文，把 `.el-overlay` 困在容器内，候选表格单元格（`z-index:1`）反盖模态框 → 「保存」按钮点不到；修复提交 `0403b29`（`position: static` 复位） |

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
| D-002 | BD-09 坐标转换对境外坐标施加偏移，与模块文档不一致 | 轻微 | 否 | @DataEngineer | **已关闭**（2026-12-05） |
| D-003 | 越权（3002）无归属模型，资源级归属不可实现 | 严重 | **是**（角色型已落地，资源级缺口保留） | Chief 裁决 → @Backend | **部分关闭**（2026-12-05） |
| D-004 | 登录请求字段名不一致（前端 `email` vs 后端 `username`） | **致命** | **是** | @Frontend + @Backend | **待验证**（前端已修） |
| D-005 | 前端维度渲染顺序与冻结契约顺序不一致 | 轻微 | 否 | @Frontend | **已关闭**（2026-12-05） |
| D-006 | 保存方案弹层被候选表格遮挡，「保存」按钮不可点击 | 一般 | 否 | @Frontend | **待验证**（前端已修） |

> **未关闭缺陷 3 个**：D-003（严重 · 阻断验收 · 资源级缺口）、D-004（致命 · 阻断验收）、
> D-006（一般 · 阻断「保存方案」操作）。
> **未关闭的阻断验收缺陷 2 个**：D-003（资源级归属部分）、D-004。
> 累计关闭 3 个（D-001、D-002、D-005），均由责任方提交修复后**实测回归通过**才置为已关闭；
> D-003 为**部分关闭** —— 角色型 3002 已落地并补了断言，资源级归属按裁决本期不交付。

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

## D-002 · BD-09 坐标转换对境外坐标施加偏移

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否 |
| 责任人 | **@DataEngineer**（A4） |
| 状态 | **已关闭**（2026-12-05） |

> ⚠️ **事实更正（2026-12-05 第三轮复核）**：本缺陷**最初登记的描述有误**。
> 原描述称「`wgs84_to_bd09` 对境外坐标原样返回、仅 `bd09_to_wgs84` 会偏移」，
> 实际是**两个方向都发生了偏移**。更正依据：A4 的复算数据 + QA 的独立复现
> （见下方「事实更正核对」）。本节已按更正后的事实重写。

### 现象（更正后）

`06_数据工程/src/coords.py` 模块文档声明「**中国境外坐标不做偏移，直接原样返回**」。
`wgs84_to_gcj02` / `gcj02_to_wgs84` 实现了该保护，
但 **BD-09 层的一对底层函数 `gcj02_to_bd09` / `bd09_to_gcj02` 未做境外判断**，
因此**经由 BD-09 的两个方向（`wgs84_to_bd09` 与 `bd09_to_wgs84`）对境外坐标都会施加偏移**。

### 实测（偏差）

**方向一：`bd09_to_wgs84`（修复前）**

| 坐标 | 输入 | 输出 | 偏移 |
|---|---|---|---|
| 纽约 | (−74.0060, 40.7128) | (−74.012467, 40.706819) | 0.0088° ≈ **980 米** |
| 伦敦 | (−0.1276, 51.5072) | (−0.133986, 51.501182) | 0.0088° ≈ 975 米 |
| 东京 | (139.6917, 35.6895) | (139.685288, 35.683093) | 0.0091° ≈ 1000 米 |

**方向二：`wgs84_to_bd09`（修复前）** —— 原先**同样会偏移**，并非原样返回：

| 坐标 | 输入 | 输出 | 偏移 |
|---|---|---|---|
| 纽约 | (−74.0060, 40.7128) | (−73.999492, 40.718856) | ≈0.0065° 经度 / 0.0061° 纬度 ≈ **0.9 公里** |

### 事实更正核对（2026-12-05）

| 项 | 内容 |
|---|---|
| 更正来源 | A4（@DataEngineer）在修复后主动提出：原缺陷描述只覆盖了一个方向 |
| QA 独立复现 | QA 用修复前的实现复算 `old_wgs84_to_bd09(纽约)` → `(−73.999492, 40.718856)`，与 A4 报告值偏差 **5.86e-08** |
| 判定 | **A4 的更正是对的，QA 原缺陷描述有误**；本台账按更正后的事实重写 |
| 影响评估 | 不影响 D-002 的严重程度与关闭结论 —— 缺陷范围由「一个方向」扩大到「两个方向」，修复后四个方向全部原样返回 |

### 复现（实测）

```python
from src.coords import bd09_to_wgs84, wgs84_to_bd09
bd09_to_wgs84(-74.0060, 40.7128)   # → (-74.012467, 40.706819)  期望原样返回
wgs84_to_bd09(-74.0060, 40.7128)   # → (-73.999492, 40.718856)  期望原样返回（原描述误判为已保护）
```

对应用例：
* `contract/test_coords_transform.py::test_out_of_china_bd09_to_wgs84_is_not_offset`
  （修复前标记 `xfail(strict=True)`；**2026-12-05 修复后已移除标记，现为 passed**）
* `contract/test_coords_transform.py::test_out_of_china_wgs84_to_bd09_is_not_offset`
  （同批摘除标记，现为 passed）

### 影响

**本项目实际影响低** —— 业务 POI 全部位于中国境内，境外分支不会触发。
但作为对外的坐标工具模块，行为与自身文档不符且四个方向不满足「境外原样返回」的一致约定，属实现瑕疵。

### 建议

在 BD-09 层的一对底层函数（`gcj02_to_bd09` / `bd09_to_gcj02`）补 `out_of_china` 判断，
与 `wgs84_to_gcj02` 保持一致；补齐四方向对称用例。

### 修复与验证（2026-12-05，A4 已修 → 已关闭）

| 项 | 实测结果 |
|---|---|
| 修复提交 | A4 `1d5d5ac fix(data): 修正 BD-09 坐标转换对境外坐标施加偏移的问题 (D-002)` |
| 实现落点 | **BD-09 层的一对底层函数 `gcj02_to_bd09` / `bd09_to_gcj02`** 补齐境外保护（不是在 `bd09_to_wgs84` 入口单点打补丁），四个方向对称生效 |
| 用例 | `contract/test_coords_transform.py` 两个境外用例去掉 `xfail(strict=True)` 后均 **passed** |
| QA 实测 | 纽约 / 伦敦 / 东京在 `wgs84_to_gcj02`、`gcj02_to_wgs84`、`wgs84_to_bd09`、`bd09_to_wgs84` 四个方向**均原样返回**；境内往返精度未劣化（2.5e-07 ~ 1.0e-06） |
| 契约层结果 | `python3 -m pytest contract/ -q` → **80 passed / 0 xfailed** |

---

## D-003 · 越权（3002）无归属模型（已裁决方案 B · 部分关闭）

| 项 | 内容 |
|---|---|
| 严重程度 | 严重 ｜ 阻断验收：**是**（需 Chief 决策） |
| 责任人 | **Chief 裁决** → 执行方 @Backend |
| 状态 | **部分关闭**（2026-12-05）—— 角色型 3002 已落地待验证；资源级归属按裁决本期不交付 |

### 现象

看板错误码分段定义了 `3002 无权访问该资源`（已认证但无权），本迭代任务亦要求覆盖「越权（3xxx）」。
缺陷登记时（2026-12-05 上午）当前实现下 **3002 无任何可触发路径**：

1. 冻结的 `locations` 表 9 个字段中**没有归属人字段**（`id / name / longitude / latitude /
   brand_type / budget_per_sqm / is_deleted / created_at / updated_at`），
   方案无归属概念，**无法判断「他人资源」**；
2. `SecurityConfig` 仅配置 `anyRequest().authenticated()`，**无任何基于角色或归属的授权规则**；
   全仓库无 `@PreAuthorize` / `hasRole` / `hasAuthority`；
3. `AuthService` 给所有登录用户固定角色 `USER`，无差异化角色。

因此当时可达的权限错误只有 **3001（未认证）** 与 **3003（限流）**。

### 复现

```bash
grep -rn "PreAuthorize\|hasRole\|hasAuthority" 04_后端项目/src/main/java/   # 登记时无输出
grep -rn "owner\|created_by\|user_id" 04_后端项目/src/main/java/com/xiangmeng/locationsystem/location/  # 无输出
```

对应用例：`security/test_access_control.py::test_cross_user_resource_access_returns_3002`
（仍标记 `xfail(strict=True)`，理由已按裁决改写）

### 裁决与落地（2026-12-05）

**产品负责人裁决：方案 B** —— JWT 角色声明（`ADMIN` / `USER`）+ `@PreAuthorize` 守卫。

| 裁决要点 | 落地内容 |
|---|---|
| 不新增角色表、不改冻结表结构 | `locations` 仍 9 字段；角色随 JWT 声明下发 |
| 越权统一抛 `ErrorCode.FORBIDDEN(3002)` | 不新增错误码；`RestAccessDeniedHandler` → 3002 |
| AI 服务为服务间调用，不引入用户角色 | AI 侧鉴权口径不变 |
| **资源级归属本期不交付** | 登记为**契约面缺口**；落地须给 `locations` 加归属人字段，并走正式契约变更申请、与甲方规格对齐 |

**A2 已实现（代码复核）**

| 位置 | 实现 |
|---|---|
| `config/AuthProperties.java` | `AUTH_USERS` 账号串支持 `username:bcryptHash[:ROLE]`；未知角色一律降级为 `USER`（防越权） |
| `security/JwtService.java` | JWT `roles` 声明（`CLAIM_ROLES`） |
| `security/AuthService.java` | 登录结果下发 `roles` |
| `security/JwtAuthenticationFilter.java` | 解析 `roles` → `SimpleGrantedAuthority` |
| `location/service/LocationService.java:187` | `@PreAuthorize("hasRole('ADMIN')")` —— `DELETE /api/v1/locations/{id}` 仅 ADMIN |
| `security/RestAccessDeniedHandler.java` | 越权统一响应 `ErrorCode.FORBIDDEN`（3002） |

**QA 已补断言**

| 用例 | 断言 |
|---|---|
| `security/test_access_control.py::test_login_response_declares_roles_claim` | 登录响应下发 `roles`，取值仅 `ADMIN` / `USER` |
| `security/test_access_control.py::test_user_role_calling_admin_only_operation_returns_3002` | **USER 调用 ADMIN-only 操作（`DELETE /api/v1/locations/{id}`）→ HTTP 403 / 业务码 3002**（落地细则⑤） |
| `security/test_access_control.py::test_admin_role_calling_admin_only_operation_is_allowed` | ADMIN 调用同一操作 → 200（正向对照，证明 3002 来自角色判定而非一刀切拒绝） |
| `security/test_access_control.py::test_cross_user_resource_access_returns_3002` | 资源级 3002 —— 保留 `xfail(strict=True)`，理由已改写为引用本次裁决 |

> **待验证项**：后端 8080 未运行，上述用例当前为 skip（标注「待环境就绪后执行」）。
> 后端联调后复跑即可将 D-003 的角色型部分置为已关闭；**资源级部分按裁决保留为契约面缺口**，
> 不作为本迭代的关闭条件。

---

## D-004 · 登录请求字段名不一致（致命）

| 项 | 内容 |
|---|---|
| 严重程度 | **致命** ｜ 阻断验收：**是** |
| 责任人 | **@Frontend**（A1）主责，**@Backend**（A2）会签 |
| 状态 | **待验证**（前端已修并实测通过；后端未运行，登录链路无法端到端验证） |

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

### 修复与复测（2026-12-05 第三轮复核 · 前端已修，待验证）

前端已把请求体字段由 `email` 改为 `username`，并在表单文案中说明
「后端登录契约字段为 username，此处填写的邮箱即作为 username 下发」。

**E2E 复测实测结果**（前端 dev server 5173 在线，后端 8080 未启动）

| 指标 | 上一轮（修复前） | 本轮（修复后） |
|---|---|---|
| 通过 / 失败 | 2 passed / 3 failed | **3 passed / 2 failed** |
| `test_login_request_payload_uses_username_field` | **失败**：`expected { Object (email, password) } to have property 'username'` | **通过** ← D-004 核心证据已消除 |
| `test_login_valid_credentials_enter_evaluate_page` | 失败 | 失败（后端未运行 → 登录无 token → 不跳转） |
| `test_login_token_is_stored_in_localstorage` | 失败 | 失败（同上） |
| `test_login_invalid_credentials_shows_error` | 通过 | 通过 |
| `test_login_unauthenticated_redirects_to_login_with_redirect` | 通过 | 通过 |

> **结论**：D-004 的**前端侧已实测修复**（请求体字段名与后端契约对齐，断言由失败转通过）。
> 剩余 2 例失败的根因是**后端 8080 未运行**，属环境未就绪、非前端缺陷；
> 后端联调后复跑 5/5 通过即可关闭本缺陷。
> **仍需 @Backend 会签**：`POST /api/v1/auth/login` 必须可签发真实 JWT（当前返回体需含 `roles` 声明，见 D-003）。

---

## D-005 · 前端维度渲染顺序与冻结契约顺序不一致

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否 |
| 责任人 | **@Frontend**（A1） |
| 状态 | **待验证**（前端已改） |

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

### 修复与复核（2026-12-05 第三轮复核 · 前端已改 → **已关闭**）

前端 `03_前端项目/src/types/location.ts` 的 `DIMENSION_CODES` 已实测为：

```ts
export const DIMENSION_CODES = ['traffic', 'population', 'rent', 'competition', 'visibility'] as const
```

与冻结契约顺序**逐项一致**（原为 `traffic → competition → rent → population → visibility`）。

**已关闭依据（2026-12-05，QA）**：静态代码比对已升级为**可执行门禁** —— 新增
`contract/test_frontend_contract_alignment.py`，直接扫描前端源码中的 `DIMENSION_CODES` 声明并断言其**顺序**
与冻结契约逐项一致（不只比集合，顺序错乱正是本缺陷的表现形式）：

| 用例 | 断言 |
|---|---|
| `test_frontend_declares_dimension_codes_constant` | 前端存在 `DIMENSION_CODES` 常量声明（渲染顺序的单一来源）；未声明时按「前置条件不满足」skip，不判缺陷 |
| `test_frontend_dimension_codes_order_matches_frozen_contract` | 扫描前端源码内**全部** `DIMENSION_CODES` 声明，逐一断言顺序 == `traffic → population → rent → competition → visibility` |

实测：`2 passed`。该用例已登记为验收路径 **AC-22**，后续前端若再调乱顺序，CI 第 1 层（contract）立即报错。

> 残留（非缺陷）：渲染层的**视觉**顺序校验仍需在前端联调后由 E2E 截图复核；当前断言锁住的是**数据源顺序**，
> 而前端雷达图/贡献度图均按 `code` 映射取值，数据本身不会错位。

---

## D-006 · 保存方案弹层被候选表格遮挡，「保存」按钮不可点击

| 项 | 内容 |
|---|---|
| 严重程度 | 一般 ｜ 阻断验收：否（但阻断「保存方案」这一切片链路环节的操作） |
| 责任人 | **@Frontend**（A1） |
| 状态 | **待验证**（前端已修） |

### 现象

@Frontend 自查发现：兼容容器 `.el-dialog__wrapper` 命中 Element Plus 遗留的
`position: fixed` 样式，**创建了层叠上下文**，把 `.el-overlay`（`z-index: 2006`）
困在容器内部；候选表格单元格（`z-index: 1`）因此反盖在模态框之上，
「保存」按钮点不到 —— QA 的 `cy.get('.el-dialog__footer button').contains('保存').click()`
同样会被遮挡拦截。

### 修复与复核（2026-12-05）

| 项 | 内容 |
|---|---|
| 修复提交 | `0403b29 fix(frontend): 修复保存方案弹层被候选表格遮挡（D-006）` |
| 修复方式 | 兼容容器 `.el-dialog__wrapper` 的 `position` 复位为 `static`，不再创建层叠上下文 |
| 前端自查 | 提交附实测记录第 18 项：保存按钮中心点的顶层元素为按钮本身；保存后 `.el-dialog__wrapper` 存在且 `display:none` |
| 前端单测 | `pnpm test` → 7 个文件 / 69 个用例全部通过（D-004 / D-005 / D-006 回归已含） |

> **待验证项**：QA 侧需在后端联调后跑一次「打开保存弹层 → 点击保存」的 E2E，
> 确认保存链路可完成（当前因后端未运行无法端到端验证）。QA 将在 E2E 中补该断言。

---

## 配置提示（非缺陷，供联调参考）

| 项 | 说明 |
|---|---|
| PostGIS 端口 | 本机 PostGIS 容器映射在 **55432**，而后端 `application.yml` 默认 `POSTGRES_PORT:5432`。启动后端须显式指定 `POSTGRES_PORT=55432`，否则连不上库 |
| 压测隔离库 | 压测会写库，后端须以 `POSTGRES_DB=aisspro_qa_test` 启动，避免污染开发库 `aisspro` |
| 限流与压测 | 后端默认限流 120 次/分钟/用户，压测 500 次请求会触发 3003；压测前须调高阈值 |
| ADMIN 测试账号 | 角色型 3002 断言与 `DELETE /api/v1/locations/{id}` 用例需要 **ADMIN 角色**账号：后端 `AUTH_USERS` 中须配置 `qa_admin:<bcrypt>:ADMIN`；未配置时相关用例标记 skip 并写明「待环境就绪后执行」 |
| 登录响应须含 roles | D-003 方案 B 落地后，登录响应 `data.roles` 必须下发 `ADMIN` / `USER`；QA 有专门断言 |
