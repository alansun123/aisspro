package com.xiangmeng.locationsystem.common.exception;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.xiangmeng.locationsystem.common.api.ApiResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.json.Jackson2ObjectMapperBuilder;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.NoHandlerFoundException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

/**
 * 未定义路由的响应口径测试。
 *
 * <p>缺陷：请求不存在的路径时，后端返回 HTTP 500 / code 1000（兜底 {@code Exception} 分支），
 * 把「客户端打错 URL」伪装成「服务端挂了」，与错误码分段（1xxx 系统 / 2xxx 业务 /
 * 3xxx 权限 / 4xxx 参数 / 5xxx API）不符。
 *
 * <p>期望：未定义路由落到 4xxx 段唯一的 {@code INVALID_PARAMETER}（4001 / HTTP 400），
 * 响应体仍是冻结的统一响应体；<b>不新增错误码、不改响应体结构</b>。
 *
 * @author A2 Backend
 */
class UndefinedRouteTest {

    /** 待测试的 MockMvc。 */
    private MockMvc mockMvc;

    /** 全局异常处理器（被测对象）。 */
    private GlobalExceptionHandler handler;

    @BeforeEach
    @SuppressWarnings("deprecation")
    void setUp() {
        handler = new GlobalExceptionHandler();
        ObjectMapper objectMapper = Jackson2ObjectMapperBuilder.json()
                .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
                .build();
        mockMvc = MockMvcBuilders.standaloneSetup(new ProbeController())
                .setMessageConverters(new MappingJackson2HttpMessageConverter(objectMapper))
                .setControllerAdvice(handler)
                // 模拟「路径完全未命中」的分支：让 DispatcherServlet 抛出 NoHandlerFoundException
                .addDispatcherServletCustomizer(
                        servlet -> servlet.setThrowExceptionIfNoHandlerFound(true))
                .build();
    }

    @Test
    @DisplayName("未定义路由：返回 HTTP 400 + 业务码 4001，且响应体符合统一响应体")
    void undefinedRoute_returns4001() throws Exception {
        mockMvc.perform(get("/api/v1/definitely-not-exist"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001))
                .andExpect(jsonPath("$.message").value("请求参数校验失败"))
                .andExpect(jsonPath("$.details").value("未定义的请求路径"))
                // 统一响应体：六个字段齐全（data / pagination 为 null 也要出现）
                .andExpect(content().string(containsString("\"code\":4001")))
                .andExpect(content().string(containsString("\"message\"")))
                .andExpect(content().string(containsString("\"data\":null")))
                .andExpect(content().string(containsString("\"pagination\":null")))
                .andExpect(content().string(containsString("\"details\"")))
                .andExpect(content().string(containsString("\"timestamp\"")));
    }

    @Test
    @DisplayName("未定义路由：POST 同样返回 400 + 4001")
    void undefinedRoute_post_returns4001() throws Exception {
        mockMvc.perform(post("/api/v1/pois/query")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("已定义路由：行为不受影响，仍返回 200")
    void definedRoute_stillWorks() throws Exception {
        mockMvc.perform(get("/api/v1/probe"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200));
    }

    @Test
    @DisplayName("NoResourceFoundException（默认静态资源映射分支）：映射到 400 / 4001")
    void noResourceFoundException_mapsTo4001() {
        NoResourceFoundException ex = new NoResourceFoundException(HttpMethod.GET, "api/v1/nope");

        ResponseEntity<ApiResponse<Void>> response = handler.handleNoHandlerFound(ex);

        assertUnified4001(response);
    }

    @Test
    @DisplayName("NoHandlerFoundException（关闭资源映射分支）：映射到 400 / 4001")
    void noHandlerFoundException_mapsTo4001() {
        NoHandlerFoundException ex = new NoHandlerFoundException("GET", "/api/v1/nope", HttpHeaders.EMPTY);

        ResponseEntity<ApiResponse<Void>> response = handler.handleNoHandlerFound(ex);

        assertUnified4001(response);
    }

    /**
     * 断言响应为 HTTP 400 + 业务码 4001，且响应体是冻结的统一响应体结构。
     *
     * @param response 处理器返回的响应
     */
    private void assertUnified4001(ResponseEntity<ApiResponse<Void>> response) {
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        ApiResponse<Void> body = response.getBody();
        assertThat(body).isNotNull();
        assertThat(body.getCode()).isEqualTo(4001);
        assertThat(body.getMessage()).isEqualTo("请求参数校验失败");
        assertThat(body.getDetails()).isEqualTo("未定义的请求路径");
        assertThat(body.getData()).isNull();
        assertThat(body.getPagination()).isNull();
        assertThat(body.getTimestamp()).isNotBlank();
    }

    /**
     * 探针控制器：仅用于验证「已定义路由」与「未定义路由」的差异。
     */
    @RestController
    static class ProbeController {

        /**
         * 已定义的路由。
         *
         * @return 探针响应
         */
        @GetMapping("/api/v1/probe")
        ApiResponse<String> probe() {
            return ApiResponse.ok("ok");
        }

        /**
         * 已定义的 POST 路由。
         *
         * @return 探针响应
         */
        @PostMapping("/api/v1/probe")
        ApiResponse<String> probePost() {
            return ApiResponse.ok("ok");
        }
    }
}
