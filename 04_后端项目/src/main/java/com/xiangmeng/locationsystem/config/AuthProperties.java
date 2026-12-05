package com.xiangmeng.locationsystem.config;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 登录账号与角色配置。
 *
 * <p>账号表通过环境变量 {@code AUTH_USERS} 注入，格式：
 * <pre>
 * username:bcryptHash[:ROLE]
 * </pre>
 * 多个账号以逗号分隔；{@code ROLE} 可省略，省略时默认为 {@code USER}。
 *
 * <p><b>角色取值</b>：{@code ADMIN} / {@code USER}（D-003 裁决：JWT 角色声明 + @PreAuthorize，
 * 不新增角色表、不改冻结表结构）。演示环境的角色来源为登录凭据映射：
 * 演示管理员账号 → {@code ADMIN}，普通账号 → {@code USER}；
 * 角色随登录响应一并下发，便于演示说明与追溯。
 *
 * <p>密码只允许以 **BCrypt 哈希** 形式出现，明文口令不得写入配置或仓库。
 *
 * @author A2 Backend
 */
@ConfigurationProperties(prefix = "aisspro.auth")
public class AuthProperties {

    /** 角色：管理员。 */
    public static final String ROLE_ADMIN = "ADMIN";

    /** 角色：普通用户。 */
    public static final String ROLE_USER = "USER";

    /** 原始账号配置串。 */
    private String users = "";

    /**
     * 解析后的账号表：用户名 → 账号信息。
     *
     * @return 账号表；未配置时为空 Map
     */
    public Map<String, AuthUser> parsedUsers() {
        Map<String, AuthUser> parsed = new LinkedHashMap<>();
        if (users == null || users.isBlank()) {
            return parsed;
        }
        for (String entry : users.split(",")) {
            String trimmed = entry.trim();
            if (trimmed.isEmpty()) {
                continue;
            }
            String[] parts = trimmed.split(":");
            if (parts.length < 2 || parts[0].isBlank() || parts[1].isBlank()) {
                continue;
            }
            String role = parts.length >= 3 && !parts[2].isBlank() ? parts[2].trim().toUpperCase() : ROLE_USER;
            if (!ROLE_ADMIN.equals(role) && !ROLE_USER.equals(role)) {
                // 未知角色一律降级为普通用户，避免越权
                role = ROLE_USER;
            }
            parsed.put(parts[0].trim(), new AuthUser(parts[0].trim(), parts[1].trim(), role));
        }
        return parsed;
    }

    /**
     * 账号信息。
     *
     * @param username     用户名
     * @param passwordHash BCrypt 口令哈希
     * @param role         角色（ADMIN / USER）
     */
    public record AuthUser(String username, String passwordHash, String role) {
    }

    /**
     * 列出全部账号（供审计与文档核对）。
     *
     * @return 账号列表
     */
    public List<AuthUser> userList() {
        return new ArrayList<>(parsedUsers().values());
    }

    public String getUsers() {
        return users;
    }

    public void setUsers(String users) {
        this.users = users;
    }
}
