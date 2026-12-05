package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.xiangmeng.locationsystem.config.JwtProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/**
 * {@link JwtService} 单元测试。
 *
 * @author A2 Backend
 */
class JwtServiceTest {

    /** 固定的测试密钥。 */
    private static final String SECRET = "unit-test-only-jwt-secret-key-0123456789-abcdef";

    /** 被测服务。 */
    private JwtService jwtService;

    @BeforeEach
    void setUp() {
        JwtProperties properties = new JwtProperties();
        properties.setSecret(SECRET);
        properties.setExpireMinutes(60);
        properties.setIssuer("aisspro-backend");
        jwtService = new JwtService(properties);
    }

    @Test
    @DisplayName("签发的令牌可被解析，用户名与角色正确")
    void generateToken_tokenCanBeParsed() {
        String token = jwtService.generateToken("admin", List.of("USER"));

        Claims claims = jwtService.parse(token);

        assertThat(claims.getSubject()).isEqualTo("admin");
        assertThat(claims.getIssuer()).isEqualTo("aisspro-backend");
        assertThat(claims.get("roles", List.class)).containsExactly("USER");
    }

    @Test
    @DisplayName("令牌有效期取自配置")
    void generateToken_expiryMatchesConfiguration() {
        assertThat(jwtService.getExpireSeconds()).isEqualTo(3600L);
    }

    @Test
    @DisplayName("被篡改的令牌解析失败")
    void parse_tamperedToken_throwsJwtException() {
        String token = jwtService.generateToken("admin", List.of("USER"));
        String tampered = token.substring(0, token.length() - 3) + "abc";

        assertThatThrownBy(() -> jwtService.parse(tampered)).isInstanceOf(JwtException.class);
    }

    @Test
    @DisplayName("使用其他密钥签发的令牌无法通过校验")
    void parse_tokenSignedWithAnotherSecret_throwsJwtException() {
        JwtProperties other = new JwtProperties();
        other.setSecret("another-unit-test-secret-key-0123456789-abcdef");
        other.setIssuer("aisspro-backend");
        String foreignToken = new JwtService(other).generateToken("admin", List.of("USER"));

        assertThatThrownBy(() -> jwtService.parse(foreignToken)).isInstanceOf(JwtException.class);
    }

    @Test
    @DisplayName("密钥缺失时构造失败（防止弱密钥上线）")
    void constructor_missingSecret_throwsIllegalStateException() {
        JwtProperties properties = new JwtProperties();
        properties.setSecret("");

        assertThatThrownBy(() -> new JwtService(properties))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("JWT 密钥未配置");
    }

    @Test
    @DisplayName("密钥长度不足 32 字节时构造失败")
    void constructor_shortSecret_throwsIllegalStateException() {
        JwtProperties properties = new JwtProperties();
        properties.setSecret("too-short");

        assertThatThrownBy(() -> new JwtService(properties))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("长度不足 32 字节");
    }
}
