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

## 二、一键启动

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
用户名：admin
口令：  dev_only_change_me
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
http://localhost:3000     # Grafana，默认 admin / dev_only_change_me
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
| `docker compose up` 报端口占用 | 本机 A1/A3 的 dev server 占 8000 / 5173 | 改 `.env` 的 `AI_SERVICE_HOST_PORT` / `FRONTEND_HOST_PORT` |
| AI 服务 `/health` 返回 `degraded` | 模型产物未生成 | 镜像构建时已训练；若手工构建请确认 `models/artifacts/model.joblib` 存在 |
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
