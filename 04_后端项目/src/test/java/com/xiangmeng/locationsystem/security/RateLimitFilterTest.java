package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.xiangmeng.locationsystem.config.RateLimitProperties;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

/**
 * {@link RateLimitFilter} 单元测试（评审问题 14 接口限流防刷）。
 *
 * @author A2 Backend
 */
class RateLimitFilterTest {

    /** 限流阈值。 */
    private static final int LIMIT = 2;

    /** 被测过滤器。 */
    private RateLimitFilter filter;

    /** 限流器。 */
    private RateLimiter rateLimiter;

    @BeforeEach
    void setUp() {
        RateLimitProperties properties = new RateLimitProperties();
        properties.setRequestsPerMinute(LIMIT);
        properties.setEnabled(true);
        rateLimiter = new RateLimiter(properties);
        filter = new RateLimitFilter(properties, rateLimiter, new SecurityErrorResponder(new ObjectMapper()));
    }

    @Test
    @DisplayName("未超过阈值时请求正常通过")
    void doFilter_belowLimit_passesRequest() throws Exception {
        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain chain = new MockFilterChain();

        filter.doFilter(newRequest(), response, chain);

        assertThat(response.getStatus()).isEqualTo(200);
        assertThat(chain.getRequest()).isNotNull();
    }

    @Test
    @DisplayName("超过阈值时返回 429 与错误码 3003")
    void doFilter_aboveLimit_returnsTooManyRequests() throws Exception {
        for (int i = 0; i < LIMIT; i++) {
            filter.doFilter(newRequest(), new MockHttpServletResponse(), new MockFilterChain());
        }

        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain chain = new MockFilterChain();
        filter.doFilter(newRequest(), response, chain);

        assertThat(response.getStatus()).isEqualTo(429);
        assertThat(response.getContentAsString()).contains("3003");
        assertThat(chain.getRequest()).isNull();
    }

    @Test
    @DisplayName("非 /api/v1 路径不受限流约束")
    void doFilter_nonApiPath_skipsRateLimit() throws Exception {
        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain chain = new MockFilterChain();

        filter.doFilter(new MockHttpServletRequest("GET", "/actuator/health"), response, chain);

        assertThat(chain.getRequest()).isNotNull();
    }

    @Test
    @DisplayName("限流关闭时不做拦截")
    void doFilter_disabled_skipsRateLimit() throws Exception {
        RateLimitProperties disabled = new RateLimitProperties();
        disabled.setEnabled(false);
        RateLimitFilter disabledFilter = new RateLimitFilter(disabled, rateLimiter,
                new SecurityErrorResponder(new ObjectMapper()));

        for (int i = 0; i < LIMIT + 3; i++) {
            MockFilterChain chain = new MockFilterChain();
            disabledFilter.doFilter(newRequest(), new MockHttpServletResponse(), chain);
            assertThat(chain.getRequest()).isNotNull();
        }
    }

    /**
     * 构造来自同一 IP 的请求（限流主体按 IP 归集）。
     *
     * @return Mock 请求
     */
    private MockHttpServletRequest newRequest() {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/v1/data/poi");
        request.setRemoteAddr("10.0.0.8");
        return request;
    }
}
