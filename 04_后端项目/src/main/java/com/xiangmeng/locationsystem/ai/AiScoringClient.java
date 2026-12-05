package com.xiangmeng.locationsystem.ai;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.config.AiProperties;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

/**
 * AI 评分服务客户端（协同看板「接口 2」，由 @AIEngineer 提供）。
 *
 * <p>调用 {@code POST {base-url}/api/v1/ai/score}。异常语义：
 * <ul>
 *   <li>连接失败 / 超时 / 服务端 5xx（含模型未就绪 503）→ 错误码 5002（AI 服务不可用），HTTP 503；</li>
 *   <li>请求被 AI 侧拒绝（4xx）或响应体无法解析 → 错误码 5001（AI 服务返回异常），HTTP 502；</li>
 *   <li>返回空结果 → 错误码 5001。</li>
 * </ul>
 *
 * <p>**降级原则**：AI 服务不可用时向上抛出明确错误码，绝不返回未经 AI 评分的假分数。
 *
 * @author A2 Backend
 */
@Service
public class AiScoringClient {

    private static final Logger log = LoggerFactory.getLogger(AiScoringClient.class);

    /** AI 评分接口路径。 */
    private static final String SCORE_PATH = "/api/v1/ai/score";

    /** AI 评分服务 HTTP 客户端。 */
    private final RestClient restClient;

    /** AI 配置。 */
    private final AiProperties properties;

    /**
     * 构造 AI 客户端。
     *
     * @param restClient HTTP 客户端
     * @param properties AI 配置
     */
    public AiScoringClient(RestClient aiRestClient, AiProperties properties) {
        this.restClient = aiRestClient;
        this.properties = properties;
    }

    /**
     * 调用 AI 评分服务为候选点位打分。
     *
     * @param candidates 候选点位特征列表
     * @param weights    归一化后的维度权重
     * @param brandType  业态
     * @return AI 评分响应
     * @throws BusinessException AI 服务不可用或返回异常时抛出
     */
    public AiScoreResponse score(List<AiCandidate> candidates, Map<String, Double> weights, String brandType) {
        if (candidates == null || candidates.isEmpty()) {
            throw new BusinessException(ErrorCode.INVALID_PARAMETER, "候选点位不能为空");
        }
        if (candidates.size() > properties.getMaxCandidates()) {
            throw new BusinessException(ErrorCode.INVALID_PARAMETER,
                    "候选点位数量 " + candidates.size() + " 超过上限 " + properties.getMaxCandidates());
        }

        AiScoreRequest request = new AiScoreRequest(candidates, weights, brandType);
        try {
            AiScoreResponse response = restClient.post()
                    .uri(SCORE_PATH)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(AiScoreResponse.class);

            if (response == null || response.results() == null || response.results().isEmpty()) {
                log.error("AI 评分服务返回空结果: candidates={}", candidates.size());
                throw new BusinessException(ErrorCode.AI_SERVICE_ERROR,
                        "AI 评分服务返回结果为空", "results 缺失或为空数组");
            }
            if (response.modelVersion() != null
                    && !response.modelVersion().equals(properties.getExpectedModelVersion())) {
                log.warn("AI 模型版本与期望不一致: 期望={} 实际={}",
                        properties.getExpectedModelVersion(), response.modelVersion());
            }
            return response;
        } catch (ResourceAccessException ex) {
            log.error("AI 评分服务不可达: {}", ex.getMessage());
            throw new BusinessException(ErrorCode.AI_SERVICE_UNAVAILABLE,
                    "AI 评分服务暂不可用，请稍后重试", ex.getMessage());
        } catch (HttpServerErrorException ex) {
            log.error("AI 评分服务返回服务端错误: status={} body={}",
                    ex.getStatusCode(), ex.getResponseBodyAsString());
            throw new BusinessException(ErrorCode.AI_SERVICE_UNAVAILABLE,
                    "AI 评分服务暂不可用，请稍后重试", ex.getResponseBodyAsString());
        } catch (RestClientResponseException ex) {
            log.error("AI 评分服务拒绝了请求: status={} body={}",
                    ex.getStatusCode(), ex.getResponseBodyAsString());
            throw new BusinessException(ErrorCode.AI_SERVICE_ERROR,
                    "AI 评分服务拒绝了本次请求", ex.getResponseBodyAsString());
        } catch (RestClientException ex) {
            log.error("调用 AI 评分服务异常: {}", ex.getMessage());
            throw new BusinessException(ErrorCode.AI_SERVICE_ERROR,
                    "AI 评分服务调用异常", ex.getMessage());
        }
    }
}
