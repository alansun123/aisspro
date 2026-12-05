package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.stereotype.Component;

/**
 * 越权访问时的统一响应（错误码 3002）。
 *
 * @author A2 Backend
 */
@Component
public class RestAccessDeniedHandler implements AccessDeniedHandler {

    /** 错误输出器。 */
    private final SecurityErrorResponder errorResponder;

    /**
     * 构造拒绝处理器。
     *
     * @param errorResponder 错误输出器
     */
    public RestAccessDeniedHandler(SecurityErrorResponder errorResponder) {
        this.errorResponder = errorResponder;
    }

    @Override
    public void handle(HttpServletRequest request, HttpServletResponse response,
                       AccessDeniedException accessDeniedException) throws IOException {
        errorResponder.write(response, ErrorCode.FORBIDDEN, "当前账号无权访问该资源");
    }
}
