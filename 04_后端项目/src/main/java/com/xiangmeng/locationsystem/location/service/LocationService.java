package com.xiangmeng.locationsystem.location.service;

import com.xiangmeng.locationsystem.common.api.PageResult;
import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.common.util.GeoUtils;
import com.xiangmeng.locationsystem.common.util.MaskingUtils;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.dto.LocationQueryResult;
import com.xiangmeng.locationsystem.location.dto.LocationScoreView;
import com.xiangmeng.locationsystem.location.dto.SaveLocationRequest;
import com.xiangmeng.locationsystem.location.entity.Location;
import com.xiangmeng.locationsystem.location.entity.LocationScore;
import com.xiangmeng.locationsystem.location.mapper.LocationMapper;
import com.xiangmeng.locationsystem.location.mapper.LocationScoreMapper;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 选址方案服务：保存方案、查询方案详情、分页列表与软删除。
 *
 * <p>方案的自然键为「名称 + 坐标 + 业态」：同名同坐标同业态视为同一方案，
 * 保存时做幂等 upsert，避免重复提交产生重复行；不同名称的方案可并存于同一坐标，
 * 以支持方案对比（US-025）。
 *
 * <p><b>角色鉴权</b>（D-003 裁决）：Service 层用 {@code @PreAuthorize} 表达权限，
 * 越权由全局异常处理器统一转成错误码 3002。
 * <ul>
 *   <li>评估 / 保存 / 详情 / 列表 / POI 查询：ADMIN 与 USER 均可；</li>
 *   <li>删除方案（{@code DELETE /api/v1/locations/{id}}）：<b>仅 ADMIN</b>。
 *       本期不交付资源级归属，冻结的 {@code locations} 表 9 字段中没有归属人字段，
 *       普通用户无法证明某个方案归自己所有，故破坏性删除收敛到管理员；</li>
 *   <li>令牌必须携带有效角色声明（{@code roles}）；缺失或无法识别的角色一律按越权处理
 *       （3002），不做「只登录不授权」的放行；</li>
 *   <li>资源级归属（同一资源归属不同主体）本期**不交付** —— 列表因此是全量视图
 *       （详情接口同样对 USER 开放，列表不再单独设限）；归属落地须走正式契约变更申请。</li>
 * </ul>
 *
 * @author A2 Backend
 */
@Service
public class LocationService {

    private static final Logger log = LoggerFactory.getLogger(LocationService.class);

    /** 方案 Mapper。 */
    private final LocationMapper locationMapper;

    /** 评分结果 Mapper。 */
    private final LocationScoreMapper locationScoreMapper;

    /**
     * 构造方案服务。
     *
     * @param locationMapper      方案 Mapper
     * @param locationScoreMapper 评分结果 Mapper
     */
    public LocationService(LocationMapper locationMapper, LocationScoreMapper locationScoreMapper) {
        this.locationMapper = locationMapper;
        this.locationScoreMapper = locationScoreMapper;
    }

    /**
     * 保存选址方案。
     *
     * <p>只接受冻结表 {@code locations} 9 字段中的用户可填属性
     * （name / longitude / latitude / brand_type / budget_per_sqm）；
     * {@code radius_m}、{@code weights}、{@code evaluation_id} 等评估上下文由评估链路
     * 写入 {@code location_scores}，方案对比所需的总分与维度一律从评分表读取。
     *
     * @param request 保存请求
     * @return 方案详情
     */
    @PreAuthorize("hasAnyRole('ADMIN', 'USER')")
    @Transactional(rollbackFor = Exception.class)
    public LocationDetailResponse save(SaveLocationRequest request) {
        double longitude = GeoUtils.normalizeLongitude(request.getLongitude());
        double latitude = GeoUtils.normalizeLatitude(request.getLatitude());

        Location location = locationMapper.selectByNaturalKey(
                request.getName(), longitude, latitude, request.getBrandType());
        if (location == null) {
            location = new Location();
            location.setName(request.getName());
            location.setLongitude(longitude);
            location.setLatitude(latitude);
            location.setBrandType(request.getBrandType());
            location.setBudgetPerSqm(request.getBudgetPerSqm());
            location.setIsDeleted(Boolean.FALSE);
            try {
                locationMapper.insert(location);
            } catch (DuplicateKeyException ex) {
                // 并发写入同一自然键：回查既有记录，保持幂等
                Location concurrent = locationMapper.selectByNaturalKey(
                        request.getName(), longitude, latitude, request.getBrandType());
                if (concurrent == null) {
                    throw ex;
                }
                location = concurrent;
            }
            // 回读一次，补齐数据库生成的 created_at / updated_at
            Location persisted = locationMapper.selectById(location.getId());
            if (persisted != null) {
                location = persisted;
            }
            log.info("保存选址方案: id={} name={} brandType={}", location.getId(),
                    MaskingUtils.maskText(location.getName()), location.getBrandType());
        } else {
            location.setBudgetPerSqm(request.getBudgetPerSqm());
            locationMapper.updateById(location);
            log.info("更新已存在的选址方案: id={} name={}", location.getId(),
                    MaskingUtils.maskText(location.getName()));
        }
        return toDetail(location);
    }

    /**
     * 查询选址方案详情。
     *
     * @param id 方案主键
     * @return 方案详情（含最近一次评分）
     */
    @PreAuthorize("hasAnyRole('ADMIN', 'USER')")
    public LocationDetailResponse getById(Long id) {
        Location location = locationMapper.selectById(id);
        if (location == null) {
            throw new BusinessException(ErrorCode.LOCATION_NOT_FOUND, "选址方案不存在: id=" + id);
        }
        return toDetail(location);
    }

    /**
     * 分页查询选址方案列表（方案对比 US-025 的数据来源）。
     *
     * <p>元素结构与 {@code GET /api/v1/locations/{id}} 一致，内嵌最近一次评分
     * （total_score / dimensions / model_version / risk_level / evaluated_at）。
     *
     * <p>本期资源级归属未交付，列表为全量视图（ADMIN 与 USER 可见同一集合）。
     *
     * @param page    页码，从 1 开始；为空时取 1
     * @param size    每页条数；为空时取默认 20，上限 100
     * @param keyword 方案名称模糊搜索关键字；为空时返回全量
     * @return 列表与分页信息
     */
    @PreAuthorize("hasAnyRole('ADMIN', 'USER')")
    public LocationQueryResult listLocations(Integer page, Integer size, String keyword) {
        int currentPage = page == null || page < 1 ? 1 : page;
        int pageSize = size == null || size < 1 ? 20 : Math.min(size, 100);
        String nameKeyword = keyword == null ? "" : keyword.trim();
        long total = locationMapper.countActive(nameKeyword);
        int offset = (currentPage - 1) * pageSize;

        List<Location> locations = locationMapper.selectActivePage(nameKeyword, pageSize, offset);
        List<LocationDetailResponse> records = new ArrayList<>();
        if (locations != null && !locations.isEmpty()) {
            Map<Long, LocationScore> latestScores = loadLatestScores(locations);
            for (Location location : locations) {
                records.add(toDetail(location, latestScores.get(location.getId())));
            }
        }
        log.debug("查询选址方案列表: page={} size={} total={}", currentPage, pageSize, total);
        return new LocationQueryResult(records, new PageResult(currentPage, pageSize, total));
    }

    /**
     * 删除选址方案（逻辑删除，**仅 ADMIN**）。
     *
     * <p>按冻结表的 {@code is_deleted} 语义做**软删除**：数据行保留，
     * {@code updated_at} 由数据库触发器刷新，便于审计与追溯；
     * 方案详情与列表不再返回该行。
     *
     * <p>关联的 {@code location_scores} 评分记录**不删除**，作为评估历史留痕。
     *
     * <p><b>权限</b>：仅 {@code ADMIN} 可调用；{@code USER} 调用返回 3002
     * （无权访问该资源）。理由：本期不交付资源级归属，普通用户无法证明某个方案
     * 归自己所有，破坏性删除收敛到管理员。
     *
     * @param id 方案主键
     * @return 被删除方案的详情（删除前的快照）
     */
    @PreAuthorize("hasRole('ADMIN')")
    @Transactional(rollbackFor = Exception.class)
    public LocationDetailResponse delete(Long id) {
        Location location = locationMapper.selectById(id);
        if (location == null) {
            throw new BusinessException(ErrorCode.LOCATION_NOT_FOUND, "选址方案不存在: id=" + id);
        }
        LocationDetailResponse snapshot = toDetail(location);
        locationMapper.deleteById(id);
        log.info("逻辑删除选址方案: id={} name={}", id, MaskingUtils.maskText(location.getName()));
        return snapshot;
    }

    /**
     * 把方案实体转换为详情视图。
     *
     * @param location 方案实体
     * @return 方案详情
     */
    private LocationDetailResponse toDetail(Location location) {
        return toDetail(location, locationScoreMapper.selectLatestByLocationId(location.getId()));
    }

    /**
     * 把方案实体转换为详情视图（使用已批量加载的评分）。
     *
     * @param location 方案实体
     * @param latest   最近一次评分，可为空
     * @return 方案详情
     */
    private LocationDetailResponse toDetail(Location location, LocationScore latest) {
        LocationDetailResponse response = new LocationDetailResponse();
        response.setId(location.getId());
        response.setName(location.getName());
        response.setLongitude(location.getLongitude());
        response.setLatitude(location.getLatitude());
        response.setBrandType(location.getBrandType());
        response.setBudgetPerSqm(location.getBudgetPerSqm());
        response.setCreatedAt(location.getCreatedAt());
        response.setUpdatedAt(location.getUpdatedAt());
        if (latest != null) {
            response.setLatestScore(toScoreView(latest));
        }
        return response;
    }

    /**
     * 批量加载一组候选点位的最新评分（避免列表接口的 N+1 查询）。
     *
     * @param locations 候选点位
     * @return 候选点位主键 → 最新评分
     */
    private Map<Long, LocationScore> loadLatestScores(List<Location> locations) {
        Map<Long, LocationScore> scores = new LinkedHashMap<>();
        List<Long> locationIds = locations.stream().map(Location::getId).toList();
        if (locationIds.isEmpty()) {
            return scores;
        }
        List<LocationScore> latest = locationScoreMapper.selectLatestByLocationIds(locationIds);
        if (latest != null) {
            for (LocationScore score : latest) {
                scores.put(score.getLocationId(), score);
            }
        }
        return scores;
    }

    /**
     * 把评分实体转换为视图。
     *
     * @param latest 评分实体
     * @return 评分视图
     */
    private LocationScoreView toScoreView(LocationScore latest) {
        LocationScoreView scoreView = new LocationScoreView();
        scoreView.setId(latest.getId());
        scoreView.setLocationId(latest.getLocationId());
        scoreView.setTotalScore(latest.getTotalScore());
        scoreView.setDimensions(latest.getDimensions());
        scoreView.setModelVersion(latest.getModelVersion());
        scoreView.setRiskLevel(latest.getRiskLevel());
        scoreView.setEvaluatedAt(latest.getEvaluatedAt());
        return scoreView;
    }
}
