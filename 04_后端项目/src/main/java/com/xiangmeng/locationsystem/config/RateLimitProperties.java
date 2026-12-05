package com.xiangmeng.locationsystem.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 接口限流配置（评审问题 1 / 14）。
 *
 * @author A2 Backend
 */
@ConfigurationProperties(prefix = "aisspro.rate-limit")
public class RateLimitProperties {

    /** 单个主体每分钟允许的请求数。 */
    private int requestsPerMinute = 120;

    /** 是否启用限流。 */
    private boolean enabled = true;

    public int getRequestsPerMinute() {
        return requestsPerMinute;
    }

    public void setRequestsPerMinute(int requestsPerMinute) {
        this.requestsPerMinute = requestsPerMinute;
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
