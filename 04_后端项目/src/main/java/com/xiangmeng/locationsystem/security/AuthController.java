package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.common.api.ApiResponse;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.security.SecurityRequirements;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 登录接口。
 *
 * <p>账号口令通过环境变量 {@code AUTH_USERS} 注入（只存 BCrypt 哈希），
 * 登录成功返回 HS256 JWT，后续接口以 {@code Authorization: Bearer <token>} 携带。
 *
 * @author A2 Backend
 */
@RestController
@RequestMapping("/api/v1/auth")
@Tag(name = "鉴权", description = "登录与令牌签发")
public class AuthController {

    /** 登录服务。 */
    private final AuthService authService;

    /**
     * 构造登录控制器。
     *
     * @param authService 登录服务
     */
    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    /**
     * 账号登录并签发 JWT。
     *
     * @param request 登录请求
     * @return 统一响应体，data 含 token / token_type / expires_in / username
     */
    @Operation(summary = "账号登录", description = "校验账号口令（BCrypt）并签发 HS256 JWT")
    @SecurityRequirements
    @PostMapping("/login")
    public ApiResponse<AuthService.LoginResult> login(@Valid @RequestBody LoginRequest request) {
        return ApiResponse.ok(authService.login(request.username(), request.password()));
    }
}
