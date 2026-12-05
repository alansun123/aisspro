package com.xiangmeng.locationsystem.common.exception;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * {@link GlobalExceptionHandler} 单元测试。
 *
 * <p>验证各类异常都被转换为冻结契约的统一响应体，并绑定正确的错误码与 HTTP 状态码。
 *
 * @author A2 Backend
 */
class GlobalExceptionHandlerTest {

    /** 待测试的 MockMvc。 */
    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        mockMvc = MockMvcBuilders.standaloneSetup(new ExceptionTriggerController())
                .setControllerAdvice(new GlobalExceptionHandler())
                .build();
    }

    @Test
    @DisplayName("业务异常：按错误码返回业务段（2xxx）")
    void handleBusinessException_returnsBusinessErrorCode() throws Exception {
        mockMvc.perform(get("/trigger/business"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value(2001))
                .andExpect(jsonPath("$.message").value("选址方案不存在"))
                .andExpect(jsonPath("$.timestamp").exists());
    }

    @Test
    @DisplayName("业务异常带明细：明细写入 details 字段")
    void handleBusinessException_returnsDetails() throws Exception {
        mockMvc.perform(get("/trigger/business-with-details"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.code").value(5002))
                .andExpect(jsonPath("$.details").value("连接超时"));
    }

    @Test
    @DisplayName("请求体校验失败：返回参数段错误码 4001")
    void handleMethodArgumentNotValid_returnsInvalidParameter() throws Exception {
        mockMvc.perform(post("/trigger/body")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"name\":null}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001))
                .andExpect(jsonPath("$.details").exists());
    }

    @Test
    @DisplayName("请求体不可解析：返回 4001")
    void handleNotReadable_returnsInvalidParameter() throws Exception {
        mockMvc.perform(post("/trigger/body")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{not-json"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("缺少必填参数：返回 4001")
    void handleMissingParam_returnsInvalidParameter() throws Exception {
        mockMvc.perform(get("/trigger/missing-param"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001))
                .andExpect(jsonPath("$.details").value("缺少必填参数: required"));
    }

    @Test
    @DisplayName("参数类型不匹配：返回 4001")
    void handleTypeMismatch_returnsInvalidParameter() throws Exception {
        mockMvc.perform(get("/trigger/type-mismatch").param("id", "not-a-number"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("方法级约束校验失败：返回 4001")
    void handleConstraintViolation_returnsInvalidParameter() throws Exception {
        mockMvc.perform(get("/trigger/constraint"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(4001));
    }

    @Test
    @DisplayName("认证失败：返回权限段错误码 3001")
    void handleAuthentication_returnsUnauthorized() throws Exception {
        mockMvc.perform(get("/trigger/auth"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value(3001));
    }

    @Test
    @DisplayName("越权访问：返回权限段错误码 3002")
    void handleAccessDenied_returnsForbidden() throws Exception {
        mockMvc.perform(get("/trigger/denied"))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value(3002));
    }

    @Test
    @DisplayName("数据层异常：返回 API 段错误码 5003")
    void handleDataAccess_returnsDataAccessError() throws Exception {
        mockMvc.perform(get("/trigger/data"))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.code").value(5003));
    }

    @Test
    @DisplayName("未分类异常：兜底返回系统段错误码 1000")
    void handleUnexpected_returnsInternalError() throws Exception {
        mockMvc.perform(get("/trigger/boom"))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.code").value(1000));
    }

    /** 触发各类异常的测试控制器。 */
    @RestController
    static class ExceptionTriggerController {

        @GetMapping("/trigger/business")
        void business() {
            throw new BusinessException(ErrorCode.LOCATION_NOT_FOUND);
        }

        @GetMapping("/trigger/business-with-details")
        void businessWithDetails() {
            throw new BusinessException(ErrorCode.AI_SERVICE_UNAVAILABLE, "AI 评分服务暂不可用", "连接超时");
        }

        @PostMapping("/trigger/body")
        void body(@Valid @RequestBody SampleRequest request) {
            // 参数校验失败时不会进入方法体
        }

        @GetMapping("/trigger/missing-param")
        void missingParam(@RequestParam("required") String required) {
            // 缺少参数时不会进入方法体
        }

        @GetMapping("/trigger/type-mismatch")
        void typeMismatch(@RequestParam("id") Long id) {
            // 参数类型不匹配时不会进入方法体
        }

        @GetMapping("/trigger/constraint")
        void constraint() {
            throw new ConstraintViolationException("radiusM: 必须大于等于 100",
                    java.util.Collections.<jakarta.validation.ConstraintViolation<?>>emptySet());
        }

        @GetMapping("/trigger/auth")
        void auth() {
            throw new AuthenticationServiceException("bad credentials");
        }

        @GetMapping("/trigger/denied")
        void denied() {
            throw new AccessDeniedException("denied");
        }

        @GetMapping("/trigger/data")
        void data() {
            throw new DataAccessResourceFailureException("db down");
        }

        @GetMapping("/trigger/boom")
        void boom() {
            throw new IllegalStateException("boom");
        }
    }

    /** 校验失败的请求体。 */
    static class SampleRequest {

        @NotNull(message = "name 不能为空")
        private String name;

        public String getName() {
            return name;
        }

        public void setName(String name) {
            this.name = name;
        }
    }
}
