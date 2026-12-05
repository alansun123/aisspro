package com.xiangmeng.locationsystem.location.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import java.time.OffsetDateTime;
import lombok.Getter;
import lombok.Setter;

/**
 * 候选点位与已保存方案（冻结表 {@code locations}，9 个字段）。
 *
 * <p>字段与 {@code 06_数据工程/schemas/locations.schema.json} 逐字段一致：
 * id / name / longitude / latitude / brand_type / budget_per_sqm /
 * is_deleted / created_at / updated_at。
 *
 * @author A2 Backend
 */
@Getter
@Setter
@TableName("locations")
public class Location {

    /** 主键，自增标识。 */
    @TableId(type = IdType.AUTO)
    private Long id;

    /** 候选点位名称。 */
    private String name;

    /** 经度（WGS84）。 */
    private Double longitude;

    /** 纬度（WGS84）。 */
    private Double latitude;

    /** 待选址品牌业态（6 值枚举，与 pois.category 独立）。 */
    private String brandType;

    /** 预算租金上限（元/平方米/月）。 */
    private Integer budgetPerSqm;

    /** 逻辑删除标记。 */
    @TableLogic
    private Boolean isDeleted;

    /** 创建时间。 */
    private OffsetDateTime createdAt;

    /** 最后更新时间（由数据库触发器维护）。 */
    private OffsetDateTime updatedAt;
}
