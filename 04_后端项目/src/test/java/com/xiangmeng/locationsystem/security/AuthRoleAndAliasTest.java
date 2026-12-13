package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.xiangmeng.locationsystem.common.exception.GlobalExceptionHandler;
import com.xiangmeng.locationsystem.config.AuthProperties;
import com.xiangmeng.locationsystem.config.JwtProperties;
import io.jsonwebtoken.Claims;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

/**
 * 角色模型（D-003）与登录字段别名（D-004）单元测试。
 *
 * <ul>
 *   <li>D-003：JWT 增加 {@code roles} 声明（ADMIN / USER），角色来源为登录凭据映射，
 *       并随登录响应下发，便于追溯；</li>
 *   <li>D-004：{@code username} 为登录字段的唯一规范名，兼容接受 {@code email} 别名。</li>
 * </ul>
 *
 * @author A2 Backend
 */
class AuthRoleAndAliasTest {

    /** 固定测试口令（**测试专用常量，非任何演示账号口令**，仅用于本单元测试）。 */
    private static final String RAW_PASSWORD = "TestOnly-Pwd-2026!";

    /** 固定测试口令的 BCrypt 哈希（运行时生成，保证与 {@link #RAW_PASSWORD} 始终一致）。 */
    private static final String PASSWORD_HASH = new BCryptPasswordEncoder().encode(RAW_PASSWORD);

    /** JWT 服务。 */
    private JwtService jwtService;

    @BeforeEach
    void setUp() {
        JwtProperties jwtProperties = new JwtProperties();
        jwtProperties.setSecret("unit-test-only-jwt-secret-key-0123456789-abcdef");
        jwtProperties.setExpireMinutes(60);
        jwtService = new JwtService(jwtProperties);
    }

    @Test
    @DisplayName("D-003：账号标注 ADMIN：登录角色为 ADMIN 且写入 JWT roles 声明")
    void login_adminAccount_returnsAdminRoleInToken() {
        AuthService service = serviceWith("admin:" + PASSWORD_HASH + ":ADMIN");

        AuthService.LoginResult result = service.login("admin", RAW_PASSWORD);

        assertThat(result.roles()).containsExactly("ADMIN");
        Claims claims = jwtService.parse(result.token());
        assertThat(claims.get(JwtService.CLAIM_ROLES, List.class)).containsExactly("ADMIN");
    }

    @Test
    @DisplayName("D-003：账号未标注角色时默认为 USER")
    void login_accountWithoutRole_defaultsToUser() {
        AuthService service = serviceWith("viewer:" + PASSWORD_HASH);

        AuthService.LoginResult result = service.login("viewer", RAW_PASSWORD);

        assertThat(result.roles()).containsExactly("USER");
    }

    @Test
    @DisplayName("D-003：未知角色降级为 USER，避免越权")
    void login_unknownRole_downgradesToUser() {
        AuthService service = serviceWith("x:" + PASSWORD_HASH + ":SUPERUSER");

        AuthService.LoginResult result = service.login("x", RAW_PASSWORD);

        assertThat(result.roles()).containsExactly("USER");
    }

    @Test
    @DisplayName("D-003：登录响应携带用户名与角色，角色来源可追溯到登录凭据")
    void loginResult_exposesUsernameAndRoles() {
        AuthService service = serviceWith("admin:" + PASSWORD_HASH + ":ADMIN");

        AuthService.LoginResult result = service.login("admin", RAW_PASSWORD);

        assertThat(result.username()).isEqualTo("admin");
        assertThat(result.tokenType()).isEqualTo("Bearer");
        assertThat(result.roles()).containsExactly("ADMIN");
    }

    @Test
    @DisplayName("D-004：email 作为 username 别名可正常登录")
    void login_emailAlias_isAccepted() throws Exception {
        MockMvc mockMvc = mockMvc(serviceWith("admin:" + PASSWORD_HASH + ":ADMIN"));

        mockMvc.perform(post("/api/v1/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"admin\",\"password\":\"" + RAW_PASSWORD + "\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data.token").isNotEmpty())
                .andExpect(jsonPath("$.data.roles[0]").value("ADMIN"));
    }

    @Test
    @DisplayName("D-004：username 与 email 同时出现时以 username 为准")
    void login_usernameTakesPrecedenceOverEmailAlias() throws Exception {
        MockMvc mockMvc = mockMvc(serviceWith("admin:" + PASSWORD_HASH + ":ADMIN"));

        mockMvc.perform(post("/api/v1/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"admin\",\"email\":\"other@example.com\","
                                + "\"password\":\"" + RAW_PASSWORD + "\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.username").value("admin"));
    }

    /**
     * 构造登录服务。
     *
     * @param users 账号配置串
     * @return 登录服务
     */
    private AuthService serviceWith(String users) {
        AuthProperties authProperties = new AuthProperties();
        authProperties.setUsers(users);
        return new AuthService(authProperties, new BCryptPasswordEncoder(), jwtService);
    }

    /**
     * 构造登录控制器的 MockMvc。
     *
     * @param service 登录服务
     * @return MockMvc
     */
    private MockMvc mockMvc(AuthService service) {
        return MockMvcBuilders.standaloneSetup(new AuthController(service))
                .setControllerAdvice(new GlobalExceptionHandler())
                .build();
    }
}
