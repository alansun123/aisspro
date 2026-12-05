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
