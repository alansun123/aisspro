-- =============================================================================
-- V1__baseline_data_layer.sql
-- AISSPRO 数据层基线迁移（A4 DataEngineer 数据层 DDL 的原样 vendored 副本）
--
-- 来源：06_数据工程/db/ddl/001_extensions.sql
--        06_数据工程/db/ddl/002_core_tables.sql
--        06_数据工程/db/ddl/003_support_tables.sql
--        06_数据工程/db/ddl/004_indexes.sql
--        06_数据工程/db/ddl/005_radius_functions.sql
--
-- 契约来源：00_项目管理/03_协同看板.md「契约冻结」+「表结构归属与建表路径」裁决
--
-- 裁决要点（Chief · 2026-12-05）：
--   1. 数据层表由 A4 拥有，本迁移把 A4 的 DDL **原样 vendored** 进来，
--      保证数据库中任何一张表只经 Flyway 一条路径创建，不存在手工执行 DDL 的第二条路径；
--   2. `is_deleted` 使用 boolean（PostgreSQL 原生类型），created_at/updated_at 使用 timestamptz，
--      id 为 bigint GENERATED ALWAYS AS IDENTITY，pois.geom 为 geography(Point,4326) GENERATED STORED；
--   3. 后端不另建 pois / poi_attributes / population_density / rent_samples /
--      transport_stations / competitors，字段不得增删改；
--   4. 半径查询直接调用本文件中的 pois_within_radius(...) 等函数，后端不另写 POI 空间查询；
--   5. 本脚本不含 DROP TABLE，全部为幂等 DDL。
--
-- 业务表由 A2 在 V2__locations.sql / V3__location_scores.sql 中创建。
-- =============================================================================


-- ---------------------------------------------------------------------------
-- >>> BEGIN vendored: 001_extensions.sql
-- ---------------------------------------------------------------------------

-- =============================================================================
-- 001_extensions.sql
-- AISSPRO 数据层 · 扩展与公共函数
--
-- 所属：06_数据工程 (A4 DataEngineer)
-- 契约来源：00_项目管理/03_协同看板.md「契约冻结」章节
-- 说明：Backend 请将本目录 DDL 转写为 Flyway 迁移脚本（V3__），字段不得增删改。
-- =============================================================================

-- PostGIS：空间类型、距离计算、空间索引
CREATE EXTENSION IF NOT EXISTS postgis;

-- pg_trgm：POI / 竞品名称模糊检索（支撑 US-030 竞品检索）
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- -----------------------------------------------------------------------------
-- updated_at 自动维护（幂等：重复执行不会报错）
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION aisspro_set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION aisspro_set_updated_at() IS '行更新时自动刷新 updated_at';

-- <<< END vendored: 001_extensions.sql

-- ---------------------------------------------------------------------------
-- >>> BEGIN vendored: 002_core_tables.sql
-- ---------------------------------------------------------------------------

-- =============================================================================
-- 002_core_tables.sql
-- AISSPRO 数据层 · 核心表（冻结契约表 pois + 扩展表 poi_attributes）
--
-- 所属：06_数据工程 (A4 DataEngineer)
-- 契约来源：00_项目管理/03_协同看板.md「契约冻结」章节
--
-- ⚠ 冻结字段（10 个，Backend 不得增删改）：
--    id, name, category, longitude, latitude, address, source,
--    is_deleted, created_at, updated_at
--    附加列 geom 为 PostGIS **生成列**，由 longitude/latitude 自动派生，
--    不引入新的业务语义，也不改变冻结字段集合。
--
-- 坐标口径：全部以 **WGS84** 存储；高德 GCJ-02 / 百度 BD-09 由适配层统一纠偏后入库。
-- =============================================================================

-- -----------------------------------------------------------------------------
-- pois：POI 基础数据（看板冻结表）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pois (
    id          bigint              GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        varchar(128)        NOT NULL,
    category    varchar(32)         NOT NULL,
    longitude   double precision    NOT NULL,
    latitude    double precision    NOT NULL,
    address     varchar(256),
    source      varchar(16)         NOT NULL,
    is_deleted  boolean             NOT NULL DEFAULT false,
    created_at  timestamptz         NOT NULL DEFAULT now(),
    updated_at  timestamptz         NOT NULL DEFAULT now(),
    geom        geography(Point, 4326) GENERATED ALWAYS AS (
                    ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
                ) STORED,
    CONSTRAINT ck_pois_longitude CHECK (longitude BETWEEN -180 AND 180),
    CONSTRAINT ck_pois_latitude  CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT ck_pois_category  CHECK (
        category IN ('餐饮', '零售', '医疗', '教育', '交通', '办公', '休闲娱乐', '居住')
    ),
    CONSTRAINT ck_pois_source CHECK (source IN ('AMAP', 'BAIDU', 'NBS', 'FIXTURE'))
);

COMMENT ON TABLE pois IS 'POI 基础数据（看板冻结表）；source=FIXTURE 表示合成数据';
COMMENT ON COLUMN pois.source IS '来源系统：AMAP/BAIDU/NBS；FIXTURE 表示合成数据';
COMMENT ON COLUMN pois.geom IS 'WGS84 点位坐标，由 longitude/latitude 自动派生的 PostGIS 生成列';

DROP TRIGGER IF EXISTS trg_pois_updated_at ON pois;
CREATE TRIGGER trg_pois_updated_at
    BEFORE UPDATE ON pois
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- -----------------------------------------------------------------------------
-- poi_attributes：POI 扩展属性（评分 / 评论数 / 营业面积等）
--
-- 非冻结表，A4 扩展。PRD 要求 POI 采集「名称、类型、经纬度、评分、评论数」，
-- 而冻结表 pois 不含后三项，故置于扩展表，保持冻结表零字段差异。
-- source_poi_id 为源系统自然键，支撑增量 upsert（幂等重跑不产生重复行）。
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS poi_attributes (
    poi_id            bigint           PRIMARY KEY REFERENCES pois(id) ON DELETE CASCADE,
    source_poi_id     varchar(64)      NOT NULL UNIQUE,
    rating            numeric(2, 1)    CHECK (rating IS NULL OR rating BETWEEN 0 AND 5),
    review_count      integer          CHECK (review_count IS NULL OR review_count >= 0),
    business_area_sqm numeric(10, 2)   CHECK (business_area_sqm IS NULL OR business_area_sqm > 0),
    tel               varchar(32),
    open_hours        varchar(64),
    extra             jsonb            NOT NULL DEFAULT '{}'::jsonb,
    created_at        timestamptz      NOT NULL DEFAULT now(),
    updated_at        timestamptz      NOT NULL DEFAULT now()
);

COMMENT ON TABLE poi_attributes IS 'POI 扩展属性（评分/评论数/营业面积等），A4 扩展表';
COMMENT ON COLUMN poi_attributes.source_poi_id IS '源系统 POI 唯一键，用于增量 upsert';

DROP TRIGGER IF EXISTS trg_poi_attributes_updated_at ON poi_attributes;
CREATE TRIGGER trg_poi_attributes_updated_at
    BEFORE UPDATE ON poi_attributes
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- <<< END vendored: 002_core_tables.sql

-- ---------------------------------------------------------------------------
-- >>> BEGIN vendored: 003_support_tables.sql
-- ---------------------------------------------------------------------------

-- =============================================================================
-- 003_support_tables.sql
-- AISSPRO 数据层 · 特征支撑表（人口 / 租金 / 交通 / 竞品）
--
-- 所属：06_数据工程 (A4 DataEngineer)
-- 说明：均为 **A4 自有扩展表**，不改变看板冻结的 locations / location_scores / pois
--       三张表的字段定义。AIEngineer 的 5 维特征全部可由本文件 + pois 关联得到。
-- 坐标口径：WGS84。
-- =============================================================================

-- -----------------------------------------------------------------------------
-- population_density：行政区划人口密度（US-011）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS population_density (
    id                    bigint            GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    district_code         varchar(16)       NOT NULL UNIQUE,
    district_name         varchar(64)       NOT NULL,
    longitude             double precision  NOT NULL,
    latitude              double precision  NOT NULL,
    population_density    double precision  NOT NULL,
    population_total      integer,
    age_0_14_pct          numeric(5, 2),
    age_15_64_pct         numeric(5, 2),
    age_65_plus_pct       numeric(5, 2),
    avg_annual_income_yuan integer,
    consumer_power_index  numeric(6, 3),
    data_year             smallint          NOT NULL,
    source                varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    data_source           varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    is_deleted            boolean           NOT NULL DEFAULT false,
    created_at            timestamptz       NOT NULL DEFAULT now(),
    updated_at            timestamptz       NOT NULL DEFAULT now(),
    geom                  geography(Point, 4326) GENERATED ALWAYS AS (
                              ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
                          ) STORED,
    CONSTRAINT ck_population_density_positive CHECK (population_density >= 0),
    CONSTRAINT ck_population_source CHECK (source IN ('AMAP', 'BAIDU', 'NBS', 'FIXTURE')),
    CONSTRAINT ck_population_data_source CHECK (data_source IN ('LIVE', 'FIXTURE'))
);

COMMENT ON TABLE population_density IS '行政区划人口密度与消费力（A4 扩展表，AI 人口维度特征源）';
COMMENT ON COLUMN population_density.population_density IS '人口密度，单位：人/平方公里';
COMMENT ON COLUMN population_density.avg_annual_income_yuan IS '人均可支配收入，单位：元/年';
COMMENT ON COLUMN population_density.consumer_power_index IS '消费力指数，1.0 为基准（无量纲）';
COMMENT ON COLUMN population_density.data_source IS '数据真实性：LIVE=真实 API，FIXTURE=合成数据';

DROP TRIGGER IF EXISTS trg_population_density_updated_at ON population_density;
CREATE TRIGGER trg_population_density_updated_at
    BEFORE UPDATE ON population_density
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- -----------------------------------------------------------------------------
-- rent_samples：租金水平样本（US-043）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rent_samples (
    id            bigint            GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    rent_key      varchar(64)       NOT NULL UNIQUE,
    area_name     varchar(64)       NOT NULL,
    longitude     double precision  NOT NULL,
    latitude      double precision  NOT NULL,
    rent_per_sqm  numeric(10, 2)    NOT NULL,
    property_type varchar(32)       NOT NULL,
    floor_level   varchar(16),
    area_sqm      numeric(10, 2),
    data_month    char(7)           NOT NULL,
    source        varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    data_source   varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    is_deleted    boolean           NOT NULL DEFAULT false,
    created_at    timestamptz       NOT NULL DEFAULT now(),
    updated_at    timestamptz       NOT NULL DEFAULT now(),
    geom          geography(Point, 4326) GENERATED ALWAYS AS (
                      ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
                  ) STORED,
    CONSTRAINT ck_rent_positive CHECK (rent_per_sqm > 0),
    CONSTRAINT ck_rent_source CHECK (source IN ('AMAP', 'BAIDU', 'NBS', 'FIXTURE')),
    CONSTRAINT ck_rent_data_source CHECK (data_source IN ('LIVE', 'FIXTURE'))
);

COMMENT ON TABLE rent_samples IS '商圈租金水平样本（A4 扩展表，AI 租金性价比维度特征源）';
COMMENT ON COLUMN rent_samples.rent_key IS '样本唯一键（合成数据为 SYN-RENT-xxxxxx），用于增量 upsert';
COMMENT ON COLUMN rent_samples.rent_per_sqm IS '租金单价，单位：元/平方米/月';
COMMENT ON COLUMN rent_samples.data_month IS '数据所属月份，格式 YYYY-MM';

-- 兼容历史版本：早期 DDL 未建 rent_key，此处补齐并回填（保证 DDL 可重复执行）
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'rent_samples' AND column_name = 'rent_key'
    ) THEN
        ALTER TABLE rent_samples ADD COLUMN rent_key varchar(64);
        UPDATE rent_samples SET rent_key = 'LEGACY-' || id WHERE rent_key IS NULL;
        ALTER TABLE rent_samples ALTER COLUMN rent_key SET NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS uk_rent_samples_rent_key
            ON rent_samples (rent_key);
    END IF;
END $$;

DROP TRIGGER IF EXISTS trg_rent_samples_updated_at ON rent_samples;
CREATE TRIGGER trg_rent_samples_updated_at
    BEFORE UPDATE ON rent_samples
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- -----------------------------------------------------------------------------
-- transport_stations：交通站点（US-012 / US-044）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transport_stations (
    id                   bigint            GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    station_key          varchar(64)       NOT NULL UNIQUE,
    station_name         varchar(128)      NOT NULL,
    station_type         varchar(16)       NOT NULL,
    line_name            varchar(64),
    longitude            double precision  NOT NULL,
    latitude             double precision  NOT NULL,
    daily_passenger_flow integer,
    exit_count           smallint,
    service_hours        varchar(32),
    source               varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    data_source          varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    is_deleted           boolean           NOT NULL DEFAULT false,
    created_at           timestamptz       NOT NULL DEFAULT now(),
    updated_at           timestamptz       NOT NULL DEFAULT now(),
    geom                 geography(Point, 4326) GENERATED ALWAYS AS (
                             ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
                         ) STORED,
    CONSTRAINT ck_transport_type CHECK (station_type IN ('地铁', '公交', '停车场')),
    CONSTRAINT ck_transport_source CHECK (source IN ('AMAP', 'BAIDU', 'NBS', 'FIXTURE')),
    CONSTRAINT ck_transport_data_source CHECK (data_source IN ('LIVE', 'FIXTURE'))
);

COMMENT ON TABLE transport_stations IS '地铁/公交/停车场站点（A4 扩展表，AI 人流量与可达性特征源）';
COMMENT ON COLUMN transport_stations.daily_passenger_flow IS '日均客流，单位：人次/日';

DROP TRIGGER IF EXISTS trg_transport_stations_updated_at ON transport_stations;
CREATE TRIGGER trg_transport_stations_updated_at
    BEFORE UPDATE ON transport_stations
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- -----------------------------------------------------------------------------
-- competitors：竞品门店（US-030 / US-031 / US-032）
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS competitors (
    id                     bigint            GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    competitor_key         varchar(64)       NOT NULL UNIQUE,
    brand_name             varchar(64)       NOT NULL,
    brand_type             varchar(16)       NOT NULL,
    store_name             varchar(128)      NOT NULL,
    category               varchar(32)       NOT NULL,
    longitude              double precision  NOT NULL,
    latitude               double precision  NOT NULL,
    rating                 numeric(2, 1),
    review_count           integer,
    estimated_daily_traffic integer,
    avg_order_value_yuan   numeric(10, 2),
    business_area_sqm      numeric(10, 2),
    source                 varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    data_source            varchar(16)       NOT NULL DEFAULT 'FIXTURE',
    is_deleted             boolean           NOT NULL DEFAULT false,
    created_at             timestamptz       NOT NULL DEFAULT now(),
    updated_at             timestamptz       NOT NULL DEFAULT now(),
    geom                   geography(Point, 4326) GENERATED ALWAYS AS (
                               ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
                           ) STORED,
    CONSTRAINT ck_competitor_brand_type CHECK (
        brand_type IN ('餐饮', '零售', '咖啡', '便利店', '服饰', '健身')
    ),
    CONSTRAINT ck_competitor_source CHECK (source IN ('AMAP', 'BAIDU', 'NBS', 'FIXTURE')),
    CONSTRAINT ck_competitor_data_source CHECK (data_source IN ('LIVE', 'FIXTURE'))
);

COMMENT ON TABLE competitors IS '竞品门店数据（A4 扩展表，AI 竞争环境维度特征源）';
COMMENT ON COLUMN competitors.estimated_daily_traffic IS '估算日均客流，单位：人次/日（估算值，仅供相对比较）';
COMMENT ON COLUMN competitors.avg_order_value_yuan IS '估算客单价，单位：元/单';

DROP TRIGGER IF EXISTS trg_competitors_updated_at ON competitors;
CREATE TRIGGER trg_competitors_updated_at
    BEFORE UPDATE ON competitors
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- <<< END vendored: 003_support_tables.sql

-- ---------------------------------------------------------------------------
-- >>> BEGIN vendored: 004_indexes.sql
-- ---------------------------------------------------------------------------

-- =============================================================================
-- 004_indexes.sql
-- AISSPRO 数据层 · 索引
--
-- 所属：06_数据工程 (A4 DataEngineer)
-- 说明：空间索引统一使用 GiST，配合 geography 类型实现 **米制** 距离查询
--       （ST_DWithin(geography, geography, meters) 可走该索引）。
-- =============================================================================

-- 空间索引：半径圈查询（500m / 1km / 3km）走索引，避免全表扫描
CREATE INDEX IF NOT EXISTS idx_pois_geom
    ON pois USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_population_density_geom
    ON population_density USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_rent_samples_geom
    ON rent_samples USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_transport_stations_geom
    ON transport_stations USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_competitors_geom
    ON competitors USING GIST (geom);

-- 业态过滤 + 逻辑删除过滤（半径查询的常用组合条件）
-- 说明：使用复合索引 (category, is_deleted) 而非部分索引，避免查询计划器把
--       该索引误选为半径查询的驱动扫描（部分索引谓词仅覆盖 is_deleted，
--       会导致扫描全部有效行后再做距离过滤）。
CREATE INDEX IF NOT EXISTS idx_pois_category
    ON pois (category, is_deleted);
CREATE INDEX IF NOT EXISTS idx_pois_source
    ON pois (source);

-- 竞品按品牌 / 业态过滤
CREATE INDEX IF NOT EXISTS idx_competitors_brand
    ON competitors (brand_name, is_deleted);
CREATE INDEX IF NOT EXISTS idx_competitors_brand_type
    ON competitors (brand_type, is_deleted);

-- 交通站点按类型过滤
CREATE INDEX IF NOT EXISTS idx_transport_stations_type
    ON transport_stations (station_type, is_deleted);

-- 人口表按年份过滤
CREATE INDEX IF NOT EXISTS idx_population_density_year
    ON population_density (data_year);

-- 名称模糊检索（US-030 竞品检索 / POI 检索）
CREATE INDEX IF NOT EXISTS idx_pois_name_trgm
    ON pois USING GIN (name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_competitors_store_name_trgm
    ON competitors USING GIN (store_name gin_trgm_ops);

-- <<< END vendored: 004_indexes.sql

-- ---------------------------------------------------------------------------
-- >>> BEGIN vendored: 005_radius_functions.sql
-- ---------------------------------------------------------------------------

-- =============================================================================
-- 005_radius_functions.sql
-- AISSPRO 数据层 · 半径圈查询函数（500m / 1km / 3km）
--
-- 所属：06_数据工程 (A4 DataEngineer)
-- 需求来源：业务需求调研报告 1.2 / 2.2.3 ——「周边 500 米至 3 公里范围」；
--           看板接口 3：GET /api/v1/data/poi?longitude=&latitude=&radius_m=&category=
--
-- 实现说明：
--   * 使用 geography 类型 + ST_DWithin，**距离单位为米**，且可命中 GiST 空间索引；
--   * 逻辑删除数据（is_deleted = true）一律不返回；
--   * 返回列含 data_source（LIVE / FIXTURE），与看板「数据真实性标记」约定一致。
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 数据真实性映射：source -> data_source
--   FIXTURE -> FIXTURE（合成数据）；其余来源系统 -> LIVE（真实 API）
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION aisspro_data_source(p_source varchar)
RETURNS varchar
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE WHEN p_source = 'FIXTURE' THEN 'FIXTURE' ELSE 'LIVE' END;
$$;

COMMENT ON FUNCTION aisspro_data_source(varchar) IS '来源系统到数据真实性标识的映射（FIXTURE/LIVE）';

-- -----------------------------------------------------------------------------
-- 通用半径查询：pois_within_radius
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION pois_within_radius(
    p_longitude double precision,
    p_latitude  double precision,
    p_radius_m  double precision,
    p_category  varchar DEFAULT NULL,
    p_limit     integer DEFAULT 1000
)
RETURNS TABLE (
    id           bigint,
    name         varchar,
    category     varchar,
    longitude    double precision,
    latitude     double precision,
    address      varchar,
    source       varchar,
    data_source  varchar,
    distance_m   double precision
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        p.id,
        p.name,
        p.category,
        p.longitude,
        p.latitude,
        p.address,
        p.source,
        aisspro_data_source(p.source) AS data_source,
        ST_Distance(
            p.geom,
            ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326)::geography
        ) AS distance_m
    FROM pois p
    WHERE p.is_deleted = false
      AND ST_DWithin(
            p.geom,
            ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326)::geography,
            p_radius_m
          )
      AND (p_category IS NULL OR p.category = p_category)
    ORDER BY distance_m ASC
    LIMIT GREATEST(p_limit, 0);
$$;

COMMENT ON FUNCTION pois_within_radius(double precision, double precision, double precision, varchar, integer)
    IS '半径圈查询（米）：返回半径内 POI 及其到中心的距离';

-- -----------------------------------------------------------------------------
-- 便捷函数：500m / 1km / 3km
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION pois_within_500m(
    p_longitude double precision,
    p_latitude  double precision,
    p_category  varchar DEFAULT NULL,
    p_limit     integer DEFAULT 1000
)
RETURNS TABLE (
    id           bigint,
    name         varchar,
    category     varchar,
    longitude    double precision,
    latitude     double precision,
    address      varchar,
    source       varchar,
    data_source  varchar,
    distance_m   double precision
)
LANGUAGE sql
STABLE
AS $$
    SELECT * FROM pois_within_radius(p_longitude, p_latitude, 500, p_category, p_limit);
$$;

CREATE OR REPLACE FUNCTION pois_within_1km(
    p_longitude double precision,
    p_latitude  double precision,
    p_category  varchar DEFAULT NULL,
    p_limit     integer DEFAULT 1000
)
RETURNS TABLE (
    id           bigint,
    name         varchar,
    category     varchar,
    longitude    double precision,
    latitude     double precision,
    address      varchar,
    source       varchar,
    data_source  varchar,
    distance_m   double precision
)
LANGUAGE sql
STABLE
AS $$
    SELECT * FROM pois_within_radius(p_longitude, p_latitude, 1000, p_category, p_limit);
$$;

CREATE OR REPLACE FUNCTION pois_within_3km(
    p_longitude double precision,
    p_latitude  double precision,
    p_category  varchar DEFAULT NULL,
    p_limit     integer DEFAULT 1000
)
RETURNS TABLE (
    id           bigint,
    name         varchar,
    category     varchar,
    longitude    double precision,
    latitude     double precision,
    address      varchar,
    source       varchar,
    data_source  varchar,
    distance_m   double precision
)
LANGUAGE sql
STABLE
AS $$
    SELECT * FROM pois_within_radius(p_longitude, p_latitude, 3000, p_category, p_limit);
$$;

-- -----------------------------------------------------------------------------
-- 业态统计（AIEngineer 取特征用）：半径内各业态 POI 数量
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION poi_category_stats_within_radius(
    p_longitude double precision,
    p_latitude  double precision,
    p_radius_m  double precision
)
RETURNS TABLE (
    category     varchar,
    poi_count    bigint,
    radius_m     double precision
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        p.category,
        count(*)::bigint AS poi_count,
        p_radius_m::double precision AS radius_m
    FROM pois p
    WHERE p.is_deleted = false
      AND ST_DWithin(
            p.geom,
            ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326)::geography,
            p_radius_m
          )
    GROUP BY p.category, p_radius_m
    ORDER BY poi_count DESC;
$$;

-- -----------------------------------------------------------------------------
-- 竞品半径查询（US-030）
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION competitors_within_radius(
    p_longitude double precision,
    p_latitude  double precision,
    p_radius_m  double precision,
    p_brand_type varchar DEFAULT NULL,
    p_limit     integer DEFAULT 2000
)
RETURNS TABLE (
    id                     bigint,
    brand_name             varchar,
    brand_type             varchar,
    store_name             varchar,
    category               varchar,
    longitude              double precision,
    latitude               double precision,
    rating                 numeric,
    review_count           integer,
    estimated_daily_traffic integer,
    source                 varchar,
    data_source            varchar,
    distance_m             double precision
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        c.id,
        c.brand_name,
        c.brand_type,
        c.store_name,
        c.category,
        c.longitude,
        c.latitude,
        c.rating,
        c.review_count,
        c.estimated_daily_traffic,
        c.source,
        aisspro_data_source(c.source) AS data_source,
        ST_Distance(
            c.geom,
            ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326)::geography
        ) AS distance_m
    FROM competitors c
    WHERE c.is_deleted = false
      AND ST_DWithin(
            c.geom,
            ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326)::geography,
            p_radius_m
          )
      AND (p_brand_type IS NULL OR c.brand_type = p_brand_type)
    ORDER BY distance_m ASC
    LIMIT GREATEST(p_limit, 0);
$$;

-- -----------------------------------------------------------------------------
-- 最近交通站点（AIEngineer 可达性特征）
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION nearest_transport_stations(
    p_longitude double precision,
    p_latitude  double precision,
    p_radius_m  double precision DEFAULT 3000,
    p_limit     integer DEFAULT 10
)
RETURNS TABLE (
    id                   bigint,
    station_name         varchar,
    station_type         varchar,
    line_name            varchar,
    daily_passenger_flow integer,
    source               varchar,
    data_source          varchar,
    distance_m           double precision
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        t.id,
        t.station_name,
        t.station_type,
        t.line_name,
        t.daily_passenger_flow,
        t.source,
        aisspro_data_source(t.source) AS data_source,
        ST_Distance(
            t.geom,
            ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326)::geography
        ) AS distance_m
    FROM transport_stations t
    WHERE t.is_deleted = false
      AND ST_DWithin(
            t.geom,
            ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326)::geography,
            p_radius_m
          )
    ORDER BY distance_m ASC
    LIMIT GREATEST(p_limit, 0);
$$;

-- <<< END vendored: 005_radius_functions.sql
