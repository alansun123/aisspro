package com.xiangmeng.locationsystem.location.dto;

import java.util.List;
import lombok.Getter;
import lombok.Setter;

/**
 * 候选点位及其评分（协同看板「接口 1」candidates 元素）。
 *
 * <p>字段与冻结契约逐字段对齐：
 * {@code location_id / name / longitude / latitude / total_score /
 * dimensions / risk_level / data_source}。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class CandidateResult {

    /** 候选点位业务主键（locations.id）。 */
    private Long locationId;

    /** 候选点位名称。 */
    private String name;

    /** 经度（WGS84）。 */
    private Double longitude;

    /** 纬度（WGS84）。 */
    private Double latitude;

    /** 综合评分（0–100）。 */
    private Double totalScore;

    /** 五维评分分解。 */
    private List<DimensionScore> dimensions;

    /** 风险等级 LOW / MEDIUM / HIGH。 */
    private String riskLevel;

    /** 数据真实性标记：FIXTURE（合成数据）或 LIVE（真实 API）。 */
    private String dataSource;
}
