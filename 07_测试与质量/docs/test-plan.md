# AISSPRO Sprint 1 · 测试计划（切片 V5）

> 责任人：**A5 QA** ｜ 契约来源：`00_项目管理/03_协同看板.md`「契约冻结」
> 关联：开发规范第六章「测试规范」、评审问题 10 / 11 / 12 / 13 / 14 / 15
> 本计划对着**已冻结契约**编写，用例先于实现落地；**不修改任何生产代码**。

---

## 一、测试目标

| 目标 | 判定标准 |
|---|---|
| 功能正确 | 切片全链路（登录 → 评估 → 地图标注 → 维度图 → 保存方案 → 方案对比）端到端可演示 |
| 契约一致 | 接口 1/2/3 的字段、错误码分段、统一响应体与冻结契约**逐字段**一致 |
| 数据一致 | 表结构、类型、枚举、触发器、空间索引、数据真实性标记与裁决一致 |
| 性能达标 | 单次选址评估 **≤ 5 秒**（合同硬指标） |
| 安全可控 | 鉴权、越权、注入、XSS、限流、审计日志、脱敏均有对应用例且可执行 |
| 缺陷可追溯 | 每个缺陷有编号、等级、责任人、复现步骤与状态 |

---

## 二、测试范围

### 2.1 在范围内（本迭代）

| # | 对象 | 说明 |
|---|---|---|
| 1 | 接口 1 `POST /api/v1/locations/evaluate` | 正常路径、权重自定义、参数非法（4xxx）、越权（3xxx）、AI 降级 |
| 2 | 接口 2 `POST /api/v1/ai/score` | 5 维输出、权重归一化、错误码分段、模型版本一致性 |
| 3 | 接口 3 `GET /api/v1/data/poi` | 半径查询、分页、`data_source` 标注、地址脱敏 |
| 4 | 统一响应体 | `code / message / data / pagination / timestamp` 与错误码分段 |
| 5 | 三张冻结表 | 类型、约束、触发器、索引、幂等性、枚举取值域 |
| 6 | 坐标纠偏 | WGS84 / GCJ-02 / BD-09 互转 |
| 7 | 端到端 | Cypress 全链路 |
| 8 | 性能 | ≤5s、100 并发、1000 点位批量 |
| 9 | 安全 | JWT、越权、SQL 注入、XSS、限流、审计日志、脱敏 |
| 10 | 回归 | 核心回归用例集 |

### 2.2 不在范围内（已记录，不计入本轮缺陷）

| # | 事项 | 原因 |
|---|---|---|
| 1 | 报告多格式导出（Word / PDF） | 看板标注「延后 · 本迭代外」（评审问题 5） |
| 2 | 数据导出 Excel | 看板标注「延后 · 本迭代外」（评审问题 6） |
| 3 | 移动端适配 | 看板 V4 / 评审问题 4，非本切片验收项 |
| 4 | 真实业务数据准确率对标 | 甲方真实数据未提供（看板 D4），A/B 方案只能用合成数据 |
| 5 | 分布式限流 | A2 本切片用进程内滑动窗口，Redis 分布式限流在 V6 |
| 6 | 第三方付费数据源联调 | 密钥未提供（看板 D2），数据层固定回退 fixture |

---

## 三、测试分层策略

| 层级 | 目录 | 工具 | 范围 | 覆盖率目标 | 执行时机 |
|---|---|---|---|---|---|
| 单元测试 | 各 Agent 自有目录 | JUnit 5 / Vitest / pytest | 类与方法级 | **行覆盖 ≥ 80%** | 提交前 |
| 接口集成 | `integration/` | pytest + httpx | 接口 1/2/3 分支与边界 | **接口覆盖 ≥ 70%** | 每日构建 |
| 契约一致性 | `contract/` | pytest + psycopg2 | 冻结契约逐字段断言 | **冻结字段 100%** | 每日构建 |
| 安全 | `security/` | pytest + httpx | 敏感路径 | **敏感路径 100%** | 每日构建 / 发布前 |
| 回归 | `regression/` | pytest + httpx | 主干链路与契约形状 | **核心回归集全通过** | 每次提交 |
| 端到端 | `e2e/` | Cypress | 核心流程 | **核心流程 100%** | 每周 / 里程碑 |
| 性能 | `performance/` | pytest + httpx（Locust 可选） | 核心接口 | 指标型 | 发布前 |

> **关于「覆盖率 100%」的准确口径**：合同第五条写的是「测试用例覆盖率 100%」，
> 指的是 **验收用例覆盖 100%** —— 每条 P0 验收路径与评审问题 10–15 都有对应用例。
> 代码行覆盖率按上表分层目标执行，两者**分别统计、分别列示**，不混为一谈。

### 3.1 测试金字塔配比

```
        E2E (Cypress)            少量 · 关键路径 · 慢
      ─────────────────────
    集成 / 契约 / 安全 (pytest)  中量 · 接口与数据契约 · 中速
   ───────────────────────────
  单元测试 (各 Agent)            大量 · 方法级 · 快
```

**原则**：能用下层验证的，不放到上层；E2E 只保留跨端契约风险点
（字段名对不上、渲染时机、路由守卫），不重复覆盖分支逻辑。

---

## 四、环境依赖

| 依赖 | 版本 | 用途 | 当前状态 |
|---|---|---|---|
| PostgreSQL 15 + PostGIS 3.4 | 容器 `aisspro-postgis`（端口 **55432**） | 隔离测试库 + 空间索引断言 | ✅ 已就绪 |
| Redis 7 | — | 本切片未使用（缓存为评审问题 3） | — |
| Flyway 10 | 容器 `flyway/flyway:10-alpine` | 隔离库建表（唯一路径） | ✅ 已就绪 |
| Java 17 + Maven | **纯 Docker**（`maven:3.9-eclipse-temurin-17`） | 后端构建与单测 | 按团队决策不装本机 JDK |
| Python 3.12 | pytest 9.2 / httpx 0.29 / psycopg2 2.9 | QA 测试基座 | ✅ 已就绪 |
| Node 18+ | Cypress 13 | 端到端 | 安装中 |
| AI 评分服务 | FastAPI + uvicorn（端口 8000） | 接口 2 | ✅ 已就绪 |
| 后端服务 | Spring Boot（端口 8080） | 接口 1 / 3 | ⬜ 联调中 |

> **端口提示**：本机 PostGIS 映射在 **55432**，而后端 `application.yml` 默认 `POSTGRES_PORT:5432`，
> 启动后端时必须显式指定 `POSTGRES_PORT=55432`，否则连不上库。

---

## 五、测试数据策略

| 规则 | 落地方式 |
|---|---|
| 工厂方法生成，禁止硬编码 | 全部请求体 / 响应体 / 数据库行由 `factories/` 产出 |
| 隔离测试库 | `aisspro_qa_test`，与开发库 `aisspro` 物理分离，用例结束即销毁 |
| 单一建表路径 | 隔离库经 **Flyway** 建表，与生产同一路径（A4 DDL 以 V1 基线 vendored） |
| 可复现 | 合成数据固定种子 20261205，产物标注 `SYNTHETIC DATA` |
| 数据真实性 | 响应 `data_source` 必标 `FIXTURE` / `LIVE`，合成数据不得标 `LIVE` |
| 不触碰生产 | 攻击性验证有回环地址守卫，只允许本地隔离环境 |

---

## 六、用例命名规范

遵循 `02_开发规范.md` 6.2 节 `test<方法名>_<场景>_<预期结果>()`：

| 语言 | 形式 | 示例 |
|---|---|---|
| Python | `test_<方法>_<场景>_<预期>` | `test_evaluate_valid_request_returns_200_envelope` |
| Cypress | `it('test<方法>_<场景>_<预期>')` | `it('test_evaluate_map_shows_candidate_markers')` |

---

## 七、进入 / 退出标准

### 7.1 进入标准（开始执行前必须满足）

| # | 条件 | 校验方式 |
|---|---|---|
| 1 | 契约已冻结且无未决变更 | 看板「契约冻结」章节 |
| 2 | 被测服务已部署到测试环境并可访问 | `/actuator/health`、`/health` 探活 |
| 3 | 隔离测试库可用且可重建 | `docker ps` + Flyway migrate |
| 4 | 测试账号已配置到后端 `AUTH_USERS` | 登录接口返回 200 |
| 5 | 测试依赖已安装 | `pip install -r requirements.txt`、`npm install`（e2e） |
| 6 | 缺陷分级与准入门槛已确认 | `docs/defect-log.md` |

### 7.2 退出标准（判定本轮测试通过）

| # | 条件 | 阈值 |
|---|---|---|
| 1 | 单元覆盖率 | ≥ 80%（各 Agent 自测报告为准） |
| 2 | 集成接口覆盖率 | ≥ 70% |
| 3 | 端到端核心流程 | 100% 通过 |
| 4 | 冻结契约字段覆盖 | 100% |
| 5 | 性能 | 单次评估 p95 与 max 均 ≤ 5 秒 |
| 6 | 致命 / 严重缺陷 | **0 个未关闭** |
| 7 | 一般缺陷 | 未关闭 ≤ 2 个，且均有规避方案 |
| 8 | 契约一致性缺陷 | **0 个未关闭**（契约是本迭代的硬约束） |
| 9 | 安全高危缺陷 | **0 个未关闭** |
| 10 | 报告 | 覆盖率报告与执行摘要已生成并归档 |

### 7.3 缺陷分级与门禁

| 等级 | 定义 | 门禁 |
|---|---|---|
| 致命 | 切片链路不可用 / 数据错误 / 凭据泄露 | 立即阻断，不允许合入 |
| 严重 | 核心接口不符合冻结契约 / 安全高危 | 阻断合入 |
| 一般 | 非核心路径缺陷，有规避方案 | 可带缺陷合入，须登记 |
| 轻微 | 体验类问题 | 不阻断，登记待排期 |

---

## 八、执行与报告

```bash
cd 07_测试与质量
python3 -m pytest -q                                  # 全量
python3 -m pytest -m integration -q                   # 接口集成
python3 -m pytest -m contract -q                      # 契约与数据一致性
python3 -m pytest -m security -q                      # 安全
python3 -m pytest -m regression -q                    # 回归
python3 -m pytest -m perf -q                         # 性能
python3 -m pytest --cov=. --cov-report=xml:reports/coverage/coverage.xml -q

cd e2e && npx cypress run                             # 端到端
```

| 报告 | 位置 |
|---|---|
| 覆盖率（HTML / XML） | `reports/coverage/` |
| 执行摘要 | `reports/execution-summary.md` |
| 性能结果 | `reports/performance/*.json` |
| 缺陷台账 | `docs/defect-log.md` |
| A/B 测试结果 | `reports/ab/` |

> **覆盖率数字必须来自实测输出**，任何未执行的项标注「待环境就绪后执行」，不填占位值。

---

## 九、评审问题对应关系

| 评审问题 | 责任 | 落点 |
|---|---|---|
| 10 · AI 准确率 A/B 测试方法 | QA + AIEngineer | `docs/accuracy-ab-plan.md` |
| 11 · 性能测试场景定义 | QA | `performance/scenarios.md` + `performance/test_performance_sla.py` |
| 12 · 回归测试策略 | QA | `regression/` + 本文件第 3、7 节 |
| 13 · 数据脱敏策略 | Backend + DataEngineer | `security/test_data_masking.py` |
| 14 · API 限流防刷 | Backend | `security/test_rate_limit.py` |
| 15 · 日志审计（导出 / 权限变更） | Backend | `security/test_audit_log.py` |

---

## 十、CI 分层执行口径（2026-12-05 Chief 裁决：qa-test Job 分两层）

> 原则：**「因后端未起而 skip」与「真失败」必须显式区分**；第 1 层不依赖后端运行态，**不得因后端未起而红**。

### 10.1 第 1 层 · CI 必跑（每次 push / PR 必跑）

| 项 | 内容 |
|---|---|
| 用例集合 | `contract/` + `security/`（`-m "contract or security"`），含契约字段与数据一致性断言 |
| 前置依赖 | **仅** PostgreSQL 15 + PostGIS（隔离测试库 `aisspro_qa_test`）与 AI 服务 :8000（可选）；**不依赖后端 8080 运行态** |
| 守卫条件 1 | 后端不可达 → 用例 **skip**（原因写明「待环境就绪后执行：后端未启动」），**禁止 fail** |
| 守卫条件 2 | 隔离测试库不可创建 → **skip**（原因写明「无法创建隔离测试库 aisspro_qa_test」），**禁止 fail** |
| 守卫条件 3 | 第 1 层**不执行** `performance/` 用例（`-m "not perf"`），`status=invalid` 守卫只在第 2 层生效 |
| 守卫条件 4 | 跳过数量须与「环境缺项清单」一致，异常增减须人工确认后方可放行 |
| 通过判据 | **failed = 0**，且 skip 原因全部可归入上述缺项 |
| 当前实测 | `109 passed / 62 skipped / 0 failed`（后端已在线；鉴权用例因测试账号未配置进 `AUTH_USERS` 而 skip，隔离库已能自动 provision、数据库断言真实执行）—— 第 1 层**不受环境阻塞影响** |

### 10.2 第 2 层 · 里程碑前跑（integration + regression + performance + e2e）

| 项 | 内容 |
|---|---|
| 用例集合 | `integration/` + `regression/` + `performance/` + `e2e/`（Cypress 3 规格 / 17 用例） |
| 前置依赖 | CI 内**自起**全栈：`docker-compose.full.yml` → 后端 8080（以 `POSTGRES_DB=aisspro_qa_test` 启动隔离库）+ AI 服务 :8000 + 前端 dev server 5173；**不依赖任何人的本机常驻服务** |
| 触发时机 | `workflow_dispatch` 手动触发 + `main` 合并前（PR 合并门禁） |
| 守卫条件 1 | 后端起不来 → 整层判定为 **blocked**（非 fail），报告写明阻塞原因，**不得记为通过** |
| 守卫条件 2 | `performance/` 命中 `status=invalid`（全部请求失败、无成功样本）→ **fail** 并标记该次运行无效，**不得**引用其耗时/吞吐数字 |
| 守卫条件 3 | 压测前须以隔离库启动后端，并按 `performance/scenarios.md` 调高限流阈值，避免污染开发库 `aisspro` 与误触 3003 |
| 通过判据 | 单次评估 p95 ≤ 5 秒；并发 100 用户错误率 ≤ 1% 且 p95 ≤ 15 秒；E2E 核心流程 100% 通过；**failed = 0** |
| 当前阻塞 | 147 条用例因测试账号未配置进后端 `AUTH_USERS`（142）与 AI 降级/后端日志场景未配置（4）、roles 声明未下发（1）而 skip，**解阻塞点在第 2 层**，第 1 层不受影响。当前第 2 层实测 `11 passed / 86 skipped / 0 failed` |

### 10.3 `qa-test` Job 骨架（供 @DevOps 落入 `.github/workflows/ci.yml`）

> 现状：A6 已交付 `ci.yml`（lint / unit-test / integration-test / build-images / image-audit），
> 但**尚未包含 07_测试与质量 的 QA 套件**。以下为 A5 给出的两层 job 规格，端口与健康端点均已核实。
> 注意：`ci.yml` 属 A6 目录，A5 不代改，请 @DevOps 按此骨架落地。

**第 1 层（qa-test-l1）· 必跑**

```yaml
  qa-test-l1:
    name: QA Gate L1 (contract + security)
    runs-on: ubuntu-latest
    timeout-minutes: 15
    services:
      postgis:
        image: postgis/postgis:15-3.4
        env:
          POSTGRES_DB: aisspro_qa_test
          POSTGRES_USER: aisspro
          POSTGRES_PASSWORD: ci_only_ephemeral_pw
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U aisspro -d aisspro_qa_test"
          --health-interval 10s --health-timeout 5s --health-retries 10
    env:
      AISS_DB_HOST: localhost
      AISS_DB_PORT: "5432"
      AISS_DB_NAME: aisspro_qa_test
      AISS_DB_USER: aisspro
      AISS_DB_PASSWORD: ci_only_ephemeral_pw
      AISS_AI_URL: http://localhost:8000
      AISS_BASE_URL: http://localhost:8080   # 第 1 层故意不启后端
    steps:
      - uses: actions/checkout@v4
      - name: 安装 QA 测试依赖
        working-directory: 07_测试与质量
        run: python -m pip install --upgrade pip && python -m pip install -r requirements.txt
      - name: 第 1 层用例（后端未起时只允许 skip，不允许 fail）
        working-directory: 07_测试与质量
        run: python -m pytest -m "contract or security" -q
```

* 门禁：**pytest 退出码必须为 0**（failed = 0）；skip 全部可归入「后端未起 / 隔离库不可创建 / AI 降级场景未配置」缺项；
* 第 1 层**不启动后端**，因此后端未起只会 skip，不会红。

**第 2 层（qa-test-l2）· 里程碑前跑**

```yaml
  qa-test-l2:
    name: QA Gate L2 (integration + regression + perf + e2e)
    if: github.event_name == 'workflow_dispatch' || github.ref == 'refs/heads/main'
    needs: [qa-test-l1, integration-test]
    runs-on: ubuntu-latest
    timeout-minutes: 45
    env:
      AISS_BASE_URL: http://localhost:8080
      AISS_AI_URL: http://localhost:8000
      AISS_WEB_URL: http://localhost:5173
      VITE_DEMO_AUTH: "false"
    steps:
      - uses: actions/checkout@v4
      - name: 启动全栈（CI 内自起，不依赖任何常驻本机服务）
        working-directory: 08_基础设施/docker
        run: docker compose -f docker-compose.full.yml up -d
      - name: 等待后端与 AI 服务就绪
        run: |
          for i in $(seq 1 60); do
            curl -fsS http://localhost:8080/actuator/health && break || sleep 5
          done
          curl -fsS http://localhost:8000/health
      - name: 安装 QA 测试依赖
        working-directory: 07_测试与质量
        run: python -m pip install --upgrade pip && python -m pip install -r requirements.txt
      - name: 第 2 层用例
        working-directory: 07_测试与质量
        run: python -m pytest -m "integration or regression or perf" -q
      - name: 端到端（Cypress）
        working-directory: 07_测试与质量/e2e
        run: npm ci && npx cypress run
```

**已核实的编排事实**（A5 于 2026-12-05 核对 `08_基础设施/docker/docker-compose.full.yml` 与后端 `application.yml`）：

| 项 | 值 |
|---|---|
| compose 服务名 | `ai-service` / `backend` / `frontend`（另有 `docker-compose.yml` 依赖栈） |
| 端口映射 | `AI_SERVICE_HOST_PORT` 默认 8000、`BACKEND_HOST_PORT` 默认 8080、`FRONTEND_HOST_PORT` 默认 5173（容器内 80） |
| 后端健康端点 | `GET /actuator/health`（`management.endpoints.web.exposure.include: health,info`） |
| AI 健康端点 | `GET /health`（`05_AI模型项目/src/aisspro_ai/app.py`） |
| 隔离库 | 第 2 层压测须以 `POSTGRES_DB=aisspro_qa_test` 启动后端，避免污染开发库 `aisspro` |

> 第 2 层的 `status=invalid` 守卫：全部请求失败且无成功样本时判定该次运行**无效并 fail**，
> 且失真的耗时/吞吐字段一律置 `null`，**不得**被引用为压测结果。
