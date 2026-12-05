package com.xiangmeng.locationsystem.location.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.xiangmeng.locationsystem.common.api.PageResult;
import com.xiangmeng.locationsystem.common.exception.GlobalExceptionHandler;
import com.xiangmeng.locationsystem.location.dto.PoiQueryResult;
import com.xiangmeng.locationsystem.location.dto.PoiView;
import com.xiangmeng.locationsystem.location.service.PoiService;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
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
 * {@link PoiController} 单元测试（协同看板「接口 3」）。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class PoiControllerTest {

    @Mock
    private PoiService poiService;

    /** 待测试的 MockMvc。 */
    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        ObjectMapper objectMapper = Jackson2ObjectMapperBuilder.json()
                .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
                .build();
        Validator validator = Validation.buildDefaultValidatorFactory().getValidator();
        mockMvc = MockMvcBuilders.standaloneSetup(new PoiController(poiService, validator))
                .setMessageConverters(new MappingJackson2HttpMessageConverter(objectMapper))
                .setControllerAdvice(new GlobalExceptionHandler())
                .build();
    }

    @Test
    @DisplayName("POI 查询：返回 data 列表与 pagination")
    void queryPoi_returnsRecordsAndPagination() throws Exception {
        when(poiService.queryPoi(any())).thenReturn(queryResult());

        mockMvc.perform(get("/api/v1/data/poi")
                        .param("longitude", "121.4737")
                        .param("latitude", "31.2304")
                        .param("radius_m", "500"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data[0].id").value(1))
                .andExpect(jsonPath("$.data[0].category").value("餐饮"))
                .andExpect(jsonPath("$.data[0].data_source").value("FIXTURE"))
                .andExpect(jsonPath("$.data[0].distance_m").value(88.5))
                .andExpect(jsonPath("$.pagination.page").value(1))
                .andExpect(jsonPath("$.pagination.size").value(20))
                .andExpect(jsonPath("$.pagination.total").value(1));
    }

    @Test
    @DisplayName("POI 查询：缺少必填参数时返回 4001")
    void queryPoi_missingParameter_returnsInvalidParameter() throws Exception {
        mockMvc.perform(get("/api/v1/data/poi").param("longitude", "121.4737"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("POI 查询：业态枚举非法时返回 4001")
    void queryPoi_invalidCategory_returnsInvalidParameter() throws Exception {
        mockMvc.perform(get("/api/v1/data/poi")
                        .param("longitude", "121.4737")
                        .param("latitude", "31.2304")
                        .param("radius_m", "500")
                        .param("category", "汽车"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    /**
     * 构造查询结果。
     *
     * @return 查询结果
     */
    private PoiQueryResult queryResult() {
        PoiView view = new PoiView();
        view.setId(1L);
        view.setName("星巴克");
        view.setCategory("餐饮");
        view.setLongitude(121.4737D);
        view.setLatitude(31.2304D);
        view.setAddress("上海市浦东新区世纪大道 **** 号");
        view.setSource("FIXTURE");
        view.setDataSource("FIXTURE");
        view.setDistanceM(88.5D);
        return new PoiQueryResult(List.of(view), new PageResult(1, 20, 1));
    }
}
