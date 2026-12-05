package com.xiangmeng.locationsystem.location.controller;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.xiangmeng.locationsystem.common.api.PageResult;
import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.common.exception.GlobalExceptionHandler;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.dto.LocationQueryResult;
import com.xiangmeng.locationsystem.location.dto.LocationScoreView;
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
import org.springframework.http.converter.json.Jackson2ObjectMapperBuilder;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

/**
 * {@link LocationController} 的**方案列表与删除**端点单元测试。
 *
 * <p>校验冻结契约的响应结构：{@code data} 为方案数组、{@code pagination} 为分页信息，
 * 元素内嵌 {@code latest_score}（与详情接口一致）。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class LocationListDeleteControllerTest {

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
    @DisplayName("列表：返回方案数组与分页信息，元素内嵌最近一次评分")
    void list_returnsRecordsAndPagination() throws Exception {
        when(locationService.listLocations(1, 20, null)).thenReturn(queryResult());

        mockMvc.perform(get("/api/v1/locations"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data[0].id").value(11))
                .andExpect(jsonPath("$.data[0].name").value("候选点位A"))
                .andExpect(jsonPath("$.data[0].brand_type").value("餐饮"))
                .andExpect(jsonPath("$.data[0].latest_score.total_score").value(82.50))
                .andExpect(jsonPath("$.data[0].latest_score.risk_level").value("LOW"))
                .andExpect(jsonPath("$.pagination.page").value(1))
                .andExpect(jsonPath("$.pagination.size").value(20))
                .andExpect(jsonPath("$.pagination.total").value(1))
                .andExpect(jsonPath("$.pagination.total_pages").value(1));
    }

    @Test
    @DisplayName("列表：keyword 查询参数透传到服务层")
    void list_passesKeywordToService() throws Exception {
        when(locationService.listLocations(1, 20, "人民广场")).thenReturn(queryResult());

        mockMvc.perform(get("/api/v1/locations").param("keyword", "人民广场"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200));

        verify(locationService).listLocations(1, 20, "人民广场");
    }

    @Test
    @DisplayName("删除：返回 200 与删除前的方案快照")
    void delete_returnsSnapshot() throws Exception {
        when(locationService.delete(11L)).thenReturn(detail());

        mockMvc.perform(delete("/api/v1/locations/11"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data.id").value(11))
                .andExpect(jsonPath("$.data.name").value("候选点位A"));
    }

    @Test
    @DisplayName("删除：方案不存在返回 2001 / HTTP 404")
    void delete_missingPlan_returnsBusinessError() throws Exception {
        when(locationService.delete(404L)).thenThrow(
                new BusinessException(ErrorCode.LOCATION_NOT_FOUND, "选址方案不存在: id=404"));

        mockMvc.perform(delete("/api/v1/locations/404"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value(2001))
                .andExpect(jsonPath("$.message").value("选址方案不存在: id=404"));
    }

    /**
     * 构造分页查询结果。
     *
     * @return 分页查询结果
     */
    private LocationQueryResult queryResult() {
        return new LocationQueryResult(List.of(detail()), new PageResult(1, 20, 1L));
    }

    /**
     * 构造方案详情。
     *
     * @return 方案详情
     */
    private LocationDetailResponse detail() {
        LocationDetailResponse detail = new LocationDetailResponse();
        detail.setId(11L);
        detail.setName("候选点位A");
        detail.setLongitude(121.4737D);
        detail.setLatitude(31.2304D);
        detail.setBrandType("餐饮");
        detail.setBudgetPerSqm(800);
        detail.setCreatedAt(OffsetDateTime.parse("2026-12-05T10:00:00Z"));
        detail.setUpdatedAt(OffsetDateTime.parse("2026-12-05T11:00:00Z"));

        LocationScoreView scoreView = new LocationScoreView();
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
