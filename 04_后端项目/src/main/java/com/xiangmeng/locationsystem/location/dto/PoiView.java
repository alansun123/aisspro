package com.xiangmeng.locationsystem.location.dto;

import lombok.Getter;
import lombok.Setter;

/**
 * POI 查询结果视图。
 *
 * <p>{@code address} 已做脱敏处理（评审问题 13）。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class PoiView {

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

    /** 地址（已脱敏）。 */
    private String address;

    /** 来源系统：AMAP / BAIDU / NBS / FIXTURE。 */
    private String source;

    /** 数据真实性标记：FIXTURE（合成数据）或 LIVE（真实 API）。 */
    private String dataSource;

    /** 到查询中心的距离（米）。 */
    private Double distanceM;
}
