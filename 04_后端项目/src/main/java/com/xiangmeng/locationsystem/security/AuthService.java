package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.common.util.MaskingUtils;
import com.xiangmeng.locationsystem.config.AuthProperties;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

/**
 * 登录服务。
 *
 * <p>口令以 BCrypt 哈希比对（开发规范 7.3）；账号不存在与口令错误返回**同一**提示，
 * 避免账号枚举。登录成功后按账号配置映射角色并签发 HS256 JWT，
 * 角色随登录响应下发（可追溯到登录凭据）。
 *
 * @author A2 Backend
 */
@Service
public class AuthService {

    private static final Logger log = LoggerFactory.getLogger(AuthService.class);

    /** 授予登录用户的默认角色。 */
    public static final String DEFAULT_ROLE = AuthProperties.ROLE_USER;

    /** 账号配置。 */
    private final AuthProperties authProperties;

    /** 口令编码器（BCrypt）。 */
    private final PasswordEncoder passwordEncoder;

    /** JWT 服务。 */
    private final JwtService jwtService;

    /**
     * 构造登录服务。
     *
     * @param authProperties  账号配置
     * @param passwordEncoder 口令编码器
     * @param jwtService      JWT 服务
     */
    public AuthService(AuthProperties authProperties, PasswordEncoder passwordEncoder, JwtService jwtService) {
        this.authProperties = authProperties;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
    }

    /**
     * 校验账号口令并签发带角色的令牌。
     *
     * @param username    用户名
     * @param rawPassword 明文口令
     * @return 登录结果（含角色）
     */
    public LoginResult login(String username, String rawPassword) {
        Map<String, AuthProperties.AuthUser> users = authProperties.parsedUsers();
        AuthProperties.AuthUser user = username == null ? null : users.get(username);
        if (user == null || rawPassword == null || rawPassword.isEmpty()
                || !passwordEncoder.matches(rawPassword, user.passwordHash())) {
            log.warn("登录失败: username={}", MaskingUtils.maskAccount(username));
            throw new BusinessException(ErrorCode.UNAUTHORIZED, "用户名或密码错误");
        }
        List<String> roles = List.of(user.role());
        String token = jwtService.generateToken(user.username(), roles);
        log.info("登录成功: username={} roles={}", MaskingUtils.maskAccount(user.username()), roles);
        return new LoginResult(token, "Bearer", jwtService.getExpireSeconds(), user.username(), roles);
    }

    /**
     * 登录结果。
     *
     * @param token      访问令牌
     * @param tokenType  令牌类型
     * @param expiresIn  有效期（秒）
     * @param username   用户名
     * @param roles      角色（ADMIN / USER），与 JWT 中的 roles 声明一致
     */
    public record LoginResult(String token, String tokenType, long expiresIn, String username, List<String> roles) {
    }
}
