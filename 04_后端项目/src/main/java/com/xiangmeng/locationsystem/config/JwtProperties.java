package com.xiangmeng.locationsystem.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * JWT 相关配置。
 *
 * <p>{@code secret} 必须由环境变量注入且长度不少于 32 字节（HS256 要求），
 * 生产环境禁止使用默认值。
 *
 * @author A2 Backend
 */
@ConfigurationProperties(prefix = "aisspro.jwt")
public class JwtProperties {

    /** 签名密钥；为空时应用启动失败。 */
    private String secret = "";

    /** Token 有效期（分钟）。 */
    private int expireMinutes = 120;

    /** 签发者标识。 */
    private String issuer = "aisspro-backend";

    public String getSecret() {
        return secret;
    }

    public void setSecret(String secret) {
        this.secret = secret;
    }

    public int getExpireMinutes() {
        return expireMinutes;
    }

    public void setExpireMinutes(int expireMinutes) {
        this.expireMinutes = expireMinutes;
    }

    public String getIssuer() {
        return issuer;
    }

    public void setIssuer(String issuer) {
        this.issuer = issuer;
    }
}
