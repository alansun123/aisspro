package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;

import com.xiangmeng.locationsystem.config.JwtProperties;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

/**
 * {@link JwtAuthenticationFilter} 单元测试。
 *
 * @author A2 Backend
 */
class JwtAuthenticationFilterTest {

    /** 被测过滤器。 */
    private JwtAuthenticationFilter filter;

    /** JWT 服务。 */
    private JwtService jwtService;

    @BeforeEach
    void setUp() {
        JwtProperties properties = new JwtProperties();
        properties.setSecret("unit-test-only-jwt-secret-key-0123456789-abcdef");
        properties.setIssuer("aisspro-backend");
        jwtService = new JwtService(properties);
        filter = new JwtAuthenticationFilter(jwtService);
    }

    @AfterEach
    void tearDown() {
        SecurityContextHolder.clearContext();
    }

    @Test
    @DisplayName("携带合法令牌时写入认证上下文")
    void doFilter_validToken_setsAuthenticationContext() throws Exception {
        String token = jwtService.generateToken("admin", java.util.List.of("USER"));
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/v1/locations");
        request.addHeader("Authorization", "Bearer " + token);

        filter.doFilter(request, new MockHttpServletResponse(), new MockFilterChain());

        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        assertThat(authentication).isNotNull();
        assertThat(authentication.getName()).isEqualTo("admin");
        assertThat(authentication.getAuthorities()).extracting("authority").containsExactly("ROLE_USER");
    }

    @Test
    @DisplayName("令牌非法时保持匿名")
    void doFilter_invalidToken_leavesAnonymous() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/v1/locations");
        request.addHeader("Authorization", "Bearer not-a-real-token");

        filter.doFilter(request, new MockHttpServletResponse(), new MockFilterChain());

        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        assertThat(authentication == null || "anonymousUser".equals(authentication.getName())).isTrue();
    }

    @Test
    @DisplayName("未携带 Authorization 头时保持匿名")
    void doFilter_noAuthorizationHeader_leavesAnonymous() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/v1/locations");

        filter.doFilter(request, new MockHttpServletResponse(), new MockFilterChain());

        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        assertThat(authentication == null || "anonymousUser".equals(authentication.getName())).isTrue();
    }

    @Test
    @DisplayName("空 Bearer 令牌按未携带处理")
    void doFilter_emptyBearerToken_leavesAnonymous() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/v1/locations");
        request.addHeader("Authorization", "Bearer   ");

        filter.doFilter(request, new MockHttpServletResponse(), new MockFilterChain());

        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        assertThat(authentication == null || "anonymousUser".equals(authentication.getName())).isTrue();
    }
}
