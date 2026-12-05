package com.xiangmeng.locationsystem.location.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import com.xiangmeng.locationsystem.location.mapper.JsonbTypeHandler;
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import lombok.Getter;
import lombok.Setter;

/**
 * 评分结果（冻结表 {@code location_scores}，10 个字段）。
 *
 * <p>字段与 {@code 06_数据工程/schemas/location_scores.schema.json} 逐字段一致：
 * id / location_id / total_score / dimensions(JSONB) / model_version /
 * risk_level / evaluated_at / is_deleted / created_at / updated_at。
 *
 * @author A2 Backend
 */
@Getter
@Setter
@TableName(value = "location_scores", autoResultMap = true)
public class LocationScore {

    /** 主键，自增标识。 */
    @TableId(type = IdType.AUTO)
    private Long id;

    /** 关联候选点位（→ locations.id）。 */
    private Long locationId;

    /** 综合评分（0–100）。 */
    private BigDecimal totalScore;

    /** 五维评分分解（JSONB）。 */
    @TableField(typeHandler = JsonbTypeHandler.class)
    private List<DimensionScore> dimensions;

    /** 模型版本号。 */
    private String modelVersion;

    /** 风险等级 LOW / MEDIUM / HIGH。 */
    private String riskLevel;

    /** 评分计算时间。 */
    private OffsetDateTime evaluatedAt;

    /** 逻辑删除标记。 */
    @TableLogic
    private Boolean isDeleted;

    /** 创建时间。 */
    private OffsetDateTime createdAt;

    /** 最后更新时间（由数据库触发器维护）。 */
    private OffsetDateTime updatedAt;
}
