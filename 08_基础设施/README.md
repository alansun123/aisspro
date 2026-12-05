# AISSPRO 基础设施（A6 DevOps）

> AI智能选址系统 · 切片 V0（本地依赖环境）+ 切片 V6（全栈交付与 CI/CD）
> 负责人：@DevOps（A6）· 契约与端口约定以 `00_项目管理/03_协同看板.md` 为准

---

## 一、职责边界

| 项 | 说明 |
|---|---|
| 职责 | CI/CD 流水线设计与维护、容器化交付、K8s 编排、监控告警、基础设施即代码、日志规范落地 |
| 专属目录 | `08_基础设施/`（唯一可写）＋ `.github/workflows/`（CI 配置，唯一目录外写入授权） |
| 不做的事 | 不修改业务代码（`03_`~`07_` 只读）、不操作生产数据、不向公网暴露端口、不配置真实域名与证书、不推送镜像仓库 |
| 上报路径 | 遇到阻塞/决策点先报 Chief，由 Chief 裁决（见「八·决策与审批权限」） |

---

## 二、产出索引

### 切片 V0 —— 本地依赖环境

| 路径 | 说明 |
|---|---|
| `docker/docker-compose.yml` | 依赖服务编排：PostgreSQL 15 + PostGIS 3.4、Redis 7、MinIO 兼容对象存储、Elasticsearch 8、Airflow、Prometheus、Grafana（**不含**三个应用） |
| `docker/.env.example` | 环境变量模板（端口、口令、镜像版本）；实际 `.env` 已被 `.gitignore` 排除 |
| `docker/prometheus/prometheus.yml` | Prometheus 主配置（抓取目标 + 规则文件挂载） |
| `../monitoring/prometheus/alerts.yml` | 告警规则**唯一事实来源**（本地与 K8s 挂载同一份，见「监控」小节） |

### 切片 V6 —— 全栈交付

| 路径 | 说明 |
|---|---|
| `docker/backend.Dockerfile` | Spring Boot 3 后端镜像：maven 多阶段构建 → JRE 17 运行时，非 root、无密钥、含 healthcheck |
| `docker/frontend.Dockerfile` | Vue3 前端镜像：Node 22 构建 → Nginx 静态托管 + `/api` 反代，非 root、无密钥、含 healthcheck |
| `docker/ai.Dockerfile` | FastAPI AI 评分服务镜像：python:3.12-slim，非 root、无密钥、含 healthcheck |
| `docker/*.Dockerfile.dockerignore` | 构建上下文裁剪（仓库根为上下文时排除 `node_modules`/`target`/`01_合同与需求` 等） |
| `docker/docker-compose.full.yml` | 全栈一键起：依赖服务 + 后端 + AI + 前端 |
| `docker/nginx/nginx.conf` | 前端 Nginx 主配置（日志格式与后端对齐，含 `request_id`） |
| `docker/nginx/default.conf.template` | 前端 Nginx server 片段模板（`API_UPSTREAM` 由 envsubst 渲染） |
| `../.github/workflows/ci.yml` | CI 流水线：Lint → 单元测试 → 集成测试 → 构建镜像 → 镜像自检（Java 步骤走 maven 容器，凭据走 CI Secrets） |
| `kubernetes/` | 各服务 Deployment + Service + ConfigMap + HPA + 资源 limits + Ingress + ServiceMonitor/PrometheusRule |
| `kubernetes/README.md` | K8s 清单说明与部署步骤 |
| `monitoring/prometheus/alerts.yml` | Prometheus 告警规则（CPU / 内存 / API 延迟 / 错误率 / DB 连接池，5 组 20 条） |
| `monitoring/grafana/dashboards/aisspro-overview.json` | Grafana 仪表盘 JSON（14 个面板） |
| `monitoring/README.md` | 监控指标、告警阈值与处置 runbook |
| `terraform/` | 测试环境基础设施骨架（VPC / 子网 / K8s 集群 / 节点池） |
| `terraform/README.md` | Terraform 使用说明 |
| `docs/demo-runbook.md` | **对外演示手册**：一键启动、健康自检、接口自检、演示动线、常见问题 |
| `docs/logging-spec.md` | 日志格式规范落地说明 |
| `docs/verification-log.md` | 本机实跑验证记录（原始输出留档） |

---

## 三、一键启动命令

### 3.1 切片 V0：本地依赖环境

```bash
cd 08_基础设施/docker
cp .env.example .env            # 按需改端口与开发口令；.env 不入库
docker compose up -d            # 后台起依赖
docker compose ps               # 查看状态（验收要求贴出真实输出）
```

停止与清理：

```bash
docker compose down             # 停止容器，保留数据卷
docker compose down -v          # 同时删除数据卷（会清空本地开发数据）
```

> 所有镜像均使用**固定版本号**，不使用 `latest` tag。口令为**仅供本地开发**的弱口令，
> 通过 `.env` 占位注入；任何环境下都不得使用这些口令。

### 3.2 切片 V6：三应用镜像构建

> **构建上下文 = 仓库根目录**。Dockerfile 位于 `08_基础设施/docker/`，而应用源码在
> 其他 Agent 的目录；Docker BuildKit 不允许读取构建上下文之外的文件
> （以应用目录为上下文会直接报 `additional privileges requested`），
> 因此统一以仓库根为上下文、Dockerfile 路径写在上下文之内。
> 上下文裁剪见 `docker/*.Dockerfile.dockerignore`。

```bash
# 在仓库根目录执行
docker build -f 08_基础设施/docker/backend.Dockerfile  -t aisspro/backend:0.1.0 .
docker build -f 08_基础设施/docker/frontend.Dockerfile -t aisspro/frontend:0.1.0 .
docker build -f 08_基础设施/docker/ai.Dockerfile       -t aisspro/ai:0.1.0 .
```

> 后端构建走 `maven:3.9-eclipse-temurin-17` 容器，**本机无需安装 JDK/Maven**。
> AI 镜像在**构建期**用固定种子的 SYNTHETIC 数据训练模型（模型二进制不入库）。

### 3.3 切片 V6：全栈一键起（对外可演示产物）

```bash
cd 08_基础设施/docker
cp .env.example .env            # 首次运行
docker compose -f docker-compose.full.yml up -d --build
docker compose -f docker-compose.full.yml ps
```

完整演示步骤见 `docs/demo-runbook.md`（含接口自检命令、演示动线与常见问题）。

---

## 四、端口表

### 4.1 依赖服务（切片 V0）

| 服务 | 容器内端口 | 宿主机端口 | 用途 | 健康检查 |
|---|---|---|---|---|
| PostgreSQL 15 + PostGIS 3.4 | 5432 | 5432 | 业务库 + 空间数据 | `pg_isready` |
| Redis 7 | 6379 | 6379 | 缓存 / 会话 / 限流计数 | `redis-cli ping` |
| 对象存储（MinIO 兼容） | 9000 | 9000 | 对象存储（S3 兼容） | `mc ready local` |
| 对象存储控制台 | 9001 | 9001 | 管理台 | — |
| Elasticsearch 8 | 9200 | 9200 | POI 检索 | `/_cluster/health` |
| Airflow 元数据库 | 5432 | **不映射** | Airflow 元数据（容器内网可达） | `pg_isready` |
| Airflow Webserver | 8080 | 8081 | DAG 编排控制台 | `/_health` |
| Prometheus | 9090 | 9090 | 指标采集 | `/-/healthy` |
| Grafana | 3000 | 3000 | 可视化与仪表盘 | `/api/health` |

### 4.2 应用服务（切片 V6，全栈编排时生效）

| 服务 | 容器内端口 | 宿主机端口 | 健康检查路径 | 运行用户 |
|---|---|---|---|---|
| 后端 Backend（Spring Boot 3） | 8080 | 8080 | `GET /actuator/health` | uid 10001 `app` |
| AI 评分服务（FastAPI） | 8000 | 8000 | `GET /health` | uid 10002 `aisspro` |
| 前端 Frontend（Nginx） | 80 | 5173 | `GET /healthz` | uid 101 `nginx` |

> 宿主机端口全部可通过 `.env` 覆盖（`POSTGRES_HOST_PORT` 等）。
> 本机若已有开发服务占用 8000 / 5173（A1/A3 的本地 dev server），请在 `.env` 中改端口，
> 避免 `docker compose up` 因端口占用失败。

---

## 五、CI 触发方式

流水线定义：`.github/workflows/ci.yml`（由 A6 DevOps 维护）。

| 触发条件 | 行为 |
|---|---|
| `push` 到 `develop` | 全量执行：Lint → 单元测试 → 集成测试 → 构建镜像 → 镜像自检 |
| `push` 到 `main` | 全量执行（镜像仅构建不推送） |
| `pull_request` 指向 `develop` / `main` | 全量执行，镜像仅构建不推送 |
| 手动触发（`workflow_dispatch`） | 支持，可选择是否跳过集成测试 |

阶段顺序与实现：

1. **Lint** —— 前端 ESLint + Prettier；后端 maven 容器 `verify -DskipTests`；AI Python Black/isort/flake8
2. **单元测试** —— 后端 `mvn test`（maven 容器）、前端 `vitest run`、AI `pytest`、数据工程 `pytest`
3. **集成测试** —— 由 PostGIS + Redis 组成的 `services:` 容器组提供依赖
4. **构建镜像** —— `docker/build-push-action`，构建不推送（推送属对外发布，须 Chief 决策）
5. **镜像自检** —— 校验非 root / 含 healthcheck / 不含明文密钥（AWS AKIA、私钥、GitHub PAT 特征）

凭据策略：仓库内**不出现任何密钥**。镜像仓库等凭据统一走 GitHub **Actions Secrets**
（`CR_PAT`、`VITE_MAPBOX_TOKEN` 等），本机与仓库均不落地明文；
未配置 Secrets 时推送步骤自动跳过，仅构建不推送。

> **Java 步骤一律使用 `maven:3.9-eclipse-temurin-17` 容器**，CI 不安装 JDK。

---

## 六、监控

- 告警规则唯一事实来源：`monitoring/prometheus/alerts.yml`（5 组 20 条）。
  本地 compose 与 K8s 环境**挂载同一份文件**，避免两套阈值漂移。
- 覆盖范围：CPU、内存、API 延迟（P95/P99）、API 错误率、数据库连接池（HikariCP）、可用性。
- Grafana 仪表盘：`monitoring/grafana/dashboards/aisspro-overview.json`（14 个面板）。
- 指标来源、阈值与处置流程：`monitoring/README.md`。

---

## 七、镜像安全基线

| 要求 | 落地方式 | 验证 |
|---|---|---|
| 不使用 `latest` tag | 全部固定版本号；CI 用 `0.1.0-<run_number>` 派生 | ✅ |
| 不把密钥打进镜像 | Dockerfile 内无明文口令；配置走环境变量 / K8s Secret | ✅ |
| 非 root 运行 | 后端 uid 10001 / AI uid 10002 / 前端 uid 101 | ✅ |
| 含 healthcheck | 三个 Dockerfile 均声明 `HEALTHCHECK` | ✅ |
| 契约版本可追溯 | 镜像 LABEL 标注 title / version / vendor | ✅ |

---

## 八、决策与审批权限

自报 Chief、无需逐级上问的事项：Dockerfile 与 compose 编排、镜像版本与基础镜像选择、
K8s manifest 与 HPA 参数、CI 流水线阶段与执行顺序、监控指标与告警阈值、本地环境搭建、
目录与文件组织、依赖版本、文档写法、任务拆分与排期、分支与提交方式、Terraform 骨架、缺陷修复方式。

必须由 Chief 转交产品负责人的 6 类：①密钥/凭据/Token 的获取与对外暴露；
②访问控制与网络暴露面（公网端口、K8s RBAC、网络策略、域名与 SSL 证书）；
③生产环境、真实业务数据、不可逆操作与对外发布（git push、镜像推送、正式部署）；
④付费第三方服务与费用；⑤基础设施相关的安全基线变更；⑥合同、知识产权、法务与合规，及本机系统级软件安装。

---

## 九、验证记录

| 项 | 验证方式 | 结果 |
|---|---|---|
| 依赖服务一键起 | `docker compose up -d` + `docker compose ps` | 见 `docs/verification-log.md` |
| PostgreSQL + PostGIS 可连 | 容器内 `psql` 执行版本与空间扩展查询 | ✅ |
| Redis 可连 | `redis-cli ping` | ✅ |
| 对象存储可用 | `mc ready local` + `/minio/health/live` | ✅ |
| compose 配置有效（V0 / 全栈） | `docker compose config -q` | ✅ |
| 全栈 13 个服务解析正确 | `docker compose -f docker-compose.full.yml config --services` | ✅ |
| 三个应用镜像构建 | `docker compose build` 实跑 | ✅ |
| 镜像无 `latest` tag | 全部固定版本号 | ✅ |
| 镜像不含密钥 | Dockerfile 无明文口令；CI 镜像自检扫描 AKIA/私钥/PAT 特征 | ✅ |
| 镜像非 root | 运行用户 `app` / `aisspro` / `nginx` | ✅ |
| AI 代码风格（CI 同款命令） | `black --check` / `isort --check-only` / `flake8` | ✅ 12 files unchanged，0 issue |
| 前端代码风格（CI 同款命令） | `pnpm lint` / `pnpm format:check` | ✅ 0 error，格式全部通过 |
| 后端可编译（CI 同款容器） | `mvn -B -q compile`（maven 容器） | ✅ |
| K8s 清单语法 | YAML 解析 + `kubectl apply --dry-run=client` | ✅ 9 文件 25 资源 |
| Grafana 仪表盘 JSON | JSON 解析 | ✅ 14 面板 |
| 告警规则 | 解析统计 | ✅ 5 组 20 条 |

> 原始实跑输出留档见 `docs/verification-log.md`。
