package com.xiangmeng.locationsystem.ai;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

/**
 * AI 评分服务请求体（接口 2）。
 *
 * <pre>{@code
 * {
 *   "candidates": [ { "location_id": 1, "longitude": 121.4737, "latitude": 31.2304,
 *                     "poi_count": 42, "rent_per_sqm": 760, "population_density": 18300 } ],
 *   "weights": { "traffic": 0.3 },
 *   "brand_type": "餐饮"
 * }
 * }</pre>
 *
 * @param candidates 候选点位列表，至少 1 条
 * @param weights    维度权重（可部分指定，服务端归一化到 1.0）
 * @param brandType  业态名称
 * @author A2 Backend
 */
@JsonIgnoreProperties(ignoreUnknown = false)
public record AiScoreRequest(
        @JsonProperty("candidates") List<AiCandidate> candidates,
        @JsonProperty("weights") Map<String, Double> weights,
        @JsonProperty("brand_type") String brandType) {
}
