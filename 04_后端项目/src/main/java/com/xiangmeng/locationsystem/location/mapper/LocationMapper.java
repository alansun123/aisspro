package com.xiangmeng.locationsystem.location.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.xiangmeng.locationsystem.location.entity.Location;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

/**
 * 选址方案 Mapper。
 *
 * @author A2 Backend
 */
@Mapper
public interface LocationMapper extends BaseMapper<Location> {

    /**
     * 按自然键查询未删除的方案：名称 + 坐标 + 业态。
     *
     * <p>评估流程复用已存在的候选点位，保存方案时也据此做幂等 upsert，
     * 避免重复评估产生大量重复行。
     *
     * @param name      点位名称
     * @param longitude 经度
     * @param latitude  纬度
     * @param brandType 业态
     * @return 命中的方案；不存在时返回 null
     */
    @Select("""
            SELECT id, name, longitude, latitude, brand_type, budget_per_sqm,
                   is_deleted, created_at, updated_at
              FROM locations
             WHERE name = #{name}
               AND longitude = #{longitude}
               AND latitude = #{latitude}
               AND brand_type = #{brandType}
               AND is_deleted = false
             LIMIT 1
            """)
    Location selectByNaturalKey(@Param("name") String name,
                                @Param("longitude") Double longitude,
                                @Param("latitude") Double latitude,
                                @Param("brandType") String brandType);

    /**
     * 分页查询未删除的方案（按更新时间倒序）。
     *
     * <p>{@code keyword} 为名称模糊搜索关键字；为空串时不过滤（等价于全量）。
     *
     * @param keyword 名称模糊搜索关键字（不可为 null，空串表示不过滤）
     * @param limit   每页条数
     * @param offset  偏移量
     * @return 方案列表
     */
    @Select("""
            SELECT id, name, longitude, latitude, brand_type, budget_per_sqm,
                   is_deleted, created_at, updated_at
              FROM locations
             WHERE is_deleted = false
               AND name ILIKE '%' || #{keyword} || '%'
             ORDER BY updated_at DESC, id DESC
             LIMIT #{limit} OFFSET #{offset}
            """)
    List<Location> selectActivePage(@Param("keyword") String keyword,
                                    @Param("limit") int limit,
                                    @Param("offset") int offset);

    /**
     * 统计未删除的方案总数（分页 total）。
     *
     * @param keyword 名称模糊搜索关键字（不可为 null，空串表示不过滤）
     * @return 总数
     */
    @Select("""
            SELECT count(*)
              FROM locations
             WHERE is_deleted = false
               AND name ILIKE '%' || #{keyword} || '%'
            """)
    long countActive(@Param("keyword") String keyword);
}
