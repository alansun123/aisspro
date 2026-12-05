package com.xiangmeng.locationsystem.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * AI 评分服务相关配置（@AIEngineer 提供的接口 2）。
 *
 * @author A2 Backend
 */
@ConfigurationProperties(prefix = "aisspro.ai")
public class AiProperties {

    /** AI 评分服务基址，例如 {@code http://localhost:8000}。 */
    private String baseUrl = "http://localhost:8000";

    /** 单次调用超时时间（秒）。 */
    private int timeoutSeconds = 30;

    /** 单次评估允许提交给 AI 的候选点位上限。 */
    private int maxCandidates = 20;

    /** 期望的模型版本；与 AI 返回版本不一致时记录告警。 */
    private String expectedModelVersion = "xgb-loc-v1";

    public String getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    public int getTimeoutSeconds() {
        return timeoutSeconds;
    }

    public void setTimeoutSeconds(int timeoutSeconds) {
        this.timeoutSeconds = timeoutSeconds;
    }

    public int getMaxCandidates() {
        return maxCandidates;
    }

    public void setMaxCandidates(int maxCandidates) {
        this.maxCandidates = maxCandidates;
    }

    public String getExpectedModelVersion() {
        return expectedModelVersion;
    }

    public void setExpectedModelVersion(String expectedModelVersion) {
        this.expectedModelVersion = expectedModelVersion;
    }
}
