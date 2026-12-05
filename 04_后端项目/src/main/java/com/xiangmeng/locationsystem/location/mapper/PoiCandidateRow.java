package com.xiangmeng.locationsystem.location.mapper;

import lombok.Getter;
import lombok.Setter;

/**
 * 半径查询返回的 POI 行（来自 A4 的 {@code pois_within_radius} 函数）。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class PoiCandidateRow {

    /** POI 主键。 */
    private Long id;

    /** POI 名称。 */
    private String name;

    /** POI 业态（8 值枚举）。 */
    private String category;

    /** 经度（WGS84）。 */
    private Double longitude;

    /** 纬度（WGS84）。 */
    private Double latitude;

    /** 地址。 */
    private String address;

    /** 来源系统。 */
    private String source;

    /** 数据真实性标记。 */
    private String dataSource;

    /** 到查询中心的距离（米）。 */
    private Double distanceM;
}
