package com.xiangmeng.locationsystem.location.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.xiangmeng.locationsystem.common.exception.GlobalExceptionHandler;
import com.xiangmeng.locationsystem.location.dto.CandidateResult;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import com.xiangmeng.locationsystem.location.dto.EvaluationResponse;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.service.LocationEvaluationService;
import com.xiangmeng.locationsystem.location.service.LocationService;
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.MediaType;
import org.springframework.http.converter.json.Jackson2ObjectMapperBuilder;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

/**
 * {@link LocationController} 单元测试。
 *
 * <p>重点校验冻结契约的 **snake_case 字段名** 与统一响应体结构。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class LocationControllerTest {

    @Mock
    private LocationEvaluationService evaluationService;

    @Mock
    private LocationService locationService;

    /** 待测试的 MockMvc。 */
    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        ObjectMapper objectMapper = Jackson2ObjectMapperBuilder.json()
                .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
                .build();
        mockMvc = MockMvcBuilders.standaloneSetup(new LocationController(evaluationService, locationService))
                .setMessageConverters(new MappingJackson2HttpMessageConverter(objectMapper))
                .setControllerAdvice(new GlobalExceptionHandler())
                .build();
    }

    @Test
    @DisplayName("选址评估：返回 evaluation_id / candidates / model_version / data_freshness")
    void evaluate_returnsContractFields() throws Exception {
        when(evaluationService.evaluate(any())).thenReturn(evaluationResponse());

        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "餐饮",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "radius_m": 500,
                                  "budget_per_sqm": 800,
                                  "weights": { "traffic": 0.3 }
                                }
                                """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data.evaluation_id").value("eval-uuid-0001"))
                .andExpect(jsonPath("$.data.model_version").value("xgb-loc-v1"))
                .andExpect(jsonPath("$.data.data_freshness").value("2026-12-05"))
                .andExpect(jsonPath("$.data.candidates[0].location_id").value(11))
                .andExpect(jsonPath("$.data.candidates[0].name").value("候选点位A"))
                .andExpect(jsonPath("$.data.candidates[0].total_score").value(82.5))
                .andExpect(jsonPath("$.data.candidates[0].risk_level").value("LOW"))
                .andExpect(jsonPath("$.data.candidates[0].data_source").value("FIXTURE"))
                .andExpect(jsonPath("$.data.candidates[0].dimensions[0].code").value("traffic"))
                .andExpect(jsonPath("$.data.candidates[0].dimensions[0].contribution").value(26.4));
    }

    @Test
    @DisplayName("选址评估：业态枚举非法时返回 4001")
    void evaluate_invalidBrandType_returnsInvalidParameter() throws Exception {
        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "服饰专卖",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "radius_m": 500,
                                  "budget_per_sqm": 800
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001))
                .andExpect(jsonPath("$.details").exists());
    }

    @Test
    @DisplayName("选址评估：半径超出范围时返回 4001")
    void evaluate_invalidRadius_returnsInvalidParameter() throws Exception {
        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "餐饮",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "radius_m": 10,
                                  "budget_per_sqm": 800
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("保存方案：返回方案 id 与 brand_type")
    void save_returnsLocationDetail() throws Exception {
        when(locationService.save(any())).thenReturn(locationDetail());

        mockMvc.perform(post("/api/v1/locations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "name": "候选点位A",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "brand_type": "餐饮",
                                  "budget_per_sqm": 800
                                }
                                """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data.id").value(11))
                .andExpect(jsonPath("$.data.brand_type").value("餐饮"))
                .andExpect(jsonPath("$.data.budget_per_sqm").value(800));
    }

    @Test
    @DisplayName("查询方案详情：返回方案与最近评分")
    void getById_returnsLocationDetail() throws Exception {
        when(locationService.getById(11L)).thenReturn(locationDetail());

        mockMvc.perform(get("/api/v1/locations/11"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data.id").value(11))
                .andExpect(jsonPath("$.data.latest_score.total_score").value(82.50))
                .andExpect(jsonPath("$.data.latest_score.risk_level").value("LOW"));
    }

    /**
     * 构造评估响应。
     *
     * @return 评估响应
     */
    private EvaluationResponse evaluationResponse() {
        CandidateResult candidate = new CandidateResult();
        candidate.setLocationId(11L);
        candidate.setName("候选点位A");
        candidate.setLongitude(121.4737D);
        candidate.setLatitude(31.2304D);
        candidate.setTotalScore(82.5D);
        candidate.setRiskLevel("LOW");
        candidate.setDataSource("FIXTURE");
        candidate.setDimensions(List.of(new DimensionScore("traffic", "人流量", 88.0D, 0.3D, 26.4D)));

        EvaluationResponse response = new EvaluationResponse();
        response.setEvaluationId("eval-uuid-0001");
        response.setCandidates(List.of(candidate));
        response.setModelVersion("xgb-loc-v1");
        response.setDataFreshness("2026-12-05");
        return response;
    }

    /**
     * 构造方案详情。
     *
     * @return 方案详情
     */
    private LocationDetailResponse locationDetail() {
        LocationDetailResponse detail = new LocationDetailResponse();
        detail.setId(11L);
        detail.setName("候选点位A");
        detail.setLongitude(121.4737D);
        detail.setLatitude(31.2304D);
        detail.setBrandType("餐饮");
        detail.setBudgetPerSqm(800);
        detail.setCreatedAt(OffsetDateTime.parse("2026-12-05T10:00:00Z"));
        detail.setUpdatedAt(OffsetDateTime.parse("2026-12-05T10:00:00Z"));

        com.xiangmeng.locationsystem.location.dto.LocationScoreView scoreView =
                new com.xiangmeng.locationsystem.location.dto.LocationScoreView();
        scoreView.setId(3L);
        scoreView.setLocationId(11L);
        scoreView.setTotalScore(new BigDecimal("82.50"));
        scoreView.setModelVersion("xgb-loc-v1");
        scoreView.setRiskLevel("LOW");
        scoreView.setEvaluatedAt(OffsetDateTime.parse("2026-12-05T10:30:00Z"));
        scoreView.setDimensions(List.of(new DimensionScore("traffic", "人流量", 88.0D, 0.3D, 26.4D)));
        detail.setLatestScore(scoreView);
        return detail;
    }
}
