package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.config.AuthProperties;
import com.xiangmeng.locationsystem.config.JwtProperties;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

/**
 * {@link AuthService} 单元测试（BCrypt 口令校验 + JWT 签发）。
 *
 * @author A2 Backend
 */
class AuthServiceTest {

    /** 固定测试口令。 */
    private static final String RAW_PASSWORD = "Aisspro@2026";

    /** 固定测试口令的 BCrypt 哈希。 */
    private static final String PASSWORD_HASH = "$2a$10$VaqGntRArWWqegoshlllpOG1F9MmnMssWMiy/TuKpWcvZmI4Xa0Vm";

    /** 被测服务。 */
    private AuthService authService;

    @BeforeEach
    void setUp() {
        AuthProperties authProperties = new AuthProperties();
        authProperties.setUsers("admin:" + PASSWORD_HASH);

        JwtProperties jwtProperties = new JwtProperties();
        jwtProperties.setSecret("unit-test-only-jwt-secret-key-0123456789-abcdef");
        jwtProperties.setExpireMinutes(60);

        PasswordEncoder passwordEncoder = new BCryptPasswordEncoder();
        authService = new AuthService(authProperties, passwordEncoder, new JwtService(jwtProperties));
    }

    @Test
    @DisplayName("口令正确时签发令牌")
    void login_validCredentials_returnsToken() {
        AuthService.LoginResult result = authService.login("admin", RAW_PASSWORD);

        assertThat(result.token()).isNotBlank();
        assertThat(result.tokenType()).isEqualTo("Bearer");
        assertThat(result.username()).isEqualTo("admin");
        assertThat(result.expiresIn()).isEqualTo(3600L);
    }

    @Test
    @DisplayName("口令错误时拒绝登录")
    void login_wrongPassword_throwsUnauthorized() {
        assertThatThrownBy(() -> authService.login("admin", "wrong-password"))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.UNAUTHORIZED));
    }

    @Test
    @DisplayName("账号不存在时拒绝登录，且提示与口令错误一致（防账号枚举）")
    void login_unknownUser_throwsSameMessage() {
        assertThatThrownBy(() -> authService.login("ghost", RAW_PASSWORD))
                .isInstanceOf(BusinessException.class)
                .hasMessage("用户名或密码错误");
    }

    @Test
    @DisplayName("空口令被拒绝")
    void login_emptyPassword_throwsUnauthorized() {
        assertThatThrownBy(() -> authService.login("admin", ""))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.UNAUTHORIZED));
    }

    @Test
    @DisplayName("null 用户名被拒绝")
    void login_nullUsername_throwsUnauthorized() {
        assertThatThrownBy(() -> authService.login(null, RAW_PASSWORD))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.UNAUTHORIZED));
    }
}
