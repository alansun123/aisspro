-- =============================================================================
-- V2__locations.sql
-- AISSPRO 业务表：locations（候选点位与已保存方案）
--
-- 契约来源：00_项目管理/03_协同看板.md「契约冻结」+「枚举取值域冻结」
-- 字段来源：06_数据工程/schemas/locations.schema.json（A4 维护，A2 按同一 schema 建表）
-- 归属：A2 Backend（业务表，建表方唯一）
--
-- 冻结字段（9 个，与看板逐字段一致，无增无减）：
--   id, name, longitude, latitude, brand_type, budget_per_sqm,
--   is_deleted, created_at, updated_at
--
-- 类型裁决（Chief · 2026-12-05）：
--   * is_deleted 使用 boolean（A4 DDL 与看板裁决一致），非 MySQL 风格 TINYINT；
--   * created_at / updated_at 使用 timestamptz；
--   * id 为 bigint GENERATED ALWAYS AS IDENTITY。
--
-- 枚举裁决：
--   * brand_type = 6 值（餐饮/零售/咖啡/便利店/服饰/健身），**与 pois.category 的 8 值
--     是两个不同字段，不共用枚举**；
--   * pois.category 的 8 值 CHECK 由 A4 在 V1 基线迁移中建立，此处不得重复定义。
--
-- 本脚本禁止 DROP TABLE，逻辑删除一律通过 is_deleted。
-- =============================================================================

CREATE TABLE IF NOT EXISTS locations (
    id              bigint              GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            varchar(128)        NOT NULL,
    longitude       double precision    NOT NULL,
    latitude        double precision    NOT NULL,
    brand_type      varchar(32)         NOT NULL,
    budget_per_sqm  integer             NOT NULL,
    is_deleted      boolean             NOT NULL DEFAULT false,
    created_at      timestamptz         NOT NULL DEFAULT now(),
    updated_at      timestamptz         NOT NULL DEFAULT now(),
    CONSTRAINT ck_locations_longitude CHECK (longitude BETWEEN -180 AND 180),
    CONSTRAINT ck_locations_latitude  CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT ck_locations_budget    CHECK (budget_per_sqm > 0),
    CONSTRAINT ck_locations_brand_type CHECK (
        brand_type IN ('餐饮', '零售', '咖啡', '便利店', '服饰', '健身')
    )
);

COMMENT ON TABLE locations IS '候选点位与已保存方案（看板冻结表）';
COMMENT ON COLUMN locations.brand_type IS '待选址品牌业态（6 值枚举，与 pois.category 独立）';
COMMENT ON COLUMN locations.budget_per_sqm IS '预算租金上限，单位：元/平方米/月';
COMMENT ON COLUMN locations.is_deleted IS '逻辑删除：false=未删除，true=已删除';

-- -----------------------------------------------------------------------------
-- updated_at 自动维护：复用 A4 的 aisspro_set_updated_at()（V1 基线已建）
-- -----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_locations_updated_at ON locations;
CREATE TRIGGER trg_locations_updated_at
    BEFORE UPDATE ON locations
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- -----------------------------------------------------------------------------
-- 索引
-- -----------------------------------------------------------------------------

-- 按业态筛选未删除方案（前端列表筛选）
CREATE INDEX IF NOT EXISTS idx_locations_brand_type
    ON locations (brand_type) WHERE is_deleted = false;

-- 自然键定位：评估候选去重与方案 upsert 均走该索引
-- （name + 坐标 + 业态）相同视为同一方案，允许同名不同方案共存于不同坐标
CREATE INDEX IF NOT EXISTS idx_locations_name_geo_brand
    ON locations (name, longitude, latitude, brand_type) WHERE is_deleted = false;

-- 自然键唯一约束：把「保存方案 / 评估候选」的幂等 upsert 语义落到数据库，
-- 并发写入同一自然键时由数据库拦截（应用层捕获 DuplicateKeyException 后回查）。
-- 部分索引条件 is_deleted = false：逻辑删除后的同名方案可重新创建。
CREATE UNIQUE INDEX IF NOT EXISTS uk_locations_natural
    ON locations (name, longitude, latitude, brand_type) WHERE is_deleted = false;

-- 坐标范围查询
CREATE INDEX IF NOT EXISTS idx_locations_longitude_latitude
    ON locations (longitude, latitude);
