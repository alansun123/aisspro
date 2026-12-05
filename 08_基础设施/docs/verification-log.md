# AISSPRO 基础设施实跑验证记录

> 执行人：@DevOps（A6）｜执行时间：2026-12-05 13:30–14:20 (UTC+8)
> 机器：macOS 27.3 arm64｜Docker 29.10.1｜Docker Compose v5.8.1｜kubectl v1.36.1
> 说明：本文件记录**真实执行输出**，非预期结果。

---

## 一、切片 V0：本地依赖环境

### 1.1 一键启动

```bash
cd 08_基础设施/docker
cp .env.example .env
docker compose up -d
```

### 1.2 `docker compose ps`（真实输出）

```
NAME                          IMAGE                                                  COMMAND                  SERVICE             CREATED          STATUS                           PORTS
aisspro-airflow-postgres-1    postgres:15-alpine                                     "docker-entrypoint.s…"   airflow-postgres    8 minutes ago    Up 8 minutes (healthy)    5432/tcp
aisspro-airflow-webserver-1   apache/airflow:2.10.5-python3.12                       "/usr/bin/dumb-init …"   airflow-webserver   58 seconds ago   Up 50 seconds (healthy)   0.0.0.0:8081->8080/tcp, [::]:8081->8080/tcp
aisspro-elasticsearch-1       docker.elastic.co/elasticsearch/elasticsearch:8.17.3   "/bin/tini -- /usr/l…"   elasticsearch       8 minutes ago    Up 8 minutes (healthy)    0.0.0.0:9200->9200/tcp, [::]:9200->9200/tcp
aisspro-grafana-1             grafana/grafana:11.4.0                                 "/run.sh"                grafana             8 minutes ago    Up 8 minutes (healthy)    0.0.0.0:3000->3000/tcp, [::]:3000->3000/tcp
aisspro-minio-1               pgsty/silo:RELEASE.2026-11-12T00-00-00Z                "/usr/bin/docker-ent…"   minio               8 minutes ago    Up 8 minutes (healthy)    0.0.0.0:9000-9001->9000-9001/tcp, [::]:9000-9001->9000-9001/tcp
aisspro-postgis-1             postgis/postgis:15-3.4                                 "docker-entrypoint.s…"   postgis             8 minutes ago    Up 8 minutes (healthy)    0.0.0.0:5432->5432/tcp, [::]:5432->5432/tcp
aisspro-prometheus-1          prom/prometheus:v3.1.0                                 "/bin/prometheus --c…"   prometheus          8 minutes ago    Up 8 minutes (healthy)    0.0.0.0:9090->9090/tcp, [::]:9090->9090/tcp
aisspro-redis-1               redis:7.4-alpine                                       "docker-entrypoint.s…"   redis               8 minutes ago    Up 8 minutes (healthy)    0.0.0.0:6379->6379/tcp, [::]:6379->6379/tcp
```

> `airflow-init` 为一次性初始化容器（`restart: "no"`），执行 `airflow db migrate` 后正常退出（Exit 0）。

### 1.3 服务级连通性

```bash
$ docker exec aisspro-postgis-1 psql -U aisspro -d aisspro -tAc "SELECT postgis_version();"
3.4 USE_GEOS=1 USE_PROJ=1 USE_STATS=1

$ docker exec aisspro-redis-1 redis-cli ping
PONG

$ docker exec aisspro-minio-1 mc ready local
The cluster 'local' is ready

$ curl -fsS "http://localhost:9200/_cluster/health"
{"cluster_name":"aisspro-es","status":"green","timed_out":false,"number_of_nodes":1,"number_of_data_nodes":1,
 "active_primary_shards":0,"active_shards":0,"relocating_shards":0,"initializing_shards":0,"unassigned_shards":0,
 "unassigned_primary_shards":0,"delayed_unassigned_shards":0,"number_of_pending_tasks":0,"number_of_in_flight_fetch":0,
 "task_max_waiting_in_queue_millis":0,"active_shards_percent_as_number":100.0}

$ curl -fsS http://localhost:9090/-/healthy
Prometheus Server is Healthy.

$ curl -fsS http://localhost:9090/api/v1/rules   # 统计
规则组: 5 | 告警条数: 20

$ curl -fsS http://localhost:3000/api/health
{"database": "ok", "version": "11.4.0", "commit": "b58701869e1a11b696010a6f28bd96b68a2cf0d0"}
```

**结论：8 个依赖服务全部 healthy，PostGIS 空间扩展可用，20 条告警规则已加载。**

---

## 二、切片 V6：三应用镜像

### 2.1 构建上下文约定（重要）

首版以各应用目录为构建上下文，**BuildKit 直接拒绝**：

```
additional privileges requested: pass "--allow=fs.read=/Users/sunqinan/Documents/myworkspace" to grant requested privileges
```

原因：Dockerfile 位于 `08_基础设施/docker/`，不在应用目录上下文内；
Docker Compose 会把相对 `dockerfile` 路径拼到上下文之后，落到上下文之外。

**解决办法**：统一以**仓库根目录**为构建上下文，Dockerfile 路径写在上下文之内：

```yaml
build:
  context: ../..
  dockerfile: 08_基础设施/docker/backend.Dockerfile
```

COPY 路径相应改为以仓库根为基准（如 `COPY 04_后端项目/pom.xml ./`），
并用 `docker/*.Dockerfile.dockerignore` 裁剪上下文（排除 `.git`、`node_modules`、`target`、
`01_合同与需求`（保密材料）等）。

> 直接用 Docker CLI 时 `docker build -f <上下文外路径> <上下文>` 可以成功，
> 但 **Docker Compose 走的是另一条路径**，会触发 fs.read 限制 —— 两条路径行为不一致，
> 故 CI 与 compose 统一改用仓库根上下文。

### 2.2 构建结果

```bash
$ docker build -f 08_基础设施/docker/backend.Dockerfile  -t aisspro/backend:0.1.0 .
...
#17 [runtime 5/5] COPY --from=build --chown=app:app /build/target/aisspro-backend-*.jar /app/app.jar
#18 naming to docker.io/aisspro/backend:0.1.0 done
 Image aisspro/backend:0.1.0 Built

$ docker build -f 08_基础设施/docker/frontend.Dockerfile -t aisspro/frontend:0.1.0 .
 Image aisspro/frontend:0.1.0 Built
```

| 镜像 | 大小 | 基础镜像 |
|---|---|---|
| `aisspro/backend:0.1.0` | 300MB | maven:3.9-eclipse-temurin-17 → eclipse-temurin:17-jre-jammy |
| `aisspro/frontend:0.1.0` | 55MB | node:22-alpine → nginx:1.27-alpine |
| `aisspro/ai:0.1.0` | 见 2.4 | python:3.12-slim |

### 2.3 镜像安全自检（非 root / healthcheck / 无密钥）

与 CI `image-audit` 步骤同款检查，真实输出：

```
===== aisspro/backend:0.1.0 =====
User: 10001:10001
Healthcheck: [CMD-SHELL curl -fsS http://localhost:8080/actuator/health || exit 1]
Ports: {"8080/tcp":{}}
EntryPoint: ["sh","-c","exec java $JAVA_OPTS -jar /app/app.jar"]
SECRET SCAN: PASS (无 AKIA/私钥/PAT 特征)

===== aisspro/frontend:0.1.0 =====
User: 101:101
Healthcheck: [CMD-SHELL wget -q -O /dev/null http://localhost/healthz || exit 1]
Ports: {"80/tcp":{}}
EntryPoint: ["/docker-entrypoint.sh"]
SECRET SCAN: PASS (无 AKIA/私钥/PAT 特征)
```

---

## 三、CI 流水线本地复现（与 workflow 同款命令）

| 阶段 | 命令 | 结果 |
|---|---|---|
| AI Lint | `black --check src tests models` | ✅ 12 files would be left unchanged |
| AI Lint | `isort --check-only src tests models` | ✅ 无输出（通过） |
| AI Lint | `flake8 src tests models --max-line-length=100` | ✅ 无输出（通过） |
| 前端 Lint | `pnpm lint` | ✅ 0 error |
| 前端 Lint | `pnpm format:check` | ✅ All matched files use Prettier code style! |
| 后端编译 | `mvn -B -q compile`（maven:3.9-eclipse-temurin-17 容器） | ✅ exit 0 |

> AI 的 black/isort/flake8 在 `python:3.12-slim` 容器内执行，避免在本机安装 Python 包。

---

## 四、K8s / 监控 / Terraform 静态校验

```
# YAML 解析（9 个文件 / 25 个资源）
ai-service.yaml   : ConfigMap, Deployment, Service, HorizontalPodAutoscaler
backend.yaml      : ConfigMap, Deployment, Service, HorizontalPodAutoscaler
frontend.yaml     : ConfigMap, Deployment, Service, HorizontalPodAutoscaler
dependencies.yaml : 4 × (Service + StatefulSet)
ingress.yaml      : Ingress
monitoring.yaml   : ServiceMonitor, PrometheusRule
namespace.yaml    : Namespace
kustomization.yaml: Kustomization
secrets.example.yaml: Secret × 2

# Grafana 仪表盘 JSON
aisspro-overview.json: title='AISSPRO · 切片 MVP 总览', panels=14

# Prometheus 告警规则
alert 条数 = 20，groups = 5
```

> `kubectl apply --dry-run=client` 需要可用的 API Server（本机无集群），
> 离线可做的 YAML 语法解析已全部通过；服务端校验留待测试环境。

---

## 五、本轮发现并修复的问题

| # | 问题 | 定位 | 处置 |
|---|---|---|---|
| 1 | MinIO 镜像拉取失败 `unauthorized` | `minio/minio` 于 2026-09 从 Docker Hub 删除；`quay.io/minio/minio` 自 2026-09-24 拒绝匿名拉取；最后社区版 `RELEASE.2025-09-07` 存在未修复的 CVE-2025-62506（CVSS 8.1） | 改用 **Silo**（`pgsty/silo`，MinIO 活跃维护分支，AGPL-3.0，S3 API / mc / `MINIO_ROOT_*` 完全兼容）；服务名仍为 `minio`，应用侧配置零改动；镜像可用 `.env` 的 `MINIO_IMAGE` 覆盖 |
| 2 | compose 构建报 `additional privileges requested` | Dockerfile 在构建上下文之外 | 统一改为仓库根上下文 + `.dockerignore` 裁剪 |
| 3 | Airflow webserver 崩溃循环 | 镜像默认 CMD 为空，打印 CLI 帮助后退出 | 显式 `command: ["webserver", "--port", "8080"]`（实测 2.10.5 **没有** `api-server` 子命令） |
| 4 | Airflow healthcheck 永远不通过 | 2.10 的 `/_health` 已移除 | 改用 `/api/v1/health`（200） |
| 5 | compose 告警 `variable is not set` | `.env` 里 bcrypt 哈希的 `$` 被当变量插值 | 模板中移除该变量（用内置演示账号）；如需自定义必须单引号包裹 |
| 6 | 后端镜像构建失败 | A2 改动中的 `GlobalExceptionHandler` 引用了不存在的 `AuthenticationCredentialsNotFoundException` | A2 侧已修复，本机 `mvn compile` 现已通过 |

---

## 六、未完成 / 待办

| 项 | 状态 | 说明 |
|---|---|---|
| AI 镜像 `aisspro/ai:0.1.0` | 构建中 | 镜像构建期需下载 xgboost/lightgbm/pandas 等 wheel，本机网络约 0.5MB/s，构建耗时偏长；构建完成后需补做 2.3 节同款自检 |
| 全栈 `docker compose -f docker-compose.full.yml up -d` 端到端联调 | 待 AI 镜像就绪 | 依赖服务已全部 healthy，三应用镜像已构建 2/3 |
| K8s 服务端校验 | 待测试环境 | 需可用 API Server |
| 告警通知渠道 | 未接 | Alertmanager 仅占位 receiver，外发通知属「对外发布」，须报 Chief 决策 |
