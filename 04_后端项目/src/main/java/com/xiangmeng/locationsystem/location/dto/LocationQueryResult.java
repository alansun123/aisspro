package com.xiangmeng.locationsystem.location.dto;

import com.xiangmeng.locationsystem.common.api.PageResult;
import java.util.List;

/**
 * 选址方案分页查询结果（记录 + 分页信息）。
 *
 * @param records    当前页方案（元素结构与 {@code GET /api/v1/locations/{id}} 一致）
 * @param pagination 分页信息
 * @author A2 Backend
 */
public record LocationQueryResult(List<LocationDetailResponse> records, PageResult pagination) {
}
