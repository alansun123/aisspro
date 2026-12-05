package com.xiangmeng.locationsystem.location.dto;

import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import lombok.Getter;
import lombok.Setter;

/**
 * 评分结果视图。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class LocationScoreView {

    /** 评分记录主键。 */
    private Long id;

    /** 关联候选点位。 */
    private Long locationId;

    /** 综合评分（0–100）。 */
    private BigDecimal totalScore;

    /** 五维评分分解。 */
    private List<DimensionScore> dimensions;

    /** 模型版本号。 */
    private String modelVersion;

    /** 风险等级。 */
    private String riskLevel;

    /** 评分计算时间。 */
    private OffsetDateTime evaluatedAt;
}
