package com.xiangmeng.locationsystem.common.exception;

/**
 * 业务异常。
 *
 * <p>携带错误码与可选明细，由 {@link GlobalExceptionHandler} 统一转换为统一响应体。
 *
 * @author A2 Backend
 */
public class BusinessException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    /** 错误码枚举。 */
    private final ErrorCode errorCode;

    /** 错误明细，可为空。 */
    private final String details;

    /**
     * 使用错误码默认提示构造异常。
     *
     * @param errorCode 错误码
     */
    public BusinessException(ErrorCode errorCode) {
        super(errorCode.getMessage());
        this.errorCode = errorCode;
        this.details = null;
    }

    /**
     * 使用错误码与自定义提示构造异常。
     *
     * @param errorCode 错误码
     * @param message   自定义提示
     */
    public BusinessException(ErrorCode errorCode, String message) {
        super(message);
        this.errorCode = errorCode;
        this.details = null;
    }

    /**
     * 使用错误码、自定义提示与明细构造异常。
     *
     * @param errorCode 错误码
     * @param message   自定义提示
     * @param details   错误明细
     */
    public BusinessException(ErrorCode errorCode, String message, String details) {
        super(message);
        this.errorCode = errorCode;
        this.details = details;
    }

    public ErrorCode getErrorCode() {
        return errorCode;
    }

    public String getDetails() {
        return details;
    }
}
