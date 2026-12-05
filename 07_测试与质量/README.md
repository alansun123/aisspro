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

---

## 二·一、本轮实测结果

> 由 `python3 tools/measure_coverage.py` 实测生成，**无估算值**。

| 指标 | 实测值 | 说明 |
|---|---|---|
| 用例总数 | **251** | pytest 收集（Cypress 另计：3 个规格文件 / 17 个用例） |
| 通过（passed） | **94** | 立即可执行的用例（连续两轮实测一致） |
| 跳过（skipped） | **157** | 依赖后端在线（8080 未启动），已标注「待环境就绪后执行」 |
| 预期失败（xfailed） | **0** | D-001 / D-002 已由 A3 / A4 修复，严格 xfail 标记随之移除 |
| 失败（failed） | **0** | — |
| 验收用例覆盖率 | **100.0%**（72/72） | 合同「测试用例覆盖率 100%」口径 |
| 评审问题覆盖率 | **100.0%**（23/23） | 问题 10 / 11 / 12 / 13 / 14 / 15 |
| 契约字段覆盖率 | **100.0%**（70/70） | 冻结契约逐字段断言 |

**A/B 实测（Track 1，合成数据）**：规则基线 MAE 7.69 vs 模型基线 MAE 3.05，
ΔMAE −4.64，Bootstrap 95% CI [−5.04, −4.26]（不含 0），Wilcoxon p ≈ 0；
**Top-10 候选重合度 0.00** —— 两套方案推荐的点位完全不重叠。
判定：`statistically_significant_below_practical_threshold`（未达预注册的 5 分实用门槛，待 Chief 裁决）。

> **待复核（2026-12-05）**：`Top-10 候选重合度 0.00` 的根因是规则基线用**硬截断**饱和，
> 在 `competition` 维度产生 258 组并列，使排序类指标失真。`ab/run_ab_test.py` 的 harness 修正
> （严格单调饱和基线 `_soft_saturate`）正在并行落地，修正后须**重跑 A/B 并刷新** `reports/ab/ab_report.*`；
> 本节数字以重跑结果为准，判定口径（ΔMAE 95% CI 不含 0、未达 5 分实用门槛）不变。

**当前未关闭缺陷 3 个**：D-004（致命 · 登录字段名不一致 · **阻断验收**）、
D-003（严重 · 3002 不可实现 · **阻断验收** · 待决策）、D-005（轻微 · 前端维度渲染顺序）。
**本轮关闭 2 个**：D-001（A3 `d4ddb05`，模型版本号收敛为唯一来源）、D-002（A4 `1d5d5ac`，境外坐标偏移）。
详见 `docs/defect-log.md`。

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

### 端点与环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `AISS_BASE_URL` | `http://localhost:8080` | 后端服务地址 |
| `AISS_AI_URL` | `http://localhost:8000` | AI 评分服务地址 |
| `AISS_WEB_URL` | `http://localhost:5173` | 前端 dev server（Cypress） |
| `AISS_DB_HOST` / `AISS_DB_PORT` | `127.0.0.1` / `55432` | 本地 PostGIS |
| `AISS_DB_NAME` / `AISS_DB_USER` / `AISS_DB_PASSWORD` | `aisspro_qa_test` / `postgres` / `dev_only_change_me` | **隔离测试库**（QA 自建，与开发库 `aisspro` 分离） |
| `AISS_JWT_SECRET` | 测试专用密钥（≥32 字节） | 仅本地测试使用 |
| `AISS_TEST_USER` / `AISS_TEST_PASSWORD` | 测试账号 | 登录集成测试 |

> 未启动的服务不会被伪造为「通过」：相关用例标记为 `skip`，跳过原因写明「待环境就绪后执行」。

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
| 性能结果 | `reports/performance/` | `pytest -m perf` 产出 JSON |

**所有数字必须来自实际执行输出**；未执行的项在报告中写明「待环境就绪后执行」，不填占位数值。

> **压测产物有效性规则**：`reports/performance/*.json` 若本次运行**没有任何成功样本**（全部请求失败），
> 报告会带 `"status": "invalid"` 与 `invalid_reason`，且 `throughput_rps` / 各分位耗时置为 `null`。
> 这类运行**不得**作为压测结果引用或入库 —— 吞吐若按「请求数 ÷ 墙钟」计算，在全失败场景下会退化成
> 「失败请求的除法结果」（例如 500 次失败 / 0.108 秒 ≈ 4639 rps），看似极高实则毫无性能含义。
> 2026-12-05 曾产生过这样一份失真产物，已删除并由脚本改为显式标记无效。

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
