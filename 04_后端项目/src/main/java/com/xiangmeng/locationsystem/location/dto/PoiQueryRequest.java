package com.xiangmeng.locationsystem.location.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import lombok.Getter;
import lombok.Setter;

/**
 * POI 半径查询请求（协同看板「接口 3」）。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class PoiQueryRequest {

    /** 中心点经度（WGS84）。 */
    @NotNull(message = "longitude 不能为空")
    @DecimalMin(value = "-180.0", message = "longitude 必须在 -180 ~ 180 之间")
    @DecimalMax(value = "180.0", message = "longitude 必须在 -180 ~ 180 之间")
    private Double longitude;

    /** 中心点纬度（WGS84）。 */
    @NotNull(message = "latitude 不能为空")
    @DecimalMin(value = "-90.0", message = "latitude 必须在 -90 ~ 90 之间")
    @DecimalMax(value = "90.0", message = "latitude 必须在 -90 ~ 90 之间")
    private Double latitude;

    /** 查询半径（米）。 */
    @NotNull(message = "radius_m 不能为空")
    @Min(value = 50, message = "radius_m 不能小于 50 米")
    @Max(value = 5000, message = "radius_m 不能大于 5000 米")
    private Integer radiusM;

    /** 业态过滤（8 值枚举，与 locations.brand_type 独立）；为空表示不过滤。 */
    @Pattern(regexp = "^(餐饮|零售|医疗|教育|交通|办公|休闲娱乐|居住)$",
            message = "category 取值非法，可选：餐饮/零售/医疗/教育/交通/办公/休闲娱乐/居住")
    private String category;

    /** 页码，从 1 开始。 */
    @Min(value = 1, message = "page 必须大于等于 1")
    private Integer page = 1;

    /** 每页条数。 */
    @Min(value = 1, message = "size 必须大于等于 1")
    @Max(value = 100, message = "size 不能大于 100")
    private Integer size;
}
