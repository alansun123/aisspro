package com.xiangmeng.locationsystem.common.exception;

import org.springframework.http.HttpStatus;

/**
 * 错误码枚举。
 *
 * <p>分段约定见开发规范 4.3 节、协同看板「契约冻结」章节：
 * <ul>
 *   <li>1xxx 系统错误</li>
 *   <li>2xxx 业务错误</li>
 *   <li>3xxx 权限错误</li>
 *   <li>4xxx 参数错误</li>
 *   <li>5xxx API 错误</li>
 * </ul>
 *
 * <p>每个错误码同时绑定 HTTP 状态码，便于全局异常处理器统一输出。
 *
 * @author A2 Backend
 */
public enum ErrorCode {

    /** 系统内部错误（兜底）。 */
    INTERNAL_ERROR(1000, "系统内部错误", HttpStatus.INTERNAL_SERVER_ERROR),

    /** 选址方案不存在。 */
    LOCATION_NOT_FOUND(2001, "选址方案不存在", HttpStatus.NOT_FOUND),

    /** 指定半径内未找到候选点位。 */
    NO_CANDIDATE_FOUND(2002, "指定半径内未找到候选点位", HttpStatus.UNPROCESSABLE_ENTITY),

    /** 业务操作不被允许。 */
    INVALID_OPERATION(2003, "当前业务状态不允许该操作", HttpStatus.BAD_REQUEST),

    /** 未认证或凭证已失效。 */
    UNAUTHORIZED(3001, "未认证或凭证已失效", HttpStatus.UNAUTHORIZED),

    /** 已认证但无权访问该资源。 */
    FORBIDDEN(3002, "无权访问该资源", HttpStatus.FORBIDDEN),

    /** 触发接口限流（防刷）。 */
    RATE_LIMIT_EXCEEDED(3003, "请求过于频繁，请稍后重试", HttpStatus.TOO_MANY_REQUESTS),

    /** 请求参数校验失败。 */
    INVALID_PARAMETER(4001, "请求参数校验失败", HttpStatus.BAD_REQUEST),

    /** AI 评分服务返回异常（4xx/5xx 或响应体无法解析）。 */
    AI_SERVICE_ERROR(5001, "AI 评分服务返回异常", HttpStatus.BAD_GATEWAY),

    /** AI 评分服务不可用（连接失败、超时、未就绪）。 */
    AI_SERVICE_UNAVAILABLE(5002, "AI 评分服务暂不可用", HttpStatus.SERVICE_UNAVAILABLE),

    /** 数据层访问失败。 */
    DATA_ACCESS_ERROR(5003, "数据层访问失败", HttpStatus.INTERNAL_SERVER_ERROR);

    /** 业务错误码。 */
    private final int code;

    /** 默认提示信息。 */
    private final String message;

    /** 绑定的 HTTP 状态码。 */
    private final HttpStatus httpStatus;

    ErrorCode(int code, String message, HttpStatus httpStatus) {
        this.code = code;
        this.message = message;
        this.httpStatus = httpStatus;
    }

    public int getCode() {
        return code;
    }

    public String getMessage() {
        return message;
    }

    public HttpStatus getHttpStatus() {
        return httpStatus;
    }
}
