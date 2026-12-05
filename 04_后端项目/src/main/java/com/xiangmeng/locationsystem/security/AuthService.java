package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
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
 * 避免账号枚举。登录成功后签发 HS256 JWT。
 *
 * @author A2 Backend
 */
@Service
public class AuthService {

    private static final Logger log = LoggerFactory.getLogger(AuthService.class);

    /** 授予登录用户的默认角色。 */
    public static final String DEFAULT_ROLE = "USER";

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
     * 校验账号口令并签发令牌。
     *
     * @param username    用户名
     * @param rawPassword 明文口令
     * @return 登录结果
     */
    public LoginResult login(String username, String rawPassword) {
        Map<String, String> users = authProperties.parsedUsers();
        String hash = username == null ? null : users.get(username);
        if (hash == null || rawPassword == null || rawPassword.isEmpty()
                || !passwordEncoder.matches(rawPassword, hash)) {
            log.warn("登录失败: username={}", username);
            throw new BusinessException(ErrorCode.UNAUTHORIZED, "用户名或密码错误");
        }
        String token = jwtService.generateToken(username, List.of(DEFAULT_ROLE));
        log.info("登录成功: username={}", username);
        return new LoginResult(token, "Bearer", jwtService.getExpireSeconds(), username);
    }

    /**
     * 登录结果。
     *
     * @param token      访问令牌
     * @param tokenType  令牌类型
     * @param expiresIn  有效期（秒）
     * @param username   用户名
     */
    public record LoginResult(String token, String tokenType, long expiresIn, String username) {
    }
}
