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
