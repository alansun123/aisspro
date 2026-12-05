package com.xiangmeng.locationsystem.location.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.util.Map;
import lombok.Getter;
import lombok.Setter;

/**
 * 选址评估请求（协同看板「接口 1」）。
 *
 * <p>字段与冻结契约逐字段对齐：
 * {@code brand_type / longitude / latitude / radius_m / budget_per_sqm / weights}。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class EvaluateLocationRequest {

    /** 待选址品牌业态（6 值枚举）。 */
    @NotBlank(message = "brand_type 不能为空")
    @Pattern(regexp = "^(餐饮|零售|咖啡|便利店|服饰|健身)$",
            message = "brand_type 取值非法，可选：餐饮/零售/咖啡/便利店/服饰/健身")
    private String brandType;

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

    /** 评估半径（米）。 */
    @NotNull(message = "radius_m 不能为空")
    @Min(value = 100, message = "radius_m 不能小于 100 米")
    @Max(value = 5000, message = "radius_m 不能大于 5000 米")
    private Integer radiusM;

    /** 预算租金上限（元/平方米/月）。 */
    @NotNull(message = "budget_per_sqm 不能为空")
    @Min(value = 1, message = "budget_per_sqm 必须大于 0")
    @Max(value = 100000, message = "budget_per_sqm 超出合理范围")
    private Integer budgetPerSqm;

    /** 维度权重（可部分指定，未指定维度取默认值，总和归一化到 1.0）。 */
    private Map<String, Double> weights;
}
