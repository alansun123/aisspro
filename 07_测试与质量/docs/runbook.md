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
**无需手工建表**。手工复现（口令从 `.env` 读取，**禁止硬编码** —— D-010 整改后旧弱口令已轮换且不回滚）：

```bash
get_env() { grep -E "^$1=" "$PWD/../08_基础设施/docker/.env" | head -1 | cut -d= -f2- \
  | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'\$//"; }

docker run --rm --network container:aisspro-postgis \
  -v "$PWD/../04_后端项目/src/main/resources/db/migration:/flyway/sql" \
  -e FLYWAY_URL="jdbc:postgresql://localhost:5432/aisspro_qa_test" \
  -e FLYWAY_USER="$(get_env POSTGRES_USER)" \
  -e FLYWAY_PASSWORD="$(get_env POSTGRES_PASSWORD)" \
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
| `POSTGRES_PORT` | **自动发现**（`qa_env.py` 从 Docker 探测） | PostGIS 容器由 @DataEngineer 维护，端口会变；写死会整片 error |
| `POSTGRES_DB` | `aisspro_qa_test`（契约用例）/ `aisspro_qa_api`（QA 专用后端） | 联调/压测**绝不能**用开发库 `aisspro` |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | 自动发现 | 本机开发凭据 |
| `JWT_SECRET` | ≥32 字节 | 缺失或过短时应用**启动即失败** |
| `AUTH_USERS` | `username:<BCrypt哈希>[:ROLE]` | 登录账号；省略角色默认 `USER`，未知角色降级 `USER` |
| `AI_SERVICE_URL` | `http://localhost:8000` | AI 评分服务地址 |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | 压测时调高 | 默认 120；**限流安全用例必须对着默认限流实例跑** |

> **角色口径（D-003 方案 B）**：`AUTH_USERS` 里带 `:ADMIN` 的账号可调用
> `DELETE /api/v1/locations/{id}`；`USER` 调用返回 403 / 3002。
> 登录响应会下发 `data.roles`，QA 有专门断言。

生成 BCrypt 哈希（用后端自己的实现）：

```bash
docker run --rm -v "$PWD/../04_后端项目:/w" -w /w maven:3.9-eclipse-temurin-17 \
  mvn -q dependency:build-classpath -Dmdep.outputFile=/tmp/cp.txt
```

或用任意 BCrypt 实现生成 `qa_tester` 的哈希，填入 `AUTH_USERS`。

#### 1.4.1 QA 自建后端实例（推荐：一键把集成/安全/回归/压测全部跑起来）

> 2026-12-05 实测：**自建实例 + 灌入合成 FIXTURE 后，157 条「待环境就绪」用例全部转为真实执行**
> （255 passed / 4 xfailed / 0 failed），并因此发现两个真实缺陷（D-007、D-008）。
> 本节脚本**只在本机运行**，不触碰他人容器（独立容器名 `qa-backend`、独立端口 18081、独立库）。

> **⚠️ 凭据口径（2026-12-06 起强制，@DevOps 已轮换 `POSTGRES_PASSWORD`，不回滚）**
>
> 1. **禁止硬编码数据库口令**。QA 容器曾因沿用旧口令而全部 503（HikariCP 连不上 → 健康检查超时）。
>    口令一律从仓库 `08_基础设施/docker/.env` 读取。
> 2. **禁止依赖宿主端口映射**。PostGIS 容器被重建时端口绑定可能从 `0.0.0.0:5432` 收紧为
>    `127.0.0.1:5432`，此时容器内经 `host.docker.internal` 访问不到（实测健康检查 5s 超时）。
>    QA 后端容器一律 **接入 compose 网络 `aisspro-net`**，用服务别名 `POSTGRES_HOST=postgis`，
>    与团队后端同一条路径，不受宿主端口绑定影响。
>
> 3. **端口必须绑 `127.0.0.1`**。`-p 18081:8080` 等价于 `-p 0.0.0.0:18081:8080`，会把 QA 实例
>    **暴露到局域网**（②类：鉴权/越权/限流/账号安全范畴，产品负责人已关注）。
>    2026-12-13 全栈 12 个容器实测确认：全部绑 `127.0.0.1`（`docker ps --format '{{.Ports}}'` 逐行核对）。
>    QA 实例（18081 / 18082 / 18083）一律写 `-p 127.0.0.1:<端口>:8080`；
>    起实例后必须自查：`docker ps --format '{{.Names}}\t{{.Ports}}'` 与
>    `lsof -nP -iTCP:<端口> -sTCP:LISTEN`（应只见 `127.0.0.1`，无 `0.0.0.0` 或 `*`）。
>
> 4. **`.env` 里的 `AUTH_USERS` 是 docker-compose 转义写法**（BCrypt 哈希中的 `$` 写成 `$$`）。
>    compose 注入容器时会把 `$$` 还原成 `$`，但**直接把 `.env` 的值喂给 `docker run --env-file`
>    不会还原** —— 后端会拿到 `$$2a$$10$...`，Spring 报
>    `Encoded password does not look like BCrypt`，登录一律 401 / 3001
>    （实测 2026-12-13）。**用 `--env-file` 前必须把 `$$` 还原成 `$`。**

```bash
cd 07_测试与质量

# 1) 建 QA 专用库（PostGIS 容器名/端口由 qa_env.py 自动探测）
python3 - <<'PY'
import psycopg2, qa_env
c = psycopg2.connect(host=qa_env.DB_HOST, port=qa_env.DB_PORT, user=qa_env.DB_USER,
                     password=qa_env.DB_PASSWORD, dbname="postgres")
c.autocommit = True
cur = c.cursor()
for s in ('DROP DATABASE IF EXISTS "aisspro_qa_api" WITH (FORCE)',
          'CREATE DATABASE "aisspro_qa_api"'):
    cur.execute(s); print("OK:", s)
PY

# 2) 生成后端容器环境变量 —— 口令从 .env 读取，**不写死**
#    ENV_FILE 用绝对路径：第 4 步会 cd 到别的目录，相对路径会失效
ENV_FILE="$PWD/../08_基础设施/docker/.env"
get_env() { grep -E "^$1=" "$ENV_FILE" | head -1 | cut -d= -f2- \
  | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'\$//"; }

# ⚠️ .env 的 AUTH_USERS 是 compose 转义写法（`$$` 表示字面 `$`）；
#    直接喂 --env-file 必须先还原，否则登录全 401（见上文凭据口径第 4 条）。
AUTH_LINE=$(get_env AUTH_USERS | sed -e 's/\$\$/\$/g')

# 第二账号（`security/test_rate_limit.py` 的「限流主体隔离」用例需要）：
# 本机两个测试账号口令相同（AISS_TEST_PASSWORD_2 == AISS_TEST_PASSWORD），
# 故复用 viewer 的 BCrypt 哈希追加 viewer2 —— **不新增任何凭据材料**。
# 若两个账号口令不同，则不能用此法，须另行生成哈希（严禁硬编码）。
VIEWER_HASH=$(printf '%s' "$AUTH_LINE" | tr ',' '\n' | awk -F: '$1=="viewer"{print $2}')
[ -n "$VIEWER_HASH" ] && AUTH_LINE="$AUTH_LINE,viewer2:${VIEWER_HASH}:USER"

cat > /tmp/aisspro-qa-backend.env <<EOF
SPRING_PROFILES_ACTIVE=local
AUTH_USERS=$AUTH_LINE
JWT_SECRET=$(get_env JWT_SECRET)
POSTGRES_HOST=postgis
POSTGRES_PORT=5432
POSTGRES_DB=aisspro_qa_api
POSTGRES_USER=$(get_env POSTGRES_USER)
POSTGRES_PASSWORD=$(get_env POSTGRES_PASSWORD)
AI_SERVICE_URL=http://ai-service:8000
AI_SERVICE_TIMEOUT_SECONDS=30
RATE_LIMIT_REQUESTS_PER_MINUTE=6000
EOF
chmod 600 /tmp/aisspro-qa-backend.env

# 3) 起后端（Flyway 自建表 → 与生产同一建表路径）
docker rm -f qa-backend 2>/dev/null
docker run -d --name qa-backend --env-file /tmp/aisspro-qa-backend.env \
  --network aisspro-net --add-host=host.docker.internal:host-gateway \
  -p 127.0.0.1:18081:8080 aisspro/backend:0.1.0

# 3.1) 健康校验（必须 200 才继续）
for i in $(seq 1 30); do
  s=$(curl -s -m 3 -o /dev/null -w "%{http_code}" http://localhost:18081/actuator/health)
  [ "$s" = "200" ] && { echo "healthy"; break; }; sleep 2
done

# 4) 灌入 A4 的合成 FIXTURE（POI 1500 + 支撑表），使评估链路有真实候选点位
#    口令走环境变量 DATABASE_URL（不落到命令行参数里）
cd ../06_数据工程
export DATABASE_URL="postgresql://$(get_env POSTGRES_USER):$(get_env POSTGRES_PASSWORD)@127.0.0.1:5432/aisspro_qa_api"
PYTHONPATH=. python3 scripts/load_to_postgis.py --fixtures-dir data/fixtures

# 5) 跑测试（账号与端口见 .qa-local-backend.env）
cd ../07_测试与质量 && source .qa-local-backend.env
python3 -m pytest integration/ contract/ security/ regression/ -q
```

> **限流互斥**：主套件与压测必须**放宽限流**（否则 120 次/分钟会误报 429/3003），
> 而 `security/test_rate_limit.py` 必须对着**默认限流**实例跑 —— 两者需分别重启后端。
>
> 2026-12-13 实测口径：**三个实例并存**，互不影响（全部绑 `127.0.0.1`）：
>
> | 端口 | 容器名 | 限流 | AI 指向 | 用途 |
> |---|---|---|---|---|
> | 18081 | `qa-backend` | 6000/分钟（放宽） | `http://ai-service:8000` | 主套件 + 压测 |
> | 18082 | `qa-backend-degraded` | 6000/分钟 | `http://host.docker.internal:8099`（故障 AI） | 后端侧 AI 降级用例 |
> | 18083 | `qa-backend-rl` | **默认 120/分钟** | `http://ai-service:8000` | `security/test_rate_limit.py` |
>
> 主套件对着 18081 跑时，限流用例因「未触发限流」自动 skip（**不是失败**）；
> 要让它们真正执行，须改指 18083：
>
> ```bash
> AISS_BASE_URL=http://127.0.0.1:18083 AISS_RATE_LIMIT_MAX_REQUESTS=200 \
>   python3 -m pytest security/test_rate_limit.py -q
> ```
>
> **第二账号**：`security/test_rate_limit.py` 的「限流主体隔离」用例需要第二个账号
> （`.qa-local-backend.env` 的 `AISS_TEST_USER_2` / `AISS_TEST_PASSWORD_2`）。
> `.env` 的 `AUTH_USERS` 默认只有 `admin` / `viewer` 两个账号 —— 上面步骤 2 已用
> **viewer 的哈希**追加 `viewer2:<hash>:USER`（本机两个测试账号口令相同），
> **不新增任何凭据材料**；不追加时该用例会 skip（不是失败）。
> 若两个测试账号口令不同，则不能复用哈希，须另行生成（**严禁硬编码**）。
>
> **审计日志运行时断言**还需 `AISS_BACKEND_LOG_FILE` 指向后端日志
> （`docker logs -f qa-backend > /tmp/aisspro-qa-backend.log 2>&1 &`）。
> **注意（2026-12-06 实测踩坑）**：`docker logs -f` 进程会随后端容器重启/重建而**退出**，
> 日志文件随即停止增长；此时 `test_audit_log_is_written_for_sensitive_operation` 会以
> 「未产生 LOCATION_EVALUATE 审计日志」失败（**环境问题，不是产品缺陷**）。
> 跑审计用例前先确认捕获进程存活：`ps aux | grep "[d]ocker logs -f"`；不在就重新拉起。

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

**鉴权守卫（与 pytest 侧口径一致）**

`npx cypress run` 启动时会先在 **Node 侧**探测后端可达性与测试账号配置状态
（`POST /api/v1/auth/login`，实现见 `e2e/support/guard.ts`），据此决定每条用例是**执行**还是 **skip**：

| 探测结果 | 行为 |
|---|---|
| 后端不在线（`/actuator/health` 不可达或 ≥500） | **全部用例 skip** —— 与 pytest 侧 `require_backend` 夹具一致 |
| 后端在线、测试账号已配置 | 全部用例执行 |
| 后端在线、**测试账号未配置**（登录返回 3001 / HTTP 401） | 仅标题带 `@no-auth` 的用例执行，其余 **skip** |

> **为什么是 skip 而不是 fail**：账号未配置是**环境未就绪**，不是产品缺陷。
> 记成 fail 会把环境问题污染成缺陷台账条目；记成 pass 则是伪造通过。
> 守卫**只做 skip 判定，不掩盖真实缺陷** —— 账号配置到位后用例照常执行并暴露真问题。
>
> `@no-auth` 写在 Mocha 用例标题末尾，表示该用例**不需要已配置的测试账号**
> （例如「未登录访问被重定向」「无效口令提示错误」「登录请求体字段名」）。

判定结论会打印到 **Cypress 命令日志**（`[鉴权守卫] ...`）与**终端输出**，便于 CI 日志定位。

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
