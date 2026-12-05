package com.xiangmeng.locationsystem.location.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyDouble;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.xiangmeng.locationsystem.ai.AiDimension;
import com.xiangmeng.locationsystem.ai.AiScoreResponse;
import com.xiangmeng.locationsystem.ai.AiScoreResult;
import com.xiangmeng.locationsystem.ai.AiScoringClient;
import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.config.AiProperties;
import com.xiangmeng.locationsystem.config.EvaluationProperties;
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
import java.time.OffsetDateTime;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

/**
 * {@link LocationEvaluationService} 单元测试（协同看板「接口 1」编排链路）。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class LocationEvaluationServiceTest {

    @Mock
    private CandidateQueryMapper candidateQueryMapper;

    @Mock
    private LocationMapper locationMapper;

    @Mock
    private LocationScoreMapper locationScoreMapper;

    @Mock
    private AiScoringClient aiScoringClient;

    /** 被测服务。 */
    private LocationEvaluationService service;

    @BeforeEach
    void setUp() {
        EvaluationProperties evaluationProperties = new EvaluationProperties();
        AiProperties aiProperties = new AiProperties();
        aiProperties.setMaxCandidates(20);
        service = new LocationEvaluationService(candidateQueryMapper, locationMapper, locationScoreMapper,
                aiScoringClient, evaluationProperties, aiProperties);
    }

    @Test
    @DisplayName("评估成功：返回候选点位、总分与五维分解，并落库 location_scores")
    void evaluate_success_returnsCandidatesAndPersistsScore() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(11L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString())).thenReturn(aiResponse(11L, 82.5D));
        when(candidateQueryMapper.selectMaxPoiUpdatedAt())
                .thenReturn(OffsetDateTime.parse("2026-12-05T08:00:00Z"));

        EvaluationResponse response = service.evaluate(request());

        assertThat(response.getEvaluationId()).isNotBlank();
        assertThat(response.getModelVersion()).isEqualTo("xgb-loc-v1");
        assertThat(response.getDataFreshness()).isEqualTo("2026-12-05");
        assertThat(response.getCandidates()).hasSize(1);

        var candidate = response.getCandidates().get(0);
        assertThat(candidate.getLocationId()).isEqualTo(11L);
        assertThat(candidate.getName()).isEqualTo("候选点位A");
        assertThat(candidate.getTotalScore()).isEqualTo(82.5D);
        assertThat(candidate.getRiskLevel()).isEqualTo("LOW");
        assertThat(candidate.getDataSource()).isEqualTo("FIXTURE");
        assertThat(candidate.getDimensions()).hasSize(5);
        assertThat(candidate.getDimensions().get(0).code()).isEqualTo("traffic");
        assertThat(candidate.getDimensions().get(0).weight()).isEqualTo(0.3D);
        assertThat(candidate.getDimensions().get(0).contribution()).isEqualTo(26.4D);

        verify(locationScoreMapper).insert(any(LocationScore.class));
    }

    @Test
    @DisplayName("半径内无候选点位：返回 2002 业务错误")
    void evaluate_noCandidates_throwsBusinessException() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of());

        assertThatThrownBy(() -> service.evaluate(request()))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.NO_CANDIDATE_FOUND));

        verify(aiScoringClient, never()).score(anyList(), anyMap(), anyString());
    }

    @Test
    @DisplayName("AI 服务不可用：向上抛出 5002，且不落库评分")
    void evaluate_aiServiceUnavailable_propagatesErrorWithoutPersisting() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(11L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString()))
                .thenThrow(new BusinessException(ErrorCode.AI_SERVICE_UNAVAILABLE, "AI 评分服务暂不可用，请稍后重试"));

        assertThatThrownBy(() -> service.evaluate(request()))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.AI_SERVICE_UNAVAILABLE));

        verify(locationScoreMapper, never()).insert(any(LocationScore.class));
    }

    @Test
    @DisplayName("AI 返回缺少维度：返回 5001，不伪造分数")
    void evaluate_aiMissingDimension_throwsBusinessException() {
        AiScoreResponse incomplete = new AiScoreResponse("xgb-loc-v1", "2026-12-05T10:00:00Z",
                List.of(new AiScoreResult(11L, 82.5D,
                        List.of(new AiDimension("traffic", "人流量", 88.0D, 0.3D, 26.4D)), "LOW")));

        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(11L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString())).thenReturn(incomplete);

        assertThatThrownBy(() -> service.evaluate(request()))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.AI_SERVICE_ERROR));

        verify(locationScoreMapper, never()).insert(any(LocationScore.class));
    }

    @Test
    @DisplayName("AI 未返回该候选点位：返回 5001")
    void evaluate_aiMissingCandidate_throwsBusinessException() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(11L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString()))
                .thenReturn(aiResponse(999L, 82.5D));

        assertThatThrownBy(() -> service.evaluate(request()))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.AI_SERVICE_ERROR));
    }

    @Test
    @DisplayName("复用已存在的候选点位：不再插入 locations")
    void evaluate_reusesExistingLocation() {
        Location existing = new Location();
        existing.setId(7L);
        existing.setName("候选点位A");
        existing.setLongitude(121.4737D);
        existing.setLatitude(31.2304D);
        existing.setBrandType("餐饮");
        existing.setBudgetPerSqm(800);

        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(existing);
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString())).thenReturn(aiResponse(7L, 70.0D));
        when(candidateQueryMapper.selectMaxPoiUpdatedAt()).thenReturn(null);

        EvaluationResponse response = service.evaluate(request());

        verify(locationMapper, never()).insert(any(Location.class));
        assertThat(response.getCandidates().get(0).getLocationId()).isEqualTo(7L);
        assertThat(response.getDataFreshness()).isNotBlank();
    }

    @Test
    @DisplayName("候选点位无租金样本时使用兜底单价，且人口密度缺省为 0")
    void evaluate_missingRentSample_usesFallback() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(11L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, null, null));
        when(aiScoringClient.score(anyList(), anyMap(), anyString())).thenReturn(aiResponse(11L, 82.5D));
        when(candidateQueryMapper.selectMaxPoiUpdatedAt()).thenReturn(null);

        EvaluationResponse response = service.evaluate(request());

        assertThat(response.getCandidates()).hasSize(1);
        verify(aiScoringClient).score(anyList(), anyMap(), anyString());
    }

    @Test
    @DisplayName("并发评估写入同一自然键：捕获唯一键冲突后回查既有记录")
    void evaluate_concurrentInsert_reusesExistingLocation() {
        Location concurrent = new Location();
        concurrent.setId(33L);
        concurrent.setName("候选点位A");
        concurrent.setLongitude(121.4737D);
        concurrent.setLatitude(31.2304D);
        concurrent.setBrandType("餐饮");
        concurrent.setBudgetPerSqm(800);

        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString()))
                .thenReturn(null, concurrent);
        doAnswer(invocation -> {
            throw new org.springframework.dao.DuplicateKeyException("uk_locations_natural violation");
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString())).thenReturn(aiResponse(33L, 75.0D));
        when(candidateQueryMapper.selectMaxPoiUpdatedAt()).thenReturn(null);

        EvaluationResponse response = service.evaluate(request());

        assertThat(response.getCandidates().get(0).getLocationId()).isEqualTo(33L);
    }

    @Test
    @DisplayName("AI 返回的时间戳无法解析时回退为当前时间")
    void evaluate_unparsableScoredAt_fallsBackToNow() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "候选点位A", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(11L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString()))
                .thenReturn(new AiScoreResponse("xgb-loc-v1", "not-a-timestamp",
                        List.of(new AiScoreResult(11L, 82.5D, dimensions(), "LOW"))));
        when(candidateQueryMapper.selectMaxPoiUpdatedAt()).thenReturn(null);

        EvaluationResponse response = service.evaluate(request());

        assertThat(response.getCandidates()).hasSize(1);
        verify(locationScoreMapper).insert(any(LocationScore.class));
    }

    @Test
    @DisplayName("候选点位名称缺失时使用默认名称")
    void evaluate_blankPoiName_usesDefaultName() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(42L, "  ", 121.4737D, 31.2304D)));
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(11L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(candidateQueryMapper.selectCandidateFeatures(anyDouble(), anyDouble(), anyInt(), anyInt()))
                .thenReturn(features(42, 760D, 18300D));
        when(aiScoringClient.score(anyList(), anyMap(), anyString())).thenReturn(aiResponse(11L, 82.5D));
        when(candidateQueryMapper.selectMaxPoiUpdatedAt()).thenReturn(null);

        EvaluationResponse response = service.evaluate(request());

        assertThat(response.getCandidates().get(0).getName()).isEqualTo("候选点位42");
    }

    /**
     * 构造标准评估请求。
     *
     * @return 评估请求
     */
    private EvaluateLocationRequest request() {
        EvaluateLocationRequest request = new EvaluateLocationRequest();
        request.setBrandType("餐饮");
        request.setLongitude(121.4737D);
        request.setLatitude(31.2304D);
        request.setRadiusM(500);
        request.setBudgetPerSqm(800);
        request.setWeights(null);
        return request;
    }

    /**
     * 构造 POI 候选行。
     *
     * @param id        POI 主键
     * @param name      名称
     * @param longitude 经度
     * @param latitude  纬度
     * @return POI 行
     */
    private PoiCandidateRow poiRow(Long id, String name, double longitude, double latitude) {
        PoiCandidateRow row = new PoiCandidateRow();
        row.setId(id);
        row.setName(name);
        row.setCategory("餐饮");
        row.setLongitude(longitude);
        row.setLatitude(latitude);
        row.setAddress("上海市浦东新区世纪大道 13812345678 号");
        row.setSource("FIXTURE");
        row.setDataSource("FIXTURE");
        row.setDistanceM(120.5D);
        return row;
    }

    /**
     * 构造特征行。
     *
     * @param poiCount           POI 数量
     * @param rentPerSqm         租金单价
     * @param populationDensity  人口密度
     * @return 特征行
     */
    private CandidateFeatures features(Integer poiCount, Double rentPerSqm, Double populationDensity) {
        CandidateFeatures features = new CandidateFeatures();
        features.setPoiCount(poiCount);
        features.setRentPerSqm(rentPerSqm == null ? null : BigDecimal.valueOf(rentPerSqm));
        features.setPopulationDensity(populationDensity);
        return features;
    }

    /**
     * 构造五个维度的 AI 评分结果。
     *
     * @param locationId 候选点位主键
     * @param totalScore 综合分
     * @return AI 评分响应
     */
    private AiScoreResponse aiResponse(long locationId, double totalScore) {
        return new AiScoreResponse("xgb-loc-v1", "2026-12-05T10:00:00Z",
                List.of(new AiScoreResult(locationId, totalScore, dimensions(), "LOW")));
    }

    /**
     * 构造五维分解。
     *
     * @return 维度列表
     */
    private List<AiDimension> dimensions() {
        return List.of(
                new AiDimension("traffic", "人流量", 88.0D, 0.3D, 26.4D),
                new AiDimension("population", "客群匹配度", 80.0D, 0.2D, 16.0D),
                new AiDimension("rent", "租金性价比", 75.0D, 0.2D, 15.0D),
                new AiDimension("competition", "竞争环境", 70.0D, 0.2D, 14.0D),
                new AiDimension("visibility", "可视性与可达性", 60.0D, 0.1D, 6.0D));
    }
}
