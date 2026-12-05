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
