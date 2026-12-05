package com.xiangmeng.locationsystem.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.xiangmeng.locationsystem.common.api.ApiResponse;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;

/**
 * 安全模块的统一错误输出器。
 *
 * <p>过滤器与异常处理器统一输出冻结契约的响应体结构，避免出现「Spring 默认错误页」。
 *
 * @author A2 Backend
 */
@Component
public class SecurityErrorResponder {

    /** JSON 序列化器。 */
    private final ObjectMapper objectMapper;

    /**
     * 构造错误输出器。
     *
     * @param objectMapper JSON 序列化器
     */
    public SecurityErrorResponder(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    /**
     * 写出错误响应。
     *
     * @param response  HTTP 响应
     * @param errorCode 错误码
     * @param details   错误明细，可为 null
     * @throws IOException 写出失败
     */
    public void write(HttpServletResponse response, ErrorCode errorCode, String details) throws IOException {
        response.setStatus(errorCode.getHttpStatus().value());
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        objectMapper.writeValue(response.getWriter(),
                ApiResponse.error(errorCode.getCode(), errorCode.getMessage(), details));
    }
}
