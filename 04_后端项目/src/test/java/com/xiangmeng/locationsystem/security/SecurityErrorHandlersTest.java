package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AuthenticationServiceException;

/**
 * 未认证 / 越权统一响应测试（错误码 3001 / 3002）。
 *
 * @author A2 Backend
 */
class SecurityErrorHandlersTest {

    /** 错误输出器。 */
    private SecurityErrorResponder errorResponder;

    @BeforeEach
    void setUp() {
        errorResponder = new SecurityErrorResponder(new ObjectMapper());
    }

    @Test
    @DisplayName("未认证访问：返回 401 与错误码 3001")
    void commence_unauthenticated_returnsUnauthorizedBody() throws Exception {
        RestAuthenticationEntryPoint entryPoint = new RestAuthenticationEntryPoint(errorResponder);
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/v1/locations");
        MockHttpServletResponse response = new MockHttpServletResponse();

        entryPoint.commence(request, response, new AuthenticationServiceException("bad token"));

        assertThat(response.getStatus()).isEqualTo(401);
        assertThat(response.getContentType()).contains("application/json");
        String body = response.getContentAsString();
        assertThat(body).contains("\"code\":3001");
        assertThat(body).contains("未认证或凭证已失效");
        assertThat(body).contains("Bearer");
    }

    @Test
    @DisplayName("越权访问：返回 403 与错误码 3002")
    void handle_accessDenied_returnsForbiddenBody() throws Exception {
        RestAccessDeniedHandler handler = new RestAccessDeniedHandler(errorResponder);
        MockHttpServletRequest request = new MockHttpServletRequest("DELETE", "/api/v1/locations/1");
        MockHttpServletResponse response = new MockHttpServletResponse();

        handler.handle(request, response, new AccessDeniedException("denied"));

        assertThat(response.getStatus()).isEqualTo(403);
        String body = response.getContentAsString();
        assertThat(body).contains("\"code\":3002");
        assertThat(body).contains("无权访问该资源");
    }
}
