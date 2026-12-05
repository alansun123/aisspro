-- =============================================================================
-- V3__location_scores.sql
-- AISSPRO 业务表：location_scores（评分结果，五维分解用 JSONB 存储）
--
-- 契约来源：00_项目管理/03_协同看板.md「契约冻结」
-- 字段来源：06_数据工程/schemas/location_scores.schema.json（A4 维护，A2 按同一 schema 建表）
-- 归属：A2 Backend（业务表，建表方唯一）
--
-- 冻结字段（10 个，与看板逐字段一致，无增无减）：
--   id, location_id, total_score, dimensions, model_version, risk_level,
--   evaluated_at, is_deleted, created_at, updated_at
--
-- dimensions 为 JSONB，元素结构（契约冻结）：
--   { "code": "traffic", "label": "人流量", "score": 88.0,
--     "weight": 0.3, "contribution": 26.4 }
--
-- 枚举裁决：risk_level = LOW / MEDIUM / HIGH（3 值）。
--
-- 本脚本禁止 DROP TABLE，逻辑删除一律通过 is_deleted。
-- =============================================================================

CREATE TABLE IF NOT EXISTS location_scores (
    id            bigint              GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location_id   bigint              NOT NULL REFERENCES locations (id) ON DELETE CASCADE,
    total_score   numeric(5, 2)       NOT NULL,
    dimensions    jsonb               NOT NULL,
    model_version varchar(64)         NOT NULL,
    risk_level    varchar(8)          NOT NULL,
    evaluated_at  timestamptz         NOT NULL,
    is_deleted    boolean             NOT NULL DEFAULT false,
    created_at    timestamptz         NOT NULL DEFAULT now(),
    updated_at    timestamptz         NOT NULL DEFAULT now(),
    CONSTRAINT ck_location_scores_total_score CHECK (total_score BETWEEN 0 AND 100),
    CONSTRAINT ck_location_scores_risk_level CHECK (
        risk_level IN ('LOW', 'MEDIUM', 'HIGH')
    )
);

COMMENT ON TABLE location_scores IS '评分结果：AI 评分服务输出的综合分与五维分解（看板冻结表）';
COMMENT ON COLUMN location_scores.dimensions IS '五维分解明细，元素含 code/label/score/weight/contribution';
COMMENT ON COLUMN location_scores.total_score IS '综合评分，取值 0–100';
COMMENT ON COLUMN location_scores.model_version IS 'AI 模型版本号，便于回溯与灰度';
COMMENT ON COLUMN location_scores.evaluated_at IS '评分计算时间（AI 服务侧时间戳）';

-- -----------------------------------------------------------------------------
-- updated_at 自动维护：复用 A4 的 aisspro_set_updated_at()（V1 基线已建）
-- -----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_location_scores_updated_at ON location_scores;
CREATE TRIGGER trg_location_scores_updated_at
    BEFORE UPDATE ON location_scores
    FOR EACH ROW EXECUTE FUNCTION aisspro_set_updated_at();

-- -----------------------------------------------------------------------------
-- 索引
-- -----------------------------------------------------------------------------

-- 按候选点位查历史评分（方案详情取最新评分走该索引倒序）
CREATE INDEX IF NOT EXISTS idx_location_scores_location_id
    ON location_scores (location_id) WHERE is_deleted = false;

-- 按评分时间倒序（最近评估列表）
CREATE INDEX IF NOT EXISTS idx_location_scores_evaluated_at
    ON location_scores (evaluated_at DESC);

-- 按模型版本回溯（模型效果对比）
CREATE INDEX IF NOT EXISTS idx_location_scores_model_version
    ON location_scores (model_version);
