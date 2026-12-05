package com.xiangmeng.locationsystem.ai;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * AI 评分服务的单个候选点位（接口 2 请求元素）。
 *
 * <p>字段与 @AIEngineer 的 {@code Candidate} 模型逐字段对齐，
 * 其 {@code extra="forbid"} 意味着多传字段会被拒绝，因此这里严格只传 6 个字段。
 *
 * @param locationId       候选点位业务主键（由后端给定）
 * @param longitude        经度（度）
 * @param latitude         纬度（度）
 * @param poiCount         半径内 POI 数量
 * @param rentPerSqm       每平米租金（元/㎡/月）
 * @param populationDensity 周边人口密度（人/km²）
 * @author A2 Backend
 */
@JsonIgnoreProperties(ignoreUnknown = false)
public record AiCandidate(
        @JsonProperty("location_id") long locationId,
        @JsonProperty("longitude") double longitude,
        @JsonProperty("latitude") double latitude,
        @JsonProperty("poi_count") int poiCount,
        @JsonProperty("rent_per_sqm") double rentPerSqm,
        @JsonProperty("population_density") double populationDensity) {
}
