package com.xiangmeng.locationsystem.common.util;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 评分维度与权重归一化工具。
 *
 * <p>协同看板「评分维度（5 项，权重可自定义，总和归一化到 1.0）」：
 * <pre>
 * traffic 人流量 / population 客群匹配度 / rent 租金性价比 /
 * competition 竞争环境 / visibility 可视性与可达性
 * </pre>
 *
 * <p>归一化算法与 @AIEngineer 的 {@code aisspro_ai.scoring.normalize_weights} **逐行对齐**：
 * <ol>
 *   <li>用户权重合并到默认权重（未指定的维度保留默认值）；</li>
 *   <li>总和归一化到 1.0；</li>
 *   <li>各维度权重四舍五入到 4 位小数；</li>
 *   <li>把舍入误差补到权重最大的维度上，保证权重之和严格等于 1.0（最大余数法）。</li>
 * </ol>
 *
 * <p>两侧使用同一套归一化结果，保证后端返回的 {@code weight} / {@code contribution}
 * 与 AI 评分服务完全一致。
 *
 * @author A2 Backend
 */
public final class WeightNormalizer {

    /** 交通 / 人流量维度编码。 */
    public static final String TRAFFIC = "traffic";

    /** 人口 / 客群匹配度维度编码。 */
    public static final String POPULATION = "population";

    /** 租金 / 租金性价比维度编码。 */
    public static final String RENT = "rent";

    /** 竞争 / 竞争环境维度编码。 */
    public static final String COMPETITION = "competition";

    /** 可视性 / 可视性与可达性维度编码。 */
    public static final String VISIBILITY = "visibility";

    /** 权重保留小数位（与 AI 评分服务一致）。 */
    public static final int WEIGHT_DECIMALS = 4;

    /** 贡献值保留小数位（与 AI 评分服务一致）。 */
    public static final int CONTRIBUTION_DECIMALS = 2;

    /** 维度的标准展示顺序。 */
    public static final List<String> DIMENSION_ORDER = List.of(TRAFFIC, POPULATION, RENT, COMPETITION, VISIBILITY);

    /** 维度编码 → 中文标签。 */
    public static final Map<String, String> DIMENSION_LABELS;

    /** 默认权重（与 AI 评分服务默认权重一致）。 */
    public static final Map<String, Double> DEFAULT_WEIGHTS;

    static {
        Map<String, String> labels = new LinkedHashMap<>();
        labels.put(TRAFFIC, "人流量");
        labels.put(POPULATION, "客群匹配度");
        labels.put(RENT, "租金性价比");
        labels.put(COMPETITION, "竞争环境");
        labels.put(VISIBILITY, "可视性与可达性");
        DIMENSION_LABELS = Collections.unmodifiableMap(labels);

        Map<String, Double> weights = new LinkedHashMap<>();
        weights.put(TRAFFIC, 0.30D);
        weights.put(POPULATION, 0.20D);
        weights.put(RENT, 0.20D);
        weights.put(COMPETITION, 0.20D);
        weights.put(VISIBILITY, 0.10D);
        DEFAULT_WEIGHTS = Collections.unmodifiableMap(weights);
    }

    /** 工具类禁止实例化。 */
    private WeightNormalizer() {
    }

    /**
     * 合并并归一化用户传入的权重，使 5 个维度权重之和严格等于 1.0。
     *
     * <p>规则：
     * <ul>
     *   <li>传 null 或空 Map：返回默认权重；</li>
     *   <li>只传部分维度：未传维度保留默认值，再整体归一化；</li>
     *   <li>出现未知维度编码、负权重、非有限数值或总权重为 0：抛出参数错误。</li>
     * </ul>
     *
     * @param weights 用户权重，可为 null
     * @return 归一化后的权重（始终包含全部 5 个维度，顺序为标准顺序）
     */
    public static Map<String, Double> normalize(Map<String, Double> weights) {
        Map<String, Double> merged = new LinkedHashMap<>(DEFAULT_WEIGHTS);
        if (weights != null && !weights.isEmpty()) {
            for (Map.Entry<String, Double> entry : weights.entrySet()) {
                String code = entry.getKey();
                Double value = entry.getValue();
                if (code == null || !DIMENSION_LABELS.containsKey(code)) {
                    throw new BusinessException(ErrorCode.INVALID_PARAMETER,
                            "未知权重维度: " + code + "，可用维度: " + DIMENSION_ORDER);
                }
                if (value == null || !Double.isFinite(value)) {
                    throw new BusinessException(ErrorCode.INVALID_PARAMETER, "权重 " + code + " 不是有效数值");
                }
                if (value < 0) {
                    throw new BusinessException(ErrorCode.INVALID_PARAMETER, "权重 " + code + " 不能为负数");
                }
                merged.put(code, value);
            }
        }

        double total = merged.values().stream().mapToDouble(Double::doubleValue).sum();
        if (total <= 0.0D) {
            throw new BusinessException(ErrorCode.INVALID_PARAMETER,
                    "权重总和必须大于 0，请至少为一个维度传入大于 0 的权重");
        }

        Map<String, Double> normalized = new LinkedHashMap<>();
        for (Map.Entry<String, Double> entry : merged.entrySet()) {
            normalized.put(entry.getKey(), entry.getValue() / total);
        }

        Map<String, Double> rounded = new LinkedHashMap<>();
        for (Map.Entry<String, Double> entry : normalized.entrySet()) {
            rounded.put(entry.getKey(), round(entry.getValue(), WEIGHT_DECIMALS));
        }

        double drift = round(1.0D - sumOf(rounded), WEIGHT_DECIMALS);
        if (Math.abs(drift) > 0.0D) {
            String pivot = rounded.entrySet().stream()
                    .max((left, right) -> {
                        int compare = Double.compare(left.getValue(), right.getValue());
                        return compare != 0 ? compare : right.getKey().compareTo(left.getKey());
                    })
                    .map(Map.Entry::getKey)
                    .orElseThrow();
            rounded.put(pivot, round(rounded.get(pivot) + drift, WEIGHT_DECIMALS));
        }
        return rounded;
    }

    /**
     * 归一化后所有维度的权重之和（浮点误差修正）。
     *
     * @param normalizedWeights 归一化权重
     * @return 权重之和
     */
    public static double sumOf(Map<String, Double> normalizedWeights) {
        return normalizedWeights.values().stream().mapToDouble(Double::doubleValue).sum();
    }

    /**
     * 按标准顺序返回维度编码列表。
     *
     * @param normalizedWeights 归一化权重
     * @return 有序维度编码
     */
    public static List<String> orderedCodes(Map<String, Double> normalizedWeights) {
        return DIMENSION_ORDER.stream().filter(normalizedWeights::containsKey).toList();
    }

    /**
     * 获取维度中文标签。
     *
     * @param code 维度编码
     * @return 中文标签；未知编码返回编码本身
     */
    public static String labelOf(String code) {
        return DIMENSION_LABELS.getOrDefault(code, code);
    }

    /**
     * 计算维度贡献值（score × weight），与 AI 评分服务保持相同精度。
     *
     * @param score  维度得分
     * @param weight 归一化权重
     * @return 贡献值（保留 2 位小数）
     */
    public static double contribution(double score, double weight) {
        return round(score * weight, CONTRIBUTION_DECIMALS);
    }

    /**
     * 按指定小数位四舍五入。
     *
     * @param value    原值
     * @param decimals 小数位
     * @return 四舍五入后的值
     */
    public static double round(double value, int decimals) {
        return BigDecimal.valueOf(value).setScale(decimals, RoundingMode.HALF_UP).doubleValue();
    }
}
