package com.xiangmeng.locationsystem.common.util;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/**
 * {@link WeightNormalizer} 单元测试。
 *
 * <p>归一化算法与 AI 评分服务逐行对齐，重点验证「权重之和严格等于 1.0」。
 *
 * @author A2 Backend
 */
class WeightNormalizerTest {

    @Test
    @DisplayName("权重为 null 时返回默认权重，且 5 个维度之和为 1.0")
    void normalize_nullWeights_returnsDefaultWeights() {
        Map<String, Double> result = WeightNormalizer.normalize(null);

        assertThat(result).containsOnlyKeys("traffic", "population", "rent", "competition", "visibility");
        assertThat(WeightNormalizer.sumOf(result)).isCloseTo(1.0D, org.assertj.core.data.Offset.offset(1e-9));
        assertThat(result.get("traffic")).isEqualTo(0.30D);
    }

    @Test
    @DisplayName("空权重 Map 返回默认权重")
    void normalize_emptyWeights_returnsDefaultWeights() {
        Map<String, Double> result = WeightNormalizer.normalize(Map.of());

        assertThat(result).isEqualTo(WeightNormalizer.DEFAULT_WEIGHTS);
    }

    @Test
    @DisplayName("只传部分维度时，未传维度保留默认值并整体归一化")
    void normalize_partialWeights_keepsDefaultsForMissingDimensions() {
        Map<String, Double> weights = new LinkedHashMap<>();
        weights.put("traffic", 1.0D);

        Map<String, Double> result = WeightNormalizer.normalize(weights);

        assertThat(result).hasSize(5);
        assertThat(WeightNormalizer.sumOf(result)).isCloseTo(1.0D, org.assertj.core.data.Offset.offset(1e-9));
        // traffic 权重被放大，其余维度保留默认比例
        assertThat(result.get("traffic")).isGreaterThan(result.get("population"));
    }

    @Test
    @DisplayName("任意权重组合归一化后之和严格等于 1.0")
    void normalize_arbitraryWeights_sumEqualsOne() {
        Map<String, Double> weights = new LinkedHashMap<>();
        weights.put("traffic", 3.0D);
        weights.put("population", 7.0D);
        weights.put("rent", 11.0D);
        weights.put("competition", 13.0D);
        weights.put("visibility", 17.0D);

        Map<String, Double> result = WeightNormalizer.normalize(weights);

        assertThat(WeightNormalizer.sumOf(result)).isCloseTo(1.0D, org.assertj.core.data.Offset.offset(1e-9));
    }

    @Test
    @DisplayName("未知维度编码抛出参数错误")
    void normalize_unknownDimension_throwsBusinessException() {
        Map<String, Double> weights = Map.of("unknown_dimension", 1.0D);

        assertThatThrownBy(() -> WeightNormalizer.normalize(weights))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("未知权重维度");
    }

    @Test
    @DisplayName("负权重抛出参数错误")
    void normalize_negativeWeight_throwsBusinessException() {
        Map<String, Double> weights = Map.of("traffic", -1.0D);

        assertThatThrownBy(() -> WeightNormalizer.normalize(weights))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("不能为负数");
    }

    @Test
    @DisplayName("非有限数值权重抛出参数错误")
    void normalize_nonFiniteWeight_throwsBusinessException() {
        Map<String, Double> weights = Map.of("traffic", Double.NaN);

        assertThatThrownBy(() -> WeightNormalizer.normalize(weights))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("不是有效数值");
    }

    @Test
    @DisplayName("全部权重为 0 抛出参数错误")
    void normalize_zeroTotalWeight_throwsBusinessException() {
        Map<String, Double> weights = new LinkedHashMap<>();
        weights.put("traffic", 0.0D);
        weights.put("population", 0.0D);
        weights.put("rent", 0.0D);
        weights.put("competition", 0.0D);
        weights.put("visibility", 0.0D);

        assertThatThrownBy(() -> WeightNormalizer.normalize(weights))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("权重总和必须大于 0");
    }

    @Test
    @DisplayName("orderedCodes 返回标准顺序")
    void orderedCodes_returnsCanonicalOrder() {
        Map<String, Double> weights = WeightNormalizer.normalize(null);

        assertThat(WeightNormalizer.orderedCodes(weights))
                .containsExactly("traffic", "population", "rent", "competition", "visibility");
    }

    @Test
    @DisplayName("labelOf 返回中文标签，未知编码返回自身")
    void labelOf_returnsChineseLabel() {
        assertThat(WeightNormalizer.labelOf("traffic")).isEqualTo("人流量");
        assertThat(WeightNormalizer.labelOf("visibility")).isEqualTo("可视性与可达性");
        assertThat(WeightNormalizer.labelOf("mystery")).isEqualTo("mystery");
    }

    @Test
    @DisplayName("contribution = score × weight，保留 2 位小数")
    void contribution_computesScoreTimesWeight() {
        assertThat(WeightNormalizer.contribution(88.0D, 0.3D)).isEqualTo(26.4D);
        assertThat(WeightNormalizer.contribution(82.53D, 0.2D)).isEqualTo(16.51D);
    }

    @Test
    @DisplayName("round 按指定小数位四舍五入")
    void round_roundsToScale() {
        assertThat(WeightNormalizer.round(1.23456D, 2)).isEqualTo(1.23D);
        assertThat(WeightNormalizer.round(1.23556D, 2)).isEqualTo(1.24D);
        assertThat(WeightNormalizer.round(1.0D / 3, 4)).isEqualTo(0.3333D);
    }
}
