package com.xiangmeng.locationsystem.ai;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * AI 评分服务返回的单个维度分解。
 *
 * @param code         维度编码
 * @param label        维度中文标签
 * @param score        该维度得分（0–100）
 * @param weight       归一化权重
 * @param contribution 对综合分的贡献值（score × weight）
 * @author A2 Backend
 */
@JsonIgnoreProperties(ignoreUnknown = false)
public record AiDimension(
        @JsonProperty("code") String code,
        @JsonProperty("label") String label,
        @JsonProperty("score") double score,
        @JsonProperty("weight") double weight,
        @JsonProperty("contribution") double contribution) {
}
