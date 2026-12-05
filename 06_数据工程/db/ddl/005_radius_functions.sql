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
