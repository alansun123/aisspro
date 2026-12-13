# AISSPRO 后端项目（04_后端项目）

> **A2 Backend Agent 工作区** · Spring Boot 3 + Java 17 业务服务与 API
> 契约来源：`00_项目管理/03_协同看板.md`「契约冻结」章节（逐字段对齐，不得单方面变更）

---

## 一、职责与边界

| 项 | 内容 |
|---|---|
| **角色** | AISSPRO「AI智能选址系统」后端业务服务（垂直切片 V3） |
| **负责** | 工程骨架、Flyway 迁移、选址评估编排、POI 查询、方案保存与查询、统一响应体与错误码、JWT 鉴权、限流、审计日志、脱敏、OpenAPI 文档、单元测试 |
| **不负责** | 前端代码（`03_前端项目/`）、AI 模型（`05_AI模型项目/`）、数据采集与 ETL（`06_数据工程/`）、测试用例与验收（`07_测试与质量/`）、容器编排与 CI（`08_基础设施/`） |
| **唯一可写目录** | `04_后端项目/`（本目录及其子树） |
| **禁止** | `git push` / `git checkout` / `git switch` / `git merge` / `git rebase` / `git reset --hard` / `git add -A` / `git add .` / 提交密钥 / `DROP TABLE` |

---

## 二、技术栈

| 组件 | 版本 | 说明 |
|---|---|---|
| Spring Boot | 3.3.5 | Web / Validation / Security / AOP / Actuator |
| Java | 17 | 记录类型与 `List.of` 等语法糖 |
| MyBatis Plus | 3.5.9 | `mybatis-plus-spring-boot3-starter`，`@TableLogic` 逻辑删除 |
| Flyway | 10.20.1（Boot 托管 10.10.0） | `flyway-core` + `flyway-database-postgresql` |
| PostgreSQL | 15 + PostGIS 3.4 | 驱动 `postgresql`，由 A4 的 `pois.geom` 生成列提供空间能力 |
| springdoc-openapi | 2.6.0 | `springdoc-openapi-starter-webmvc-ui` |
| JJWT | 0.12.6 | `jjwt-api` + `jjwt-impl` + `jjwt-jackson`，HS256 |
| Lombok | 托管版本 | 编译期 |
| JUnit 5 / Mockito | Boot 托管 | `spring-boot-starter-test` |
| JaCoCo | 0.8.12 | 核心逻辑行覆盖率 ≥ 80%（`mvn verify` 实测，不估算） |

> **本机无 JDK / Maven**：编译与测试一律走 Docker（见第五节）。禁止擅自 `brew install`。

---

## 三、切片 V3 产出索引

### 3.1 接口清单

| 方法 | 路径 | 说明 | 权限（D-003 角色声明） |
|---|---|---|---|
| `POST` | `/api/v1/auth/login` | 账号登录换 JWT（BCrypt 校验），响应下发 `roles` | 匿名 |
| `POST` | `/api/v1/locations/evaluate` | **接口 1** 选址评估：入参校验 → PostGIS 半径查询 → AI 评分 → 合并维度与权重 → 落库 `location_scores` → 返回 `candidates` | ADMIN / USER |
| `POST` | `/api/v1/locations` | 保存选址方案（写入 `locations`，自然键幂等 upsert） | ADMIN / USER |
| `GET` | `/api/v1/locations` | **方案列表**（分页 + `keyword` 模糊搜索，元素内嵌 `latest_score`），供「保存方案 → 方案对比」 | ADMIN / USER |
| `GET` | `/api/v1/locations/{id}` | 查询选址方案详情（含最新评分） | ADMIN / USER |
| `DELETE` | `/api/v1/locations/{id}` | **逻辑删除（软删）**方案，返回删除前快照 | **仅 ADMIN**（USER → 403 / 3002） |
| `GET` | `/api/v1/data/poi` | **接口 3** POI 半径查询（封装 A4 的 `pois_within_radius`） | ADMIN / USER |
| `GET` | `/actuator/health` | 健康检查（供 @DevOps 探活） | 匿名 |
| `GET` | `/v3/api-docs` | springdoc 运行时 OpenAPI | JWT |

> 角色由登录凭据映射（`AUTH_USERS` 的第三段），JWT 载荷携带 `roles` 声明；
> 鉴权在 Service 层用 `@PreAuthorize` 表达，越权统一抛 `ErrorCode.FORBIDDEN(3002)`。
> 详见「四·二 角色与权限」与「六·一 可运行环境 / 角色账号 / 3002 复现」。

### 3.2 代码结构

```
04_后端项目/
├── pom.xml
├── Dockerfile
├── .dockerignore
├── README.md
├── docs/
│   ├── openapi.yaml                     # 接口文档（OpenAPI 3.0.3，与实现逐字段对齐）
│   └── ai-service-contract.md           # 与 @AIEngineer 的 AI 评分服务契约（请求/响应/错误码/降级约定）
├── src/main/java/com/xiangmeng/locationsystem/
│   ├── LocationsystemApplication.java
│   ├── common/
│   │   ├── api/ApiResponse.java         # 统一响应体 {code,message,data,pagination,timestamp}
│   │   ├── api/PageResult.java
│   │   ├── exception/ErrorCode.java     # 错误码分段 1xxx/2xxx/3xxx/4xxx/5xxx
│   │   ├── exception/BusinessException.java
│   │   ├── exception/GlobalExceptionHandler.java
│   │   └── util/                        # MaskingUtils / WeightNormalizer / GeoUtils
│   ├── config/                          # Security / Jwt / RateLimit / OpenApi / MyBatisPlus / RestClient
│   ├── security/                        # JwtService / RateLimiter / AuthController / 鉴权入口
│   ├── audit/                           # @Audited 注解 + AuditAspect（敏感操作审计日志）
│   ├── ai/                              # AiScoringClient + AI 契约 DTO
│   └── location/                        # 实体 / Mapper / Service / Controller / DTO
├── src/main/resources/
│   ├── application.yml / application-local.yml
│   └── db/migration/
│       ├── V1__baseline_data_layer.sql   # A4 数据层 DDL 原样 vendored（唯一建表路径）
│       ├── V2__locations.sql             # 业务表 locations
│       └── V3__location_scores.sql       # 业务表 location_scores
└── src/test/java/com/xiangmeng/locationsystem/
    └── ...                               # JUnit 5 + Mockito 单元测试
```

### 3.3 文档

| 文档 | 说明 |
|---|---|
| `docs/openapi.yaml` | 后端对外接口的 OpenAPI 3.0.3 契约（含统一响应体、错误码、鉴权方案） |
| `docs/ai-service-contract.md` | 后端 ↔ AI 评分服务的调用契约与降级约定（接口 2） |

---

## 四、Flyway 迁移清单

数据库中**任何一张表只经 Flyway 一条路径创建**（看板「表结构归属与建表路径」裁决）。

| 版本 | 文件 | 内容 | 表归属 |
|---|---|---|---|
| V1 | `V1__baseline_data_layer.sql` | 原样 vendored A4 `06_数据工程/db/ddl/001~005`（扩展 + `aisspro_set_updated_at()` + `pois` / `poi_attributes` + `population_density` / `rent_samples` / `transport_stations` / `competitors` + GiST 索引 + 半径函数） | **A4**（数据层） |
| V2 | `V2__locations.sql` | `locations`（冻结 9 字段）+ `brand_type` 6 值 CHECK + `updated_at` 触发器 + 索引（含自然键唯一索引 `uk_locations_natural`） | **A2**（业务表） |
| V3 | `V3__location_scores.sql` | `location_scores`（冻结 10 字段，维度 JSONB）+ `risk_level` 3 值 CHECK + `updated_at` 触发器 + 索引 | **A2**（业务表） |

迁移脚本约定：

- **禁止 `DROP TABLE`**，一律逻辑删除（`is_deleted boolean`）。
- 类型逐字对齐 A4 DDL：`is_deleted` 用 `boolean`，`created_at/updated_at` 用 `timestamptz`，
  `id` 为 `bigint GENERATED ALWAYS AS IDENTITY`，`pois.geom` 为 `geography(Point,4326)` GENERATED STORED。
- `locations` / `location_scores` 同样挂 A4 的 `aisspro_set_updated_at()` 触发器。
- 索引命名 `idx_<表名>_<字段名>`，唯一索引 `uk_<表名>_<字段名>`。
- 半径查询一律调用 A4 的 `pois_within_radius(...)` / `pois_within_500m` / `pois_within_1km` / `pois_within_3km`
  等函数，后端不另写 POI 空间查询。

### 枚举取值域（看板裁决）

| 字段 | 取值域 | 实现方 |
|---|---|---|
| `locations.brand_type` | `餐饮` `零售` `咖啡` `便利店` `服饰` `健身`（6 值） | A2 建 CHECK |
| `pois.category` | `餐饮` `零售` `医疗` `教育` `交通` `办公` `休闲娱乐` `居住`（8 值） | A4 建 CHECK（V1 vendored） |
| `location_scores.risk_level` | `LOW` `MEDIUM` `HIGH` | A2 建 CHECK |
| `pois.source` | `AMAP` `BAIDU` `NBS` `FIXTURE` | A4 建 CHECK（V1 vendored） |

> `pois.category`（竞品/POI 业态）与 `locations.brand_type`（待选址品牌业态）是**两个不同字段，不共用枚举**。

### 迁移实测记录（2026-12-05，PostgreSQL 15 + PostGIS 3.4 容器）

三个迁移脚本在真实 PostGIS 容器中按序执行**全部成功**（`ON_ERROR_STOP=1`，退出码 0），并做了正负向验证：

| 验证项 | 结果 |
|---|---|
| `locations` 字段数 | **9 个**，与冻结契约一致，无增无减 |
| `location_scores` 字段数 | **10 个**，与冻结契约一致，无增无减 |
| 类型一致性 | `is_deleted boolean DEFAULT false`；`created_at/updated_at timestamptz`；`dimensions jsonb`；`total_score numeric(5,2)` |
| 空间索引 | `idx_pois_geom ON pois USING GIST (geom)`（来自 A4 基线） |
| `updated_at` 触发器 | UPDATE 后自动刷新（`aisspro_set_updated_at()`） |
| A4 半径函数 | `pois_within_radius(...)` 返回 `data_source=FIXTURE` 与 `distance_m` |
| 后端特征查询 | `poi_count=1` / `rent_per_sqm=760.00` / `population_density=18300` 全部取到 |
| JSONB 维度写入 | 写入后可原样读回（`[{"code":"traffic",...}]`） |
| 负向：`brand_type='服饰专卖'` | ❌ 被 `ck_locations_brand_type` 拒绝 |
| 负向：`risk_level='CRITICAL'` | ❌ 被 `ck_location_scores_risk_level` 拒绝 |
| 负向：`total_score=150` | ❌ 被 `ck_location_scores_total_score` 拒绝 |
| 负向：自然键重复 | ❌ 被 `uk_locations_natural` 拒绝 |
| 负向：`location_id=99999` | ❌ 被外键 `location_scores_location_id_fkey` 拒绝 |

> 复现命令见下方第五节；测试库容器为一次性容器，验证后已清理，未留下任何数据。


---

## 四·一、接口行为要点（前端对接须知）

1. **方案幂等**：保存方案与评估候选共用自然键「名称 + 坐标 + 业态」。
   同名同坐标同业态视为**同一方案**（数据库唯一索引 `uk_locations_natural` 兜底），
   保存时执行 upsert 而不是新增；不同名称的方案可并存于同一坐标，支持方案对比（US-025）。
2. **坐标精度**：写入库前统一保留 **6 位小数**（`GeoUtils`），
   保证自然键的精确匹配；坐标系为 **WGS84**。
3. **POI 查询分页**：分页在内存中完成，单次最多拉取 `POI_MAX_FETCH`（默认 2000）条；
   `pagination.total` 为本次拉取到的总量。查询参数按契约为 snake_case（`radius_m`）。
4. **权重归一化**：用户可只传部分权重，未指定维度取默认值；
   5 个维度归一化后权重之和**严格等于 1.0**（与 AI 侧算法逐行对齐，见
   `docs/ai-service-contract.md` 第二节）。
5. **AI 不可用**：`POST /api/v1/locations/evaluate` 返回 `code=5002` / HTTP 503，
   **不返回任何未经 AI 评分的候选点位**，也不落库评分记录；前端应提示用户重试。
6. **数据真实性**：候选点位的 `data_source` 取自 POI 来源系统映射（`FIXTURE` / `LIVE`），
   本迭代恒为 `FIXTURE`（合成数据）。

---

## 四·二、角色与权限（D-003 裁决落地）

### 角色模型

产品负责人 2026-12-05 裁决「方案 B —— JWT 角色声明 + `@PreAuthorize`」：冻结表结构不动、
**不新增角色表**，角色由登录凭据映射并随登录响应下发，来源可追溯。

| 环节 | 实现 |
|---|---|
| 角色取值 | `ADMIN` / `USER`（`JwtService.CLAIM_ROLES = "roles"`） |
| 角色来源 | 环境变量 `AUTH_USERS`，格式 `username:bcryptHash[:ROLE]`；省略 `ROLE` 默认 `USER`；**未知角色一律降级为 `USER`**（防配置写错导致越权） |
| 下发方式 | 登录响应 `data.roles` + JWT 载荷 `roles` 声明，二者一致 |
| 鉴权位置 | Service 层 `@PreAuthorize`（`SecurityConfig` 已开 `@EnableMethodSecurity`） |
| 越权表现 | `AccessDeniedException` → 全局异常处理器 → HTTP **403** + `code=3002`「无权访问该资源」 |
| 未认证表现 | HTTP **401** + `code=3001`（不进入方法体） |

### 端点权限矩阵

| 端点 | ADMIN | USER | 说明 |
|---|:---:|:---:|---|
| `POST /api/v1/locations/evaluate` | ✅ | ✅ | 评估编排 |
| `POST /api/v1/locations` | ✅ | ✅ | 保存方案 |
| `GET /api/v1/locations` | ✅ | ✅ | 方案列表（全量视图，见下） |
| `GET /api/v1/locations/{id}` | ✅ | ✅ | 方案详情 |
| `GET /api/v1/data/poi` | ✅ | ✅ | POI 查询 |
| `DELETE /api/v1/locations/{id}` | ✅ | ❌ **3002** | 破坏性操作，仅管理员 |

**为什么删除收敛到 ADMIN**：本期**不交付资源级归属**（`locations` 冻结 9 字段中没有归属人字段，
落地须走正式契约变更申请并与甲方规格对齐）。没有归属信息时，普通用户无法证明某个方案归自己所有，
因此把破坏性删除收敛到管理员，作为本期唯一可稳定复现的 3002 场景。

**为什么列表不对 USER 设限**：详情接口 `GET /api/v1/locations/{id}` 本就对 USER 开放，
列表再单独设限只是「半数保护」；列表是「保存方案 → 方案对比」（US-025 / US-024）的数据来源，
对 USER 设限会直接切断前端演示链路。故列表与详情保持同一权限口径（全量视图）。

> **给 @A1 / @A5 的操作口径**：前端「方案列表 → 取消收藏」这条链路请使用 **ADMIN 账号**登录
> （本地 `local` profile 的演示账号 `admin` 即 ADMIN；A5 联调环境见「四·三 · 1·一」），
> 否则点「取消收藏」会得到 403 / 3002 —— 这是预期行为，不是缺陷。

### 令牌缺角色声明的处理

令牌未携带 `roles` 声明（例如上线前签发的旧令牌）→ 鉴权上下文无任何 `ROLE_*` 权限 →
一律按越权处理（3002），**不做「只登录不授权」的放行**。

### DELETE 软删语义

| 项 | 行为 |
|---|---|
| 删除方式 | **逻辑删除（软删）**：MyBatis-Plus `@TableLogic` → `UPDATE locations SET is_deleted = true` |
| 数据行 | **保留**，不物理删除，便于审计与追溯 |
| `updated_at` | 由数据库触发器 `aisspro_set_updated_at()` 刷新为删除时刻 |
| 详情 / 列表 | 删除后不再返回该方案（`GET /api/v1/locations/{id}` → 404 / `code=2001`） |
| `location_scores` | **不删除**，作为评估历史留痕保留 |
| 响应体 | `data` 为**删除前的方案快照**（含 `latest_score`） |

---

## 四·三、可运行环境 / 角色账号配置 / 3002 复现（Docker）

### 1. 起一个可运行环境（一条龙：PostGIS + 后端）

```bash
cd AISSPRO   # 仓库根 —— 后端镜像的构建上下文必须是仓库根，不是 04_后端项目/

# 1) 起数据库（PostGIS 3.4，密码仅供本地演示）
docker network create aisspro-e2e
docker run -d --name aisspro-pg --network aisspro-e2e \
  -e POSTGRES_PASSWORD=dev_only_change_me -e POSTGRES_DB=aisspro \
  postgis/postgis:15-3.4

# 2) 构建后端镜像（SSOT = 08_基础设施/docker/backend.Dockerfile）
docker build -f 08_基础设施/docker/backend.Dockerfile -t aisspro-backend:test .

# 3) 起后端（Flyway 自动执行 V1~V3 迁移）
docker run -d --name aisspro-backend --network aisspro-e2e -p 8080:8080 \
  -e POSTGRES_HOST=aisspro-pg -e POSTGRES_DB=aisspro -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=dev_only_change_me \
  -e JWT_SECRET=local-demo-only-secret-key-0123456789-abcdef \
  -e 'AUTH_USERS=admin:$2a$10$VaqGntRArWWqegoshlllpOG1F9MmnMssWMiy/TuKpWcvZmI4Xa0Vm:ADMIN,viewer:$2a$10$wwfp1FBxlDb7T4LLuNMj8.k9f/J.2TzOoBf.EJbhEHSXJEaNjoTgy:USER' \
  -e AI_SERVICE_URL=http://host.docker.internal:8000 \
  aisspro-backend:test

# 4) 探活
curl -s http://127.0.0.1:8080/actuator/health
```

> 不想连 AI 服务也可以只验证鉴权链路（登录 / 列表 / 删除）；评估接口在 AI 不可达时按约定返回
> `code=5002` / HTTP 503，**不返回假数据**。

### 1·一、A5 联调环境（A5 的 `qa_env.py` 口径）

A5 的安全 / 集成用例是**自签令牌**（用 `AISS_JWT_SECRET` 签 HS256），因此后端启动时的
`JWT_SECRET` **必须与 A5 的 `AISS_JWT_SECRET` 完全一致**，否则所有用例都会拿到 401。
以下变量与 A5 `qa_env.py` 的默认值一一对应：

```bash
cd 04_后端项目
docker run --rm --name aisspro-backend-qa -p 8080:8080 \
  -e SPRING_PROFILES_ACTIVE=local \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=55432 \
  -e POSTGRES_DB=aisspro_qa_test -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=dev_only_change_me \
  -e JWT_SECRET=aisspro-qa-local-only-test-secret-key-0123456789 \
  -e 'AUTH_USERS=qa_tester:$2y$10$niLUjV8uNy6aHHzmYVV7x.JMFoETqoZOG5jI3b9uFQNAq5I80bw8q:ADMIN,qa_tester_b:$2y$10$Hrrf5jJUBjd3za/kyaIt4uIWkpq4lDx5gziyZ8HmHLt7zU0HoM/8y:USER' \
  -e AI_SERVICE_URL=http://host.docker.internal:8000 \
  -v "$PWD":/w -w /w maven:3.9-eclipse-temurin-17 \
  mvn -q spring-boot:run
```

- 演示账号与 A5 的 `qa_env.py` 对齐：账号 `qa_tester`（ADMIN）、`qa_tester_b`（USER）；
  **明文口令不写入本仓库**，取用方式见本地 `.env` / 运行栈 `AUTH_USERS`
  （上表只给 BCrypt 哈希）；
- **角色映射**：`qa_tester` → **ADMIN**（前端 E2E 的「取消收藏」走 `DELETE`，该接口仅 ADMIN 可用），
  `qa_tester_b` → **USER**（用于复现 3002 越权路径）；
  A5 自签令牌若要调 `DELETE /api/v1/locations/{id}`，`roles` 需为 `["ADMIN"]`；
- 后端启动后 `GET /actuator/health` 返回 `UP` 即就绪；Flyway 自动执行 V1~V3 迁移；
- 全栈（PostGIS + Redis + MinIO + ES + AI 服务 + 后端 + 前端）由 A6 的
  `08_基础设施/docker/docker-compose.full.yml` 一键拉起；后端镜像的**构建上下文是仓库根**
  （SSOT `08_基础设施/docker/backend.Dockerfile`），不是本目录。

### 2. 角色账号怎么配

账号表通过环境变量 `AUTH_USERS` 注入，**不建角色表、不改冻结表结构**：

```
AUTH_USERS=username:bcryptHash[:ROLE],username2:bcryptHash[:ROLE]
```

- `ROLE` ∈ {`ADMIN`, `USER`}；**省略时默认 `USER`**；写了未知值会**降级为 `USER`**。
- 密码**只允许 BCrypt 哈希**出现在配置中，明文口令不得入库、不得进仓库。
- 本地 `local` profile 已内置两个演示账号（见 `application-local.yml`）：

| 账号 | 角色 | 口令 | 用途 |
|---|---|---|---|
| `admin` | `ADMIN` | 见本地 `.env` / 运行栈 `AUTH_USERS` | 管理操作（删除方案）、演示「保存方案 → 方案对比」 |
| `viewer` | `USER` | 见本地 `.env` / 运行栈 `AUTH_USERS` | 普通用户，复现越权 3002 |

> **明文口令不入库**：本仓库为公开仓库，演示口令一律不写入任何受版本控制的文件。
> 口令取用方式：本地 `.env`（`cp .env.example .env.local` 后自行填写）或运行栈注入的
> `AUTH_USERS`；两者都只承载 BCrypt 哈希。
> 演示口令为**本地开发用弱口令**，禁止用于测试 / 生产环境；生产一律用环境变量注入
> `AUTH_USERS` 与 `JWT_SECRET`。

### 3. 3002 怎么复现（越权 = USER 调 ADMIN-only 的删除）

```bash
# 口令取自本地 .env / 运行栈 AUTH_USERS（明文口令不写入仓库）
#   export VIEWER_PASSWORD='<本地 viewer 口令>'
#   export ADMIN_PASSWORD='<本地 admin 口令>'

# 1) 用普通账号登录，取 USER 令牌
USER_TOKEN=$(curl -s -X POST http://127.0.0.1:8080/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"viewer\",\"password\":\"$VIEWER_PASSWORD\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["data"]["token"])')

# 2) 先用管理员建一个方案
ADMIN_TOKEN=$(curl -s -X POST http://127.0.0.1:8080/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"$ADMIN_PASSWORD\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["data"]["token"])')
PLAN_ID=$(curl -s -X POST http://127.0.0.1:8080/api/v1/locations \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"复现3002用方案","longitude":121.4737,"latitude":31.2304,"brand_type":"餐饮","budget_per_sqm":800}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["data"]["id"])')

# 3) USER 调删除 → 期望 HTTP 403 + code 3002
curl -i -X DELETE "http://127.0.0.1:8080/api/v1/locations/$PLAN_ID" \
  -H "Authorization: Bearer $USER_TOKEN"
# HTTP/1.1 403
# {"code":3002,"message":"无权访问该资源","data":null,"pagination":null,"details":null,...}

# 4) ADMIN 调删除 → 期望 HTTP 200 + 删除前快照
curl -X DELETE "http://127.0.0.1:8080/api/v1/locations/$PLAN_ID" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

**第二条 3002 路径（令牌缺少角色声明）**：本期受保护端点要求令牌携带有效角色声明，
缺失或无法识别的角色一律按越权处理（3002），不做「只登录不授权」的放行 ——
用 `JWT_SECRET` 自签一个**不带 `roles`** 的令牌访问 `/api/v1/locations` 即可复现 403 / 3002。

> **给 @QA（@A5）的断言提示**：3002 = HTTP 403 + 业务码 `3002` + `message="无权访问该资源"`；
> 未认证是 401 / `3001`，限流是 429 / `3003`，三者互斥。
> 登录响应里的 `data.roles` 就是该账号的角色来源（可据此断言「角色可追溯到登录凭据」）；
> 用 `{"email":"viewer","password":"..."}` 登录同样通过（`email` 为 `username` 的兼容别名，缺陷 D-004）。
> **注意**：A5 自签令牌若要调 `DELETE /api/v1/locations/{id}`，`roles` 需为 `["ADMIN"]`。

> **给 @QA（@A5）的断言提示**：3002 = HTTP 403 + 业务码 `3002` + `message="无权访问该资源"`；
> 未认证是 401 / `3001`，限流是 429 / `3003`，三者互斥。

---

## 五、构建与测试命令（Docker，本机无 JDK/Maven）

```bash
cd 04_后端项目

# 1) 单元测试（真实输出见任务交付记录）
docker run --rm -v "$PWD":/w -w /w maven:3.9-eclipse-temurin-17 mvn test

# 2) 打包（跳过测试）
docker run --rm -v "$PWD":/w -w /w maven:3.9-eclipse-temurin-17 mvn -q clean package -DskipTests

# 3) 全量校验：测试 + JaCoCo 覆盖率门禁（核心逻辑行覆盖率 ≥ 80%，不达标直接失败）
docker run --rm -v "$PWD":/w -w /w maven:3.9-eclipse-temurin-17 mvn verify

# 4) 覆盖率报告（HTML）
#    target/site/jacoco/index.html
```

> 首次拉取 `maven:3.9-eclipse-temurin-17` 镜像较慢属正常。
>
> **镜像构建不在本目录**：本目录的 `Dockerfile` 已降级为**指针说明**（不含构建阶段，
> 直接 `docker build` 会失败并给出提示）。镜像 SSOT 为
> `08_基础设施/docker/backend.Dockerfile`，构建上下文必须是**仓库根**：
> ```bash
> cd <仓库根>
> docker build -f 08_基础设施/docker/backend.Dockerfile -t aisspro/backend:0.1.0 .
> ```
> 本节命令只负责**编译与测试**（Maven），不产出镜像。
>
> **缓存提示**：反复构建时可挂载独立的 Maven 缓存卷，避免每次重新下载依赖：
> ```bash
> docker run --rm -v "$PWD":/w -v aisspro-m2:/root/.m2 -w /w maven:3.9-eclipse-temurin-17 mvn -B clean verify
> ```

### 实测覆盖率（JaCoCo 0.8.12，2026-12-06 由 `mvn verify` 生成，非估算）

| 范围 | 行覆盖率 | 指令覆盖率 | 分支覆盖率 |
|---|---|---|---|
| **核心逻辑包**（`location.service` / `common.util` / `common.exception` / `ai` / `security`，门禁范围） | **96.18%**（654/680） | 96.11% | 76.19% |
| 全项目（含 DTO / 实体 / 配置类） | 81.26% | 82.64% | 68.59% |

- 单元测试 **149 个用例全部通过**（`Tests run: 149, Failures: 0, Errors: 0, Skipped: 0`），
  其中 D-008 新增 16 个（`JacksonCoercionConfigTest` 8 个 + `LocationCoercionControllerTest` 8 个）。
- 门禁：`mvn verify` 阶段 JaCoCo `check` 规则对上述核心包强制 **LINE COVEREDRATIO ≥ 0.80**，
  不达标直接构建失败（实测输出：`All coverage checks have been met.`）。


### 单元测试与数据库

- 单元测试**不需要真实 PostgreSQL**：全部用 Mockito 打桩，`@WebMvcTest` 走 MockMvc。
- 迁移脚本的实测由 A4 在 `postgis/postgis:15-3.4` 容器中完成；后端集成测试属 A5（V5）范围。

---

## 六、配置与密钥

全部敏感配置走**环境变量**，仓库内不出现任何密钥。变量命名沿用仓库根 `.env.example`。

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `SERVER_PORT` | `8080` | 服务端口 |
| `POSTGRES_HOST` / `POSTGRES_PORT` / `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `localhost` / `5432` / `aisspro` / `aisspro` / — | 数据库连接（密码无默认值，缺失则启动失败） |
| `JWT_SECRET` | —（生产必填） | JWT 签名密钥，**不得提交** |
| `JWT_EXPIRE_MINUTES` | `120` | Token 有效期 |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | `120` | 单主体每分钟请求上限 |
| `AI_SERVICE_URL` | `http://localhost:8000` | AI 评分服务基址 |
| `AI_SERVICE_TIMEOUT_SECONDS` | `30` | AI 评分调用超时 |
| `AUTH_USERS` | — | 登录用户表，格式 `username:bcryptHash[:ROLE],user2:bcryptHash[:ROLE]`；`ROLE` ∈ {`ADMIN`,`USER`}，省略默认 `USER`，未知值降级 `USER`；**密码只存 BCrypt 哈希** |
| `AI_CANDIDATE_LIMIT` | `20` | 单次评估候选点位上限 |
| `POI_MAX_FETCH` | `2000` | 单次 POI 查询最多拉取条数 |

本地开发可使用 `local` profile（`application-local.yml`，内含**仅限本地**的 Bootstrap 账号与默认库连接）：

```bash
docker run --rm -p 8080:8080 \
  -e SPRING_PROFILES_ACTIVE=local \
  -v "$PWD":/w -w /w maven:3.9-eclipse-temurin-17 \
  mvn -q spring-boot:run
```

> `application-local.yml` 中的账号为**开发演示用弱口令**，禁止用于任何非本地环境；生产必须通过
> `AUTH_USERS` + `JWT_SECRET` 环境变量注入。

---

## 七、错误码分段

| 段位 | 含义 | 示例 |
|---|---|---|
| `1xxx` | 系统错误 | `1000` 内部错误 |
| `2xxx` | 业务错误 | `2001` 方案不存在；`2002` 半径内无候选点位 |
| `3xxx` | 权限错误 | `3001` 未认证；`3002` 无权限；`3003` 触发限流 |
| `4xxx` | 参数错误 | `4001` 参数校验失败 |
| `5xxx` | API 错误 | `5001` AI 服务返回异常；`5002` AI 服务不可用；`5003` 数据层访问失败 |

> **AI 服务不可用时优雅降级**：返回 `code=5002` + 明确提示，HTTP 503。
> **绝不静默返回假数据**，不返回未经 AI 评分的候选点位。

### 请求体类型不匹配口径（D-008，2026-12-06）

请求体反序列化**关闭标量强制转换**：数值 / 布尔字段只接受 JSON 原生数字与布尔类型。

| 请求写法 | 结果 |
|---|---|
| `"budget_per_sqm": 800` | ✅ 200 |
| `"budget_per_sqm": "800"`（字符串数字） | ❌ HTTP 400 + `code=4001` |
| `"budget_per_sqm": "abc"`（非数字字符串） | ❌ HTTP 400 + `code=4001` |
| `"weights": { "traffic": "0.3" }` | ❌ HTTP 400 + `code=4001` |

- 实现：`config/JacksonCoercionConfig.java`（`Jackson2ObjectMapperBuilderCustomizer`，
  对 `LogicalType.Integer / Float / Boolean` 把 `CoercionInputShape.String` 设为 `CoercionAction.Fail`）。
- 响应体统一为 `{"code":4001,"details":"请求体格式错误或字段类型不匹配",...}`，
  与「非数字字符串」走同一条 `HttpMessageNotReadableException` 路径。
- **不影响**：响应序列化、文本字段、查询串参数（`@RequestParam` 走 Spring `ConversionService`）。
- 说明：冻结契约未声明「类型不匹配必须 4xxx」，本条为**实现口径统一**；
  是否写入对外规格文档由产品负责人裁决，本轮未改动 `docs/openapi.yaml`。

---

## 七·一、D-003 端到端实测记录（2026-12-05，真实镜像 + 真实 PostGIS + 契约桩 AI）

| 验证项 | 期望 | 实测结果 |
|---|---|---|
| `admin` 登录 | 200 + `roles=[ADMIN]` | ✅ `{"code":200,"data":{"username":"admin","roles":["ADMIN"],...}}`，JWT 载荷 `roles:["ADMIN"]` |
| `viewer` 登录 | 200 + `roles=[USER]` | ✅ JWT 载荷 `roles:["USER"]` |
| **USER 调 `DELETE /api/v1/locations/{id}`** | 403 + `code=3002` | ✅ `HTTP 403` / `{"code":3002,"message":"无权访问该资源",...}` |
| ADMIN 调 `DELETE /api/v1/locations/{id}` | 200 + 删除前快照 | ✅ `code=200`，`data` 含 `id`/`name`/`latest_score` |
| USER 调 `GET /api/v1/locations` | 200 + 分页 | ✅ `pagination={page:1,size:20,total:3,total_pages:1}` |
| USER 调 `POST /api/v1/locations/evaluate` | 200 + candidates | ✅ `evaluation_id` UUID、`candidates[0]` 含 5 维 `dimensions` / `total_score=80.0` |
| 软删落库 | 行保留 + `is_deleted=true` | ✅ `SELECT id,name,is_deleted FROM locations` → 行仍在，`is_deleted=t`，`updated_at` 刷新为删除时刻 |
| 评分留痕 | `location_scores` 不删 | ✅ 删除带评分的方案后，`location_scores` 行仍在（`location_id=6, total_score=80.00`） |
| 删除后查详情 | 404 + `code=2001` | ✅ `{"code":2001,"message":"选址方案不存在: id=8",...}` |
| D-004 `email` 别名登录 | 200 | ✅ `{"email":"admin"}` → `username=admin` |
| D-004 `username` 与 `email` 并存 | 以 `username` 为准 | ✅ `username=admin`（`email` 被忽略） |

**A2 本轮复测（干净 PostGIS 容器 + 真实镜像）**：在**全新数据库**（无历史数据）上重跑端到端断言
**17 项全部通过** —— 登录与角色下发、`email` 别名登录、保存方案、列表（分页 + `keyword` 过滤 +
`latest_score` 字段）、详情、USER 删除 → 403 / 3002、ADMIN 删除 → 200 + 删除前快照、
软删后详情 → 404 / 2001、软删后列表不含该方案、**软删落库行保留且 `is_deleted=true`**、
**无 `roles` 声明的令牌 → 403 / 3002**、未认证 → 401 / 3001。
单元测试同期 **149 个用例全绿**，`mvn verify` 的 JaCoCo 门禁通过（`All coverage checks have been met.`）。

> **联调提示**：A5 的隔离库必须是**干净库**。若沿用留有历史数据的库，首轮冒烟的 `pagination.total`
> 会把旧行一并计入（不影响功能，但会影响断言），这是本轮实测踩到过的坑。

---

## 八、数据真实性声明

- 本迭代外部数据源密钥（高德 / 百度 / 统计局）**未提供**，数据层当前全部产出 **SYNTHETIC DATA（合成数据）**。
- 后端响应中的 `data_source` 取自 A4 的 `aisspro_data_source(source)` 映射：`FIXTURE` → `FIXTURE`，其余 → `LIVE`，二者不可混淆。
- 合成数据仅用于联调、演示与模型自测，**不得**对外表述为真实业务数据。

---

## 九、Git 约定（Sprint 1 并发共享工作树）

```bash
git add -- 04_后端项目/
git commit -m "feat(backend): 选址评估垂直切片 V3 —— 工程骨架/Flyway/评估编排/安全/测试"
```

- 全程停留在 `develop`，**禁止** `git checkout` / `git switch` / `git merge` / `git rebase` / `git reset --hard`。
- **禁止** `git add -A` / `git add .`（会把他人半成品一并提交）。
- **禁止** `git push`（本机无 GitHub 凭据，由产品负责人统一推送）。
- 遇 `index.lock`：等待 2 秒重试，最多 3 次；仍失败则在汇报中说明，**不得强删 lock 文件**。
