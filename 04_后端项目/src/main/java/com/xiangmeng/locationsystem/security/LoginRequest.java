package com.xiangmeng.locationsystem.security;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/**
 * 登录请求体。
 *
 * <p><b>字段名规范</b>（缺陷 D-004 裁决）：{@code username} 为唯一规范字段；
 * 兼容接受 {@code email} 作为**别名**（登录接口不在冻结契约内，别名不算契约漂移）。
 *
 * <p>别名解析规则（确定性，不依赖 JSON 字段出现顺序）：
 * <ul>
 *   <li>只传 {@code username} → 使用 {@code username}；</li>
 *   <li>只传 {@code email} → 使用 {@code email} 作为 {@code username}；</li>
 *   <li>两者同时出现 → <b>以 {@code username} 为准</b>，{@code email} 被忽略。</li>
 * </ul>
 *
 * @param username 用户名（唯一规范字段；为空时回落为 {@code email} 别名）
 * @param email    账号别名（兼容字段，可为空）
 * @param password 明文口令（传输层须为 TLS，服务端仅以 BCrypt 哈希比对）
 * @author A2 Backend
 */
public record LoginRequest(
        @NotBlank(message = "username 不能为空（兼容 email 别名）")
        @Size(max = 64, message = "username 长度不能超过 64")
        String username,

        @Size(max = 64, message = "email 长度不能超过 64")
        String email,

        @NotBlank(message = "password 不能为空")
        @Size(max = 128, message = "password 长度不能超过 128")
        String password) {

    /**
     * 规范构造器：{@code username} 为空时回落到 {@code email} 别名；
     * 两者同时出现时以 {@code username} 为准（{@code email} 忽略）。
     */
    public LoginRequest {
        if (username == null || username.isBlank()) {
            username = email;
        }
    }
}
