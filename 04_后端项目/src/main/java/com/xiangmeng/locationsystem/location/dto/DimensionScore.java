package com.xiangmeng.locationsystem.location.dto;

/**
 * 单个评分维度的分解明细。
 *
 * <p>契约冻结的元素结构：{@code {code, label, score, weight, contribution}}。
 * 同时用作 {@code location_scores.dimensions} JSONB 列的序列化结构。
 *
 * @param code         维度编码（traffic / population / rent / competition / visibility）
 * @param label        维度中文标签
 * @param score        维度得分（0–100）
 * @param weight       归一化权重（5 个维度之和为 1.0）
 * @param contribution 对综合分的贡献值（score × weight）
 * @author A2 Backend
 */
public record DimensionScore(String code, String label, double score, double weight, double contribution) {
}
