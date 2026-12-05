package com.xiangmeng.locationsystem.location.dto;

import com.xiangmeng.locationsystem.common.api.PageResult;
import java.util.List;

/**
 * POI 查询结果（记录 + 分页信息）。
 *
 * @param records    当前页记录
 * @param pagination 分页信息
 * @author A2 Backend
 */
public record PoiQueryResult(List<PoiView> records, PageResult pagination) {
}
