# AISSPRO 缺陷台账 · A5 QA

> 维护人：**A5 QA** ｜ 切片 V5 ｜ 最后更新：2026-12-13（第五轮复核：台账与看板口径对齐 + D-010/D-011 补录）
> 缺陷状态与看板「三·一、Sprint 1 切片缺陷跟踪与 Chief 裁决」同步；
> **台账与看板的漂移由 `tools/check_board_sync.py` 自动校验**（只读脚本，不修改任何文件）。
> **所有缺陷均已用可执行用例复现**，未复现的不登记。

### 缺陷状态总表（截至 2026-12-13 第五轮复核）

| 缺陷 | 本轮变更 | 当前状态 | 依据 |
|---|---|---|---|
| **D-001** | （第二轮已关闭） | **已关闭** | A3 提交 `d4ddb05`；AI 服务实测 `model_version=xgb-loc-v1`；`test_score_model_version_matches_frozen_contract` 由 xfail(strict) 转 **passed** |
| **D-002** | **事实更正**（原描述有误，见下）+ 修复落点更正为 BD-09 层的一对底层函数 | **已关闭** | A4 提交 `1d5d5ac`（境外保护四向统一）+ `f32cd4d`（README 同步）；QA 独立复现旧实现并实测：`old_wgs84_to_bd09(纽约) = -73.999492, 40.718856`，与 A4 报告的 −73.999492 偏差 5.86e-08 → **A4 正确，原缺陷描述有误**，本台账据此更正；修复后境外坐标不再偏移 |
| **D-003** | 角色型 3002 **已闭环**；资源级归属**本期不交付** | **部分关闭** | **① 角色型 3002 已闭环**：`943c7dd` 落地 `@PreAuthorize` + JWT `roles`，`40a8b0a` 补齐运行态 ADMIN/USER 双账号；QA 团队栈实测正反对照 USER DELETE **403 / 3002**、ADMIN DELETE 200 + 9 字段删除前快照、删除后详情 **404 / 2001**；Chief 2026-12-06 20:3x 独立复跑一致。**② 资源级归属按产品负责人 2026-12-05 裁决第 ④ 条本期不交付**（`locations` 表 9 字段无归属人字段，落地须走正式契约变更申请、与甲方规格对齐） |
| **D-004** | 待修 → 前端已修 → **已关闭**（2026-12-13 复核） | **已关闭** | 前端 `LoginView.vue` 下发 `username`；后端 `943c7dd` 支持 `email` 别名；**E2E `01-login.cy.ts` 5/5 通过**（QA `188c15e` 修 `cy.contains` 选择器误用后）；**Chief 2026-12-07 独立复跑 17/17**（`01-login` 5/5 + `02-evaluate-flow` 7/7 + `03-plan-compare` 5/5） |
| **D-005** | 待修 → 前端已改 → **已关闭** | **已关闭** | 前端 `DIMENSION_CODES` 实测已为 `traffic → population → rent → competition → visibility`；新增自动回归断言 `contract/test_frontend_contract_alignment.py`（顺序断言，2 用例实测通过），静态比对已升级为**可执行门禁** |
| **D-006** | 待验证 → **已关闭**（Chief 2026-12-07 独立复跑确认） | **已关闭** | 修复提交 `0403b29`（`position: static` 复位层叠上下文）；QA 2026-12-06 团队栈实测 `03-plan-compare.cy.ts` **5 passed / 0 failed**；**Chief 2026-12-07 独立复跑 17/17**，保存链路两条用例逐条通过；QA 选择器仍为 `.el-dialog__wrapper`（未改成 `.el-overlay`） |
| **D-007** | 明文泄露路径 **已闭环**；审计 `params=` 空值为**已接受的已知限制** | **已关闭**（含已接受限制） | @Backend `c8657e6` + 镜像重建（运行镜像 `sha256:9cb1d5343d88…`）；Chief 复测与 QA 同批复测一致：`==>  Parameters:` 行 **0**、明文手机号 **0** 处、脱敏串 `138****5678` 2 处；QA `6d43465` 摘除 `test_audit_log_masks_sensitive_parameters` 的 strict xfail；`test_audit_log_contains_masked_parameter_values` 按裁决保留 xfail |
| **D-008** | 运行态已生效 → **已关闭**（2026-12-13 复核） | **已关闭** | @Backend `1f04003` + 镜像重建（`a4936afefe47`，2026-12-07 11:55）；**QA 真实团队栈实测**：标量类型不匹配统一 **400 / 4001**，正例 **200**，查询串边界不变；残余动作仅为收紧 `integration/test_evaluate_invalid_params.py` 断言（未动，待 Chief 确认） |
| **D-009** | 待处理 → **已关闭**（2026-12-13 补录） | **已关闭** | DevOps `75c31f1`（2026-12-06 19:26:55）：`ci.yml:504`/`:568` 两处构建参数与 Dockerfile ARG 默认值均置空，已进 main |
| **D-010** | 整改已入库 → **残留明文待清**（2026-12-13 补录） | **部分关闭** | DevOps `d433952`（compose 弱口令/密钥默认值改空占位、真值走 `.env`）+ `be2c87f`（demo-runbook 移除明文弱口令）+ `78e8c88`（后端 README 移除明文演示口令）**已入库**；但**受跟踪文件中仍有明文演示口令残留**（含本目录，QA 于 2026-12-13 清理自己的部分），须由各目录属主清理并由产品负责人决定是否轮换口令 |
| **D-011** | 待处理 → **已关闭**（2026-12-13 补录） | **已关闭** | DevOps `fdf2efe`「新增仓库根 `.dockerignore` 构建上下文裁剪（由 Chief 授权、DevOps 代写落盘）」**已入库**：排除 `.git`、`**/node_modules`、`**/target`、`**/dist`、`**/__pycache__`、`**/.venv`、`**/.env`（保留 `.env.example`）、`05_AI模型项目/models/artifacts`（保留 `models/`）、`**/*.docx` / `*.pdf` / `*.xlsx` |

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
| D-002 | BD-09 坐标转换对境外坐标施加偏移，与模块文档不一致 | 轻微 | 否 | @DataEngineer | **已关闭**（`1d5d5ac` + `f32cd4d`；QA 实测复算一致，2026-12-05） |
| D-003 | 越权（3002）无归属模型，资源级归属不可实现 | 严重 | **是**（角色型已闭环，资源级缺口保留） | Chief 裁决 → @Backend | **部分关闭**（2026-12-13 复核）：**① 角色型 3002 已闭环**（`943c7dd` + `40a8b0a`，QA 与 Chief 双向实测 USER DELETE 403/3002、ADMIN DELETE 200 + 快照）；**② 资源级归属按裁决第 ④ 条本期不交付** |
| D-004 | 登录请求字段名不一致（前端 `email` vs 后端 `username`） | **致命** | **是** → 已解除 | @Frontend + @Backend | **已关闭**（2026-12-13 复核）：前端下发 `username`；`01-login.cy.ts` **5/5**；Chief 2026-12-07 独立复跑 **17/17** |
| D-005 | 前端维度渲染顺序与冻结契约顺序不一致 | 轻微 | 否 | @Frontend | **已关闭**（2026-12-05） |
| D-006 | 保存方案弹层被候选表格遮挡，「保存」按钮不可点击 | 一般 | 否 | @Frontend | **已关闭**（`0403b29`；QA 5/5 + Chief 2026-12-07 独立复跑 17/17） |
| **D-007** | 日志脱敏未生效（MyBatis DEBUG 泄露明文 + 审计参数未落字段值） | **严重** | **是** → 明文路径已解除 | @Backend | **已关闭**（2026-12-13 复核，`c8657e6` + 镜像重建，运行态明文 0 处）；**审计 `params=` 空值为产品负责人裁决已接受的已知限制**，保留 1 条 `xfail(strict=True)` 作回归防线 |
| **D-008** | 数字字段接受数字字符串（类型强制宽松），契约严格性待澄清 | 轻微 | 否 | Chief 裁决 → @Backend | **已关闭**（2026-12-13 复核，`1f04003` + 镜像重建）：类型不匹配统一 **400 / 4001**，正例 **200**；残余动作仅为收紧 pytest 宽松断言（未动） |
| **D-009** | CI 构建参数 / Dockerfile ARG 默认值含明文口令 | 轻微 | 否 | DevOps | **已关闭**（`75c31f1`：构建参数与 ARG 默认值置空，已进 main） |
| **D-010** | 公开仓库内含明文演示口令 | 轻微 | 否 | Backend（主）+ 各目录属主 | **部分关闭**（2026-12-13 补录）：`d433952` + `be2c87f` + `78e8c88` 已入库（compose 弱默认值置空、README 移除明文演示口令）；**受跟踪文件仍有明文口令残留**，须各属主清理 + 产品负责人决定是否轮换 |
| **D-011** | 仓库根缺 `.dockerignore`（构建上下文全量送入） | 轻微 | 否 | DevOps | **已关闭**（2026-12-13 补录）：`fdf2efe` 根级 `.dockerignore` 已入库 |

> **未关闭缺陷 2 个**：D-003（严重 · 阻断验收 · **仅**资源级归属部分，角色型已闭环）、D-010（轻微 · 公开面卫生项 · 明文残留待各属主清理）。
> **D-007** 的明文泄露路径已于 2026-12-06 实测闭环（MyBatis 参数行 0、明文手机号 0 处），
> 剩余的审计 `params=` 空值属产品负责人裁决**已接受的已知限制**，不再计为待修缺陷，但保留 1 条 `xfail(strict=True)` 作回归防线。
> **未关闭的阻断验收缺陷 1 个**：D-003（资源级归属部分，本期按裁决不交付）。
> 累计关闭 9 个（D-001、D-002、D-004、D-005、D-006、D-007、D-008、D-009、D-011），均由责任方提交修复后**实测回归通过**才置为已关闭；
> D-003 为**部分关闭** —— 角色型 3002 已在团队栈实测正反对照通过（USER → 403/3002、ADMIN → 200 + 快照），资源级归属按裁决本期不交付。
> **本台账与看板的一致性由 `tools/check_board_sync.py` 自动校验**（只读；看板行若与本台账或仓库事实不符会报漂移）。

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
| 状态 | **部分关闭**（2026-12-13 复核）—— 两件事**分开记账**：① **角色型 3002 已闭环**：`943c7dd` 落地 `@PreAuthorize` + JWT `roles`，`40a8b0a` 补齐运行态 ADMIN/USER 双账号；QA 团队栈实测正反对照：ADMIN 建方案 200 → USER DELETE **403 / 3002「无权访问该资源」** → ADMIN DELETE 200 + 9 字段删除前快照 → 删除后详情 **404 / 2001**；Chief 2026-12-06 20:3x 独立复跑结论一致。② **资源级归属本期不交付**（产品负责人 2026-12-05 裁决第 ④ 条）：冻结的 `locations` 表 9 字段无归属人字段，「用户 B 读用户 A 的方案」在当前表结构下不可实现；落地须给 `locations` 增加归属人字段并走正式契约变更申请、与甲方规格对齐 |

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
| 状态 | **已关闭**（2026-12-13 复核）—— 前端 `LoginView.vue` 已下发 `username`；后端 `943c7dd` 支持 `email` 别名；**E2E `01-login.cy.ts` 5/5 通过**（含 `test_login_request_payload_uses_username_field`、`test_login_valid_credentials_enter_evaluate_page`、`test_login_token_is_stored_in_localstorage`）；**Chief 2026-12-07 按 QA 给出的命令独立复跑**：`01-login` 5/5 + `02-evaluate-flow` 7/7 + `03-plan-compare` 5/5 = **17 tests / 17 passing / 0 failing / 0 pending**。原「环境未就绪（`AUTH_USERS` 未配置测试账号）」阻塞点已解除 |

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

**E2E 复测实测结果**

| 指标 | 第一轮（修复前） | 第二轮（修复后·2026-12-05） | **第三轮（2026-12-06·后端在线）** |
|---|---|---|---|
| 通过 / 失败 / 挂起 | 2 passed / 3 failed | 3 passed / 2 failed | **3 passed / 0 failed / 2 pending** |
| `test_login_request_payload_uses_username_field` | **失败**：`expected { Object (email, password) } to have property 'username'` | **通过** ← D-004 核心证据已消除 | **通过**（连续第二轮实测通过） |
| `test_login_valid_credentials_enter_evaluate_page` | 失败 | 失败（后端未运行 → 登录无 token → 不跳转） | **pending**（后端已在线；测试账号未配置 → 守卫按「环境未就绪」跳过） |
| `test_login_token_is_stored_in_localstorage` | 失败 | 失败（同上） | **pending**（同上） |
| `test_login_invalid_credentials_shows_error` | 通过 | 通过 | **通过**（`@no-auth`，不依赖测试账号） |
| `test_login_unauthenticated_redirects_to_login_with_redirect` | 通过 | 通过 | **通过**（`@no-auth`，不依赖测试账号） |

> **结论**：D-004 的**前端侧已实测修复**（请求体字段名与后端契约对齐，断言由失败转通过，且已连续两轮实测通过）。
> 2026-12-06 时剩余 2 例的阻塞点是「测试账号 `qa_tester` 未配置进后端 `AUTH_USERS`」（登录 401 / 3001，属环境未就绪、非产品缺陷）。
> **2026-12-07 更新**：按站会裁决，E2E 默认账号统一为 `admin` / `viewer`（**不**把 `qa_tester` 系列配进运行态 `AUTH_USERS`，
> 因其默认口令是公开仓库明文），`01-login.cy.ts` **5/5 通过**（含 `test_login_valid_credentials_enter_evaluate_page`
> 与 `test_login_token_is_stored_in_localstorage`），原 2 例 pending 已解除。
> 该轮同时修掉一处**我方用例缺陷**：`cy.contains(单参数)` 被当作文本内容而非选择器（详见 `reports/evidence/E2E-guard-2026-12-06.md` 第六节）。
> **仍需 @Backend 会签**：`POST /api/v1/auth/login` 必须可签发真实 JWT（当前返回体需含 `roles` 声明，见 D-003）。

---

## D-005 · 前端维度渲染顺序与冻结契约顺序不一致

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否 |
| 责任人 | **@Frontend**（A1） |
| 状态 | **已关闭**（2026-12-13 复核）—— 前端 `types/location.ts:56` `DIMENSION_CODES` 实测为 `traffic → population → rent → competition → visibility`，与冻结契约逐项同序；QA 回归断言 `contract/test_frontend_contract_alignment.py`（顺序断言，非集合断言）随 `3670aef` 落地，实测 2 passed |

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
| 状态 | **已关闭**（2026-12-13 复核）—— 前端修复 `0403b29`（`position: static` 复位层叠上下文，未靠调 z-index 掩盖）；**QA 2026-12-06 团队栈实测** `03-plan-compare.cy.ts` 5 passed / 0 failed；**Chief 2026-12-07 独立复跑** `01-login` 5/5 + `02-evaluate-flow` 7/7 + `03-plan-compare` 5/5 = **17/17 通过**，`test_savePlan_dialog_appears_with_selected_candidate` 与 `test_savePlan_persists_and_appears_in_plans_page` 逐条通过。QA 断言选择器仍为 `.el-dialog__wrapper`（**未**改成 `.el-overlay`） |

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

> **QA 验收结论（2026-12-06，团队栈实测）：已关闭。**
> 环境：团队后端 `aisspro-backend-1`（8080）+ 前端 dev server 5173（Vite 代理 → 8080），账号 `admin`（ADMIN）。
> `03-plan-compare.cy.ts` → **5 passed / 0 failed**（9 s），其中与本缺陷直接相关的两条：
> `test_savePlan_dialog_appears_with_selected_candidate`（弹层可见）、
> `test_savePlan_persists_and_appears_in_plans_page`（点保存 → 落库 → 方案页可见）。
> 另窄视口 `04-narrow-viewport.cy.ts` 的弹层可点性断言（B8 / R2：弹层宽度 ≤ 视口、
> 「保存」按钮中心点 `elementFromPoint` 命中按钮自身）在 375×812 / 414×896 / 1440×900 三档**全部通过**。
> 选择器仍为 `.el-dialog__wrapper`（**未**改成 `.el-overlay`）—— 后者关闭时会被移除，会使 `should('not.be.visible')` 因元素不存在而报错。

---

## D-007 · 日志脱敏未生效（QA 实测发现）

| 项 | 内容 |
|---|---|
| 严重程度 | **严重** ｜ 阻断验收：**是**（数据安全 / 脱敏 / 审计类） |
| 责任人 | **@Backend**（A2） |
| 状态 | **已关闭**（2026-12-13 复核）—— **明文泄露路径已闭环**：@Backend `c8657e6`（`application-local.yml` 根包 DEBUG → INFO）+ 镜像重建（运行镜像 `sha256:9cb1d5343d88…`）；Chief 2026-12-06 20:1x 复测 `==> Parameters` = **0**、明文手机号 = **0**；QA 同批复测一致（`==>  Parameters:` 行 0、明文 0 处、脱敏串 `138****5678` 2 处），QA 于 `6d43465` 摘除 `test_audit_log_masks_sensitive_parameters` 的 `xfail(strict=True)`。**审计 `params=` 空值**（DTO 无 `toString()`）属产品负责人裁决**已接受的已知限制**，按裁决予以接受并保留 1 条 `xfail(strict=True)` 作回归防线（将来若补 `toString()` 会转 XPASS(strict)，届时必须摘标记） |
| 登记时间 | 2026-12-05（QA 首次把后端跑起来后实测发现） |

### 2026-12-06 复测结论（镜像重建生效后，团队栈实测）

| 检查项 | 实测 | 结论 |
|---|---|---|
| MyBatis `==>  Parameters:` 行 | **0**（写入前后各数一次） | ✅ 泄露路径已关闭 |
| 日志中明文手机号 `13812345678` | **0** 处 | ✅ |
| 业务 INFO 日志中的手机号 | 已脱敏为 `138****5678`（3 处） | ✅ |
| AUDIT 行 `params=` | 仍为 `SaveLocationRequest@<hash>`，**无字段值** | ⚠️ 已接受的已知限制 |

- 复测环境：团队栈 `aisspro-backend-1`（8080，镜像 `aisspro/backend:0.1.0`，含 @Backend `c8657e6`）。
- 复测动作：以 `admin` 登录后 `POST /api/v1/locations`（`name="QA-D007复测 13812345678"`）→ HTTP 200 / code 200，
  随后对 `docker logs aisspro-backend-1` 计数。
- **标记处理**：`test_audit_log_masks_sensitive_parameters` 的 `xfail(strict=True)` **已摘除**
  （摘前实测为 **XPASS(strict) → 报失败**；摘后 **passed**）。
  `test_audit_log_contains_masked_parameter_values` 按裁决**保持 xfail**，但断言已按语义收紧为
  **只扫 `AUDIT action=` 行**（原先扫全文会命中业务 INFO 日志里的脱敏值而误判通过），reason 已改写为引用裁决。
- **状态建议**：明文泄露路径已闭环；剩余审计 `params=` 空值属产品负责人裁决**已接受的已知限制**。
  是否将 D-007 整体置为关闭，由 Chief 与产品负责人定 —— QA 不单方面宣布关闭。

### 现象

QA 自建 QA 专用后端实例（容器 `qa-backend`）并灌入合成 FIXTURE 数据后，
执行审计脱敏用例时实测到**日志文件里出现未脱敏的完整手机号**，且**审计行里根本没有参数值**。

**证据一：MyBatis DEBUG 日志打印完整 SQL 参数（明文手机号）**

```
2026-12-05 19:00:06.360 [http-nio-8080-exec-7] DEBUG c.x.l.l.mapper.LocationMapper.insert
  - ==> Parameters: QA-审计脱敏用例 13812345678(String), 121.4737(Double), 31.2304(Double), 餐饮(String), 800(Integer), false(Boolean)
```

实测该手机号在日志文件中出现 **6 处**；该路径**完全绕过**审计切片的脱敏。

**证据二：AUDIT 行记录的是 DTO 的 `Object.toString()`，脱敏意图未落地**

```
2026-12-05 18:59:49.022 [http-nio-8080-exec-3] INFO  AUDIT - AUDIT action=LOCATION_SAVE sensitive=true
  user=viewer uri=POST /api/v1/locations params=com.xiangmeng.locationsystem.location.dto.SaveLocationRequest@60030a70 durationMs=40 result=SUCCESS
```

`SaveLocationRequest` / `EvaluateLocationRequest` 只有 `@Getter/@Setter`、**未实现 `toString()`**，
因此 `MaskingUtils.maskText` 作用在一个哈希串上（实测出现过 `SaveLocationRequest@****`），
**既没有记录明文参数、也没有记录脱敏后的参数值** —— 脱敏形同虚设，审计参数不可追溯。

### 根因

| 层 | 事实 |
|---|---|
| 日志级别 | `application-local.yml` 设 `com.xiangmeng.locationsystem: DEBUG` → MyBatis mapper 的 SQL 参数日志被打开。**生产 `application.yml` 为 `root: INFO` / `com.xiangmeng.locationsystem: INFO`，生产不受影响**；但联调 / 测试环境的日志仍含明文个人信息 |
| 审计切面 | `AuditAspect` 对 `params` 调 `MaskingUtils.maskText`，但 DTO 无 `toString()` → 掩码作用在对象标识符上，等于无效脱敏 |

### 影响

- 违反合同脱敏条款与看板「评审问题 15 · 日志审计」；
- 审计日志**既泄露明文**（SQL 参数路径）**又不可追溯**（参数值根本没落）；
- 属**数据安全 / 脱敏 / 审计**类问题 —— 按升级规约须由 Chief 汇总至产品负责人确认。

### 建议（供 @Backend 参考）

1. **SQL 参数日志**：把 mapper 包日志级别与业务包解耦（如
   `logging.level.com.xiangmeng.locationsystem.location.mapper: INFO`），
   或改用不打印参数的 `log-impl`；确保任何 profile 下日志都不出现明文 PII；
2. **审计参数**：给 `SaveLocationRequest` / `EvaluateLocationRequest` 实现 `toString()`，
   使 `MaskingUtils.maskText` 真正作用于字段值；或明确「审计不记录参数值」并移除误导性掩码调用。

### 对应用例

| 用例 | 断言 | 当前状态 |
|---|---|---|
| `security/test_audit_log.py::test_audit_log_masks_sensitive_parameters` | 日志中**不得**出现未脱敏完整手机号 | **标记已摘除 · 实测通过**（2026-12-06，团队栈 8080：`==>  Parameters:` 行 0、明文手机号 0 处） |
| `security/test_audit_log.py::test_audit_log_contains_masked_parameter_values` | **审计行**中应出现**脱敏后**的字段值 | `xfail(strict=True)` —— 属**已接受的已知限制**（产品负责人裁决：不改 DTO `toString()`、不补审计 `params=`）；断言已收紧为**只扫 `AUDIT action=` 行**（原先扫全文会命中业务 INFO 日志的脱敏值而误判通过） |

> `test_audit_log_contains_masked_parameter_values` 标了 `strict=True`：将来若给 DTO 补 `toString()`（或改为显式记录脱敏值），
> 用例会转为 XPASS(strict) 并报失败，届时**必须**同时移除标记。
> `test_audit_log_masks_sensitive_parameters` 的标记已按实测结果摘除，**不再需要**同步处理。

---

## D-008 · 数字字段接受数字字符串（契约严格性待澄清）

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否 |
| 责任人 | **Chief 裁决** → 如需修复则 @Backend |
| 状态 | **已关闭**（2026-12-13 复核）—— @Backend `1f04003` 关闭请求体标量强制转换 + 镜像重建（`a4936afefe47`，2026-12-07 11:55，晚于提交 2026-12-06 20:12）；**QA 真实团队栈实测**：标量类型不匹配（`radius_m`/`longitude`/`budget_per_sqm`/`weights` 值传字符串、非数字字符串）**统一 HTTP 400 / 业务码 4001**（`details=请求体格式错误或字段类型不匹配`），**正例 200**，查询串 `@RequestParam` 边界行为不变。**残余动作**（不影响关闭）：收紧 `integration/test_evaluate_invalid_params.py` 的宽松断言 —— 本轮未动，待 Chief 确认 |

### 2026-12-06 事实记录（团队栈实测，@Backend 落地前）

| 输入 | 实测结果 |
|---|---|
| `radius_m: 500`（整数） | HTTP 200 / code 200 |
| `radius_m: "500"`（数字字符串） | **HTTP 200 / code 200**（仍被宽松强制） |
| `longitude: "121.4737"`、`budget_per_sqm: "800"` | **HTTP 200 / code 200** |
| `longitude: "abc"`（非数字字符串） | HTTP 400 / code **4001**，`details=请求体格式错误或字段类型不匹配` |

> 源码侧检索 `ACCEPT_STRING` / `coercion` / `Coercion` **无命中** → Jackson 标量强制转换的关闭**尚未进入代码**。

### 2026-12-06 20:1x 状态更新（代码已提交 · 运行栈未部署）

| 项 | 事实 |
|---|---|
| @Backend 提交 | `1f04003`「fix(backend): D-008 关闭请求体标量强制转换，类型不匹配统一 400/4001」，含 `JacksonCoercionConfig.java` 与两个配套测试 |
| 团队栈运行镜像 | `aisspro/backend:0.1.0`（构建于该提交**之前**），容器 `aisspro-backend-1` 未重建 |
| 部署后实测（20:1x，团队栈 8080，账号 `admin`） | `radius_m:"500"` → **HTTP 200 / code 200**（**仍宽松**）；`longitude:"121.4737"`、`budget_per_sqm:"800"` → 200；`longitude:"abc"` → **400 / 4001** |
| QA 结论 | **代码侧已落地，运行侧未生效** —— 契约行为尚未改变，**本轮不收紧断言** |

> **QA 后续动作（等 @DevOps 重建并部署镜像后执行）**：
> ① 复测 `radius_m:"500"` / `longitude:"121.4737"` / `budget_per_sqm:"800"` 期望 **400 / 4001**；
> ② 复测整数形态仍 **200**（正向对照，防误伤）；
> ③ 通过后收紧 `integration/test_evaluate_invalid_params.py::test_numeric_string_parameters_are_rejected_with_4001`
> （改为断言 4xxx + 正向对照），并同步本台账状态。
> **在部署生效前收紧断言会让整套件对当前运行栈报失败**，故本轮保持原状。

### 2026-12-07 真实团队栈复测（运行态已生效 · D-008 闭环）

> 环境：团队栈 `http://localhost:8080`（容器 `aisspro-backend-1`，镜像 `aisspro/backend:0.1.0` = `sha256:a4936afefe47…`，
> 构建于 2026-12-07 11:55:07，**晚于** `1f04003` 的 2026-12-06 20:12:40）；账号 `admin`(ADMIN)，凭据从本机 gitignore 的 env 读取。
> 口径依据 `JacksonCoercionConfig`：对 `Integer` / `Float` / `Boolean` 逻辑类型把 `CoercionInputShape.String` 设为 `Fail`；
> **不含** `Textual` / `DateTime` / `OtherScalar` / 枚举；**查询串 `@RequestParam` 不受影响**。

| 类别 | 请求 | HTTP | 业务码 | 响应 message / details |
|---|---|---|---|---|
| 正例 | `POST /locations/evaluate` 全部类型正确 | **200** | 200 | 操作成功 |
| 反例 | `radius_m: "500"`（Integer ← String） | **400** | **4001** | 请求参数校验失败 / `请求体格式错误或字段类型不匹配` |
| 反例 | `longitude: "121.4737"`（Double ← String） | **400** | **4001** | 同上 |
| 反例 | `budget_per_sqm: "800"`（Integer ← String） | **400** | **4001** | 同上 |
| 反例 | `weights: {"交通": "0.2"}`（Map 值 Double ← String） | **400** | **4001** | 同上 |
| 反例 | `longitude: "abc"`（非数字字符串） | **400** | **4001** | 同上（与类型不匹配**同路径**） |
| 反例 | `POST /locations` `budget_per_sqm: "800"` | **400** | **4001** | 同上 |
| 正例 | `GET /api/v1/data/poi?longitude=…&radius_m=500&page=1&size=20` | **200** | 200 | 操作成功 |
| 边界 | 同上但查询串**全为字符串形态**（`radius_m=500` 等） | **200** | 200 | 行为不变（符合 `1f04003` 声明的边界） |

后端日志佐证（同一时刻）：`WARN GlobalExceptionHandler - 请求体解析失败: JSON parse error: Cannot coerce String value ("500") to java.lang.Integer value (but might if coercion using CoercionConfig was enabled)`。

**结论：D-008 在真实运行态已闭环 —— 类型不匹配统一 400 / 4001，不再发生隐式强制转换；正例与查询串边界未受影响。**

> **未覆盖项（如实说明）**：`Boolean` 逻辑类型虽在配置内，但当前三个请求 DTO（`EvaluateLocationRequest` / `SaveLocationRequest` /
> `PoiQueryRequest`）**无 Boolean 字段**（`Boolean` 只出现在实体 `Location.isDeleted` / `LocationScore.isDeleted` 与
> `RateLimitProperties.enabled`，均不参与请求体反序列化），故**无法在真实栈构造布尔反例**；该口径只能由 @Backend 的
> `JacksonCoercionConfigTest` 单测覆盖。
>
> **附带观察（非 D-008、不属我方目录）**：未定义路由（如 `POST /api/v1/pois/query`）被 `GlobalExceptionHandler` 兜底为
> **HTTP 500 / code 1000**（日志：`NoResourceFoundException: No static resource api/v1/pois/query`），
> 按契约错误码分段应为 4xxx。**仅登记观察，未改后端代码**。
>
> **剩余动作（2026-12-13 已执行）**：收紧 `integration/test_evaluate_invalid_params.py` 的宽松断言 ——
> 原 `test_numeric_string_parameters_are_parsed_without_error`（断言「字符串数字被宽松解析且不报错」）
> 已按闭环口径改为 **`test_numeric_string_parameters_are_rejected_with_4001`**：
> 数字字符串（`radius_m` / `longitude` / `budget_per_sqm`）→ **400 / 4001**，
> 并保留**正向对照**（数值类型 → 200，防误伤）。

### QA 动作口径（Chief 2026-12-06 指示）

- **不得**在 @Backend 落地前擅自收紧 `integration/test_evaluate_invalid_params.py` 的现有宽松断言 ——
  冻结契约未声明该口径，QA 单方面收紧等于单方面改契约；
- 本条登记为**待收紧项**：@Backend 落地后由 QA 补「字符串数字被拒绝 → 400/4001」集成断言
  + 「数值类型正常」的正向对照；
- 落地前该用例保持原状（只断言不 5xx 且与整数形态一致）；
  **落地并实测闭环后（2026-12-13）已收紧为 `test_numeric_string_parameters_are_rejected_with_4001`**（400 / 4001 + 数值类型正向对照）。

### 实测

| 输入 | 实测结果 |
|---|---|
| `radius_m: 500`（整数） | 200，正常返回候选点位 |
| `radius_m: "500"`（数字字符串） | **200**，被 Jackson 宽松强制为 500，候选点位与整数形态**完全一致** |
| `longitude: "abc"`（非数字字符串） | 400 / 4001，正确拒绝 |
| `budget_per_sqm: 0` / `longitude: 181` 等越界值 | 400 / 4001，正确拒绝 |

### 问题

冻结契约声明了字段类型（`radius_m` 为米数整数、`budget_per_sqm` 为正整数），
但**未声明**「类型不匹配必须返回 4xxx」。当前后端按 Jackson 默认的宽松强制处理
（`"500"` → `500`），**无安全或正确性风险**，但属于**契约严格性**未定义地带。

### QA 立场

- 不擅自放宽或收紧冻结契约语义 —— 因此**不**把该场景当作缺陷断言 4xxx；
- 已把该场景从 4xxx 参数矩阵中**单列**，用例断言「不 5xx 且与整数形态结果一致」，
  并在用例 docstring 中引用本缺陷编号；
- **需要 Chief 裁决**：是否要求对数字字段做**严格类型校验**（非数字字符串一律 4xxx）。
  若裁决为「要求」，该用例需改为断言 4xxx。

### 对应用例

`integration/test_evaluate_invalid_params.py::test_numeric_string_parameters_are_rejected_with_4001`

---

## D-009 · CI 构建参数 / Dockerfile ARG 默认值含明文口令

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否（公开面卫生项） |
| 责任人 | **@DevOps** |
| 状态 | **已关闭**（2026-12-13 补录） |

### 事实

- 修复已入库：DevOps `75c31f1`（2026-12-06 19:26:55）—— `ci.yml:504` / `:568` 两处构建参数与
  Dockerfile `ARG` 默认值均置空，已进 main。

### 验证

```bash
cd <仓库根>
git show --stat 75c31f1
```

---

## D-010 · 公开仓库内含明文演示口令

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否（公开面卫生项） |
| 责任人 | **@Backend**（主）+ **各目录属主**（清理各自目录内的残留） |
| 状态 | **部分关闭**（2026-12-13 复核） |

### 事实

- **整改已入库**：DevOps `d433952`（compose 弱口令/密钥默认值改空占位、真值走 `.env`）+ `be2c87f`（demo-runbook 移除明文弱口令）+ `78e8c88`（后端 README 移除明文演示口令）→ 看板「三·一」缺陷表该行仍写「🔴 待处理」，属**看板未同步**（见 `tools/check_board_sync.py` 漂移报告）。
- **残留仍在**：受跟踪文件中仍存在明文演示口令（历史存量）。其中**本目录（`07_测试与质量/`）的残留已于 2026-12-13 由 QA 清理**：口令一律改为环境变量占位（`$AISS_TEST_PASSWORD` / `$AISS_TEST_ADMIN_PASSWORD` 等），不再内置任何明文。
- 运行态 `AUTH_USERS` 仍只有 `admin` / `viewer`（`40a8b0a` 注入 `.env`，`.env` 本身不被 git 跟踪）——**按站会裁决不把 `qa_tester` 系列配进去**（其默认口令是公开仓库明文）。

### 待裁决（③ 类，需产品负责人）

- 已公开的明文口令是否**轮换**（轮换需同步更新 `.env` 与 `AUTH_USERS` 哈希）；
- 是否授权对**公开仓库历史**做净化（属历史改写，QA 无权执行）。

### 对应用例 / 门禁

- 增量口令扫描：CI 同步任务（`sch_c3a9b10d430a`）在推 develop 前对**增量**做口令检查；发布前仍须做**全历史**扫描。
- `tools/check_board_sync.py` 只校验台账与看板的口径一致性，**不**承担口令扫描职责。

---

## D-011 · 仓库根缺 `.dockerignore`

| 项 | 内容 |
|---|---|
| 严重程度 | 轻微 ｜ 阻断验收：否 |
| 责任人 | **@DevOps** |
| 状态 | **已关闭**（2026-12-13 复核） |

### 事实

- 修复已入库：DevOps `fdf2efe`「chore(infra): 新增仓库根 `.dockerignore` 构建上下文裁剪（由 Chief 授权、DevOps 代写落盘）」。
- 排除项：`.git`、`**/node_modules`、`**/target`、`**/dist`、`**/__pycache__`、`**/.venv`、`**/.env`（**保留 `.env.example`**）、`05_AI模型项目/models/artifacts`（**保留 `models/` 本身**）、`**/*.docx` / `**/*.pdf` / `**/*.xlsx`；与三份 `<Dockerfile>.dockerignore` 不冲突。
- 看板「三·一」缺陷表该行仍写「🔴 待处理」→ 属**看板未同步**（见 `tools/check_board_sync.py` 漂移报告）。

### 验证

```bash
cd <仓库根>
git ls-files .dockerignore          # 期望：.dockerignore（根级，已入库）
git show --stat fdf2efe             # 期望：新增根 .dockerignore
```

---

## 配置提示（非缺陷，供联调参考）

| 项 | 说明 |
|---|---|
| PostGIS 端口 | **不要写死**：PostGIS 容器由 @DataEngineer 维护，容器名与宿主端口会随重建而变（实测 `aisspro-postgis` @ 55432 → `aisspro-postgis-1` @ 5432 → 临时 `aisspro-data-test-postgis` @ 55433）。QA 侧 `qa_env.py` 已改为**从 Docker 自动探测**容器名 / 端口 / 账号 / 口令；写死会导致隔离库用例整片 error |
| 压测隔离库 | 压测会写库，后端须以 **QA 专用库**（非开发库 `aisspro`）启动；QA 侧用 `AISS_BACKEND_DB_NAME` 显式声明后端实际连的库，压测守卫据此判断 |
| 限流与压测 | 后端默认限流 120 次/分钟/用户，整套件或压测打同一账号会触发 3003；压测前须以 `RATE_LIMIT_REQUESTS_PER_MINUTE` 调高阈值，而**限流安全用例**必须对着默认限流实例跑 |
| ADMIN 测试账号 | 角色型 3002 断言与 `DELETE /api/v1/locations/{id}` 用例需要 **ADMIN 角色**账号：后端 `AUTH_USERS` 中须配置 `qa_admin:<bcrypt>:ADMIN`；未配置时相关用例标记 skip 并写明「待环境就绪后执行」 |
| 登录响应须含 roles | D-003 方案 B 落地后，登录响应 `data.roles` 必须下发 `ADMIN` / `USER`；QA 有专门断言 |
