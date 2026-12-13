package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.config.AuthProperties;
import com.xiangmeng.locationsystem.config.JwtProperties;
import java.util.List;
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

    /** 固定测试口令（**测试专用常量，非任何演示账号口令**，仅用于本单元测试）。 */
    private static final String RAW_PASSWORD = "TestOnly-Pwd-2026!";

    /** 固定测试口令的 BCrypt 哈希（运行时生成，保证与 {@link #RAW_PASSWORD} 始终一致）。 */
    private static final String PASSWORD_HASH = new BCryptPasswordEncoder().encode(RAW_PASSWORD);

    /** 被测服务。 */
    private AuthService authService;

    /** 令牌服务（用于断言 JWT 的 roles 声明）。 */
    private JwtService jwtService;

    @BeforeEach
    void setUp() {
        jwtService = new JwtService(jwtProperties());
        authService = new AuthService(authProperties("admin:" + PASSWORD_HASH), encoder(), jwtService);
    }

    /**
     * 构造 JWT 配置。
     *
     * @return JWT 配置
     */
    private JwtProperties jwtProperties() {
        JwtProperties jwtProperties = new JwtProperties();
        jwtProperties.setSecret("unit-test-only-jwt-secret-key-0123456789-abcdef");
        jwtProperties.setExpireMinutes(60);
        return jwtProperties;
    }

    /**
     * 构造账号配置。
     *
     * @param users 账号配置串
     * @return 账号配置
     */
    private AuthProperties authProperties(String users) {
        AuthProperties authProperties = new AuthProperties();
        authProperties.setUsers(users);
        return authProperties;
    }

    /**
     * 构造口令编码器。
     *
     * @return BCrypt 口令编码器
     */
    private PasswordEncoder encoder() {
        return new BCryptPasswordEncoder();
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

    @Test
    @DisplayName("显式配置 ADMIN 角色时，登录结果与令牌都带 ADMIN（D-003 角色声明）")
    void login_explicitAdminRole_returnsAdminRole() {
        AuthService service = new AuthService(authProperties("root:" + PASSWORD_HASH + ":ADMIN"), encoder(), jwtService);

        AuthService.LoginResult result = service.login("root", RAW_PASSWORD);

        assertThat(result.roles()).containsExactly("ADMIN");
        assertThat(jwtService.parse(result.token()).get("roles", List.class)).containsExactly("ADMIN");
    }

    @Test
    @DisplayName("省略角色时默认降级为 USER")
    void login_withoutRole_defaultsToUser() {
        AuthService service = new AuthService(authProperties("plain:" + PASSWORD_HASH), encoder(), jwtService);

        AuthService.LoginResult result = service.login("plain", RAW_PASSWORD);

        assertThat(result.roles()).containsExactly("USER");
        assertThat(jwtService.parse(result.token()).get("roles", List.class)).containsExactly("USER");
    }

    @Test
    @DisplayName("未知角色一律降级为 USER（防止配置写错导致越权）")
    void login_unknownRole_downgradesToUser() {
        AuthService service = new AuthService(authProperties("weird:" + PASSWORD_HASH + ":SUPER_ADMIN"), encoder(),
                jwtService);

        AuthService.LoginResult result = service.login("weird", RAW_PASSWORD);

        assertThat(result.roles()).containsExactly("USER");
    }

    @Test
    @DisplayName("多个账号按各自配置映射角色")
    void login_multipleAccounts_mapRolesIndividually() {
        AuthService service = new AuthService(
                authProperties("root:" + PASSWORD_HASH + ":ADMIN,plain:" + PASSWORD_HASH), encoder(), jwtService);

        assertThat(service.login("root", RAW_PASSWORD).roles()).containsExactly("ADMIN");
        assertThat(service.login("plain", RAW_PASSWORD).roles()).containsExactly("USER");
    }
}
