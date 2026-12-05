package com.xiangmeng.locationsystem.common.api;

import com.fasterxml.jackson.annotation.JsonInclude;

/**
 * 统一响应体。
 *
 * <p>结构与开发规范 4.2 节、协同看板「契约冻结」章节一致：
 * <pre>{@code
 * {"code":200,"message":"操作成功","data":{...},"pagination":{...},"timestamp":"2026-12-05T10:00:00Z"}
 * }</pre>
 *
 * <p>{@code code} 取值遵循分段约定：1xxx 系统 / 2xxx 业务 / 3xxx 权限 / 4xxx 参数 / 5xxx API。
 *
 * @param <T> 业务数据类型
 * @author A2 Backend
 */
@JsonInclude(JsonInclude.Include.ALWAYS)
public class ApiResponse<T> {

    /** 业务状态码；成功固定为 200。 */
    private int code;

    /** 提示信息；成功为「操作成功」。 */
    private String message;

    /** 业务数据；失败时为 null。 */
    private T data;

    /** 分页信息；非分页接口为 null。 */
    private PageResult pagination;

    /** 错误明细；成功时为 null。 */
    private String details;

    /** 服务端时间戳（ISO8601，UTC）。 */
    private String timestamp;

    public ApiResponse() {
        this.timestamp = java.time.Instant.now().toString();
    }

    public ApiResponse(int code, String message, T data, PageResult pagination, String details) {
        this.code = code;
        this.message = message;
        this.data = data;
        this.pagination = pagination;
        this.details = details;
        this.timestamp = java.time.Instant.now().toString();
    }

    /**
     * 构造成功响应（无分页）。
     *
     * @param data 业务数据
     * @param <T>  业务数据类型
     * @return 成功响应
     */
    public static <T> ApiResponse<T> ok(T data) {
        return new ApiResponse<>(200, "操作成功", data, null, null);
    }

    /**
     * 构造成功响应（带分页）。
     *
     * @param data       业务数据
     * @param pagination 分页信息
     * @param <T>        业务数据类型
     * @return 成功响应
     */
    public static <T> ApiResponse<T> ok(T data, PageResult pagination) {
        return new ApiResponse<>(200, "操作成功", data, pagination, null);
    }

    /**
     * 构造失败响应。
     *
     * @param code    错误码
     * @param message 错误描述
     * @param details 错误明细，可为 null
     * @param <T>     业务数据类型
     * @return 失败响应
     */
    public static <T> ApiResponse<T> error(int code, String message, String details) {
        return new ApiResponse<>(code, message, null, null, details);
    }

    public int getCode() {
        return code;
    }

    public void setCode(int code) {
        this.code = code;
    }

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }

    public PageResult getPagination() {
        return pagination;
    }

    public void setPagination(PageResult pagination) {
        this.pagination = pagination;
    }

    public String getDetails() {
        return details;
    }

    public void setDetails(String details) {
        this.details = details;
    }

    public String getTimestamp() {
        return timestamp;
    }

    public void setTimestamp(String timestamp) {
        this.timestamp = timestamp;
    }
}
