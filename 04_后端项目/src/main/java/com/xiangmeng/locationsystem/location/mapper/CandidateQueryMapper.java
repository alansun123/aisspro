package com.xiangmeng.locationsystem.location.mapper;

import java.time.OffsetDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

/**
 * 候选点位查询 Mapper（A4 数据层）。
 *
 * <p>POI 半径查询直接调用 A4 的 {@code pois_within_radius(...)} 函数，
 * 后端不另写 POI 空间查询逻辑（看板「表结构归属与建表路径」裁决第 5 条）。
 *
 * @author A2 Backend
 */
@Mapper
public interface CandidateQueryMapper {

    /**
     * 查询半径内的 POI 候选点位。
     *
     * @param longitude 中心点经度
     * @param latitude  中心点纬度
     * @param radiusM   半径（米）
     * @param category  业态过滤；为 null 表示不过滤
     * @param limit     最大返回条数
     * @return POI 行列表（按距离升序）
     */
    List<PoiCandidateRow> selectPoiCandidates(@Param("longitude") double longitude,
                                               @Param("latitude") double latitude,
                                               @Param("radiusM") int radiusM,
                                               @Param("category") String category,
                                               @Param("limit") int limit);

    /**
     * 查询候选点位的 AI 特征（POI 数量、租金、人口密度）。
     *
     * @param longitude       候选点位经度
     * @param latitude        候选点位纬度
     * @param poiCountRadiusM POI 计数半径（米）
     * @param featureRadiusM  租金 / 人口搜索半径（米）
     * @return 特征行；无数据时各项为 null
     */
    CandidateFeatures selectCandidateFeatures(@Param("longitude") double longitude,
                                              @Param("latitude") double latitude,
                                              @Param("poiCountRadiusM") int poiCountRadiusM,
                                              @Param("featureRadiusM") int featureRadiusM);

    /**
     * 查询 POI 数据的最新更新时间（用于响应中的 data_freshness）。
     *
     * @return 最新更新时间；无数据时返回 null
     */
    OffsetDateTime selectMaxPoiUpdatedAt();
}
