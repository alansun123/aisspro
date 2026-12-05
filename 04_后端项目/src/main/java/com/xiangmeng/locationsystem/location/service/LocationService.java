package com.xiangmeng.locationsystem.location.service;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.common.util.GeoUtils;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.dto.LocationScoreView;
import com.xiangmeng.locationsystem.location.dto.SaveLocationRequest;
import com.xiangmeng.locationsystem.location.entity.Location;
import com.xiangmeng.locationsystem.location.entity.LocationScore;
import com.xiangmeng.locationsystem.location.mapper.LocationMapper;
import com.xiangmeng.locationsystem.location.mapper.LocationScoreMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 选址方案服务：保存方案与查询方案详情。
 *
 * <p>方案的自然键为「名称 + 坐标 + 业态」：同名同坐标同业态视为同一方案，
 * 保存时做幂等 upsert，避免重复提交产生重复行；不同名称的方案可并存于同一坐标，
 * 以支持方案对比（US-025）。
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
     * @param request 保存请求
     * @return 方案详情
     */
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
            log.info("保存选址方案: id={} name={} brandType={}", location.getId(), location.getName(),
                    location.getBrandType());
        } else {
            location.setBudgetPerSqm(request.getBudgetPerSqm());
            locationMapper.updateById(location);
            log.info("更新已存在的选址方案: id={} name={}", location.getId(), location.getName());
        }
        return toDetail(location);
    }

    /**
     * 查询选址方案详情。
     *
     * @param id 方案主键
     * @return 方案详情（含最近一次评分）
     */
    public LocationDetailResponse getById(Long id) {
        Location location = locationMapper.selectById(id);
        if (location == null) {
            throw new BusinessException(ErrorCode.LOCATION_NOT_FOUND, "选址方案不存在: id=" + id);
        }
        return toDetail(location);
    }

    /**
     * 把方案实体转换为详情视图。
     *
     * @param location 方案实体
     * @return 方案详情
     */
    private LocationDetailResponse toDetail(Location location) {
        LocationDetailResponse response = new LocationDetailResponse();
        response.setId(location.getId());
        response.setName(location.getName());
        response.setLongitude(location.getLongitude());
        response.setLatitude(location.getLatitude());
        response.setBrandType(location.getBrandType());
        response.setBudgetPerSqm(location.getBudgetPerSqm());
        response.setCreatedAt(location.getCreatedAt());
        response.setUpdatedAt(location.getUpdatedAt());

        LocationScore latest = locationScoreMapper.selectLatestByLocationId(location.getId());
        if (latest != null) {
            LocationScoreView scoreView = new LocationScoreView();
            scoreView.setId(latest.getId());
            scoreView.setLocationId(latest.getLocationId());
            scoreView.setTotalScore(latest.getTotalScore());
            scoreView.setDimensions(latest.getDimensions());
            scoreView.setModelVersion(latest.getModelVersion());
            scoreView.setRiskLevel(latest.getRiskLevel());
            scoreView.setEvaluatedAt(latest.getEvaluatedAt());
            response.setLatestScore(scoreView);
        }
        return response;
    }
}
