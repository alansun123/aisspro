package com.xiangmeng.locationsystem.location.dto;

import java.time.OffsetDateTime;
import lombok.Getter;
import lombok.Setter;

/**
 * 选址方案详情（{@code GET /api/v1/locations/{id}}）。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class LocationDetailResponse {

    /** 方案主键。 */
    private Long id;

    /** 方案名称。 */
    private String name;

    /** 经度（WGS84）。 */
    private Double longitude;

    /** 纬度（WGS84）。 */
    private Double latitude;

    /** 待选址品牌业态。 */
    private String brandType;

    /** 预算租金上限（元/平方米/月）。 */
    private Integer budgetPerSqm;

    /** 创建时间。 */
    private OffsetDateTime createdAt;

    /** 最后更新时间。 */
    private OffsetDateTime updatedAt;

    /** 最近一次评分（无评分记录时为 null）。 */
    private LocationScoreView latestScore;
}
