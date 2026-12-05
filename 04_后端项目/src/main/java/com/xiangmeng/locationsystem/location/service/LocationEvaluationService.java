package com.xiangmeng.locationsystem.location.service;

import com.xiangmeng.locationsystem.ai.AiCandidate;
import com.xiangmeng.locationsystem.ai.AiDimension;
import com.xiangmeng.locationsystem.ai.AiScoreResponse;
import com.xiangmeng.locationsystem.ai.AiScoreResult;
import com.xiangmeng.locationsystem.ai.AiScoringClient;
import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.common.util.GeoUtils;
import com.xiangmeng.locationsystem.common.util.WeightNormalizer;
import com.xiangmeng.locationsystem.config.AiProperties;
import com.xiangmeng.locationsystem.config.EvaluationProperties;
import com.xiangmeng.locationsystem.location.dto.CandidateResult;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import com.xiangmeng.locationsystem.location.dto.EvaluateLocationRequest;
import com.xiangmeng.locationsystem.location.dto.EvaluationResponse;
import com.xiangmeng.locationsystem.location.entity.Location;
import com.xiangmeng.locationsystem.location.entity.LocationScore;
import com.xiangmeng.locationsystem.location.mapper.CandidateFeatures;
import com.xiangmeng.locationsystem.location.mapper.CandidateQueryMapper;
import com.xiangmeng.locationsystem.location.mapper.LocationMapper;
import com.xiangmeng.locationsystem.location.mapper.LocationScoreMapper;
import com.xiangmeng.locationsystem.location.mapper.PoiCandidateRow;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 选址评估编排服务（协同看板「接口 1」）。
 *
 * <p>链路：入参校验 → PostGIS 半径查询候选点位与 POI → 调用 @AIEngineer 的
 * {@code POST /api/v1/ai/score} → 合并维度与权重 → 落库 {@code location_scores} → 返回 candidates。
 *
 * <p><b>降级原则</b>：AI 评分服务不可用时向上抛出错误码 5002 并中断流程，
 * 绝不返回未经 AI 评分的候选点位（不返回假数据）。
 *
 * @author A2 Backend
 */
@Service
public class LocationEvaluationService {

    private static final Logger log = LoggerFactory.getLogger(LocationEvaluationService.class);

    /** 数据新鲜度格式。 */
    private static final DateTimeFormatter FRESHNESS_FORMAT = DateTimeFormatter.ofPattern("yyyy-MM-dd");

    /** 候选点位查询 Mapper。 */
    private final CandidateQueryMapper candidateQueryMapper;

    /** 方案 Mapper。 */
    private final LocationMapper locationMapper;

    /** 评分结果 Mapper。 */
    private final LocationScoreMapper locationScoreMapper;

    /** AI 评分服务客户端。 */
    private final AiScoringClient aiScoringClient;

    /** 评估参数配置。 */
    private final EvaluationProperties evaluationProperties;

    /** AI 配置。 */
    private final AiProperties aiProperties;

    /**
     * 构造评估服务。
     *
     * @param candidateQueryMapper 候选点位查询 Mapper
     * @param locationMapper       方案 Mapper
     * @param locationScoreMapper  评分结果 Mapper
     * @param aiScoringClient      AI 评分服务客户端
     * @param evaluationProperties 评估参数配置
     * @param aiProperties         AI 配置
     */
    public LocationEvaluationService(CandidateQueryMapper candidateQueryMapper,
                                      LocationMapper locationMapper,
                                      LocationScoreMapper locationScoreMapper,
                                      AiScoringClient aiScoringClient,
                                      EvaluationProperties evaluationProperties,
                                      AiProperties aiProperties) {
        this.candidateQueryMapper = candidateQueryMapper;
        this.locationMapper = locationMapper;
        this.locationScoreMapper = locationScoreMapper;
        this.aiScoringClient = aiScoringClient;
        this.evaluationProperties = evaluationProperties;
        this.aiProperties = aiProperties;
    }

    /**
     * 执行一次选址评估。
     *
     * @param request 评估请求
     * @return 评估响应
     * @throws BusinessException 半径内无候选点位、AI 服务不可用或返回异常时抛出
     */
    @PreAuthorize("hasAnyRole('ADMIN', 'USER')")
    @Transactional(rollbackFor = Exception.class)
    public EvaluationResponse evaluate(EvaluateLocationRequest request) {
        Map<String, Double> weights = WeightNormalizer.normalize(request.getWeights());
        double longitude = GeoUtils.normalizeLongitude(request.getLongitude());
        double latitude = GeoUtils.normalizeLatitude(request.getLatitude());

        List<PoiCandidateRow> poiRows = candidateQueryMapper.selectPoiCandidates(
                longitude, latitude, request.getRadiusM(), null, Math.max(1, aiProperties.getMaxCandidates()));
        if (poiRows == null || poiRows.isEmpty()) {
            log.warn("半径内无候选点位: lon={} lat={} radius={}m brandType={}",
                    longitude, latitude, request.getRadiusM(), request.getBrandType());
            throw new BusinessException(ErrorCode.NO_CANDIDATE_FOUND,
                    "半径 " + request.getRadiusM() + " 米内未找到候选点位，请调整中心点或扩大半径");
        }

        List<AiCandidate> aiCandidates = new ArrayList<>(poiRows.size());
        Map<Long, Location> locationById = new LinkedHashMap<>();
        Map<Long, String> dataSourceByLocationId = new LinkedHashMap<>();
        for (PoiCandidateRow row : poiRows) {
            Location location = upsertCandidateLocation(row, request);
            locationById.put(location.getId(), location);
            dataSourceByLocationId.put(location.getId(),
                    row.getDataSource() == null || row.getDataSource().isBlank() ? "FIXTURE" : row.getDataSource());
            CandidateFeatures features = candidateQueryMapper.selectCandidateFeatures(
                    location.getLongitude(), location.getLatitude(),
                    evaluationProperties.getPoiCountRadiusM(), evaluationProperties.getFeatureRadiusM());
            aiCandidates.add(toAiCandidate(location, features));
        }

        AiScoreResponse aiResponse = aiScoringClient.score(aiCandidates, weights, request.getBrandType());

        Map<Long, AiScoreResult> resultByLocationId = new LinkedHashMap<>();
        for (AiScoreResult result : aiResponse.results()) {
            resultByLocationId.put(result.locationId(), result);
        }

        List<CandidateResult> candidates = new ArrayList<>(aiCandidates.size());
        for (AiCandidate aiCandidate : aiCandidates) {
            AiScoreResult aiResult = resultByLocationId.get(aiCandidate.locationId());
            if (aiResult == null) {
                log.error("AI 评分结果缺少候选点位: locationId={}", aiCandidate.locationId());
                throw new BusinessException(ErrorCode.AI_SERVICE_ERROR,
                        "AI 评分结果不完整，缺少候选点位 " + aiCandidate.locationId());
            }
            Location location = locationById.get(aiCandidate.locationId());
            List<DimensionScore> dimensions = mergeDimensions(aiResult, weights);

            persistScore(location, aiResult, dimensions, aiResponse);

            CandidateResult candidate = new CandidateResult();
            candidate.setLocationId(location.getId());
            candidate.setName(location.getName());
            candidate.setLongitude(location.getLongitude());
            candidate.setLatitude(location.getLatitude());
            candidate.setTotalScore(round(aiResult.totalScore(), 2));
            candidate.setDimensions(dimensions);
            candidate.setRiskLevel(aiResult.riskLevel());
            candidate.setDataSource(dataSourceByLocationId.get(location.getId()));
            candidates.add(candidate);
        }

        EvaluationResponse response = new EvaluationResponse();
        response.setEvaluationId(UUID.randomUUID().toString());
        response.setCandidates(candidates);
        response.setModelVersion(aiResponse.modelVersion());
        response.setDataFreshness(resolveDataFreshness());
        log.info("选址评估完成: evaluationId={} candidates={} modelVersion={}",
                response.getEvaluationId(), candidates.size(), response.getModelVersion());
        return response;
    }

    /**
     * 新建或复用候选点位对应的方案行。
     *
     * <p>自然键为「名称 + 坐标 + 业态」，保证重复评估不会产生重复行。
     *
     * @param row     POI 候选行
     * @param request 评估请求
     * @return 方案实体（含主键）
     */
    private Location upsertCandidateLocation(PoiCandidateRow row, EvaluateLocationRequest request) {
        double longitude = GeoUtils.normalizeLongitude(row.getLongitude());
        double latitude = GeoUtils.normalizeLatitude(row.getLatitude());
        String name = row.getName() == null || row.getName().isBlank()
                ? "候选点位" + row.getId()
                : row.getName();

        Location existing = locationMapper.selectByNaturalKey(name, longitude, latitude, request.getBrandType());
        if (existing != null) {
            if (!request.getBudgetPerSqm().equals(existing.getBudgetPerSqm())) {
                existing.setBudgetPerSqm(request.getBudgetPerSqm());
                locationMapper.updateById(existing);
            }
            return existing;
        }

        Location location = new Location();
        location.setName(name);
        location.setLongitude(longitude);
        location.setLatitude(latitude);
        location.setBrandType(request.getBrandType());
        location.setBudgetPerSqm(request.getBudgetPerSqm());
        location.setIsDeleted(Boolean.FALSE);
        try {
            locationMapper.insert(location);
        } catch (DuplicateKeyException ex) {
            // 并发评估写入同一自然键：回查既有记录，保持幂等
            Location concurrent = locationMapper.selectByNaturalKey(name, longitude, latitude,
                    request.getBrandType());
            if (concurrent == null) {
                throw ex;
            }
            location = concurrent;
        }
        return location;
    }

    /**
     * 把候选点位与数据层特征组装成 AI 评分请求元素。
     *
     * @param location 方案实体
     * @param features 数据层特征
     * @return AI 候选点位
     */
    private AiCandidate toAiCandidate(Location location, CandidateFeatures features) {
        int poiCount = features == null || features.getPoiCount() == null ? 0 : features.getPoiCount();
        double rentPerSqm;
        if (features == null || features.getRentPerSqm() == null) {
            rentPerSqm = evaluationProperties.getDefaultRentPerSqm();
            log.warn("候选点位 {} 无租金样本，使用兜底单价 {} 元/㎡/月",
                    location.getId(), rentPerSqm);
        } else {
            rentPerSqm = features.getRentPerSqm().doubleValue();
        }
        double populationDensity = features == null || features.getPopulationDensity() == null
                ? 0.0D
                : features.getPopulationDensity();
        return new AiCandidate(location.getId(), location.getLongitude(), location.getLatitude(),
                poiCount, rentPerSqm, populationDensity);
    }

    /**
     * 合并 AI 返回的维度与后端归一化后的权重。
     *
     * <p>权重以后端归一化结果为准（与 AI 侧算法一致），
     * 贡献值 = score × weight；AI 未返回的维度视为契约不完整，直接报错而不是补 0 分。
     *
     * @param aiResult AI 评分结果
     * @param weights  归一化权重
     * @return 有序的五维分解
     */
    private List<DimensionScore> mergeDimensions(AiScoreResult aiResult, Map<String, Double> weights) {
        Map<String, AiDimension> aiDimensions = new LinkedHashMap<>();
        if (aiResult.dimensions() != null) {
            for (AiDimension dimension : aiResult.dimensions()) {
                if (dimension != null && dimension.code() != null) {
                    aiDimensions.put(dimension.code(), dimension);
                }
            }
        }

        List<DimensionScore> merged = new ArrayList<>();
        for (String code : WeightNormalizer.orderedCodes(weights)) {
            AiDimension aiDimension = aiDimensions.get(code);
            if (aiDimension == null) {
                log.error("AI 评分结果缺少维度: locationId={} code={}", aiResult.locationId(), code);
                throw new BusinessException(ErrorCode.AI_SERVICE_ERROR,
                        "AI 评分结果缺少维度: " + code,
                        "results[" + aiResult.locationId() + "].dimensions 缺少 " + code);
            }
            double weight = weights.get(code);
            String label = aiDimension.label() == null || aiDimension.label().isBlank()
                    ? WeightNormalizer.labelOf(code)
                    : aiDimension.label();
            merged.add(new DimensionScore(code, label, aiDimension.score(), weight,
                    WeightNormalizer.contribution(aiDimension.score(), weight)));
        }
        return merged;
    }

    /**
     * 落库评分结果。
     *
     * @param location   方案实体
     * @param aiResult   AI 评分结果
     * @param dimensions 合并后的维度分解
     * @param aiResponse AI 响应
     */
    private void persistScore(Location location, AiScoreResult aiResult,
                              List<DimensionScore> dimensions, AiScoreResponse aiResponse) {
        LocationScore score = new LocationScore();
        score.setLocationId(location.getId());
        score.setTotalScore(BigDecimal.valueOf(aiResult.totalScore()).setScale(2, RoundingMode.HALF_UP));
        score.setDimensions(dimensions);
        score.setModelVersion(aiResponse.modelVersion());
        score.setRiskLevel(aiResult.riskLevel());
        score.setEvaluatedAt(parseScoredAt(aiResponse.scoredAt()));
        score.setIsDeleted(Boolean.FALSE);
        locationScoreMapper.insert(score);
    }

    /**
     * 解析 AI 服务返回的评分时间。
     *
     * @param scoredAt ISO8601 时间串
     * @return 时间；解析失败时回退为当前时间
     */
    private OffsetDateTime parseScoredAt(String scoredAt) {
        if (scoredAt == null || scoredAt.isBlank()) {
            return OffsetDateTime.now(ZoneOffset.UTC);
        }
        try {
            return OffsetDateTime.parse(scoredAt);
        } catch (RuntimeException ex) {
            log.warn("AI 评分时间解析失败，使用当前时间: {}", scoredAt);
            return OffsetDateTime.now(ZoneOffset.UTC);
        }
    }

    /**
     * 解析数据新鲜度（数据层 POI 的最新更新时间）。
     *
     * @return yyyy-MM-dd 格式的日期
     */
    private String resolveDataFreshness() {
        OffsetDateTime latest = candidateQueryMapper.selectMaxPoiUpdatedAt();
        if (latest == null) {
            return LocalDate.now(ZoneOffset.UTC).format(FRESHNESS_FORMAT);
        }
        return latest.withOffsetSameInstant(ZoneOffset.UTC).toLocalDate().format(FRESHNESS_FORMAT);
    }

    /**
     * 保留指定小数位。
     *
     * @param value    原值
     * @param decimals 小数位
     * @return 四舍五入后的值
     */
    private double round(double value, int decimals) {
        return BigDecimal.valueOf(value).setScale(decimals, RoundingMode.HALF_UP).doubleValue();
    }
}
