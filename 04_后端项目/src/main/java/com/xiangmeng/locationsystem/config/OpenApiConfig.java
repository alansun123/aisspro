package com.xiangmeng.locationsystem.config;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Contact;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.info.License;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * OpenAPI 文档配置。
 *
 * <p>运行时文档入口：{@code /v3/api-docs}；Swagger UI：{@code /swagger-ui.html}。
 * 与 {@code docs/openapi.yaml}（静态契约副本）保持一致。
 *
 * @author A2 Backend
 */
@Configuration
public class OpenApiConfig {

    /** Bearer 认证方案名。 */
    private static final String BEARER_SCHEME = "bearerAuth";

    /**
     * 构建 OpenAPI 描述。
     *
     * @return OpenAPI 对象
     */
    @Bean
    public OpenAPI aissproOpenApi() {
        return new OpenAPI()
                .info(new Info()
                        .title("AISSPRO AI智能选址系统 · 后端 API")
                        .version("0.1.0")
                        .description("""
                                垂直切片 V3 后端接口。

                                - 统一响应体：{code, message, data, pagination, timestamp}
                                - 错误码分段：1xxx 系统 / 2xxx 业务 / 3xxx 权限 / 4xxx 参数 / 5xxx API
                                - 鉴权：`Authorization: Bearer <token>`，先调用 `POST /api/v1/auth/login` 换取令牌

                                > 数据真实性：本迭代外部数据源密钥未提供，数据层产出 SYNTHETIC DATA，
                                > 响应中的 `data_source` 为 `FIXTURE`，不得表述为真实业务数据。
                                """)
                        .contact(new Contact().name("A2 Backend Agent"))
                        .license(new License().name("Proprietary")))
                .components(new Components().addSecuritySchemes(BEARER_SCHEME, new SecurityScheme()
                        .type(SecurityScheme.Type.HTTP)
                        .scheme("bearer")
                        .bearerFormat("JWT")
                        .description("登录接口返回的 JWT")))
                .addSecurityItem(new SecurityRequirement().addList(BEARER_SCHEME));
    }
}
