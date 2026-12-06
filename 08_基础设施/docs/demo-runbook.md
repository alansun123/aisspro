# AISSPRO 全栈演示手册（切片 V6 可演示产物）

> 负责人：@DevOps（A6）· 演示链路：选址评估表单 → `POST /api/v1/locations/evaluate` → AI 评分 → 地图标注 + 维度图 → 保存方案
> 契约来源：`00_项目管理/03_协同看板.md`「契约冻结」章节

---

## 一、演示前置条件

| 条件 | 说明 |
|---|---|
| Docker 29 + Compose v5 | 本机已装（实测 29.10.1 / v5.8.1） |
| 端口空闲 | 5432 / 6379 / 9000 / 9001 / 9200 / 8080 / 8081 / 9090 / 3000；**8000 与 5173 若被本机 dev server 占用，改 `.env` 端口** |
| 三个应用已交付 | 后端 V3、AI V2、前端 V4 均已完成并通过各自验收 |
| **合成数据已装载** | Flyway 只建表不灌数，**`pois` 等业务表初始为空**；不装载则评估接口返回 `2002 半径内未找到候选点位`。装载步骤见「二」 |

## 二、装载合成数据（演示前必做，仅首次）

数据由 A4（）的 ETL 管道产出，标注 `data_source=FIXTURE`。

```bash
# 在 06_数据工程/ 下执行；用一次性容器加入 compose 网络，直接连 postgis 服务名
cd 06_数据工程
docker run --rm --network aisspro-net -v "$PWD":/w -w /w \
  -e DATABASE_URL="postgresql://aisspro:${POSTGRES_PASSWORD}@postgis:5432/aisspro" \
  -e REDIS_URL="redis://redis:6379" \
  python:3.12-slim sh -c "pip install -q -r requirements.txt && python scripts/load_to_postgis.py"
```

预期输出（实测）：

```
[IMPORT] 合成数据导入完成（data_source=FIXTURE）
  - pois: 1500 行
  - population_density: 8 行
  - rent_samples: 420 行
  - transport_stations: 160 行
  - competitors: 320 行
```

> 脚本幂等，重复执行安全。Flyway 已建好表时**不要**再让 ETL 建表（不加 `--apply-ddl`），
> 避免与 A2 的冻结 DDL 打架。

## 三、一键启动

```bash
cd 08_基础设施/docker
cp .env.example .env

# 端口冲突时先改 .env：
#   AI_SERVICE_HOST_PORT=18000
#   FRONTEND_HOST_PORT=15173

docker compose -f docker-compose.full.yml up -d --build
docker compose -f docker-compose.full.yml ps
```

首次执行会本地构建三个镜像（后端需拉 Maven 依赖、AI 需训练模型，约 3–8 分钟）。

> **`JWT_SECRET` 必须 ≥ 32 字节**（HS256 最小密钥长度），否则后端启动即失败：
> `java.lang.IllegalStateException: JWT 密钥长度不足 32 字节`。
> compose 与 `.env.example` 已**不再内置任何默认值**（D-010 整改）：必须自行生成后写入 `.env`，
> 生成方式 `openssl rand -hex 32`。留空则后端启动即失败。
>
> **`AUTH_USERS` 的 bcrypt 哈希含 `$`，在 `.env` 中必须把每个 `$` 写成 `$$`**，
> 否则 compose 会把它当变量插值（报 `variable is not set`），后端登录恒 401。
> 已实测：`$$` 转义后容器内拿到的哈希长度与字符完全正确。
> compose 已**不再内置任何演示账号**，本变量必须自行写入 `.env`；
> 留空时后端回落到 `application-local.yml` 的源码默认值。

## 三、验收自检

```bash
cd 08_基础设施/docker

# 1) 全部容器状态与健康状况
docker compose -f docker-compose.full.yml ps

# 2) 后端健康（应返回 {"status":"UP"}）
curl -s http://localhost:8080/actuator/health

# 3) AI 服务健康（应返回 status=healthy, model_loaded=true）
curl -s http://localhost:8000/health

# 4) 前端探活
curl -s http://localhost:5173/healthz

# 5) OpenAPI 文档
open http://localhost:8080/swagger-ui.html
```

## 四、端到端演示脚本

### 步骤 1｜打开前端

```
http://localhost:5173
```

### 步骤 2｜登录

```
用户名与口令由 `.env` 的 `AUTH_USERS` 决定（BCrypt 哈希）。
本地演示账号与角色见 `04_后端项目/README.md` 的演示账号表；
明文口令不写入本仓库任何文件。
```

> 弱开发口令，仅用于本地演示。口令在后端以 **BCrypt 哈希**存储
> （`AUTH_USERS=admin:$2y$10$...`），明文口令不进镜像、不进仓库。

### 步骤 3｜发起选址评估

在「选址评估」页填写（字段名与冻结契约一致）：

| 字段 | 值 |
|---|---|
| brand_type（业态） | `餐饮`（6 值之一：餐饮/零售/咖啡/便利店/服饰/健身） |
| longitude | `121.4737` |
| latitude | `31.2304` |
| radius_m | `500` |
| budget_per_sqm | `800` |
| weights | traffic 0.3 / competition 0.2 / rent 0.2 / population 0.2 / visibility 0.1 |

### 步骤 4｜查看结果

预期返回结构（契约冻结）：

```json
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "evaluation_id": "uuid",
    "candidates": [
      {
        "location_id": 1,
        "name": "候选点位A",
        "longitude": 121.4737,
        "latitude": 31.2304,
        "total_score": 82.5,
        "dimensions": [
          { "code": "traffic", "label": "人流量", "score": 88.0, "weight": 0.3, "contribution": 26.4 }
        ],
        "risk_level": "LOW",
        "data_source": "FIXTURE"
      }
    ],
    "model_version": "xgb-loc-v1",
    "data_freshness": "2026-12-05"
  },
  "timestamp": "..."
}
```

实测要点（本机实跑）：

- 返回候选点数 **20**，按 `total_score` 排序；
- `model_version` = **`xgb-loc-v1`**（冻结契约值，与 AI 服务 `/health` 一致）；
- 每个候选点 `data_source` = **`FIXTURE`**；
- **5 维 `contribution` 之和 = `total_score`**（实测 9.3+7.86+9.77+14.1+3.2 = 44.23），前端维度图应与之一致；
- `risk_level` 取值 `LOW` / `MEDIUM` / `HIGH`。

**演示时必须口头说明**：`data_source` 为 `FIXTURE`，数据为 **SYNTHETIC DATA（合成数据）**，
模型指标不可对标甲方真实业务准确率（甲方真实业务数据尚未提供，见看板 D4）。

### 步骤 5｜地图与维度图

- 地图上标注返回的候选点位（Mapbox）；
- 右侧 ECharts 渲染 5 维评分（traffic / population / rent / competition / visibility）；
- 维度图与 `dimensions[].contribution` 数值一致（贡献度之和 = total_score）。

### 步骤 6｜保存方案

保存到 `locations` 表，并生成 `location_scores` 记录（含 `model_version` 与 `risk_level`）。

### 步骤 7｜监控视图（可选）

```
http://localhost:3000     # Grafana，账号见 .env 的 GRAFANA_ADMIN_USER / GRAFANA_ADMIN_PASSWORD
http://localhost:9090     # Prometheus
```

导入仪表盘：`monitoring/grafana/dashboards/aisspro-overview.json`。

## 五、后端日志核对（验证统一日志格式）

```bash
docker compose -f docker-compose.full.yml logs -f backend | head -30
```

预期格式：

```
[2026-12-05 13:42:11.482] [INFO] [location.service] [admin] [req-9f2c1a7b] 选址评估完成…
```

## 六、演示常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| `docker compose up` 报端口占用 | 本机 A1/A3 的 dev server 占 8000 / 5173 | 改 `.env` 的 `AI_SERVICE_HOST_PORT` / `FRONTEND_HOST_PORT`；前端容器对外固定 `127.0.0.1:15173`，与宿主 vite dev 的 5173 不冲突 |
| 后端启动报「JWT 密钥长度不足 32 字节」 | `.env` 未设置 `JWT_SECRET`（compose 已无默认值） | `openssl rand -hex 32` 生成后写入 `.env` |
| compose 告警 `variable is not set` | `.env` 里 `AUTH_USERS` 的 bcrypt 哈希含未转义的 `$` | 把每个 `$` 写成 `$$` |
| 评估接口返回 `2002 半径内未找到候选点位` | 合成数据未装载，`pois` 表为空 | 按「二」装载数据；或把半径调大、中心点改到数据密集区 |
| AI 服务 `/health` 返回 `degraded`| | 模型产物未生成 | 镜像构建时已训练；若手工构建请确认 `models/artifacts/model.joblib` 存在 |
| 后端启动报连不上数据库 | PostGIS 未就绪 | `docker compose ps` 确认 `postgis` 为 healthy（Flyway 会自动重试） |
| 前端 `/api` 返回 502 | 后端未启动或 `API_UPSTREAM` 未解析 | 确认 `backend` 容器 healthy；compose 已用服务名 `http://backend:8080` |
| 前端容器起不来（bind 80 失败） | 缺少 `NET_BIND_SERVICE` | compose 已声明 `cap_add`；K8s 侧见 `kubernetes/frontend.yaml` |

## 七、停止与清理

```bash
# 停止（保留数据）
docker compose -f docker-compose.full.yml down

# 停止并删除数据卷（会清空本地开发数据）
docker compose -f docker-compose.full.yml down -v
```
