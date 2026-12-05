package com.xiangmeng.locationsystem.config;

import com.xiangmeng.locationsystem.security.JwtAuthenticationFilter;
import com.xiangmeng.locationsystem.security.RateLimitFilter;
import com.xiangmeng.locationsystem.security.RestAccessDeniedHandler;
import com.xiangmeng.locationsystem.security.RestAuthenticationEntryPoint;
import java.util.Arrays;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

/**
 * 安全配置（评审问题 13 / 14 / 15）。
 *
 * <ul>
 *   <li>无状态会话 + JWT 鉴权（开发规范 7.2「所有接口必须鉴权」）；</li>
 *   <li>密码使用 BCrypt 加密存储与比对（开发规范 7.3）；</li>
 *   <li>接口限流过滤器（评审问题 1 / 14）；</li>
 *   <li>未认证 / 越权统一输出冻结契约的错误体；</li>
 *   <li>方法级鉴权 {@code @EnableMethodSecurity}：角色校验在 Service 层用
 *       {@code @PreAuthorize} 表达，越权统一由全局异常处理器转成错误码 3002
 *       （D-003 裁决：JWT 角色声明 + @PreAuthorize，不新增角色表、不改冻结表结构）。</li>
 * </ul>
 *
 * @author A2 Backend
 */
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SecurityConfig {

    /** 允许匿名访问的路径。 */
    private static final String[] PUBLIC_ENDPOINTS = {
            "/api/v1/auth/login",
            "/actuator/health",
            "/actuator/health/**",
            "/actuator/info",
            "/v3/api-docs",
            "/v3/api-docs/**",
            "/swagger-ui.html",
            "/swagger-ui/**",
            "/error"
    };

    /** 跨域允许的来源，逗号分隔；默认 {@code *} 便于本地联调。 */
    @Value("${aisspro.cors.allowed-origins:*}")
    private String allowedOrigins;

    /**
     * 口令编码器：BCrypt。
     *
     * @return BCrypt 口令编码器
     */
    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    /**
     * 安全过滤器链。
     *
     * @param http              HTTP 安全配置
     * @param jwtFilter         JWT 鉴权过滤器
     * @param rateLimitFilter   限流过滤器
     * @param entryPoint        未认证处理器
     * @param accessDeniedHandler 越权处理器
     * @return 过滤器链
     * @throws Exception 配置异常
     */
    @Bean
    public SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            JwtAuthenticationFilter jwtFilter,
            RateLimitFilter rateLimitFilter,
            RestAuthenticationEntryPoint entryPoint,
            RestAccessDeniedHandler accessDeniedHandler) throws Exception {
        http
                .csrf(AbstractHttpConfigurer::disable)
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
                        .requestMatchers(PUBLIC_ENDPOINTS).permitAll()
                        .anyRequest().authenticated())
                .exceptionHandling(handling -> handling
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler(accessDeniedHandler))
                .addFilterBefore(jwtFilter, UsernamePasswordAuthenticationFilter.class)
                .addFilterAfter(rateLimitFilter, JwtAuthenticationFilter.class);
        return http.build();
    }

    /**
     * 跨域配置。
     *
     * @return 跨域配置源
     */
    @Bean
    public CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration configuration = new CorsConfiguration();
        List<String> origins = Arrays.stream(allowedOrigins.split(","))
                .map(String::trim)
                .filter(origin -> !origin.isEmpty())
                .toList();
        configuration.setAllowedOrigins(origins);
        configuration.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
        configuration.setAllowedHeaders(List.of("*"));
        configuration.setExposedHeaders(List.of("Content-Disposition"));
        configuration.setAllowCredentials(!origins.contains("*"));
        configuration.setMaxAge(3600L);

        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", configuration);
        return source;
    }
}
