package com.xiangmeng.locationsystem.config;

import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 登录账号配置。
 *
 * <p>账号表通过环境变量 {@code AUTH_USERS} 注入，格式：
 * {@code username:bcryptHash,username2:bcryptHash}。
 *
 * <p>密码只允许以 **BCrypt 哈希** 形式出现，明文口令不得写入配置或仓库。
 * 该设计使本切片在不新增用户表（不扩张冻结的三表契约）的前提下满足
 * 开发规范 7.3「用户密码 BCrypt 加密」的要求。
 *
 * @author A2 Backend
 */
@ConfigurationProperties(prefix = "aisspro.auth")
public class AuthProperties {

    /** 原始账号配置串。 */
    private String users = "";

    /**
     * 解析后的账号表：用户名 → BCrypt 哈希。
     *
     * @return 账号表；未配置时为空 Map
     */
    public Map<String, String> parsedUsers() {
        Map<String, String> parsed = new LinkedHashMap<>();
        if (users == null || users.isBlank()) {
            return parsed;
        }
        for (String entry : users.split(",")) {
            String trimmed = entry.trim();
            if (trimmed.isEmpty()) {
                continue;
            }
            int separator = trimmed.indexOf(':');
            if (separator <= 0 || separator == trimmed.length() - 1) {
                continue;
            }
            parsed.put(trimmed.substring(0, separator).trim(), trimmed.substring(separator + 1).trim());
        }
        return parsed;
    }

    public String getUsers() {
        return users;
    }

    public void setUsers(String users) {
        this.users = users;
    }
}
