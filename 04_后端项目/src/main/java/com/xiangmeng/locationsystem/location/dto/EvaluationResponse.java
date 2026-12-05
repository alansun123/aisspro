package com.xiangmeng.locationsystem.location.dto;

import java.util.List;
import lombok.Getter;
import lombok.Setter;

/**
 * 选址评估响应（协同看板「接口 1」Response.data）。
 *
 * <p>字段与冻结契约逐字段对齐：
 * {@code evaluation_id / candidates / model_version / data_freshness}。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class EvaluationResponse {

    /** 本次评估的唯一标识（UUID）。 */
    private String evaluationId;

    /** 候选点位及其评分。 */
    private List<CandidateResult> candidates;

    /** AI 模型版本号。 */
    private String modelVersion;

    /** 数据新鲜度（数据层最新更新时间，格式 yyyy-MM-dd）。 */
    private String dataFreshness;
}
