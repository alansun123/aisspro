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
| `aisspro/ai:0.1.0` | **构建失败**（见 2.4） | python:3.12-slim |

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

## 二·四、AI 镜像构建失败（阻塞项，需 A3 + Chief 决策）

`docker build -f 08_基础设施/docker/ai.Dockerfile -t aisspro/ai:0.1.0 .` **在构建期训练阶段失败**，
Dockerfile 本身无误（依赖安装、COPY、断言均正常），失败点在 A3 的 `models/train.py` 版本自洽守卫：

```
[择优] 胜出算法：LightGBM（AUC 优先，其次平均 R²）
RuntimeError: 胜出算法为 lightgbm，但冻结版本号 xgb-loc-v1 对应算法 xgboost，二者不自洽。
版本号由看板冻结契约钉死，模型选型变更须报 Chief 批准、登记看板后再同步修改
config.MODEL_VERSION 与 MODEL_VERSION_ALGORITHM
```

### 实测择优数据（容器内，python:3.12-slim）

| 维度 | XGBoost valid R² | LightGBM valid R² |
|---|---|---|
| traffic | 0.9236 | 0.9144 |
| population | 0.7968 | 0.7885 |
| rent | 0.6025 | 0.5824 |
| competition | 0.8698 | 0.8604 |
| visibility | 0.7872 | 0.7726 |
| suitability AUC | **0.9583** | **0.9584** |
| suitability F1 | 0.8938 | 0.8825 |

**关键发现：两者 AUC 相差仅 0.0001（0.9583 vs 0.9584），择优规则为「AUC 优先，其次平均 R²」，
因此胜出算法完全取决于运行环境。**

- 本机 macOS 训练产物 `models/artifacts/metadata.json`：`algorithm = xgboost`（与冻结版本自洽）
- Linux 容器（python:3.12-slim）训练：LightGBM 以 0.0001 的 AUC 优势胜出 → 触发守卫

差异来源应为平台相关的库版本/线程数导致指标在第四位小数上翻转。

### 影响与建议

| 项 | 说明 |
|---|---|
| 影响 | `aisspro/ai:0.1.0` 无法产出 → 全栈 `docker-compose.full.yml` 无法一键起（backend `depends_on: ai-service: service_healthy`） |
| 不属于 | 非 A6 基础设施问题：Dockerfile、构建期训练、产物断言均已按 A3 要求实现 |
| 建议（供 Chief 裁决） | ① 让择优规则在 AUC 差距小于阈值（如 0.005）时改用「平均 R²」或直接固定为契约算法 xgboost，使跨平台可复现；② 或由 Chief 批准把 `MODEL_VERSION` 改为与实际胜出算法一致的版本号并登记看板；③ 期间 CI 的 `build-images` 会在 AI 步骤失败 |
| 临时绕过（不建议） | 调 `--seed`/`--n-samples` 试图让 xgboost 胜出属于操纵模型选型，不应采用 |

---

## 二·五、后端与前端镜像运行时验证（真实输出）

### 后端：启动 + Flyway 迁移

```bash
$ docker run -d --name be-test --network aisspro-net -p 18090:8080 \
    -e POSTGRES_HOST=postgis -e POSTGRES_DB=aisspro -e POSTGRES_USER=aisspro \
    -e POSTGRES_PASSWORD=dev_only_change_me -e REDIS_HOST=redis \
    -e JWT_SECRET=dev_only_change_me_jwt_secret_min_32_bytes \
    aisspro/backend:0.1.0

$ docker ps --filter name=be-test
be-test | Up About a minute (healthy)

$ curl -s http://localhost:18090/actuator/health
{"status":"UP","groups":["liveness","readiness"]}
```

Flyway 日志（节选）：

```
Successfully validated 3 migrations
Creating Schema History table "public"."flyway_schema_history" ...
Migrating schema "public" to version "1 - baseline data layer"
Migrating schema "public" to version "2 - locations"
Migrating schema "public" to version "3 - location scores"
Successfully applied 3 migrations to schema "public", now at version v3
Tomcat started on port 8080 (http) with context path '/'
Started LocationsystemApplication in 2.515 seconds
```

迁移后业务表（`\dt public.*`）：

```
competitors | flyway_schema_history | location_scores | locations
poi_attributes | pois | population_density | rent_samples | spatial_ref_sys
```

> 验证了看板裁决的「唯一建表路径」：A4 的数据层 DDL 以 V1 基线 vendored 进 Flyway，
> 业务表由 V2/V3 创建，数据库中不存在第二条建表路径。

### 前端：非 root 绑定 80 端口 + `/api` 反向代理

```bash
$ docker run -d --name fe-e2e --network aisspro-net -p 15180:80 \
    --cap-add NET_BIND_SERVICE -e API_UPSTREAM=http://be-test:8080 \
    aisspro/frontend:0.1.0

healthz: 200
index:   200
/api/v1 (经前端反代，未带 JWT): 401     # 与直连后端 401 一致 → 反代链路正确
backend direct:                401
```

Nginx 日志含统一格式要求的 `request_id` 与耗时：

```
192.168.65.1 - - [05/Dec/2026:14:19:59 +0800] "GET / HTTP/1.1" 200 570 "-" "curl/8.14.1" "-" request_id=2a15d9039e6a7433873126fa1259588a rt=0.000
```

> **非 root 绑定 80 端口已实测可行**：需 `cap_add: NET_BIND_SERVICE`
> （compose 与 K8s manifest 均已声明）。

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
| 7 | 后端容器启动即退出 | 演示用 `JWT_SECRET=dev_only_change_me_jwt_secret` 仅 29 字节，后端要求 ≥32（HS256） | `.env.example` 与 `docker-compose.full.yml` 默认值改为 `dev_only_change_me_jwt_secret_min_32_bytes`，并加注释说明长度约束 |
| 8 | 验证后端时误判「已启动」 | 宿主机 18080 已被 A2 的 `e2e-backend` 占用，`docker run -p 18080` 因端口冲突只创建未启动，curl 打到的是别人的容器 | 改用 18090 并先 `docker ps` 确认自身容器状态；教训：**验证必须核对容器自身状态，不能只看端口响应** |
| 9 | AI 镜像构建期训练失败 | LightGBM 在 Linux 容器以 0.0001 的 AUC 优势胜出，与冻结版本 `xgb-loc-v1`（xgboost）不自洽，触发 `train.py` 守卫 | **未绕过**，已上报 Chief：需 A3 调整择优规则或 Chief 批准改版本号（详见二·四） |

---

## 六、未完成 / 待办

| 项 | 状态 | 说明 |
|---|---|---|
| AI 镜像 `aisspro/ai:0.1.0` | **已解决（R-1）** | A3 按冻结版本钉死生产算法后构建通过：`AI model build ok`、`model_version=xgb-loc-v1`。本机已重建并入栈，见七 |
| 全栈 `docker compose -f docker-compose.full.yml up -d` | **已验证通过** | 12 服务（3 应用 + `include` 的 9 依赖）全部 healthy；经前端反代登录 + 带 JWT 取列表 200，见七 |
| K8s 服务端校验 | 待测试环境 | 需可用 API Server；离线 YAML 解析已通过 |
| 告警通知渠道 | 未接 | Alertmanager 仅占位 receiver，外发通知属「对外发布」，须报 Chief 决策 |
| `postgres_exporter` / `redis_exporter` | 未部署 | 连接池与 `pg_up` 规则需 exporter 才有数据；下一迭代 |

---

## 七、第二轮验证（2026-12-06 · R-1 解除后全栈闭环 + 前端探针缺陷修复）

### 七·一 AI 镜像（R-1 已解除）

```
$ docker build -f 08_基础设施/docker/ai.Dockerfile -t aisspro/ai:0.1.0 .
  模型版本   : xgb-loc-v1
  AI model build ok
```

镜像属性：`User=10002:10002`，`HEALTHCHECK=curl -fsS http://localhost:8000/health`（curl 会
在 A/AAAA 间回退，故 `localhost` 可用；仅 busybox `wget` 存在 IPv6 解析问题，见七·二）。

### 七·二 前端 HEALTHCHECK 恒定失败（本次新发现并修复）

现象：栈内 `aisspro-frontend-1` 长期 `unhealthy`，探针输出
`wget: can't connect to remote host: Connection refused`，但 nginx 进程正常。

根因（容器内实测）：

```
$ docker exec aisspro-frontend-1 sh -c 'getent hosts localhost; \
    wget -q -O /dev/null http://localhost/healthz;  echo "localhost -> $?"; \
    wget -q -O /dev/null http://127.0.0.1/healthz; echo "127.0.0.1 -> $?"'
::1               localhost  localhost
localhost -> 1        # Connection refused
127.0.0.1 -> 0        # 正常
```

镜像内 busybox `wget` 把 `localhost` 解析为 `::1`，而 nginx 只监听 IPv4 `0.0.0.0:80`
—— 官方 entrypoint 的 `10-listen-on-ipv6-by-default.sh` 在 `20-envsubst-on-templates.sh`
渲染 `default.conf` **之前**运行，拿不到配置文件，因此不会补 `listen [::]:80`。
后果：`docker compose up --wait` 与 K8s 探针会误判前端不健康。

修复：`HEALTHCHECK` 由 `http://localhost/healthz` 改为 `http://127.0.0.1/healthz`
（`08_基础设施/docker/frontend.Dockerfile`，已提交）。**未**改 nginx 监听配置，避免在
无 IPv6 的环境引入 `emerg: bind() failed`。

验证（隔离容器 `fe-hc-verify`，宿主 15190，随后已清理）：

```
healthy (failures=0)
healthz=200   root=200   api(no JWT)=401
```

栈内重建（仅 frontend，`--no-deps`，不动 backend/ai）：

```
$ docker compose -f docker-compose.full.yml -p aisspro up -d --no-deps frontend
aisspro-frontend-1  Up (healthy)  0.0.0.0:5173->80/tcp
```

### 七·三 全栈端到端（12 服务）

> **已过时**：本小节为摘要而非原始输出，且其中的登录凭据、角色与端口（`5173`、角色 `USER`）已被 2026-12-06 的 D-010 整改与 AUTH_USERS 环境注入改变。
> 当前真实输出见 **八、本轮全栈端到端真实输出（2026-12-07）**。

```
$ docker compose -f docker-compose.full.yml -p aisspro ps
ai-service / backend / frontend / postgis / redis / minio / elasticsearch /
airflow-webserver / airflow-postgres / prometheus / grafana   → 全部 running (healthy)

$ curl -s -X POST http://localhost:5173/api/v1/auth/login \
    -H 'Content-Type: application/json' \
    -d '{"username":"admin","password":"dev_only_change_me"}'      # 经前端反代
{"code":200,"data":{"token":"...","roles":["USER"]}}

$ curl -s -o /dev/null -w "%{http_code}\n" \
    -H "Authorization: Bearer $TOKEN" http://localhost:5173/api/v1/locations
200

$ curl -s http://localhost:8000/health
{"status":"healthy","model_version":"xgb-loc-v1","model_loaded":true,
 "training_data_source":"SYNTHETIC"}
```

`docker-compose.full.yml` 通过顶层 `include: docker-compose.yml` 合并依赖栈，
「一键起」能力保持不变（3 应用服务 + 9 依赖服务）。

### 七·四 本轮记录的待裁决项（**未改动**，属鉴权/暴露面）

| 项 | 实测证据 | 影响 | 处置 |
|---|---|---|---|
| `.env` 的 `JWT_SECRET` 仅 29 字节 | `docker compose config` 解析出 backend `JWT_SECRET` 长度 = **29**；而当前运行实例为 42 字节（栈启动时 `.env` 尚为长值） | 现在 `up`/重建 backend 会拿到 29 字节密钥，HS256 要求 ≥32 → 启动或签发失败 | **未改**，按 Chief 指示属产品负责人决策类；建议 `.env` 与 `.env.example` 对齐为 `dev_only_change_me_jwt_secret_min_32_bytes` |
| `.env` 的 `AUTH_USERS` 占位哈希含 `$` | `docker compose config` 产生 **5** 条 `variable is not set` 告警 | 该行未被 `docker-compose.full.yml` 引用（其内置 `$$` 转义的演示账号），但告警噪声会掩盖真实插值问题；若将来改用 `${AUTH_USERS}` 会拿到被破坏的值 | **未改**；建议删除该行或用单引号包裹 |
| 开发栈端口全网可达 | `docker ps` 显示 `0.0.0.0`：6379(Redis 免密，`redis-cli ping` 直接 PONG)、9200、9000-9001、9090、3000、8081、8080、8000、5173 | 同网段可直连无口令 Redis 与全部管理面 | **未改**；建议默认绑 `127.0.0.1`（`HOST_PORT` 侧加 `127.0.0.1:` 前缀）并给 Redis 设口令，属鉴权与暴露面决策 |

---

## 八、本轮全栈端到端真实输出（2026-12-07）

> 补齐说明：本节为**原始输出**，取代 七·三 的摘要。口令不写入本文档，
> 由 `.env` 的 `AUTH_USERS`（BCrypt 哈希）决定。

### 8.1 `docker compose ps`（真实输出，11 个常驻服务全部 healthy）

```
$ docker compose -f docker-compose.full.yml -p aisspro ps
NAME                          IMAGE                                                  SERVICE             STATUS                  PORTS
aisspro-ai-service-1          aisspro/ai:0.1.0                                       ai-service          Up 16 hours (healthy)  127.0.0.1:8000->8000/tcp
aisspro-airflow-postgres-1    postgres:15-alpine                                     airflow-postgres    Up 16 hours (healthy)  5432/tcp
aisspro-airflow-webserver-1   apache/airflow:2.10.5-python3.12                       airflow-webserver   Up 20 hours (healthy)  127.0.0.1:8081->8080/tcp
aisspro-backend-1             aisspro/backend:0.1.0                                  backend             Up 16 hours (healthy)  127.0.0.1:8080->8080/tcp
aisspro-elasticsearch-1       docker.elastic.co/elasticsearch/elasticsearch:8.17.3   elasticsearch       Up 20 hours (healthy)  127.0.0.1:9200->9200/tcp
aisspro-frontend-1            aisspro/frontend:0.1.0                                 frontend            Up 16 hours (healthy)  127.0.0.1:15173->80/tcp
aisspro-grafana-1             grafana/grafana:11.4.0                                 grafana             Up 20 hours (healthy)  127.0.0.1:3000->3000/tcp
aisspro-minio-1               pgsty/silo:RELEASE.2026-11-12T00-00-00Z                minio               Up 20 hours (healthy)  127.0.0.1:9000-9001->9000-9001/tcp
aisspro-postgis-1             postgis/postgis:15-3.4                                 postgis             Up 17 hours (healthy)  127.0.0.1:5432->5432/tcp
aisspro-prometheus-1          prom/prometheus:v3.1.0                                 prometheus          Up 20 hours (healthy)  127.0.0.1:9090->9090/tcp
aisspro-redis-1               redis:7.4-alpine                                        redis               Up 20 hours (healthy)  127.0.0.1:6379->6379/tcp
```

第 12 个服务 `airflow-init` 为一次性初始化容器（`Exited`），不计入常驻健康数。
**全部端口均绑定 `127.0.0.1`**（D-010 安全加固后），前端容器对外固定 `15173`。

### 8.2 鉴权（经前端反代 `127.0.0.1:15173`）

```
$ curl -s -X POST http://127.0.0.1:15173/api/v1/auth/login \
    -H 'Content-Type: application/json' -d "{\"username\":\"admin\",\"password\":\"$ADMIN_PASSWORD\"}"
{"code": 200, "message": "操作成功", "roles": ["ADMIN"]}

$ curl -s -X POST http://127.0.0.1:15173/api/v1/auth/login \
    -H 'Content-Type: application/json' -d "{\"username\":\"viewer\",\"password\":\"$VIEWER_PASSWORD\"}"
{"code": 200, "message": "操作成功", "roles": ["USER"]}

$ curl -s -X POST http://127.0.0.1:15173/api/v1/auth/login \
    -H 'Content-Type: application/json' -d '{"username":"admin","password":"__wrong__"}'
{"code": 3001, "message": "用户名或密码错误"}
```

说明：compose 已不再内置任何账号，`AUTH_USERS` 由 `.env` 注入；
错误口令返回「用户名或密码错误」而非「未认证或凭证已失效」，证明 D-009 未复发
（请求路径为单一 `/api/v1`）。

### 8.3 业务链路

```
$ curl -s -o /dev/null -w "%{http_code}\n" \
    -H "Authorization: Bearer $TOKEN" http://127.0.0.1:15173/api/v1/locations
200

$ curl -s -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
    -d '{"brand_type":"咖啡","longitude":121.4737,"latitude":31.2304,"radius_m":1000,"budget_per_sqm":120}' \
    http://127.0.0.1:15173/api/v1/locations/evaluate
code=200 candidates=20
```

### 8.4 健康检查

```
$ curl -s http://127.0.0.1:8080/actuator/health
{"status":"UP","groups":["liveness","readiness"]}

$ curl -s http://127.0.0.1:8000/health
{"status":"healthy","service":"aisspro-ai-scoring","model_version":"xgb-loc-v1",
 "model_loaded":true,"training_data_source":"SYNTHETIC"}
```

### 8.5 D-007 运行态（泄露面）

```
$ docker logs aisspro-backend-1 2>&1 | grep -c "==> Parameters"   → 0
$ docker logs aisspro-backend-1 2>&1 | grep -cE "1[3-9][0-9]{9}"  → 0
$ docker logs aisspro-backend-1 2>&1 | grep -c " DEBUG "          → 0
```

### 8.6 本节未覆盖的已知缺口（不在本次补齐范围）

- `qa-backend` / `qa-backend-degraded` / `qa-backend-ratelimit` 仍绑 `0.0.0.0:18081/18082/18083`，
  宿主 LAN `192.168.31.246` 实测可达 —— 属 ② 类暴露面，容器属 A5，未改动。
