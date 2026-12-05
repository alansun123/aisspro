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
