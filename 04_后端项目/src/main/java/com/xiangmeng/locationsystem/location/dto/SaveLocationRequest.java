package com.xiangmeng.locationsystem.location.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.Getter;
import lombok.Setter;

/**
 * 保存选址方案请求。
 *
 * <p>字段与冻结表 {@code locations} 对齐：
 * {@code name / longitude / latitude / brand_type / budget_per_sqm}。
 *
 * @author A2 Backend
 */
@Getter
@Setter
public class SaveLocationRequest {

    /** 方案名称。 */
    @NotBlank(message = "name 不能为空")
    @Size(max = 128, message = "name 长度不能超过 128")
    private String name;

    /** 经度（WGS84）。 */
    @NotNull(message = "longitude 不能为空")
    @DecimalMin(value = "-180.0", message = "longitude 必须在 -180 ~ 180 之间")
    @DecimalMax(value = "180.0", message = "longitude 必须在 -180 ~ 180 之间")
    private Double longitude;

    /** 纬度（WGS84）。 */
    @NotNull(message = "latitude 不能为空")
    @DecimalMin(value = "-90.0", message = "latitude 必须在 -90 ~ 90 之间")
    @DecimalMax(value = "90.0", message = "latitude 必须在 -90 ~ 90 之间")
    private Double latitude;

    /** 待选址品牌业态（6 值枚举）。 */
    @NotBlank(message = "brand_type 不能为空")
    @Pattern(regexp = "^(餐饮|零售|咖啡|便利店|服饰|健身)$",
            message = "brand_type 取值非法，可选：餐饮/零售/咖啡/便利店/服饰/健身")
    private String brandType;

    /** 预算租金上限（元/平方米/月）。 */
    @NotNull(message = "budget_per_sqm 不能为空")
    @Min(value = 1, message = "budget_per_sqm 必须大于 0")
    @Max(value = 100000, message = "budget_per_sqm 超出合理范围")
    private Integer budgetPerSqm;
}
