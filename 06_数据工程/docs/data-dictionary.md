# AISSPRO 数据字典

> **文档编号**：DD-202612-001
> **版本**：v1.0（Sprint 1 · 垂直切片 MVP）
> **维护人**：A4 DataEngineer（数据工程）
> **契约来源**：`00_项目管理/03_协同看板.md`「契约冻结」章节
> **读者**：A2 Backend（建表 / 写 Flyway 迁移）、A3 AIEngineer（取数 / 特征工程）、A1 Frontend、A5 QA

---

## 〇、重要声明（先读这一节）

| 项 | 说明 |
|---|---|
| **数据真实性** | 本迭代 **未提供外部 API Key**（看板 D2），数据层当前全部产出 **SYNTHETIC DATA（合成数据）**，响应字段一律 `data_source=FIXTURE` |
| **合成数据标注** | `pois.source='FIXTURE'` / `data_source='FIXTURE'`；fixture 文件首行带 `# SYNTHETIC DATA` 声明；`data/fixtures/manifest.json` 标注 `"synthetic": true` |
| **禁止误用** | 合成数据仅用于联调、演示与模型自测，**不得**对外表述为真实业务数据，**不得**用于对标甲方真实经营指标 |
| **坐标系** | 全库统一 **WGS84**；高德返回 GCJ-02、百度返回 BD-09，均由适配层纠偏后落库（见第五章） |
| **字段变更** | 冻结表字段变更必须先在协同看板记录「变更原因 + 影响面 + 新契约」，三方确认后再改本文件 |

---

## 一、表清单与所有权

| 表名 | 说明 | 字段数 | 冻结 | 归属 | 建表方 | 主要消费方 |
|---|---|---|---|---|---|---|
| `locations` | 候选点位与已保存方案 | 9 | ✅ | A2 Backend | **A2**（Flyway） | Backend / AIEngineer / Frontend |
| `location_scores` | 评分结果（维度 JSONB） | 10 | ✅ | A2 Backend | **A2**（Flyway） | Backend / Frontend |
| `pois` | POI 基础数据 | 11 | ✅ | A4 DataEngineer | **A4**（DDL 提供，A2 转 Flyway） | Backend / AIEngineer / Frontend |
| `poi_attributes` | POI 扩展属性（评分/评论数等） | 10 | — | A4 DataEngineer | **A4** | AIEngineer |
| `population_density` | 行政区划人口密度与消费力 | 19 | — | A4 DataEngineer | **A4** | AIEngineer |
| `rent_samples` | 商圈租金水平样本 | 16 | — | A4 DataEngineer | **A4** | AIEngineer |
| `transport_stations` | 地铁/公交/停车场站点 | 16 | — | A4 DataEngineer | **A4** | AIEngineer |
| `competitors` | 竞品门店 | 19 | — | A4 DataEngineer | **A4** | AIEngineer |

**DDL 归属说明（重要）**：
看板 V3 行写明「Backend 写 Flyway 迁移：locations / location_scores / pois」。为避免两处建表冲突，
`pois` 的 **PostGIS 相关 DDL**（geometry 生成列、GiST 索引、半径查询函数）由 A4 提供唯一权威版本
`06_数据工程/db/ddl/*.sql`，**请 A2 直接转写为 Flyway 迁移（V3__）**，字段不得增删改；
`locations` / `location_scores` 属业务表，由 A2 自行建表，A4 仅提供本文档与 `schemas/*.json` 契约。

---

## 二、看板冻结契约一致性声明

看板冻结的三张表字段与本文档 **逐字段比对，零字段差异**（由 `tests/test_contract.py` 自动校验）：

### 2.1 `locations`

看板必备字段：`id, name, longitude, latitude, brand_type, budget_per_sqm, is_deleted, created_at, updated_at`
本表字段：同上 **9 个，无增无减**。

### 2.2 `location_scores`

看板必备字段：`id, location_id, total_score, dimensions, model_version, risk_level, evaluated_at, is_deleted, created_at, updated_at`
本表字段：同上 **10 个，无增无减**。

### 2.3 `pois`

看板必备字段：`id, name, category, longitude, latitude, address, source, is_deleted, created_at, updated_at`
本表字段：上述 **10 个冻结字段 1:1 对应** + **1 个附加列 `geom`**。

> `geom` 是 PostGIS **生成列**（`geography(Point,4326) GENERATED ALWAYS AS ... STORED`），
> 由 `longitude`/`latitude` 自动派生，**不引入任何新的业务语义**，也不改变冻结字段集合。
> 它是实现交付物 5「geometry 列 + GiST 空间索引 + 半径圈查询」的必要载体。
> 若 A2 坚持冻结表不加列，可退化为独立扩展表 `poi_geometry(poi_id, geom)`，
> 但半径查询函数将改为 JOIN 实现 —— **该变更需先在看板记录**。

---

## 三、表结构明细

### 3.1 `locations` —— 候选点位与已保存方案

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `id` | `bigint` | 主键，自增标识 | — | 否 | 系统生成 | 实时 | `1` |
| `name` | `varchar(128)` | 候选点位名称 | — | 否 | 用户输入 | 实时 | `候选点位A` |
| `longitude` | `double precision` | 经度（WGS84） | 度 | 否 | 用户输入 | 实时 | `121.4737` |
| `latitude` | `double precision` | 纬度（WGS84） | 度 | 否 | 用户输入 | 实时 | `31.2304` |
| `brand_type` | `varchar(32)` | 品牌业态（6 值枚举，见 6.2） | — | 否 | 用户输入 | 实时 | `餐饮` |
| `budget_per_sqm` | `integer` | 预算租金上限 | 元/平方米/月 | 否 | 用户输入 | 实时 | `800` |
| `is_deleted` | `boolean` | 逻辑删除标记 | — | 否 | 系统维护 | 实时 | `false`（默认） |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |

索引：`PRIMARY KEY (id)`；`INDEX idx_locations_brand_type (brand_type)`

### 3.2 `location_scores` —— 评分结果

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `id` | `bigint` | 主键，自增标识 | — | 否 | 系统生成 | 实时 | `1` |
| `location_id` | `bigint` | 关联候选点位（外键 → `locations.id`） | — | 否 | 系统生成 | 实时 | `1` |
| `total_score` | `numeric(5,2)` | 综合评分（0–100） | 分 | 否 | AI 评分服务 | 实时 | `82.50` |
| `dimensions` | `jsonb` | 五维评分分解 | — | 否 | AI 评分服务 | 实时 | `[{"code":"traffic","label":"人流量","score":88.0,"weight":0.3,"contribution":26.4}]` |
| `model_version` | `varchar(64)` | 模型版本号 | — | 否 | AI 评分服务 | 实时 | `xgb-loc-v1` |
| `risk_level` | `varchar(8)` | 风险等级 | — | 否 | AI 评分服务 | 实时 | `LOW` |
| `evaluated_at` | `timestamptz` | 评分计算时间 | — | 否 | AI 评分服务 | 实时 | `2026-12-05T10:00:00Z` |
| `is_deleted` | `boolean` | 逻辑删除标记 | — | 否 | 系统维护 | 实时 | `false`（默认） |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |

`dimensions` 数组元素结构：`{"code": "traffic|population|rent|competition|visibility", "label": "中文名", "score": 0-100, "weight": 0-1, "contribution": 加权贡献值}`
索引：`PRIMARY KEY (id)`；`INDEX idx_location_scores_location_id (location_id)`

### 3.3 `pois` —— POI 基础数据（冻结表）

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `id` | `bigint` | 主键，自增标识 | — | 否 | 系统生成 | 实时 | `1` |
| `name` | `varchar(128)` | POI 名称 | — | 否 | 高德地图 / 百度地图 | 每日 | `示例餐饮 001` |
| `category` | `varchar(32)` | 统一一级业态 | — | 否 | 高德地图 / 百度地图 | 每日 | `餐饮` |
| `longitude` | `double precision` | 经度（WGS84） | 度 | 否 | 高德地图 / 百度地图 | 每日 | `121.4737` |
| `latitude` | `double precision` | 纬度（WGS84） | 度 | 否 | 高德地图 / 百度地图 | 每日 | `31.2304` |
| `address` | `varchar(256)` | 详细地址 | — | **是** | 高德地图 / 百度地图 | 每日 | `合成市合成区示例路 103 号` |
| `source` | `varchar(16)` | 来源系统（`FIXTURE` = 合成数据） | — | 否 | 高德地图 / 百度地图 | 每日 | `AMAP` |
| `is_deleted` | `boolean` | 逻辑删除标记 | — | 否 | 系统维护 | 实时 | `false`（默认） |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |
| `geom` | `geography(Point,4326)` | 空间坐标（**生成列**，由经纬度派生） | — | 是（自动生成） | 系统派生 | 实时 | `POINT(121.4737 31.2304)` |

约束：`longitude ∈ [-180,180]`；`latitude ∈ [-90,90]`；`category` 取值域见第六章；`source` 取值域见第六章。
索引：`idx_pois_geom`（GiST）、`idx_pois_category (category, is_deleted)`、`idx_pois_source`、`idx_pois_name_trgm`（GIN trgm）。

### 3.4 `poi_attributes` —— POI 扩展属性（A4 扩展表）

PRD 要求 POI 采集「名称、类型、经纬度、**评分、评论数**」，而冻结表 `pois` 不含后两项，
故置于本扩展表，**保证冻结表零字段差异**。

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `poi_id` | `bigint` | 关联 POI（主键 + 外键 → `pois.id`） | — | 否 | 系统生成 | 实时 | `1` |
| `source_poi_id` | `varchar(64)` | 源系统 POI 唯一键（增量 upsert 依据） | — | 否 | 高德地图 / 百度地图 | 每日 | `SYN-POI-000001` |
| `rating` | `numeric(2,1)` | POI 评分（0–5） | 分 | 是 | 高德地图 / 百度地图 | 每日 | `4.1` |
| `review_count` | `integer` | 评论数 | 条 | 是 | 高德地图 / 百度地图 | 每日 | `499` |
| `business_area_sqm` | `numeric(10,2)` | 营业面积 | 平方米 | 是 | 高德地图 / 百度地图 | 每日 | `1664.30` |
| `tel` | `varchar(32)` | 联系电话 | — | 是 | 高德地图 / 百度地图 | 每日 | `021-00000000` |
| `open_hours` | `varchar(64)` | 营业时间 | — | 是 | 高德地图 / 百度地图 | 每日 | `09:00-19:00` |
| `extra` | `jsonb` | 扩展信息（子业态、采集口径等） | — | 否 | 系统生成 | 每日 | `{"sub_category":"示例面馆","origin_hint":"AMAP"}` |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |

### 3.5 `population_density` —— 人口密度与消费力（A4 扩展表）

> AI 评分维度 **`population` 客群匹配度** 的唯一取数入口。

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `id` | `bigint` | 主键，自增标识 | — | 否 | 系统生成 | 实时 | `1` |
| `district_code` | `varchar(16)` | 行政区划代码（唯一） | — | 否 | 国家统计局 | 月度 | `310000` |
| `district_name` | `varchar(64)` | 行政区划名称 | — | 否 | 国家统计局 | 月度 | `示例区 01` |
| `longitude` | `double precision` | 经度（WGS84） | 度 | 否 | 国家统计局 | 月度 | `121.4737` |
| `latitude` | `double precision` | 纬度（WGS84） | 度 | 否 | 国家统计局 | 月度 | `31.2304` |
| `population_density` | `double precision` | 人口密度 | 人/平方公里 | 否 | 国家统计局 | 月度 | `18300.0` |
| `population_total` | `integer` | 常住人口 | 人 | 是 | 国家统计局 | 月度 | `420000` |
| `age_0_14_pct` | `numeric(5,2)` | 0-14 岁人口占比 | % | 是 | 国家统计局 | 月度 | `12.30` |
| `age_15_64_pct` | `numeric(5,2)` | 15-64 岁人口占比 | % | 是 | 国家统计局 | 月度 | `71.20` |
| `age_65_plus_pct` | `numeric(5,2)` | 65 岁以上人口占比 | % | 是 | 国家统计局 | 月度 | `16.50` |
| `avg_annual_income_yuan` | `integer` | 人均可支配收入 | 元/年 | 是 | 国家统计局 | 月度 | `98000` |
| `consumer_power_index` | `numeric(6,3)` | 消费力指数（1.0 为基准） | 无量纲 | 是 | 国家统计局 | 月度 | `1.120` |
| `data_year` | `smallint` | 数据年份 | 年 | 否 | 国家统计局 | 月度 | `2026` |
| `source` | `varchar(16)` | 来源系统 | — | 否 | 国家统计局 | 月度 | `NBS` |
| `data_source` | `varchar(16)` | 数据真实性标识 | — | 否 | 系统标记 | 实时 | `FIXTURE` |
| `is_deleted` | `boolean` | 逻辑删除标记 | — | 否 | 系统维护 | 实时 | `false`（默认） |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |
| `geom` | `geography(Point,4326)` | 空间坐标（生成列） | — | 是（自动生成） | 系统派生 | 实时 | `POINT(121.4737 31.2304)` |

### 3.6 `rent_samples` —— 租金水平样本（A4 扩展表）

> AI 评分维度 **`rent` 租金性价比** 的唯一取数入口。

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `id` | `bigint` | 主键，自增标识 | — | 否 | 系统生成 | 实时 | `1` |
| `rent_key` | `varchar(64)` | 样本唯一键（增量 upsert 依据） | — | 否 | 系统生成 | 实时 | `SYN-RENT-000001` |
| `area_name` | `varchar(64)` | 所属商圈名称 | — | 否 | 商业数据源 | 月度 | `示例商圈 01` |
| `longitude` | `double precision` | 经度（WGS84） | 度 | 否 | 商业数据源 | 月度 | `121.4737` |
| `latitude` | `double precision` | 纬度（WGS84） | 度 | 否 | 商业数据源 | 月度 | `31.2304` |
| `rent_per_sqm` | `numeric(10,2)` | 租金单价 | 元/平方米/月 | 否 | 商业数据源 | 月度 | `760.00` |
| `property_type` | `varchar(32)` | 物业类型 | — | 否 | 商业数据源 | 月度 | `购物中心` |
| `floor_level` | `varchar(16)` | 楼层 | — | 是 | 商业数据源 | 月度 | `1F` |
| `area_sqm` | `numeric(10,2)` | 建筑面积 | 平方米 | 是 | 商业数据源 | 月度 | `120.50` |
| `data_month` | `char(7)` | 数据所属月份 | YYYY-MM | 否 | 商业数据源 | 月度 | `2026-11` |
| `source` | `varchar(16)` | 来源系统 | — | 否 | 商业数据源 | 月度 | `FIXTURE` |
| `data_source` | `varchar(16)` | 数据真实性标识 | — | 否 | 系统标记 | 实时 | `FIXTURE` |
| `is_deleted` | `boolean` | 逻辑删除标记 | — | 否 | 系统维护 | 实时 | `false`（默认） |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |
| `geom` | `geography(Point,4326)` | 空间坐标（生成列） | — | 是（自动生成） | 系统派生 | 实时 | `POINT(121.4737 31.2304)` |

### 3.7 `transport_stations` —— 交通站点（A4 扩展表）

> AI 评分维度 **`traffic` 人流量** 与 **`visibility` 可达性** 的取数入口。

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `id` | `bigint` | 主键，自增标识 | — | 否 | 系统生成 | 实时 | `1` |
| `station_key` | `varchar(64)` | 站点唯一键（增量 upsert 依据） | — | 否 | 高德地图 | 每日 | `SYN-TRN-000001` |
| `station_name` | `varchar(128)` | 站点名称 | — | 否 | 高德地图 | 每日 | `示例地铁 0001 站` |
| `station_type` | `varchar(16)` | 设施类型 | — | 否 | 高德地图 | 每日 | `地铁` |
| `line_name` | `varchar(64)` | 线路名称 | — | 是 | 高德地图 | 每日 | `示例 2 号线` |
| `longitude` | `double precision` | 经度（WGS84） | 度 | 否 | 高德地图 | 每日 | `121.4737` |
| `latitude` | `double precision` | 纬度（WGS84） | 度 | 否 | 高德地图 | 每日 | `31.2304` |
| `daily_passenger_flow` | `integer` | 日均客流 | 人次/日 | 是 | 高德地图 | 每日 | `35000` |
| `exit_count` | `smallint` | 出入口数量 | 个 | 是 | 高德地图 | 每日 | `4` |
| `service_hours` | `varchar(32)` | 运营时间 | — | 是 | 高德地图 | 每日 | `05:30-23:00` |
| `source` | `varchar(16)` | 来源系统 | — | 否 | 高德地图 | 每日 | `AMAP` |
| `data_source` | `varchar(16)` | 数据真实性标识 | — | 否 | 系统标记 | 实时 | `FIXTURE` |
| `is_deleted` | `boolean` | 逻辑删除标记 | — | 否 | 系统维护 | 实时 | `false`（默认） |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |
| `geom` | `geography(Point,4326)` | 空间坐标（生成列） | — | 是（自动生成） | 系统派生 | 实时 | `POINT(121.4737 31.2304)` |

### 3.8 `competitors` —— 竞品门店（A4 扩展表）

> AI 评分维度 **`competition` 竞争环境** 的取数入口；支撑竞品热力图与竞争度分析。

| 字段名 | 类型 | 含义 | 单位 | 可空 | 来源系统 | 更新频率 | 示例值 |
|---|---|---|---|---|---|---|---|
| `id` | `bigint` | 主键，自增标识 | — | 否 | 系统生成 | 实时 | `1` |
| `competitor_key` | `varchar(64)` | 竞品唯一键（增量 upsert 依据） | — | 否 | 高德地图 / 百度地图 | 每日 | `SYN-CMP-000001` |
| `brand_name` | `varchar(64)` | 竞品品牌名 | — | 否 | 高德地图 / 百度地图 | 每日 | `示例品牌 A` |
| `brand_type` | `varchar(16)` | 竞品业态（6 值枚举，见 6.2） | — | 否 | 高德地图 / 百度地图 | 每日 | `餐饮` |
| `store_name` | `varchar(128)` | 门店名称 | — | 否 | 高德地图 / 百度地图 | 每日 | `示例品牌 A·中心店` |
| `category` | `varchar(32)` | 门店业态 | — | 否 | 高德地图 / 百度地图 | 每日 | `餐饮` |
| `longitude` | `double precision` | 经度（WGS84） | 度 | 否 | 高德地图 / 百度地图 | 每日 | `121.4737` |
| `latitude` | `double precision` | 纬度（WGS84） | 度 | 否 | 高德地图 / 百度地图 | 每日 | `31.2304` |
| `rating` | `numeric(2,1)` | 门店评分（0–5） | 分 | 是 | 高德地图 / 百度地图 | 每日 | `4.3` |
| `review_count` | `integer` | 评论数 | 条 | 是 | 高德地图 / 百度地图 | 每日 | `680` |
| `estimated_daily_traffic` | `integer` | 估算日均客流（**估算值**） | 人次/日 | 是 | 系统估算 | 每日 | `15` |
| `avg_order_value_yuan` | `numeric(10,2)` | 估算客单价（**估算值**） | 元/单 | 是 | 系统估算 | 每日 | `58.00` |
| `business_area_sqm` | `numeric(10,2)` | 门店面积 | 平方米 | 是 | 高德地图 / 百度地图 | 每日 | `128.00` |
| `source` | `varchar(16)` | 来源系统 | — | 否 | 高德地图 / 百度地图 | 每日 | `AMAP` |
| `data_source` | `varchar(16)` | 数据真实性标识 | — | 否 | 系统标记 | 实时 | `FIXTURE` |
| `is_deleted` | `boolean` | 逻辑删除标记 | — | 否 | 系统维护 | 实时 | `false`（默认） |
| `created_at` | `timestamptz` | 创建时间 | — | 否 | 系统生成 | 实时 | `2026-12-05T10:00:00Z` |
| `updated_at` | `timestamptz` | 最后更新时间 | — | 否 | 系统维护 | 实时 | `2026-12-05T10:00:00Z` |
| `geom` | `geography(Point,4326)` | 空间坐标（生成列） | — | 是（自动生成） | 系统派生 | 实时 | `POINT(121.4737 31.2304)` |

> ⚠ `estimated_daily_traffic` / `avg_order_value_yuan` 为 **估算指标**（由评论数与评分推算），
> 仅可用于评分模型的相对比较，**不可作为经营事实**。

---

## 四、JSON Schema 对照

机器可读契约位于 `06_数据工程/schemas/`，由 `src/schema_spec.py` 生成：

| 表名 | Schema 文件 | 说明 |
|---|---|---|
| `locations` | `schemas/locations.schema.json` | JSON Schema draft 2020-12，行对象 |
| `location_scores` | `schemas/location_scores.schema.json` | 同上 |
| `pois` | `schemas/pois.schema.json` | 同上 |
| `poi_attributes` | `schemas/poi_attributes.schema.json` | 同上 |
| `population_density` | `schemas/population_density.schema.json` | 同上 |
| `rent_samples` | `schemas/rent_samples.schema.json` | 同上 |
| `transport_stations` | `schemas/transport_stations.schema.json` | 同上 |
| `competitors` | `schemas/competitors.schema.json` | 同上 |

每个字段除标准 JSON Schema 属性外，额外携带扩展属性：
`x-postgres-type`（PG 类型）、`x-unit`（单位）、`x-nullable`、`x-source-system`（来源系统）、
`x-update-frequency`（更新频率）、`x-default`、`x-note`；表级携带 `x-frozen`、`x-owner`、`x-indexes`。

校验一致性：`python scripts/generate_schemas.py --check`（CI 门禁）。

---

## 五、坐标系与纠偏口径

| 坐标系 | 使用方 | 落库处理 |
|---|---|---|
| **WGS84** | 国家统计局、用户输入、**本系统统一存储** | 直接落库 |
| **GCJ-02** | 高德 / 腾讯 / 谷歌中国 | 适配层 `gcj02_to_wgs84()` 纠偏后落库 |
| **BD-09** | 百度 | 适配层 `bd09_to_wgs84()`（经 GCJ-02 中转）纠偏后落库 |

实现：`06_数据工程/src/coords.py`；单元测试：`06_数据工程/tests/test_coords.py`
（往返误差 < 1e-6 度，境外坐标不偏移）。

> 历史对齐说明：本次 Sprint 的合成数据与联调请求坐标（看板示例 `121.4737, 31.2304`）
> 均按 **WGS84 解释**。真实 API 接入后，适配层负责纠偏，对下游 SQL 与模型无感知。

---

## 六、枚举字典

### 6.1 统一一级业态 `pois.category` / `competitors.category`

`餐饮` · `零售` · `医疗` · `教育` · `交通` · `办公` · `休闲娱乐` · `居住`

> **8 值枚举，归属 A4（数据层）**，描述 **POI 点位业态**；与 6.2 的 `brand_type`（6 值，归属 A3）
> 是 **两个相互独立的枚举**，不共用取值域。
> 归一化规则见 `src/contracts.py::CATEGORY_ALIASES`（高德 `type` / 百度 `tag` → 一级业态）。

### 6.2 品牌业态 `locations.brand_type` / `competitors.brand_type`

`餐饮` · `零售` · `咖啡` · `便利店` · `服饰` · `健身`

> **枚举归属 A3**（AI 侧逐业态特征系数：population_affinity / poi_sensitivity / rent_tolerance）；
> A4 维护本字典与 `schemas/*.json`；A2 按此建 CHECK 约束。
> 看板裁决：6 值（枚举取值域冻结章节 + 决策日志）。

> ⚠ **与 `pois.category` 是两个相互独立的枚举**：本枚举描述 **品牌业务线**（6 值），
> `pois.category` 描述 **POI 点位业态**（8 值）。两者取值域不同、归属不同，**不共用枚举**，
> 字段变更需分别评估影响面。调研报告 2.2.3 提到的「餐饮/零售/服务」指竞品业态分布，
> 已由 `pois.category` / `competitors.category` 承载。

**品牌业态 → POI 业态 映射**（`src/contracts.py::BRAND_CATEGORY_MAPPING`）：

| brand_type | pois.category |
|---|---|
| 餐饮 | 餐饮 |
| 咖啡 | 餐饮 |
| 零售 | 零售 |
| 便利店 | 零售 |
| 服饰 | 零售 |
| 健身 | 休闲娱乐 |

### 6.3 风险等级 `location_scores.risk_level`

`LOW` · `MEDIUM` · `HIGH`

### 6.4 交通设施类型 `transport_stations.station_type`

`地铁` · `公交` · `停车场`

### 6.5 来源系统 `source`

`AMAP`（高德） · `BAIDU`（百度） · `NBS`（国家统计局） · `FIXTURE`（合成数据）

### 6.6 数据真实性标识 `data_source`

| 值 | 含义 |
|---|---|
| `LIVE` | 真实 API 数据 |
| `FIXTURE` | **合成数据**（本迭代默认） |

映射规则：`pois.source = 'FIXTURE'` ⟺ 响应 `data_source = 'FIXTURE'`；
其余来源系统 ⟺ `data_source = 'LIVE'`。数据库侧函数 `aisspro_data_source(source)` 已实现该映射。

---

## 七、空间查询（500m / 1km / 3km）

DDL：`06_数据工程/db/ddl/005_radius_functions.sql`；坐标列类型 `geography(Point,4326)`，
距离单位 **米**，查询命中 GiST 索引。

| 函数 | 返回 | 说明 |
|---|---|---|
| `pois_within_radius(lon, lat, radius_m, category, limit)` | 表 | 通用半径圈查询，含 `distance_m` |
| `pois_within_500m(lon, lat, category, limit)` | 表 | 500m 圈（业务需求默认半径） |
| `pois_within_1km(lon, lat, category, limit)` | 表 | 1km 圈 |
| `pois_within_3km(lon, lat, category, limit)` | 表 | 3km 圈 |
| `poi_category_stats_within_radius(lon, lat, radius_m)` | 表 | 圈内各业态 POI 数量（AI 特征） |
| `competitors_within_radius(lon, lat, radius_m, brand_type, limit)` | 表 | 竞品半径圈 |
| `nearest_transport_stations(lon, lat, radius_m, limit)` | 表 | 最近交通站点 |

所有函数自动排除 `is_deleted = true` 的记录，并返回 `data_source` 字段。

示例：

```sql
SELECT id, name, category, distance_m, data_source
FROM pois_within_500m(121.4737, 31.2304)
ORDER BY distance_m
LIMIT 20;
```

---

## 八、数据源与更新频率矩阵

| 数据源 | 适配器 key | 密钥环境变量 | 采集频率 | 目标表 | 本迭代状态 |
|---|---|---|---|---|---|
| 高德地图 POI | `amap_poi` | `AMAP_API_KEY` | 每日 02:00 | `pois` / `poi_attributes` | 🔶 FIXTURE（密钥未提供） |
| 百度地图 POI | `baidu_poi` | `BAIDU_API_KEY` | 每日 02:00 | `pois` / `poi_attributes` | 🔶 FIXTURE（密钥未提供） |
| 国家统计局人口 | `nbs_population` | `NBS_API_KEY` | 月度 | `population_density` | 🔶 FIXTURE（密钥未提供） |
| 交通通达度 | `transport` | `AMAP_API_KEY` | 每日 02:00 | `transport_stations` | 🔶 FIXTURE（密钥未提供） |
| 竞品门店 | `competitor` | `AMAP_API_KEY` / `BAIDU_API_KEY` | 每日 02:00 | `competitors` | 🔶 FIXTURE（密钥未提供） |
| 租金水平 | —（商业数据源，本迭代合成） | — | 月度 | `rent_samples` | 🔶 FIXTURE |

> 🔶 = 合成数据。密钥到位后 **只改 `.env`、不改代码** 即自动切换 LIVE 模式（看板 D2）。

---

## 九、变更记录

| 版本 | 日期 | 变更内容 | 变更人 |
|---|---|---|---|
| v1.1 | 2026-12-05 | 按看板裁决统一 `brand_type` 为 6 值枚举（餐饮/零售/咖啡/便利店/服饰/健身）；明确 `brand_type` 与 `pois.category` 为相互独立枚举；新增二者映射表 | A4 DataEngineer |
| v1.0 | 2026-12-05 | 初版：8 张表字段契约、枚举、坐标系、空间查询、数据源矩阵 | A4 DataEngineer |
