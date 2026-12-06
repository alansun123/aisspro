package com.xiangmeng.locationsystem.location.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.xiangmeng.locationsystem.common.exception.GlobalExceptionHandler;
import com.xiangmeng.locationsystem.config.JacksonCoercionConfig;
import com.xiangmeng.locationsystem.location.dto.CandidateResult;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import com.xiangmeng.locationsystem.location.dto.EvaluationResponse;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.service.LocationEvaluationService;
import com.xiangmeng.locationsystem.location.service.LocationService;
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
 * D-008 端到端口径测试：请求体类型不匹配一律 400 + 业务码 4001。
 *
 * <p>MockMvc 的消息转换器使用「Boot 风格构建器 + {@link JacksonCoercionConfig} 定制器」
 * 构造出的 ObjectMapper，与生产请求绑定路径一致。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class LocationCoercionControllerTest {

    @Mock
    private LocationEvaluationService evaluationService;

    @Mock
    private LocationService locationService;

    /** 待测试的 MockMvc。 */
    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        Jackson2ObjectMapperBuilder builder = Jackson2ObjectMapperBuilder.json()
                .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
        new JacksonCoercionConfig().strictScalarCoercionCustomizer().customize(builder);
        ObjectMapper objectMapper = builder.build();

        mockMvc = MockMvcBuilders.standaloneSetup(new LocationController(evaluationService, locationService))
                .setMessageConverters(new MappingJackson2HttpMessageConverter(objectMapper))
                .setControllerAdvice(new GlobalExceptionHandler())
                .build();
    }

    @Test
    @DisplayName("D-008：budget_per_sqm 为字符串数字 \"500\" → 400 + 4001")
    void evaluate_stringNumberBudget_returns4001() throws Exception {
        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "餐饮",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "radius_m": 500,
                                  "budget_per_sqm": "500"
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001))
                .andExpect(jsonPath("$.details").value("请求体格式错误或字段类型不匹配"));
    }

    @Test
    @DisplayName("D-008：radius_m 为字符串数字 \"500\" → 400 + 4001")
    void evaluate_stringNumberRadius_returns4001() throws Exception {
        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "餐饮",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "radius_m": "500",
                                  "budget_per_sqm": 800
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("D-008：longitude 为字符串数字 \"121.4737\" → 400 + 4001")
    void evaluate_stringNumberLongitude_returns4001() throws Exception {
        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "餐饮",
                                  "longitude": "121.4737",
                                  "latitude": 31.2304,
                                  "radius_m": 500,
                                  "budget_per_sqm": 800
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("D-008：weights 的值为字符串数字 \"0.3\" → 400 + 4001")
    void evaluate_stringNumberWeight_returns4001() throws Exception {
        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "餐饮",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "radius_m": 500,
                                  "budget_per_sqm": 800,
                                  "weights": { "traffic": "0.3" }
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("D-008 回归：非数字字符串 \"abc\" 仍为 400 + 4001（与字符串数字同路径）")
    void evaluate_nonNumericString_returns4001() throws Exception {
        mockMvc.perform(post("/api/v1/locations/evaluate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "brand_type": "餐饮",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "radius_m": 500,
                                  "budget_per_sqm": "abc"
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001))
                .andExpect(jsonPath("$.details").value("请求体格式错误或字段类型不匹配"));
    }

    @Test
    @DisplayName("D-008：正常数字类型请求不受影响，仍返回 200 且响应序列化不变")
    void evaluate_realNumbers_returnsOk() throws Exception {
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
                .andExpect(jsonPath("$.data.candidates[0].total_score").value(82.5))
                .andExpect(jsonPath("$.data.candidates[0].risk_level").value("LOW"))
                .andExpect(jsonPath("$.data.candidates[0].dimensions[0].contribution").value(26.4));
    }

    @Test
    @DisplayName("D-008：保存方案 budget_per_sqm 为字符串数字 → 400 + 4001")
    void save_stringNumberBudget_returns4001() throws Exception {
        mockMvc.perform(post("/api/v1/locations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "name": "候选点位A",
                                  "longitude": 121.4737,
                                  "latitude": 31.2304,
                                  "brand_type": "餐饮",
                                  "budget_per_sqm": "800"
                                }
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("D-008：保存方案正常数字请求不受影响，仍返回 200")
    void save_realNumbers_returnsOk() throws Exception {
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
                .andExpect(jsonPath("$.data.budget_per_sqm").value(800));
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
        return detail;
    }
}
