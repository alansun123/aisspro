package com.xiangmeng.locationsystem.ai;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

/**
 * AI 评分服务响应体（接口 2）。
 *
 * @param modelVersion 模型版本号
 * @param scoredAt     评分时间（ISO8601，UTC）
 * @param results      各候选点位的评分结果，顺序与请求一致
 * @author A2 Backend
 */
@JsonIgnoreProperties(ignoreUnknown = false)
public record AiScoreResponse(
        @JsonProperty("model_version") String modelVersion,
        @JsonProperty("scored_at") String scoredAt,
        @JsonProperty("results") List<AiScoreResult> results) {
}
