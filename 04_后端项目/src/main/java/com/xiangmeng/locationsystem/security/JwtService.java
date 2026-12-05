package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.config.JwtProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Collection;
import java.util.Date;
import java.util.List;
import javax.crypto.SecretKey;
import org.springframework.stereotype.Service;

/**
 * JWT 签发与校验服务。
 *
 * <p>使用 HS256 对称签名，密钥必须由环境变量注入且不少于 32 字节；
 * 密钥缺失或过短时应用启动即失败，避免以弱密钥上线。
 *
 * @author A2 Backend
 */
@Service
public class JwtService {

    /** 令牌中承载角色的 claim 名。 */
    public static final String CLAIM_ROLES = "roles";

    /** JWT 配置。 */
    private final JwtProperties properties;

    /** 签名密钥。 */
    private final SecretKey signingKey;

    /**
     * 构造 JWT 服务并校验密钥强度。
     *
     * @param properties JWT 配置
     */
    public JwtService(JwtProperties properties) {
        this.properties = properties;
        String secret = properties.getSecret();
        if (secret == null || secret.isBlank()) {
            throw new IllegalStateException("JWT 密钥未配置：请设置环境变量 JWT_SECRET");
        }
        byte[] keyBytes = secret.getBytes(StandardCharsets.UTF_8);
        if (keyBytes.length < 32) {
            throw new IllegalStateException("JWT 密钥长度不足 32 字节（当前 " + keyBytes.length + " 字节）");
        }
        this.signingKey = Keys.hmacShaKeyFor(keyBytes);
    }

    /**
     * 签发访问令牌。
     *
     * @param username 用户名
     * @param roles    角色集合
     * @return 紧凑格式的 JWT
     */
    public String generateToken(String username, Collection<String> roles) {
        Instant issuedAt = Instant.now();
        Instant expiresAt = issuedAt.plusSeconds(getExpireSeconds());
        return Jwts.builder()
                .subject(username)
                .issuer(properties.getIssuer())
                .claim(CLAIM_ROLES, List.copyOf(roles))
                .issuedAt(Date.from(issuedAt))
                .expiration(Date.from(expiresAt))
                .signWith(signingKey, Jwts.SIG.HS256)
                .compact();
    }

    /**
     * 校验并解析令牌。
     *
     * @param token JWT 字符串
     * @return 令牌载荷
     * @throws JwtException 令牌非法、签名不匹配或已过期
     */
    public Claims parse(String token) throws JwtException {
        return Jwts.parser()
                .verifyWith(signingKey)
                .requireIssuer(properties.getIssuer())
                .build()
                .parseSignedClaims(token)
                .getPayload();
    }

    /**
     * 令牌有效期（秒）。
     *
     * @return 有效期秒数
     */
    public long getExpireSeconds() {
        return properties.getExpireMinutes() * 60L;
    }
}
