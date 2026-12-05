package com.xiangmeng.locationsystem.location.mapper;

import lombok.Getter;
import lombok.Setter;

/**
 * 候选点位的 AI 特征（对应接口 2 请求中的三项特征）。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class CandidateFeatures {

    /** 候选点位周边 POI 数量。 */
    private Integer poiCount;

    /** 最近租金样本单价（元/平方米/月）；无样本时为 null。 */
    private java.math.BigDecimal rentPerSqm;

    /** 最近行政区人口密度（人/km²）；无数据时为 null。 */
    private Double populationDensity;
}
