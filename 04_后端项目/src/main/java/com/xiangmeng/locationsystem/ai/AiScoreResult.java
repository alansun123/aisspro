package com.xiangmeng.locationsystem.ai;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

/**
 * AI 评分服务返回的单个候选点位评分结果。
 *
 * @param locationId  候选点位业务主键
 * @param totalScore  综合得分（0–100）
 * @param dimensions  五维分解明细
 * @param riskLevel   风险等级 LOW / MEDIUM / HIGH
 * @author A2 Backend
 */
@JsonIgnoreProperties(ignoreUnknown = false)
public record AiScoreResult(
        @JsonProperty("location_id") long locationId,
        @JsonProperty("total_score") double totalScore,
        @JsonProperty("dimensions") List<AiDimension> dimensions,
        @JsonProperty("risk_level") String riskLevel) {
}
