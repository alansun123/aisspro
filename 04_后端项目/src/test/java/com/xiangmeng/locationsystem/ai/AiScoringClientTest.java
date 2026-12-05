package com.xiangmeng.locationsystem.ai;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withException;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.config.AiProperties;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

/**
 * {@link AiScoringClient} 单元测试。
 *
 * <p>重点验证 **优雅降级**：AI 服务不可用时抛出明确的 5002，绝不返回假数据。
 *
 * @author A2 Backend
 */
class AiScoringClientTest {

    /** AI 服务基址。 */
    private static final String BASE_URL = "http://localhost:8000";

    /** 评分接口路径。 */
    private static final String SCORE_URL = BASE_URL + "/api/v1/ai/score";

    /** 正常响应体（与 @AIEngineer 的契约一致）。 */
    private static final String SUCCESS_BODY = """
            {
              "model_version": "xgb-loc-v1",
              "scored_at": "2026-12-05T10:00:00Z",
              "results": [
                {
                  "location_id": 11,
                  "total_score": 82.5,
                  "risk_level": "LOW",
                  "dimensions": [
                    {"code": "traffic", "label": "人流量", "score": 88.0, "weight": 0.3, "contribution": 26.4}
                  ]
                }
              ]
            }
            """;

    /** Mock 服务端。 */
    private MockRestServiceServer server;

    /** 被测客户端。 */
    private AiScoringClient client;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder().baseUrl(BASE_URL);
        server = MockRestServiceServer.bindTo(builder).build();

        AiProperties properties = new AiProperties();
        properties.setBaseUrl(BASE_URL);
        properties.setMaxCandidates(20);
        client = new AiScoringClient(builder.build(), properties);
    }

    @Test
    @DisplayName("调用成功：返回模型版本与评分结果")
    void score_success_returnsModelVersionAndResults() {
        server.expect(requestTo(SCORE_URL))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withSuccess(SUCCESS_BODY, MediaType.APPLICATION_JSON));

        AiScoreResponse response = client.score(candidates(), Map.of("traffic", 0.3D), "餐饮");

        assertThat(response.modelVersion()).isEqualTo("xgb-loc-v1");
        assertThat(response.scoredAt()).isEqualTo("2026-12-05T10:00:00Z");
        assertThat(response.results()).hasSize(1);
        assertThat(response.results().get(0).totalScore()).isEqualTo(82.5D);
        assertThat(response.results().get(0).riskLevel()).isEqualTo("LOW");
        assertThat(response.results().get(0).dimensions().get(0).code()).isEqualTo("traffic");
        server.verify();
    }

    @Test
    @DisplayName("模型版本与期望不一致：仍正常返回（仅告警，不阻断）")
    void score_modelVersionMismatch_stillReturnsResponse() {
        String otherVersion = SUCCESS_BODY.replace("xgb-loc-v1", "xgb-loc-v2");
        server.expect(requestTo(SCORE_URL))
                .andRespond(withSuccess(otherVersion, MediaType.APPLICATION_JSON));

        AiScoreResponse response = client.score(candidates(), Map.of("traffic", 0.3D), "餐饮");

        assertThat(response.modelVersion()).isEqualTo("xgb-loc-v2");
        assertThat(response.results()).hasSize(1);
        server.verify();
    }

    @Test
    @DisplayName("调用成功：请求体按接口 2 契约逐字段对齐（snake_case）")
    void score_success_sendsContractShapedRequestBody() {
        server.expect(requestTo(SCORE_URL))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().json("""
                        {
                          "candidates": [
                            {
                              "location_id": 11,
                              "longitude": 121.4737,
                              "latitude": 31.2304,
                              "poi_count": 42,
                              "rent_per_sqm": 760.0,
                              "population_density": 18300.0
                            }
                          ],
                          "weights": { "traffic": 0.3 },
                          "brand_type": "餐饮"
                        }
                        """, false))
                .andRespond(withSuccess(SUCCESS_BODY, MediaType.APPLICATION_JSON));

        AiScoreResponse response = client.score(candidates(), Map.of("traffic", 0.3D), "餐饮");

        assertThat(response.results()).hasSize(1);
        server.verify();
    }

    @Test
    @DisplayName("连接失败：降级为 5002 AI 服务不可用")
    void score_connectionFailure_throwsServiceUnavailable() {
        server.expect(requestTo(SCORE_URL))
                .andRespond(withException(new IOException("Connection refused")));

        assertThatThrownBy(() -> client.score(candidates(), Map.of(), "餐饮"))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.AI_SERVICE_UNAVAILABLE))
                .hasMessageContaining("暂不可用");
    }

    @Test
    @DisplayName("AI 服务 5xx（含模型未就绪 503）：降级为 5002")
    void score_serverError_throwsServiceUnavailable() {
        server.expect(requestTo(SCORE_URL))
                .andRespond(withServerError());

        assertThatThrownBy(() -> client.score(candidates(), Map.of(), "餐饮"))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.AI_SERVICE_UNAVAILABLE));
    }

    @Test
    @DisplayName("AI 服务 4xx：返回 5001 AI 服务返回异常")
    void score_clientError_throwsAiServiceError() {
        server.expect(requestTo(SCORE_URL))
                .andRespond(withStatus(HttpStatus.BAD_REQUEST)
                        .body("{\"code\":4001,\"message\":\"参数非法\"}")
                        .contentType(MediaType.APPLICATION_JSON));

        assertThatThrownBy(() -> client.score(candidates(), Map.of(), "餐饮"))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.AI_SERVICE_ERROR));
    }

    @Test
    @DisplayName("AI 服务返回空结果：返回 5001，不返回假数据")
    void score_emptyResults_throwsAiServiceError() {
        server.expect(requestTo(SCORE_URL))
                .andRespond(withSuccess(
                        "{\"model_version\":\"xgb-loc-v1\",\"scored_at\":\"2026-12-05T10:00:00Z\",\"results\":[]}",
                        MediaType.APPLICATION_JSON));

        assertThatThrownBy(() -> client.score(candidates(), Map.of(), "餐饮"))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.AI_SERVICE_ERROR))
                .hasMessageContaining("返回结果为空");
    }

    @Test
    @DisplayName("候选点位为空：直接抛参数错误，不发起调用")
    void score_emptyCandidates_throwsInvalidParameter() {        assertThatThrownBy(() -> client.score(List.of(), Map.of(), "餐饮"))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.INVALID_PARAMETER));
    }

    @Test
    @DisplayName("候选点位超过上限：抛参数错误")
    void score_tooManyCandidates_throwsInvalidParameter() {
        List<AiCandidate> tooMany = java.util.stream.IntStream.rangeClosed(1, 21)
                .mapToObj(i -> new AiCandidate(i, 121.4737D, 31.2304D, 10, 760D, 18300D))
                .toList();

        assertThatThrownBy(() -> client.score(tooMany, Map.of(), "餐饮"))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("超过上限");
    }

    /**
     * 构造候选点位列表。
     *
     * @return 单个候选点位
     */
    private List<AiCandidate> candidates() {
        return List.of(new AiCandidate(11L, 121.4737D, 31.2304D, 42, 760D, 18300D));
    }
}
