package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.stereotype.Component;

/**
 * 未认证访问时的统一响应（错误码 3001）。
 *
 * @author A2 Backend
 */
@Component
public class RestAuthenticationEntryPoint implements AuthenticationEntryPoint {

    /** 错误输出器。 */
    private final SecurityErrorResponder errorResponder;

    /**
     * 构造入口点。
     *
     * @param errorResponder 错误输出器
     */
    public RestAuthenticationEntryPoint(SecurityErrorResponder errorResponder) {
        this.errorResponder = errorResponder;
    }

    @Override
    public void commence(HttpServletRequest request, HttpServletResponse response,
                         AuthenticationException authException) throws IOException {
        errorResponder.write(response, ErrorCode.UNAUTHORIZED, "请先登录并携带 Bearer 令牌");
    }
}
