package com.xiangmeng.locationsystem.common.exception;

import com.xiangmeng.locationsystem.common.api.ApiResponse;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

/**
 * 全局异常处理器。
 *
 * <p>把所有异常统一转换为冻结契约的响应体
 * {@code {code,message,data,pagination,timestamp,details}}，并按错误码分段绑定 HTTP 状态码。
 *
 * @author A2 Backend
 */
@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    /**
     * 业务异常。
     *
     * @param ex 业务异常
     * @return 统一响应体
     */
    @ExceptionHandler(BusinessException.class)
    public ResponseEntity<ApiResponse<Void>> handleBusinessException(BusinessException ex) {
        ErrorCode errorCode = ex.getErrorCode();
        if (errorCode.getHttpStatus().is5xxServerError()) {
            log.error("业务异常 code={} message={} details={}", errorCode.getCode(), ex.getMessage(), ex.getDetails());
        } else {
            log.warn("业务异常 code={} message={} details={}", errorCode.getCode(), ex.getMessage(), ex.getDetails());
        }
        return ResponseEntity.status(errorCode.getHttpStatus())
                .body(ApiResponse.error(errorCode.getCode(), ex.getMessage(), ex.getDetails()));
    }

    /**
     * 请求体参数校验失败（@Valid）。
     *
     * @param ex 校验异常
     * @return 统一响应体（4001）
     */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiResponse<Void>> handleMethodArgumentNotValid(MethodArgumentNotValidException ex) {
        String details = ex.getBindingResult().getFieldErrors().stream()
                .map(this::describeFieldError)
                .collect(Collectors.joining("; "));
        if (details.isEmpty()) {
            details = ex.getMessage();
        }
        log.warn("参数校验失败: {}", details);
        return ResponseEntity.status(ErrorCode.INVALID_PARAMETER.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.INVALID_PARAMETER.getCode(),
                        ErrorCode.INVALID_PARAMETER.getMessage(), details));
    }

    /**
     * 方法级参数校验失败（@Validated + @Constraint）。
     *
     * @param ex 校验异常
     * @return 统一响应体（4001）
     */
    @ExceptionHandler(ConstraintViolationException.class)
    public ResponseEntity<ApiResponse<Void>> handleConstraintViolation(ConstraintViolationException ex) {
        String details = ex.getConstraintViolations().stream()
                .map(violation -> describeConstraint(violation))
                .collect(Collectors.joining("; "));
        log.warn("参数校验失败: {}", details);
        return ResponseEntity.status(ErrorCode.INVALID_PARAMETER.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.INVALID_PARAMETER.getCode(),
                        ErrorCode.INVALID_PARAMETER.getMessage(), details));
    }

    /**
     * 请求体无法解析（JSON 格式错误、类型不匹配）。
     *
     * @param ex 解析异常
     * @return 统一响应体（4001）
     */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiResponse<Void>> handleNotReadable(HttpMessageNotReadableException ex) {
        log.warn("请求体解析失败: {}", ex.getMessage());
        return ResponseEntity.status(ErrorCode.INVALID_PARAMETER.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.INVALID_PARAMETER.getCode(),
                        ErrorCode.INVALID_PARAMETER.getMessage(), "请求体格式错误或字段类型不匹配"));
    }

    /**
     * 缺少必填请求参数。
     *
     * @param ex 缺参异常
     * @return 统一响应体（4001）
     */
    @ExceptionHandler(MissingServletRequestParameterException.class)
    public ResponseEntity<ApiResponse<Void>> handleMissingParam(MissingServletRequestParameterException ex) {
        String details = "缺少必填参数: " + ex.getParameterName();
        log.warn(details);
        return ResponseEntity.status(ErrorCode.INVALID_PARAMETER.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.INVALID_PARAMETER.getCode(),
                        ErrorCode.INVALID_PARAMETER.getMessage(), details));
    }

    /**
     * 请求参数类型不匹配。
     *
     * @param ex 类型异常
     * @return 统一响应体（4001）
     */
    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiResponse<Void>> handleTypeMismatch(MethodArgumentTypeMismatchException ex) {
        String details = "参数 " + ex.getName() + " 类型不正确";
        log.warn(details);
        return ResponseEntity.status(ErrorCode.INVALID_PARAMETER.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.INVALID_PARAMETER.getCode(),
                        ErrorCode.INVALID_PARAMETER.getMessage(), details));
    }

    /**
     * 认证失败。
     *
     * @param ex 认证异常
     * @return 统一响应体（3001）
     */
    @ExceptionHandler(AuthenticationException.class)
    public ResponseEntity<ApiResponse<Void>> handleAuthentication(AuthenticationException ex) {
        log.warn("认证失败: {}", ex.getMessage());
        return ResponseEntity.status(ErrorCode.UNAUTHORIZED.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.UNAUTHORIZED.getCode(),
                        ErrorCode.UNAUTHORIZED.getMessage(), null));
    }

    /**
     * 缺少认证凭据（方法级鉴权在无认证上下文时抛出）。
     *
     * @param ex 凭据缺失异常
     * @return 统一响应体（3001）
     */
    @ExceptionHandler(AuthenticationCredentialsNotFoundException.class)
    public ResponseEntity<ApiResponse<Void>> handleCredentialsNotFound(
            AuthenticationCredentialsNotFoundException ex) {
        log.warn("缺少认证凭据: {}", ex.getMessage());
        return ResponseEntity.status(ErrorCode.UNAUTHORIZED.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.UNAUTHORIZED.getCode(),
                        ErrorCode.UNAUTHORIZED.getMessage(), null));
    }

    /**
     * 越权访问。
     *
     * @param ex 拒绝访问异常
     * @return 统一响应体（3002）
     */
    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<ApiResponse<Void>> handleAccessDenied(AccessDeniedException ex) {
        log.warn("越权访问: {}", ex.getMessage());
        return ResponseEntity.status(ErrorCode.FORBIDDEN.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.FORBIDDEN.getCode(),
                        ErrorCode.FORBIDDEN.getMessage(), null));
    }

    /**
     * 数据层访问异常。
     *
     * @param ex 数据访问异常
     * @return 统一响应体（5003）
     */
    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ApiResponse<Void>> handleDataAccess(DataAccessException ex) {
        log.error("数据层访问失败", ex);
        return ResponseEntity.status(ErrorCode.DATA_ACCESS_ERROR.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.DATA_ACCESS_ERROR.getCode(),
                        ErrorCode.DATA_ACCESS_ERROR.getMessage(), ex.getMostSpecificCause().getMessage()));
    }

    /**
     * 兜底异常。
     *
     * @param ex 未分类异常
     * @return 统一响应体（1000）
     */
    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiResponse<Void>> handleUnexpected(Exception ex) {
        log.error("未处理异常", ex);
        return ResponseEntity.status(ErrorCode.INTERNAL_ERROR.getHttpStatus())
                .body(ApiResponse.error(ErrorCode.INTERNAL_ERROR.getCode(),
                        ErrorCode.INTERNAL_ERROR.getMessage(), null));
    }

    /**
     * 把字段级校验错误格式化为可读文本。
     *
     * @param fieldError 字段错误
     * @return 形如 {@code name: 不能为空} 的文本
     */
    private String describeFieldError(FieldError fieldError) {
        return fieldError.getField() + ": " + fieldError.getDefaultMessage();
    }

    /**
     * 把约束违规格式化为可读文本。
     *
     * @param violation 约束违规
     * @return 形如 {@code evaluate.radiusM: 必须大于等于 100} 的文本
     */
    private String describeConstraint(ConstraintViolation<?> violation) {
        String path = violation.getPropertyPath() == null ? "" : violation.getPropertyPath().toString();
        int dot = path.lastIndexOf('.');
        if (dot >= 0 && dot < path.length() - 1) {
            path = path.substring(dot + 1);
        }
        return path + ": " + violation.getMessage();
    }
}
