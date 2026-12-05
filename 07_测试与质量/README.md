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
| 用例总数 | **251** | pytest 收集 + Cypress（5 个 E2E 用例文件） |
| 通过（passed） | **92** | 立即可执行的用例 |
| 跳过（skipped） | **157** | 依赖后端在线，已标注「待环境就绪后执行」 |
| 预期失败（xfailed） | **2** | D-001 / D-002，已登记缺陷并绑定修复方 |
| 失败（failed） | **0** | — |
| 验收用例覆盖率 | **100.0%**（72/72） | 合同「测试用例覆盖率 100%」口径 |
| 评审问题覆盖率 | **100.0%**（23/23） | 问题 10 / 11 / 12 / 13 / 14 / 15 |
| 契约字段覆盖率 | **100.0%**（70/70） | 冻结契约逐字段断言 |

**A/B 实测（Track 1，合成数据）**：规则基线 MAE 7.69 vs 模型基线 MAE 3.05，
ΔMAE −4.64，Bootstrap 95% CI [−5.04, −4.26]（不含 0），Wilcoxon p ≈ 0；
**Top-10 候选重合度 0.00** —— 两套方案推荐的点位完全不重叠。
判定：`statistically_significant_below_practical_threshold`（未达预注册的 5 分实用门槛，待 Chief 裁决）。

**当前未关闭缺陷 5 个**：D-004（致命 · 登录字段名不一致）、D-003（严重 · 3002 不可实现）、
D-001（一般 · 模型版本号漂移）、D-002 / D-005（轻微）。详见 `docs/defect-log.md`。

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
