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

| 方法 | 路径 | 说明 | 权限 |
|---|---|---|---|
| `POST` | `/api/v1/auth/login` | 账号登录换 JWT（Bootstrap 用户，BCrypt 校验） | 匿名 |
| `POST` | `/api/v1/locations/evaluate` | **接口 1** 选址评估：入参校验 → PostGIS 半径查询 → AI 评分 → 合并维度与权重 → 落库 `location_scores` → 返回 `candidates` | JWT |
| `POST` | `/api/v1/locations` | 保存选址方案（写入 `locations`） | JWT |
| `GET` | `/api/v1/locations/{id}` | 查询选址方案详情（含最新评分） | JWT |
| `GET` | `/api/v1/data/poi` | **接口 3** POI 半径查询（封装 A4 的 `pois_within_radius`） | JWT |
| `GET` | `/actuator/health` | 健康检查（供 @DevOps 探活） | 匿名 |
| `GET` | `/v3/api-docs` | springdoc 运行时 OpenAPI | JWT |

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
> **缓存提示**：反复构建时可挂载独立的 Maven 缓存卷，避免每次重新下载依赖：
> ```bash
> docker run --rm -v "$PWD":/w -v aisspro-m2:/root/.m2 -w /w maven:3.9-eclipse-temurin-17 mvn -B clean verify
> ```

### 实测覆盖率（JaCoCo 0.8.12，2026-12-05 由 `mvn verify` 生成，非估算）

| 范围 | 行覆盖率 | 指令覆盖率 | 分支覆盖率 |
|---|---|---|---|
| **核心逻辑包**（`location.service` / `common.util` / `common.exception` / `ai` / `security`，门禁范围） | **96.69%**（614/635） | 96.40% | 75.23% |
| 全项目（含 DTO / 实体 / 配置类） | 81.15% | 82.25% | 68.08% |

- 单元测试 **101 个用例全部通过**（`Tests run: 101, Failures: 0, Errors: 0, Skipped: 0`）。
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
| `AUTH_USERS` | — | 登录用户表，格式 `username:bcryptHash,user2:bcryptHash`；**密码只存 BCrypt 哈希** |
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
