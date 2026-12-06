package com.xiangmeng.locationsystem.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.type.LogicalType;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * 请求体反序列化的标量强制转换收紧配置（缺陷 D-008）。
 *
 * <p><b>问题</b>：Jackson 默认把 JSON 字符串形状的输入强制转换为标量逻辑类型，
 * 因此请求体里的 {@code "budget_per_sqm": "500"} 会被宽松解析为数字 {@code 500} 并返回 200，
 * 而 {@code "budget_per_sqm": "abc"} 才返回 400 / 4001 —— 同一类「类型不匹配」输入
 * 出现两种结果，前端无法据此做稳定的入参校验。
 *
 * <p><b>做法</b>：对标量逻辑类型（整型 / 浮点 / 布尔）把「字符串形状输入」的动作从
 * {@link CoercionAction#TryConvert} 改为 {@link CoercionAction#Fail}，使其统一抛出
 * {@code MismatchedInputException}，经 Spring MVC 包装为
 * {@code HttpMessageNotReadableException}，由 {@code GlobalExceptionHandler} 映射为
 * HTTP 400 + 业务码 4001（与「非数字字符串」完全同路径）。
 *
 * <p><b>边界</b>（协同看板 D-008 裁决）：
 * <ul>
 *   <li>只作用于**请求反序列化**：Coercion 配置仅被 {@code DeserializationContext} 读取，
 *       响应序列化路径不受影响；</li>
 *   <li>不改动冻结契约的字段名、类型、语义，不改动错误码集合与响应体结构；</li>
 *   <li>不涉及枚举（请求 DTO 中无枚举字段，业态等取值约束由 {@code @Pattern} 表达），
 *       也不涉及 {@code Textual} / {@code DateTime} / {@code OtherScalar}
 *       （避免误伤 UUID、日期等本来就以字符串承载的类型）；</li>
 *   <li>查询串参数走 Spring 的 {@code ConversionService}（{@code @RequestParam}），
 *       不经过本配置，行为不变。</li>
 * </ul>
 *
 * @author A2 Backend
 */
@Configuration
public class JacksonCoercionConfig {

    /** 需要收紧的标量逻辑类型（不含 Textual / DateTime / OtherScalar / Enum）。 */
    private static final LogicalType[] STRICT_LOGICAL_TYPES = {
        LogicalType.Integer,
        LogicalType.Float,
        LogicalType.Boolean
    };

    /**
     * 注册 {@link Jackson2ObjectMapperBuilderCustomizer}，在 Spring Boot 自动配置的
     * {@code Jackson2ObjectMapperBuilder} 上追加标量强制转换收紧。
     *
     * <p>不自定义 {@code ObjectMapper} Bean、不覆盖 {@code Jackson2ObjectMapperBuilder} Bean，
     * 因此 Boot 原有的命名策略、模块注册、属性配置全部保留，改动面最小。
     *
     * @return 构建器定制器
     */
    @Bean
    public Jackson2ObjectMapperBuilderCustomizer strictScalarCoercionCustomizer() {
        return builder -> builder.postConfigurer(JacksonCoercionConfig::applyStrictScalarCoercion);
    }

    /**
     * 对给定 {@link ObjectMapper} 应用「字符串形状输入不得转换为标量」。
     *
     * <p>包级可见，便于单元测试直接断言；生产路径仅由
     * {@link #strictScalarCoercionCustomizer()} 调用。
     *
     * @param objectMapper 待配置的 ObjectMapper（由 Boot 构建器在 build() 末尾回调）
     */
    static void applyStrictScalarCoercion(ObjectMapper objectMapper) {
        for (LogicalType logicalType : STRICT_LOGICAL_TYPES) {
            objectMapper.coercionConfigFor(logicalType)
                    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
        }
    }
}
