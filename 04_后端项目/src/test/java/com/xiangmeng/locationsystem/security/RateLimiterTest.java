package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;

import com.xiangmeng.locationsystem.config.RateLimitProperties;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/**
 * {@link RateLimiter} 单元测试（评审问题 1 / 14）。
 *
 * @author A2 Backend
 */
class RateLimiterTest {

    /** 限流阈值。 */
    private static final int LIMIT = 3;

    /** 被测限流器。 */
    private RateLimiter rateLimiter;

    @BeforeEach
    void setUp() {
        RateLimitProperties properties = new RateLimitProperties();
        properties.setRequestsPerMinute(LIMIT);
        rateLimiter = new RateLimiter(properties);
    }

    @Test
    @DisplayName("未超过阈值时放行")
    void tryAcquire_belowLimit_allowsRequest() {
        assertThat(rateLimiter.tryAcquire("user:admin")).isTrue();
        assertThat(rateLimiter.tryAcquire("user:admin")).isTrue();
        assertThat(rateLimiter.tryAcquire("user:admin")).isTrue();
    }

    @Test
    @DisplayName("超过阈值后拒绝")
    void tryAcquire_aboveLimit_deniesRequest() {
        for (int i = 0; i < LIMIT; i++) {
            rateLimiter.tryAcquire("user:admin");
        }

        assertThat(rateLimiter.tryAcquire("user:admin")).isFalse();
        assertThat(rateLimiter.tryAcquire("user:admin")).isFalse();
    }

    @Test
    @DisplayName("不同主体互不影响")
    void tryAcquire_differentKeysAreIndependent() {
        for (int i = 0; i < LIMIT; i++) {
            rateLimiter.tryAcquire("user:admin");
        }

        assertThat(rateLimiter.tryAcquire("user:admin")).isFalse();
        assertThat(rateLimiter.tryAcquire("user:other")).isTrue();
    }

    @Test
    @DisplayName("reset 后计数清零")
    void reset_clearsCounter() {
        for (int i = 0; i < LIMIT; i++) {
            rateLimiter.tryAcquire("user:admin");
        }
        assertThat(rateLimiter.tryAcquire("user:admin")).isFalse();

        rateLimiter.reset("user:admin");

        assertThat(rateLimiter.tryAcquire("user:admin")).isTrue();
    }

    @Test
    @DisplayName("空 key 归一到 anonymous 主体")
    void tryAcquire_nullKey_usesAnonymousBucket() {
        assertThat(rateLimiter.tryAcquire(null)).isTrue();
        assertThat(rateLimiter.tryAcquire(null)).isTrue();
        assertThat(rateLimiter.tryAcquire(null)).isTrue();
        assertThat(rateLimiter.tryAcquire(null)).isFalse();
    }

    @Test
    @DisplayName("定时清理不会影响活跃计数")
    void evictIdleEntries_keepsActiveBuckets() {
        rateLimiter.tryAcquire("user:admin");

        rateLimiter.evictIdleEntries();

        assertThat(rateLimiter.tryAcquire("user:admin")).isTrue();
        assertThat(rateLimiter.getLimit()).isEqualTo(LIMIT);
    }
}
