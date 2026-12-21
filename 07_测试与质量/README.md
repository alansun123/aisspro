# 07 · 测试与质量（A5 QA）

> AISSPRO「AI智能选址系统」质量门禁与验收 · 本目录为 **A5 测试质量Agent（QA）专属目录**。
> 目录/文件组织与写入范围遵循 `00_项目管理/03_协同看板.md`「四·三 写入授权与最小化确认」。

---

## 一、职责

1. **对着冻结契约写测试**：契约冻结在 `00_项目管理/03_协同看板.md`「契约冻结」章节（接口 1/2/3、三张表、5 维评分、统一响应体、错误码分段）。用例先于实现落地，**不修改任何生产代码**。
2. **锁住三条线**：功能（集成 + 回归）、性能（单次评估 ≤ 5s / 100 并发 / 1000 点位批量）、安全（鉴权、越权、注入、XSS、限流、审计日志、脱敏）。
3. **质量门禁**：给出可执行、可复现的覆盖率实测数据作为验收依据，**不允许估算或编造数字**。
4. **缺陷登记与闭环**：发现问题写 `00_项目管理/03_协同看板.md` + @对应 Agent；本目录内维护缺陷台账 `docs/defect-log.md`。

### 硬性边界

| 边界 | 说明 |
|---|---|
| 不改生产代码 | 只写测试、夹具与报告；发现问题只登记与上报 |
| 只写本目录 | `07_测试与质量/**` 为唯一可写路径；其他目录（含 `09_交付物/`）须上报 Chief |
| 不删不改既有文件 | 只新增；需要覆盖时先报 Chief |
| 禁止攻击性验证外扩 | SQL 注入 / 越权 / XSS 验证 **只在本地隔离测试环境**（Docker 内 Postgres + 本机 127.0.0.1 服务）内进行，严禁对任何外部/生产系统发起 |
| 禁止 git push | 全程留在 `develop`；仅 `git add -- 07_测试与质量/` |

---

## 二、切片 V5 产出索引

| # | 交付物 | 路径 | 对应评审问题 |
|---|---|---|---|
| 1 | 测试计划 | [`docs/test-plan.md`](docs/test-plan.md) | — |
| 2 | 集成测试（接口 1/2/3） | [`integration/`](integration/) | — |
| 3 | 契约 / 数据一致性断言 | [`contract/`](contract/) | — |
| 4 | 端到端测试（Cypress） | [`e2e/`](e2e/) | — |
| 5 | 性能基线 | [`performance/`](performance/) | 问题 11 |
| 6 | A/B 测试方案 + 执行器 | [`docs/accuracy-ab-plan.md`](docs/accuracy-ab-plan.md) · [`ab/run_ab_test.py`](ab/run_ab_test.py) | 问题 10 |
| 7 | 核心回归用例集 | [`regression/`](regression/) | 问题 12 |
| 8 | 安全用例集 | [`security/`](security/) | 问题 13 / 14 / 15 |
| 9 | 缺陷台账 | [`docs/defect-log.md`](docs/defect-log.md) | — |
| 10 | 执行手册（环境与命令） | [`docs/runbook.md`](docs/runbook.md) | — |
| 11 | 验收追溯矩阵（机器可读） | [`docs/traceability.json`](docs/traceability.json) | — |
| 12 | 覆盖率实测工具 | [`tools/measure_coverage.py`](tools/measure_coverage.py) | — |
| 13 | 覆盖基座（pytest 配置 / 夹具 / 工厂） | [`conftest.py`](conftest.py) · [`factories/`](factories/) · [`qa_env.py`](qa_env.py) · [`pytest.ini`](pytest.ini) | — |
| 14 | 台账漂移校验（看板 × 台账 × 仓库实际） | [`tools/check_board_sync.py`](tools/check_board_sync.py) | B-001 |

---

## 二·一、本轮实测结果

> 由 `python3 tools/measure_coverage.py` 实测生成，**无估算值**。

| 指标 | 实测值 | 说明 |
|---|---|---|
| 用例总数 | **272** | pytest 收集（Cypress 另计：8 个规格文件 / 49 条用例，实跑 45 passing / 4 pending / 0 failing） |
| 通过（passed） | **265** | 2026-12-13 21:5x 对 **QA 专用实例 18081** 全量实测（独立库 `aisspro_qa_api`、限流放宽 6000/分钟、已灌入合成 FIXTURE 1500 POI；AI 服务在线，**数据库断言真实执行**） |
| 跳过（skipped） | **4** | 全部为**配置互斥**（主实例是「放宽限流 + AI 正常」，这两类用例在主实例上必然不触发）：AI 降级后端侧 2 条 + 限流触发 2 条 |
| 预期失败（xfailed） | **3** | D-003 资源级归属 2 条（产品负责人裁决「本期不交付」）+ D-007 审计 `params=` 1 条（裁决**已接受的已知限制**，strict 标记） |
| 失败（failed） | **0** | **本轮 0 failed**。上一版报告里的「failed 10」来自 2026-12-13 16:3x 那轮 —— 当时 QA 实例已下线、全量只能指向共享栈 8080，10 条**全部是 429/3003 限流污染**（非产品缺陷），已按本轮真实实测替换 |
| 验收用例覆盖率 | **100.0%**（96/96） | 合同「测试用例覆盖率 100%」口径；本轮由 **89 → 96**，新增 7 条 = `AC-23`（F-003 权重向导 4 条）+ `AC-24`（F-002 多点位对比与 CSV 导出 3 条） |
| 评审问题覆盖率 | **100.0%**（25/25） | 分母**保持 25 不变** —— 评审 15 项是**冻结集合**（看板评审问题跟踪表）；F-002 / F-003 属**用户故事 / Backlog**（US-005 / US-003），写入 `acceptance_paths` 而**不**进 `review_issues` |
| 契约字段覆盖率 | **100.0%**（79/79） | 冻结契约逐字段断言 |

> **本轮口径（2026-12-13 21:5x）**：QA 专用实例已按 `docs/runbook.md` 1.4.1 **重建**，三个实例并存且**全部绑 `127.0.0.1`**：
>
> | 端口 | 容器名 | 限流 | 用途 |
> |---|---|---|---|
> | 18081 | `qa-backend` | 6000/分钟（放宽） | **主套件全量 + 压测**（独立库 `aisspro_qa_api`） |
> | 18082 | `qa-backend-degraded` | 6000/分钟 | AI 降级后端侧用例（后端 AI 指向故障地址） |
> | 18083 | `qa-backend-rl` | **默认 120/分钟** | `security/test_rate_limit.py` |
>
> **端口未外露实测**：`docker ps --format '{{.Names}}\t{{.Ports}}'` → `127.0.0.1:18081->8080/tcp`；
> `lsof -nP -iTCP:18081 -sTCP:LISTEN` → 仅 `127.0.0.1`（18082 / 18083 同）。
>
> 复现命令：`cd 07_测试与质量 && set -a && . ./.qa-local-backend.env && set +a && python3 -m pytest -q && python3 tools/measure_coverage.py`
>
> **上一版报告的「failed 10」作废说明（2026-12-13 16:3x 那轮）**：该轮 QA 实例 18081–18083 已下线，
> 全量只能指向**共享栈 8080**（默认限流 120/分钟），10 条 failed **全部是 429/3003 限流污染**，
> 另 5 条 skip 同因 —— **不是产品缺陷**；本轮重建实例后同一批用例 **failed = 0**。
>
> **三个覆盖率数字与运行环境无关**：`tools/measure_coverage.py` 的判定口径是
> 「用例是否真实存在且被 pytest 收集」与「契约字段是否在测试源码中被断言」，
> **不看运行时的 passed / failed** —— 因此环境受限只影响「用例执行统计」，三个覆盖率仍为满覆盖。
>
> **4 条 skip 的明细与来源（可复核）**
>
> | # | 用例 | 跳过原因（pytest 原文） | 类别 | 分实例单独实测 |
> |---|---|---|---|---|
> | 1 | `integration/test_evaluate_ai_degradation.py:138` | 未配置 `AISS_BACKEND_DEGRADED_AI_URL` | 配置互斥 | **AI 降级 4 passed @18082** |
> | 2 | `integration/test_evaluate_ai_degradation.py:168` | 同上 | 配置互斥 | 同上 |
> | 3 | `security/test_rate_limit.py:63` | 200 次请求未触发限流（阈值高于该值） | 配置互斥 | **限流 4 passed @18083** |
> | 4 | `security/test_rate_limit.py:96` | 未触发限流 | 配置互斥 | 同上 |
>
> **结论**：4 条 skip **全部为配置互斥**，**无一条是产品缺陷**；这 4 条已分实例单独实测通过
> （AI 降级 4 passed @18082、限流 4 passed @18083），无需改写任何断言。

**A/B 实测（Track 1，合成数据 · **Linux 权威口径**重跑）**：规则基线 MAE **7.6899** vs 模型基线 MAE **3.0237**，
ΔMAE **−4.6663**，Bootstrap 95% CI [−5.0692, −4.2827]（不含 0），Wilcoxon p < 0.001；
Top-10 候选重合度 **0.0（事前登记基线）→ 0.1（修正版基线）**，两臂 Spearman 由 0.7542 升至 0.9126，
Top-50 / Top-100 / Top-200 重合度 0.4 / 0.67 / 0.825 —— 分歧集中在最高十分位，属真实分歧。

**双结论（分列）**：结论一 · MAE 门槛 → `statistically_significant_below_practical_threshold`
（|ΔMAE| 4.6663 < 事前登记的 5 分实用门槛，差 0.3337 分）→ **总判定 inconclusive，不宣布模型胜出**；
结论二 · Top-10 重合度 → `separate_metric_not_pre_registered`，**独立指标，不参与胜负判定**。

**性能实测（评审问题 11，2026-12-06 20:12 本地开发栈复跑）**：单次选址评估 p95 **31.1 ms**、最差单次 **34.9 ms**
（硬指标 ≤ 5 秒，余量约 160 倍）；并发 100 用户 500 请求 **0 错误**（错误率 0%）、p95 **865.9 ms**、吞吐 **122.88 rps**；
S3 批量 1000 POI：库内 **1339** 个 POI，查询 **8.1 ms**、评估 **33.1 ms**。
详见 `reports/performance/summary.md`（含历史轮次并列留痕）。
> **数字以 `reports/performance/*.json` 的 `measured_at` 为唯一事实来源** —— `performance/` 用例每次全量运行都会重写产物，
> 摘要与 README 须与同目录 JSON 同轮同步；不同轮次差异来自本机负载，**不代表容量变化**。

> **性能口径声明（Chief 2026-12-06 要求）**：以上数字取自**本地单节点开发栈** ——
> **本地开发栈 · 非生产拓扑 · 仅作 Sprint 1 回归基线**；
> **合同性能验收（≤5s）必须在交付环境复跑，本地数字不作验收结论**。
> 该声明已由生成器 `performance/test_performance_sla.py` 写入**每一份** JSON 产物
> （`environment` / `topology_note` / `acceptance_note` 字段），后续新增场景不会漏标。
> AI 评分服务取自 `aisspro/ai:0.1.0` 运行实例（已复核：容器内混淆矩阵 sha256 与仓库 Linux 基准一致）。

**端到端实测（2026-12-07，账号统一为 `admin`/`viewer` 后补跑）**：Cypress 17 个用例 → **17 passed / 0 failed / 0 pending**
（`01-login` 5/5、`02-evaluate-flow` 7/7、`03-plan-compare` 5/5，含 D-006 保存链路与 D-004 回归断言）。
2026-12-07 站会裁决：E2E guard 默认账号改为 `admin`(ADMIN) / `viewer`(USER)，**不**把 `qa_tester` 系列配进运行态 `AUTH_USERS`
（其默认口令是公开仓库明文）；**口令只从环境变量 `AISS_TEST_PASSWORD` 读，配置内不内置任何明文**。

> 历史留痕（2026-12-06，守卫上线首跑）：17 用例 → **3 passed / 0 failed / 14 pending** —— 当时默认账号 `qa_tester` 未配置进 `AUTH_USERS`，
> 依赖登录态的 14 条被守卫 skip。守卫口径：后端不在线 → 全部 skip；后端在线但账号未配置 → 仅标题带 `@no-auth` 的用例执行，其余 skip
> （skip 不 fail —— 环境未就绪不记成产品缺陷，也不伪造通过）。证据：`reports/evidence/E2E-guard-2026-12-06.md`。

> **口径切换已留痕（2026-12-06，Linux 权威环境）**：A3 钉死解释器 3.12 并按 Linux 重算指标
> （`95ca9ef`，依赖钉版 `a34222c`）。同一份代码 / seed / 钉版下 **XGBoost 指标在 macOS 与 Linux 有小幅差异**
> （LightGBM 跨 OS 完全一致），故 A/B 改在 Linux 容器（Python 3.12.16）内重训并重跑。
> **新旧值并列保留**：模型臂 MAE 3.0718 → **3.0237**、ΔMAE −4.6181 → **−4.6663**、
> CI [−5.0076, −4.2403] → **[−5.0692, −4.2827]**、两臂 ρ 0.7507/0.9137 → **0.7542/0.9126**；
> **规则臂 MAE 7.6899 跨 OS 完全不变** → 口径切换只影响模型臂，harness 与判定逻辑本身稳定。
> **门槛未调整、指标未更换、结论未变**（仍 inconclusive，不宣布模型胜出）。
> **跨架构已实测排除**：同一 Dockerfile 构建的 linux/arm64 与 linux/amd64 产物逐位一致 →
> 口径分界是 **OS** 而非 CPU 架构，**无需**为架构再跑一次（此前给 Chief 的补跑建议已撤回）。
> **产物来源**：A/B 数字来自**容器内现场重训**的产物（复现命令见 `docs/accuracy-ab-plan.md` 第九节）。
> **2026-12-06 更正**：`:8000` 运行实例已重建为 `aisspro/ai:0.1.0`（QA **独立复核**：容器内
> `reports/assets/confusion_matrix.png` 的 sha256 与仓库已提交的 Linux 基准图**逐位一致**
> —— `473b5986…57ef`）→ 运行实例与本轮 A/B 数字**已由同一产物支撑**，此前「旧镜像待 @DevOps 重建」的登记作废。
> 但两者**采集路径不同**（A/B 为容器内现场重训），对外引用 A/B 数字时仍须一并注明来源。

> **harness 修订已留痕（2026-12-05，来源提交 `4ecc5ce`）**：事前登记的规则基线用**硬截断**饱和，
> 基线臂 `competition` 维度仅 124/600 唯一值、43% 并列得 0 分，污染 Top-K 排序指标 ——
> 属 harness 缺陷而非指标挑选。修正为严格单调递增基线后重跑，**门槛未调整、指标未更换、结论未变**；
> 旧值 0.00 与新值 0.10 **并列保留**（0.00 是已对外汇报过的数字）。
> 完整修订记录见 `docs/accuracy-ab-plan.md` 第五节（含 5.0 修订记录表）。

**当前未关闭缺陷 2 个**：D-003（严重 · 3002 · **部分关闭**：角色型 3002 已闭环（QA 与 Chief 双向实测
USER DELETE 403/3002、ADMIN DELETE 200 + 9 字段快照、删除后详情 404/2001）；**资源级归属按裁决本期不交付**
—— 冻结的 `locations` 表 9 字段无归属人字段，落地须加归属人字段并走正式契约变更申请、与甲方规格对齐）、
D-010（轻微 · 公开仓库明文演示口令 · **部分关闭**：`d433952`/`be2c87f`/`78e8c88` 已入库，
**受跟踪文件仍有明文口令残留**，须各目录属主清理 + 产品负责人决定是否轮换）。
**D-007**：明文泄露路径已于 2026-12-06 实测闭环（MyBatis 参数行 0、明文手机号 0 处）；
剩余审计 `params=` 空值属产品负责人裁决**已接受的已知限制**，保留 1 条 `xfail(strict=True)` 作回归防线。
**未关闭且阻断验收的 1 个**：D-003（仅资源级归属部分）。
**累计关闭 9 个**：D-001（A3 `d4ddb05`，模型版本号收敛为唯一来源）、D-002（A4 `1d5d5ac`，境外坐标偏移；第三轮已做事实更正）、
D-004（前端 `username` + 后端 `email` 别名；`01-login.cy.ts` 5/5，Chief 12-07 独立复跑 17/17）、
D-005（前端维度顺序已对齐冻结契约 + 新增自动顺序断言 `contract/test_frontend_contract_alignment.py`，实测 2 passed）、
D-006（`0403b29`；QA `03-plan-compare.cy.ts` 5/5 + Chief 12-07 独立复跑 17/17）、
D-007（`c8657e6` + 镜像重建，运行态明文 0 处）、D-008（`1f04003` + 镜像重建；真实栈类型不匹配统一 400/4001、正例 200）、
D-009（`75c31f1`）、D-011（`fdf2efe` 根级 `.dockerignore`）。
详见 `docs/defect-log.md`；台账与看板的口径一致性由 `tools/check_board_sync.py` 自动校验（只读，漂移 N>0 退出码 1）。

> **环境状态说明（2026-12-13 21:5x 实测）**：
> 团队栈账号可用（`admin`=ADMIN / `viewer`=USER，登录 200 且 JWT `roles` 声明正确）；
> **QA 专用后端实例已按 runbook 1.4.1 重建**（18081 / 18082 / 18083，**全部绑 `127.0.0.1`**，
> 独立库 `aisspro_qa_api`，已灌入合成 FIXTURE 1500 POI）。
> 本轮实测：**272 条 → 265 passed / 4 skipped / 3 xfailed / 0 failed**；
> 4 条 skip 全部为**配置互斥**（AI 降级 2 + 限流 2），已分实例单独实测通过
> （AI 降级 4 passed @18082、限流 4 passed @18083）；**无产品缺陷**。
> 详见上表「4 条 skip 的明细与来源」。
>
> **历史留痕（不再作为当前口径）**：2026-12-13 16:3x 那轮因 QA 实例下线、全量指向共享栈 8080，
> 曾出现「249 passed / 13 skipped / 0 xfailed / 10 failed」，其中 **10 failed 全部是 429/3003 限流污染**
> —— **不是产品缺陷**，已由本轮重建实例后的真实实测（failed = 0）取代。
> 更早记录的「账号未配置 → 142 条鉴权用例 skip（122 passed / 148 skipped）」
> 与「齐备窗口 262 passed / 4 skipped / 4 xfailed」两档数字，均已被本轮实测取代；
> 其中「严格 xfail 标记现为 2 条」的说法**有误** —— 代码中实际为 4 处标记
> （`security/test_access_control.py:115`、`security/test_audit_log.py:124` 与 `:163`、
> `integration/test_evaluate_authorization.py:127`）；2026-12-06 摘除 D-007 明文路径的标记后为 **3 处**
> （与本轮实测 xfailed = 3 一致）。

---

## 三、测试分层与覆盖率目标

| 层级 | 工具 | 目录 | 覆盖率目标 | 执行时机 |
|---|---|---|---|---|
| 单元测试 | pytest / Vitest / JUnit5 | 各 Agent 自有目录（QA 不写） | **行覆盖率 ≥ 80%** | 提交前 |
| 接口/集成测试 | pytest + httpx | `integration/` | **接口覆盖率 ≥ 70%** | 每日构建 |
| 契约/数据一致性 | pytest + psycopg2 | `contract/` | 冻结契约字段 100% | 每日构建 |
| 端到端 | Cypress | `e2e/` | **核心流程 100%** | 每周 / 里程碑 |
| 性能 | pytest + httpx（Locust 可选） | `performance/` | 核心接口，指标型 | 发布前 |
| 安全 | pytest + httpx | `security/` | 敏感路径 100% | 每日构建 / 发布前 |
| 回归 | pytest + httpx | `regression/` | 核心回归集全通过 | 每次提交 |

> 合同强制「测试用例覆盖率 100%」指 **验收用例覆盖 100%**（每条 P0 验收路径都有对应用例），
> 代码行覆盖率按上表分层目标执行，两者不等同，报告中分别列示。

---

## 四、执行命令

```bash
cd /Users/sunqinan/Documents/myworkspace/AISSPRO/07_测试与质量

# 1) 安装测试依赖（httpx / pytest-cov / psycopg2-binary）
python3 -m pip install -r requirements.txt

# 2) 收集用例（不执行业务逻辑，确认可发现）
python3 -m pytest --collect-only -q

# 3) 全量执行（跳过需要外部服务的用例）
python3 -m pytest -q

# 4) 分层执行
python3 -m pytest -m integration   -q   # 接口集成
python3 -m pytest -m contract      -q   # 契约 / 数据一致性
python3 -m pytest -m security      -q   # 安全
python3 -m pytest -m regression    -q   # 回归
python3 -m pytest -m perf          -q   # 性能基线

# 5) 覆盖率实测报告
python3 -m pytest --cov=. --cov-report=term-missing --cov-report=html:reports/coverage/html -q
python3 -m pytest --cov=. --cov-report=xml:reports/coverage/coverage.xml -q

# 6) 端到端（需要前端 dev server 与后端）
cd e2e && npm install && npx cypress run
```

### CI 两层入口（2026-12-05 Chief 裁决）

| 层 | 用例集合 | 触发 | 关键守卫 |
|---|---|---|---|
| 第 1 层 · 必跑 | `-m "contract or security"` | 每次 push / PR | 后端未起 → **skip 不 fail**；隔离库不可创建 → **skip 不 fail**；不执行 performance |
| 第 2 层 · 里程碑前 | `integration/` + `regression/` + `performance/` + `e2e/` | `workflow_dispatch` + main 合并前 | CI 内自起全栈（`docker-compose.full.yml`）；`status=invalid` → fail 且不得引用其指标 |

> 完整清单与守卫条件见 `docs/test-plan.md` 第十节。

### 端点与环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `AISS_BASE_URL` | `http://localhost:8080` | 后端服务地址（**E2E 鉴权守卫也用它探测**，须与前端 `VITE_API_BASE_URL` 同源） |
| `AISS_AI_URL` | `http://localhost:8000` | AI 评分服务地址 |
| `AISS_WEB_URL` | `http://localhost:5173` | 前端 dev server（Cypress） |
| `AISS_DB_HOST` / `AISS_DB_PORT` | `127.0.0.1` / **自动发现** | 本地 PostGIS（端口由 Docker 探测，见下） |
| `AISS_DB_NAME` / `AISS_DB_USER` / `AISS_DB_PASSWORD` | `aisspro_qa_test` / 自动发现 / 自动发现 | **隔离测试库**（QA 自建，与开发库 `aisspro` 分离） |
| `AISS_JWT_SECRET` | 测试专用密钥（≥32 字节） | 仅本地测试使用 |
| `AISS_TEST_USER` / `AISS_TEST_PASSWORD` | 测试账号 | 登录集成测试 |
| `AISS_TEST_ADMIN_USER` / `AISS_TEST_ADMIN_PASSWORD` | `qa_admin` / （空，必填） | **ADMIN 角色**账号（D-003 角色鉴权、删除接口用例）；**口令只从环境变量读，仓库内不留明文**（D-010） |

> **数据库参数自动发现**：PostGIS 容器由 @DataEngineer 维护，**容器名与宿主端口会随重建而变化**
> （实测出现过 `aisspro-postgis` @ 55432 → `aisspro-postgis-1` @ 5432 → 临时 `aisspro-data-test-postgis` @ 55433）。
> 把端口写死会让隔离库用例整片 error —— 那是**环境漂移**而非产品缺陷。
> 因此 `qa_env.py` 默认从 Docker 探测容器名 / 宿主端口 / 账号 / 口令，探测失败才回退到内置值；
> 显式设置环境变量始终优先。

> 未启动的服务不会被伪造为「通过」：相关用例标记为 `skip`，跳过原因写明「待环境就绪后执行」。
>
> **E2E 端到端同一口径**：后端不在线 → 全部端到端用例 skip；
> 后端在线但 `AUTH_USERS` 未配置测试账号 → 仅标题带 `@no-auth` 的用例执行，其余 skip
> （守卫实现见 `e2e/support/guard.ts`，说明见 `docs/runbook.md` 2.4）。

---

## 五、报告位置

| 报告 | 路径 | 生成方式 |
|---|---|---|
| 覆盖率摘要（验收 / 评审问题 / 契约字段） | `reports/coverage-summary.md` · `reports/coverage-summary.json` | `python3 tools/measure_coverage.py` |
| 覆盖率（HTML，本地可浏览） | `reports/coverage/html/index.html` | `pytest --cov-report=html`（可再生，不入库） |
| 覆盖率（XML / Cobertura，供 CI 读取） | `reports/coverage/coverage.xml` | `pytest --cov-report=xml`（可再生，不入库） |
| A/B 测试实测结果 | `reports/ab/ab_report.md` · `ab_report.json` | `ab/run_ab_test.py` |
| 用例执行摘要 | `reports/execution-summary.md` | 每次执行后落盘 |
| 缺陷台账 | `docs/defect-log.md` | 发现缺陷即时登记 |
| 台账漂移校验报告 | 终端输出（不入库） | `python3 tools/check_board_sync.py`（只读脚本；漂移 N>0 时退出码 1） |
| 性能结果 | `reports/performance/` | `pytest -m perf` 产出 JSON（摘要见 `reports/performance/summary.md`） |
| NF-001 响应时间验收结论 | `reports/evidence/NF-001-响应时间验收-2026-12-21.md` | QA 手工汇总（数字全部引自实测产物） |
| 热力图渲染耗时（NF-001 ②） | `reports/performance/s3_heatmap_render.json` | Cypress 用例 `e2e/cypress/e2e/08-heatmap-render.cy.ts` 产出 |

**所有数字必须来自实际执行输出**；未执行的项在报告中写明「待环境就绪后执行」，不填占位数值。

> **压测产物有效性规则**：`reports/performance/*.json` 若本次运行**没有任何成功样本**（全部请求失败），
> 报告会带 `"status": "invalid"` 与 `invalid_reason`，且 `throughput_rps` / 各分位耗时置为 `null`。
> 这类运行**不得**作为压测结果引用或入库 —— 吞吐若按「请求数 ÷ 墙钟」计算，在全失败场景下会退化成
> 「失败请求的除法结果」（例如 500 次失败 / 0.108 秒 ≈ 4639 rps），看似极高实则毫无性能含义。
> 2026-12-05 曾产生过这样一份失真产物，已删除并由脚本改为显式标记无效。

---

## 五·一、NF-001 响应时间验收（2026-12-21）

| # | 验收项 | 判定 | 实测数字 | 产物 |
|---|---|---|---|---|
| ① | 评分计算 **< 1s** | **达标**（Chief 12-21 实测） | 35 次采样，max **69.9 ms**，`ai_degraded=false` | `reports/performance/s1_evaluation_scoring.json` |
| ② | 热力图渲染 **< 3s** | **达标（PASS，本轮 QA 实测）** | 判据 A 5 次采样：min **301.8 ms** / mean **356.1 ms** / p50 **326.7 ms** / p95 **432.7 ms** / max **432.7 ms**，错误 0；判据 B max **208.1 ms** | `reports/performance/s3_heatmap_render.json` |
| ③ | 报告生成 **< 5s** | **不可验收** | 属 **US-007**（本迭代外），无可测对象，本轮不判定 | — |

> **口径**：本地单机开发栈 · 合成数据（SYNTHETIC DATA）· 非生产拓扑；
> **合同性能验收须在交付环境复跑，本地数字不作验收结论**。
> 测量口径与复现命令见 `reports/evidence/NF-001-响应时间验收-2026-12-21.md`。

---

## 六、目录结构

```
07_测试与质量/
├── README.md                  # 本文件
├── pytest.ini                 # pytest 配置与标记（marker）
├── requirements.txt           # 测试依赖
├── conftest.py                # 全局夹具：服务探活、隔离库、HTTP 客户端
├── factories/                 # 测试数据工厂（禁止硬编码测试数据）
│   ├── evaluate_factory.py    #   选址评估请求体
│   ├── auth_factory.py        #   账号 / 令牌
│   └── db_factory.py          #   数据库夹具与清理
├── integration/               # 接口 1/2/3 集成测试
├── contract/                  # 冻结契约与数据一致性断言
├── security/                  # 安全用例集（问题 13/14/15）
├── regression/                # 核心回归用例集（问题 12）
├── performance/               # 性能基线（问题 11）
├── e2e/                       # Cypress 端到端
├── docs/                      # 测试计划、A/B 方案、缺陷台账、执行手册
└── reports/                   # 实测报告输出
```

---

## 七、用例命名与数据规范（遵循 `02_开发规范.md` 6.2 / 6.3）

- **命名**：`test<方法名>_<场景>_<预期结果>()`，例：`test_evaluate_valid_request_returns_200_envelope`。
- **数据**：一律由 `factories/` 工厂方法生成，禁止在用例里硬编码请求体、账号、坐标、时间戳。
- **隔离**：数据库用例使用独立测试库 `aisspro_qa_test`，每次执行前重建；不触碰开发库 `aisspro`。
- **注释**：中文注释，说明「断言什么」「为什么」，不写废话。

---

## 八、测试产物与证据留存策略（2026-12-05 决定）

> 背景：V5 首个提交（`57004d9`）把 6 张 Cypress 失败截图（≈3.2 MB 二进制）带进了版本库，
> 第二个提交（`c079b57`）已把它们移出索引并补上忽略规则。本节固化后续口径。

| 产物类型 | 处置 | 规则 |
|---|---|---|
| Cypress `screenshots/` `videos/` `downloads/` | **不入库** | 由 `e2e/.gitignore` 挡掉；本地排查用，仓库不留二进制 |
| pytest 缓存 / `.coverage` / `coverage/` HTML·XML | **不入库** | 根 `.gitignore` 已覆盖；可再生产物 |
| 失败证据 | **入库（文本化）** | 以「可复现用例 + 文本证据条目」留证，不以二进制截图留证 |
| 覆盖率实测报告 | **入库** | `reports/coverage-summary.*`、`reports/execution-summary.md`（由 `tools/measure_coverage.py` 落盘） |
| 压测产物（全失败运行） | **不入库** | 报告带 `status: invalid` 标记；失真的吞吐/分位一律置 `null`，不得作为压测结果引用 |

### 8.1 关于历史中已存在的 6 张失败截图

1. **当前 HEAD 已不再跟踪**：`git ls-files` 无 `screenshots/` 条目，`e2e/.gitignore` 第 8 行 `cypress/screenshots/` 生效；
   `git check-ignore -v` 可复核。
2. **内容核验（已逐张查看）**：仅本地 Vite 登录页（`http://localhost:5173/login`）、测试账号 `qa_tester`、
   密码掩码、断言失败高亮与 `POST 500 /api/v1/auth/login` 报错。**不含 JWT / token 明文 / 公司名称 /
   合同金额 / 个人信息**，不构成公开范围问题。
3. **不做历史重写**：清除这 6 个 blob 需再次 `filter-branch` + `force-push`。依据团队规约，force-push 属
   「一次性例外」，仅为 ≈3.2 MB 非敏感二进制重写历史，收益不抵风险（临近里程碑、27 提交历史已净化过两轮）。
   **待 Chief 确认后归档，不再变更。**
4. **文本化留证**：失败上下文、根因、复现命令见 `reports/evidence/D-004-e2e-login-failure.md`。

### 8.2 新增产物留存的硬性要求

- 新增用例目录时，**同步在同目录补 `.gitignore`**，禁止运行产物进入索引；
- 提交前自查本目录内有无 `screenshots/` `videos/` `node_modules/` `.pytest_cache/` `__pycache__/` 残留；
- 需要留证时用文本（Markdown / JSON / 日志摘要），二进制一律只留本地。

### 8.3 A/B harness 修订来源（留痕）

| 项 | 内容 |
|---|---|
| 修订提交 | **`4ecc5ce`**（文件 `ab/run_ab_test.py`）：规则基线饱和函数由硬截断改为严格单调递增 |
| 修订原因 | 基线臂 `competition` 维度 124/600 唯一值、43% 并列得 0 分，污染 Top-K 排序指标 —— harness 缺陷，非指标挑选 |
| 归属 | 该提交由 A3 会话产生，但**文件在 A5 专属目录**；按「目录归属看文件在谁的专属目录」的团队规则，**内容保留、归属权退回 A5**，后续修改以 A5 名义提交 |
| 留痕 | 完整修订记录见 `docs/accuracy-ab-plan.md` 第五节（含 5.0 修订记录表）；Top-10 重合度**新旧值并列保留**（0.00 事前登记基线 / 0.10 修正版基线），门槛与判定口径均未调整 |
