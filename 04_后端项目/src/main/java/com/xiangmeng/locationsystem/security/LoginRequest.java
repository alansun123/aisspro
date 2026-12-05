package com.xiangmeng.locationsystem.security;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/**
 * 登录请求体。
 *
 * @param username 用户名
 * @param password 明文口令（传输层须为 TLS，服务端仅以 BCrypt 哈希比对）
 * @author A2 Backend
 */
public record LoginRequest(
        @NotBlank(message = "username 不能为空")
        @Size(max = 64, message = "username 长度不能超过 64")
        String username,

        @NotBlank(message = "password 不能为空")
        @Size(max = 128, message = "password 长度不能超过 128")
        String password) {
}
