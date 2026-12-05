# AISSPRO 测试执行手册（切片 V5）

> 维护人：**A5 QA** ｜ 所有命令均在 `07_测试与质量/` 下执行
> 环境变量默认值见 [`qa_env.py`](../qa_env.py)

---

## 一、环境准备

### 1.1 Python 依赖

```bash
cd /Users/sunqinan/Documents/myworkspace/AISSPRO/07_测试与质量
python3 -m pip install -r requirements.txt
```

### 1.2 隔离测试库（PostGIS + Flyway）

本机 PostGIS 容器：`aisspro-postgis`（镜像 `postgis/postgis:15-3.4`，宿主端口 **55432**）。

```bash
docker ps | grep aisspro-postgis
```

隔离库 `aisspro_qa_test` 由 **Flyway** 自动创建（pytest 会话级夹具负责建库 + 迁移 + 销毁），
**无需手工建表**。手工复现：

```bash
docker run --rm --network container:aisspro-postgis \
  -v "$PWD/../04_后端项目/src/main/resources/db/migration:/flyway/sql" \
  -e FLYWAY_URL="jdbc:postgresql://localhost:5432/aisspro_qa_test" \
  -e FLYWAY_USER=postgres -e FLYWAY_PASSWORD=dev_only_change_me \
  -e FLYWAY_LOCATIONS=filesystem:/flyway/sql \
  flyway/flyway:10-alpine migrate
```

### 1.3 AI 评分服务

```bash
cd ../05_AI模型项目
PYTHONPATH=src ./.venv/bin/python -m aisspro_ai     # http://localhost:8000
curl -s http://localhost:8000/health
```

### 1.4 后端服务

> 本机不装 JDK / Maven，**走 Docker**（团队决策）。

必需环境变量：

| 变量 | 本机取值 | 说明 |
|---|---|---|
| `POSTGRES_PORT` | `55432` | 本机 PostGIS 映射端口（**默认值 5432 连不上**） |
| `POSTGRES_DB` | `aisspro_qa_test` | 联调/压测建议用隔离库 |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | `postgres` / `dev_only_change_me` | 本机开发凭据 |
| `JWT_SECRET` | ≥32 字节 | 缺失或过短时应用**启动即失败** |
| `AUTH_USERS` | `qa_tester:<BCrypt哈希>` | 登录账号（格式 `用户名:哈希,用户名2:哈希`） |
| `AI_SERVICE_URL` | `http://localhost:8000` | AI 评分服务地址 |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | 压测时调高 | 默认 120 |

生成 BCrypt 哈希（用后端自己的实现）：

```bash
docker run --rm -v "$PWD/../04_后端项目:/w" -w /w maven:3.9-eclipse-temurin-17 \
  mvn -q dependency:build-classpath -Dmdep.outputFile=/tmp/cp.txt
```

或用任意 BCrypt 实现生成 `qa_tester` 的哈希，填入 `AUTH_USERS`。

### 1.5 前端 dev server（端到端用）

```bash
cd ../03_前端项目
npx vite --host 127.0.0.1 --port 5173
```

`.env` 需包含：

```
VITE_API_BASE_URL=http://localhost:8080
VITE_DEMO_AUTH=false          # 关闭演示模式，避免掩盖真实鉴权问题
```

---

## 二、日常执行

### 2.1 全量

```bash
cd 07_测试与质量
python3 -m pytest -q
```

### 2.2 分层

| 层 | 命令 | 依赖 |
|---|---|---|
| 契约 / 数据一致性 | `python3 -m pytest -m contract -q` | Docker + PostGIS |
| 接口集成 | `python3 -m pytest -m integration -q` | 后端 + AI |
| 安全 | `python3 -m pytest -m security -q` | 后端 |
| 回归 | `python3 -m pytest -m regression -q` | 后端 |
| 性能 | `python3 -m pytest -m perf -q` | 后端（连隔离库）+ AI |
| 端到端 | `cd e2e && npx cypress run` | 前端 + 后端 + AI |

### 2.3 覆盖率实测

```bash
python3 -m pytest --cov=. --cov-report=term-missing \
  --cov-report=html:reports/coverage/html \
  --cov-report=xml:reports/coverage/coverage.xml -q
```

产物：

| 文件 | 说明 |
|---|---|
| `reports/coverage/html/index.html` | HTML 报告 |
| `reports/coverage/coverage.xml` | Cobertura XML（供 CI 读取） |

> 覆盖率数字**只认工具实测输出**。未执行的层在摘要中标注「待环境就绪后执行」。

### 2.4 端到端

```bash
cd e2e
npm install
npx cypress run                              # 无头
npx cypress open                             # 交互调试
CYPRESS_BASE_URL=http://127.0.0.1:5173 npx cypress run
```

---

## 三、特殊场景

### 3.1 AI 服务降级场景（后端侧）

`integration/test_evaluate_ai_degradation.py` 的后端侧用例需要**后端指向一个故障 AI**：

```bash
# 1) 起一个无模型产物的 AI 实例（返回 503 / 5031）
cd 05_AI模型项目
AI_ARTIFACT_DIR=/tmp/empty_artifacts AI_SERVICE_PORT=8099 \
  PYTHONPATH=src ./.venv/bin/python -m aisspro_ai &

# 2) 让后端指向它
AI_SERVICE_URL=http://localhost:8099 <启动后端>

# 3) 执行
cd 07_测试与质量
AISS_BACKEND_DEGRADED_AI_URL=http://localhost:8080 \
  AISS_DEGRADED_TOKEN=<登录得到的 token> \
  python3 -m pytest integration/test_evaluate_ai_degradation.py -v
```

> AI 侧的真实降级路径（503 + 5031）**无需任何额外配置**，
> 用例会自动启动降级实例执行，已实测通过。

### 3.2 审计日志运行时断言

后端把日志写到文件后：

```bash
AISS_BACKEND_LOG_FILE=/path/to/backend.log python3 -m pytest security/test_audit_log.py -v
```

未设置该变量时，审计用例执行**结构断言**（静态校验 `@Audited` 标注、
字段完整性与参数脱敏），运行时断言自动跳过。

### 3.3 限流用例

默认阈值 120 次/分钟，触发较慢。建议把后端配成 `RATE_LIMIT_REQUESTS_PER_MINUTE=20`：

```bash
AISS_RATE_LIMIT_MAX_REQUESTS=60 python3 -m pytest security/test_rate_limit.py -v
```

### 3.4 批量 1000 点位场景

见 [`performance/scenarios.md`](../performance/scenarios.md) 第二节，
需先向隔离库灌入 1000 条 POI。

### 3.5 A/B 测试（评审问题 10）

```bash
cd ab
../05_AI模型项目/.venv/bin/python run_ab_test.py
```

---

## 四、缺陷上报路径

| 情形 | 动作 |
|---|---|
| 发现问题 | 先写本目录 `docs/defect-log.md`，再同步 `00_项目管理/03_协同看板.md` + @对应 Agent |
| 涉及安全性 / 合规 / 付费 / 不可逆操作 | **先报 Chief**，由 Chief 转产品负责人 |
| 攻击性验证 | 只在本地回环环境执行；`security/conftest.py` 有自动守卫 |
| 需要修改生产代码 | **QA 不改生产代码**，一律通过缺陷单转交 |

---

## 五、常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 用例全部 skip 且提示「后端未启动」 | 后端未运行或端口不对 | `curl http://localhost:8080/actuator/health` |
| 契约用例报「无法创建隔离测试库」 | Docker 未运行 / 容器名不同 | `docker ps`；用 `AISS_POSTGIS_CONTAINER` 覆盖 |
| Flyway 迁移失败 | 迁移目录不可达 | 确认 `04_后端项目/src/main/resources/db/migration` 存在 |
| 端到端报「无法验证 baseUrl」 | 前端 dev server 未启动 | 见 1.5；注意监听地址为 `127.0.0.1` |
| 压测报 429 | 触发限流 | 调高 `RATE_LIMIT_REQUESTS_PER_MINUTE` |
| 压测报「会污染开发库」 | 后端连的是开发库 | 以 `POSTGRES_DB=aisspro_qa_test` 重启后端 |
| 登录一直失败 | 后端 `AUTH_USERS` 未配置 / `JWT_SECRET` 缺失 | 见 1.4 |
