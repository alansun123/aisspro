package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.config.RateLimitProperties;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * 接口限流过滤器（评审问题 1 / 14）。
 *
 * <p>对 {@code /api/v1/**} 生效，限流主体优先取已认证用户名，匿名请求回落到来源 IP。
 * 触发限流时返回错误码 3003 与 HTTP 429。
 *
 * @author A2 Backend
 */
@Component
public class RateLimitFilter extends OncePerRequestFilter {

    private static final Logger log = LoggerFactory.getLogger(RateLimitFilter.class);

    /** 受保护路径前缀。 */
    private static final String PROTECTED_PREFIX = "/api/v1/";

    /** 限流配置。 */
    private final RateLimitProperties properties;

    /** 限流器。 */
    private final RateLimiter rateLimiter;

    /** 错误输出器。 */
    private final SecurityErrorResponder errorResponder;

    /**
     * 构造限流过滤器。
     *
     * @param properties     限流配置
     * @param rateLimiter    限流器
     * @param errorResponder 错误输出器
     */
    public RateLimitFilter(RateLimitProperties properties, RateLimiter rateLimiter,
                            SecurityErrorResponder errorResponder) {
        this.properties = properties;
        this.rateLimiter = rateLimiter;
        this.errorResponder = errorResponder;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                    FilterChain filterChain) throws ServletException, IOException {
        if (!properties.isEnabled() || !request.getRequestURI().startsWith(PROTECTED_PREFIX)) {
            filterChain.doFilter(request, response);
            return;
        }

        String key = resolveKey(request);
        if (!rateLimiter.tryAcquire(key)) {
            log.warn("触发限流: principal={} uri={} limit={}/min", key, request.getRequestURI(),
                    rateLimiter.getLimit());
            errorResponder.write(response, ErrorCode.RATE_LIMIT_EXCEEDED,
                    "每分钟最多 " + rateLimiter.getLimit() + " 次请求，请稍后重试");
            return;
        }
        filterChain.doFilter(request, response);
    }

    /**
     * 解析限流主体：已认证用户名优先，否则使用来源 IP。
     *
     * @param request HTTP 请求
     * @return 限流主体标识
     */
    private String resolveKey(HttpServletRequest request) {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication != null && authentication.isAuthenticated()
                && authentication.getName() != null
                && !"anonymousUser".equals(authentication.getName())) {
            return "user:" + authentication.getName();
        }
        String forwarded = request.getHeader("X-Forwarded-For");
        if (forwarded != null && !forwarded.isBlank()) {
            return "ip:" + forwarded.split(",")[0].trim();
        }
        return "ip:" + request.getRemoteAddr();
    }
}
