package com.xiangmeng.locationsystem.config;

import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

/**
 * AI 评分服务 HTTP 客户端配置。
 *
 * <p>使用 Spring {@link RestClient}（同步）调用 @AIEngineer 的
 * {@code POST /api/v1/ai/score}，连接与读取超时均取自 {@link AiProperties}，
 * 保证 AI 服务不可用时能快速失败并进入优雅降级。
 *
 * @author A2 Backend
 */
@Configuration
public class AiClientConfig {

    /**
     * 构建面向 AI 评分服务的 {@link RestClient}。
     *
     * @param builder      RestClient 构建器
     * @param aiProperties AI 配置
     * @return RestClient
     */
    @Bean
    public RestClient aiRestClient(RestClient.Builder builder, AiProperties aiProperties) {
        Duration timeout = Duration.ofSeconds(Math.max(1, aiProperties.getTimeoutSeconds()));
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(timeout);
        requestFactory.setReadTimeout(timeout);
        return builder
                .baseUrl(aiProperties.getBaseUrl())
                .requestFactory(requestFactory)
                .build();
    }
}
