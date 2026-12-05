package com.xiangmeng.locationsystem.location.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.xiangmeng.locationsystem.location.entity.LocationScore;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

/**
 * 评分结果 Mapper。
 *
 * @author A2 Backend
 */
@Mapper
public interface LocationScoreMapper extends BaseMapper<LocationScore> {

    /**
     * 查询某候选点位的最新一条评分。
     *
     * @param locationId 候选点位主键
     * @return 最新评分；不存在时返回 null
     */
    @Select("""
            SELECT id, location_id, total_score, dimensions, model_version, risk_level,
                   evaluated_at, is_deleted, created_at, updated_at
              FROM location_scores
             WHERE location_id = #{locationId}
               AND is_deleted = false
             ORDER BY evaluated_at DESC, id DESC
             LIMIT 1
            """)
    @Results({
            @Result(property = "id", column = "id", id = true),
            @Result(property = "locationId", column = "location_id"),
            @Result(property = "totalScore", column = "total_score"),
            @Result(property = "dimensions", column = "dimensions", typeHandler = JsonbTypeHandler.class),
            @Result(property = "modelVersion", column = "model_version"),
            @Result(property = "riskLevel", column = "risk_level"),
            @Result(property = "evaluatedAt", column = "evaluated_at"),
            @Result(property = "isDeleted", column = "is_deleted"),
            @Result(property = "createdAt", column = "created_at"),
            @Result(property = "updatedAt", column = "updated_at")
    })
    LocationScore selectLatestByLocationId(@Param("locationId") Long locationId);

    /**
     * 批量查询多个候选点位的最新评分（列表接口用，避免 N+1 查询）。
     *
     * @param locationIds 候选点位主键集合
     * @return 每个候选点位至多一条最新评分
     */
    @Select("""
            <script>
            SELECT DISTINCT ON (location_id)
                   id, location_id, total_score, dimensions, model_version, risk_level,
                   evaluated_at, is_deleted, created_at, updated_at
              FROM location_scores
             WHERE is_deleted = false
               AND location_id IN
               <foreach item="locationId" collection="locationIds" open="(" separator="," close=")">
                   #{locationId}
               </foreach>
             ORDER BY location_id, evaluated_at DESC, id DESC
            </script>
            """)
    @Results({
            @Result(property = "id", column = "id", id = true),
            @Result(property = "locationId", column = "location_id"),
            @Result(property = "totalScore", column = "total_score"),
            @Result(property = "dimensions", column = "dimensions", typeHandler = JsonbTypeHandler.class),
            @Result(property = "modelVersion", column = "model_version"),
            @Result(property = "riskLevel", column = "risk_level"),
            @Result(property = "evaluatedAt", column = "evaluated_at"),
            @Result(property = "isDeleted", column = "is_deleted"),
            @Result(property = "createdAt", column = "created_at"),
            @Result(property = "updatedAt", column = "updated_at")
    })
    List<LocationScore> selectLatestByLocationIds(@Param("locationIds") List<Long> locationIds);
}
