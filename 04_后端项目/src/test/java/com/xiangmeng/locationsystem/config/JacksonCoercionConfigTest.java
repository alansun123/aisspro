package com.xiangmeng.locationsystem.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.exc.MismatchedInputException;
import com.xiangmeng.locationsystem.location.dto.EvaluateLocationRequest;
import com.xiangmeng.locationsystem.location.dto.SaveLocationRequest;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.jackson.JacksonAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.http.converter.json.Jackson2ObjectMapperBuilder;

/**
 * {@link JacksonCoercionConfig} 单元测试（缺陷 D-008）。
 *
 * <p>覆盖两条路径：
 * <ol>
 *   <li>直接对构建出的 {@link ObjectMapper} 断言「字符串形状输入 → 标量」被拒绝；</li>
 *   <li>用 {@link ApplicationContextRunner} 验证该定制器确实被 Spring Boot 的
 *       {@code JacksonAutoConfiguration} 采纳（即生产运行时请求绑定用的就是收紧后的 mapper）。</li>
 * </ol>
 *
 * @author A2 Backend
 */
class JacksonCoercionConfigTest {

    /**
     * 按生产路径构造 ObjectMapper：Boot 风格构建器 + 本配置类的定制器。
     *
     * @return 收紧后的 ObjectMapper
     */
    private ObjectMapper strictObjectMapper() {
        Jackson2ObjectMapperBuilder builder = Jackson2ObjectMapperBuilder.json()
                .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
        new JacksonCoercionConfig().strictScalarCoercionCustomizer().customize(builder);
        return builder.build();
    }

    @Test
    @DisplayName("D-008：字符串数字 → Integer 字段被拒绝（不再宽松解析为 500）")
    void stringNumber_forIntegerField_isRejected() {
        ObjectMapper mapper = strictObjectMapper();

        assertThatThrownBy(() -> mapper.readValue("""
                {
                  "brand_type": "餐饮",
                  "longitude": 121.4737,
                  "latitude": 31.2304,
                  "radius_m": "500",
                  "budget_per_sqm": 800
                }
                """, EvaluateLocationRequest.class))
                .isInstanceOf(MismatchedInputException.class)
                .hasMessageContaining("radius_m");
    }

    @Test
    @DisplayName("D-008：字符串数字 → Double 字段被拒绝")
    void stringNumber_forDoubleField_isRejected() {
        ObjectMapper mapper = strictObjectMapper();

        assertThatThrownBy(() -> mapper.readValue("""
                {
                  "brand_type": "餐饮",
                  "longitude": "121.4737",
                  "latitude": 31.2304,
                  "radius_m": 500,
                  "budget_per_sqm": 800
                }
                """, EvaluateLocationRequest.class))
                .isInstanceOf(MismatchedInputException.class)
                .hasMessageContaining("longitude");
    }

    @Test
    @DisplayName("D-008：字符串数字 → Map<String,Double> 的值被拒绝")
    void stringNumber_forMapDoubleValue_isRejected() {
        ObjectMapper mapper = strictObjectMapper();

        assertThatThrownBy(() -> mapper.readValue("""
                {
                  "brand_type": "餐饮",
                  "longitude": 121.4737,
                  "latitude": 31.2304,
                  "radius_m": 500,
                  "budget_per_sqm": 800,
                  "weights": { "traffic": "0.3" }
                }
                """, EvaluateLocationRequest.class))
                .isInstanceOf(MismatchedInputException.class);
    }

    @Test
    @DisplayName("D-008 回归：非数字字符串仍然被拒绝（与字符串数字同路径）")
    void nonNumericString_isStillRejected() {
        ObjectMapper mapper = strictObjectMapper();

        assertThatThrownBy(() -> mapper.readValue("""
                {
                  "brand_type": "餐饮",
                  "longitude": 121.4737,
                  "latitude": 31.2304,
                  "radius_m": 500,
                  "budget_per_sqm": "abc"
                }
                """, EvaluateLocationRequest.class))
                .isInstanceOf(MismatchedInputException.class);
    }

    @Test
    @DisplayName("D-008：真实数字类型请求不受影响（含 weights）")
    void realNumbers_areAccepted() throws Exception {
        ObjectMapper mapper = strictObjectMapper();

        EvaluateLocationRequest request = mapper.readValue("""
                {
                  "brand_type": "餐饮",
                  "longitude": 121.4737,
                  "latitude": 31.2304,
                  "radius_m": 500,
                  "budget_per_sqm": 800,
                  "weights": { "traffic": 0.3 }
                }
                """, EvaluateLocationRequest.class);

        assertThat(request.getBrandType()).isEqualTo("餐饮");
        assertThat(request.getLongitude()).isEqualTo(121.4737D);
        assertThat(request.getLatitude()).isEqualTo(31.2304D);
        assertThat(request.getRadiusM()).isEqualTo(500);
        assertThat(request.getBudgetPerSqm()).isEqualTo(800);
        assertThat(request.getWeights()).containsEntry("traffic", 0.3D);
    }

    @Test
    @DisplayName("D-008：文本字段（brand_type / name）不受影响，字符串仍正常解析")
    void textualFields_areUnaffected() throws Exception {
        ObjectMapper mapper = strictObjectMapper();

        SaveLocationRequest request = mapper.readValue("""
                {
                  "name": "候选点位A",
                  "longitude": 121.4737,
                  "latitude": 31.2304,
                  "brand_type": "餐饮",
                  "budget_per_sqm": 800
                }
                """, SaveLocationRequest.class);

        assertThat(request.getName()).isEqualTo("候选点位A");
        assertThat(request.getBrandType()).isEqualTo("餐饮");
    }

    @Test
    @DisplayName("D-008：响应序列化行为不受影响（Coercion 仅作用于反序列化）")
    void serialization_isUnaffected() throws Exception {
        ObjectMapper mapper = strictObjectMapper();

        SaveLocationRequest request = new SaveLocationRequest();
        request.setName("候选点位A");
        request.setLongitude(121.4737D);
        request.setLatitude(31.2304D);
        request.setBrandType("餐饮");
        request.setBudgetPerSqm(800);

        String json = mapper.writeValueAsString(request);

        assertThat(json).contains("\"budget_per_sqm\":800");
        assertThat(json).contains("\"longitude\":121.4737");
    }

    @Test
    @DisplayName("D-008：Spring Boot JacksonAutoConfiguration 确实采纳本定制器")
    void bootAutoConfiguration_appliesCustomizer() {
        new ApplicationContextRunner()
                .withConfiguration(AutoConfigurations.of(JacksonAutoConfiguration.class))
                .withUserConfiguration(JacksonCoercionConfig.class)
                // 与 application.yml 保持一致：冻结契约字段名为 snake_case
                .withPropertyValues("spring.jackson.property-naming-strategy=SNAKE_CASE")
                .run(context -> {
                    ObjectMapper mapper = context.getBean(ObjectMapper.class);

                    assertThatThrownBy(() -> mapper.readValue(
                            "{\"radius_m\":\"500\"}", EvaluateLocationRequest.class))
                            .isInstanceOf(MismatchedInputException.class);

                    EvaluateLocationRequest ok = mapper.readValue(
                            "{\"radius_m\":500}", EvaluateLocationRequest.class);
                    assertThat(ok.getRadiusM()).isEqualTo(500);
                });
    }
}
