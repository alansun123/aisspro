package com.xiangmeng.locationsystem.location.controller;

import com.xiangmeng.locationsystem.audit.Audited;
import com.xiangmeng.locationsystem.common.api.ApiResponse;
import com.xiangmeng.locationsystem.location.dto.EvaluateLocationRequest;
import com.xiangmeng.locationsystem.location.dto.EvaluationResponse;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.dto.LocationQueryResult;
import com.xiangmeng.locationsystem.location.dto.SaveLocationRequest;
import com.xiangmeng.locationsystem.location.service.LocationEvaluationService;
import com.xiangmeng.locationsystem.location.service.LocationService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 选址接口。
 *
 * <p><b>角色鉴权</b>（D-003 裁决）：鉴权在 Service 层用 {@code @PreAuthorize} 表达，
 * 越权统一由全局异常处理器转成错误码 3002。
 * <ul>
 *   <li>{@code POST /evaluate}、{@code POST /locations}、{@code GET /locations}、
 *       {@code GET /locations/{id}}：ADMIN 与 USER 均可；</li>
 *   <li>{@code DELETE /locations/{id}}：<b>仅 ADMIN</b>；USER 调用返回 403 / 3002
 *       （本期不交付资源级归属，破坏性删除收敛到管理员）。</li>
 * </ul>
 *
 * @author A2 Backend
 */
@RestController
@RequestMapping("/api/v1/locations")
@Tag(name = "选址", description = "选址评估、方案保存、列表与删除")
public class LocationController {

    /** 评估编排服务。 */
    private final LocationEvaluationService evaluationService;

    /** 方案服务。 */
    private final LocationService locationService;

    /**
     * 构造选址控制器。
     *
     * @param evaluationService 评估编排服务
     * @param locationService   方案服务
     */
    public LocationController(LocationEvaluationService evaluationService, LocationService locationService) {
        this.evaluationService = evaluationService;
        this.locationService = locationService;
    }

    /**
     * 选址评估（协同看板「接口 1」）。
     *
     * <p>入参校验 → 半径查询候选点位与 POI → AI 评分 → 合并维度与权重 → 落库 → 返回 candidates。
     *
     * @param request 评估请求
     * @return 统一响应体
     */
    @Operation(summary = "选址评估", description = "返回候选点位、总分与五维分解")
    @PostMapping("/evaluate")
    @Audited("LOCATION_EVALUATE")
    public ApiResponse<EvaluationResponse> evaluate(@Valid @RequestBody EvaluateLocationRequest request) {
        return ApiResponse.ok(evaluationService.evaluate(request));
    }

    /**
     * 保存选址方案。
     *
     * <p>只接受冻结表 {@code locations} 9 字段中的用户可填属性；
     * 评估上下文（radius_m / weights / evaluation_id）不由此接口接收。
     *
     * @param request 保存请求
     * @return 统一响应体
     */
    @Operation(summary = "保存选址方案", description = "按「名称 + 坐标 + 业态」幂等 upsert")
    @PostMapping
    @Audited("LOCATION_SAVE")
    public ApiResponse<LocationDetailResponse> save(@Valid @RequestBody SaveLocationRequest request) {
        return ApiResponse.ok(locationService.save(request));
    }

    /**
     * 分页查询选址方案列表。
     *
     * <p>元素结构与 {@code GET /api/v1/locations/{id}} 一致，内嵌最近一次评分，
     * 供前端「保存方案 → 方案对比」（US-025/024）使用。
     *
     * <p>本期不交付资源级归属，列表为全量视图（ADMIN 与 USER 可见同一集合）。
     *
     * @param page    页码，从 1 开始
     * @param size    每页条数（上限 100）
     * @param keyword 方案名称模糊搜索关键字，可为空
     * @return 统一响应体（含分页信息）
     */
    @Operation(summary = "查询选址方案列表", description = "分页返回方案及其最近一次评分，元素结构与详情接口一致；ADMIN 与 USER 均可")
    @GetMapping
    @Audited("LOCATION_LIST")
    public ApiResponse<List<LocationDetailResponse>> list(
            @RequestParam(name = "page", required = false) Integer page,
            @RequestParam(name = "size", required = false) Integer size,
            @RequestParam(name = "keyword", required = false) String keyword) {
        int currentPage = page == null || page < 1 ? 1 : page;
        int pageSize = size == null || size < 1 ? 20 : Math.min(size, 100);
        LocationQueryResult result = locationService.listLocations(currentPage, pageSize, keyword);
        return ApiResponse.ok(result.records(), result.pagination());
    }

    /**
     * 查询选址方案详情。
     *
     * @param id 方案主键
     * @return 统一响应体
     */
    @Operation(summary = "查询选址方案详情", description = "返回方案及其最近一次评分")
    @GetMapping("/{id}")
    @Audited("LOCATION_QUERY")
    public ApiResponse<LocationDetailResponse> getById(@PathVariable("id") Long id) {
        return ApiResponse.ok(locationService.getById(id));
    }

    /**
     * 删除选址方案（**仅 ADMIN**）。
     *
     * <p>按 {@code is_deleted} 语义做逻辑删除，数据行保留用于审计；
     * 关联的评分记录不删除，作为评估历史留痕。USER 调用返回 403 / 3002。
     *
     * @param id 方案主键
     * @return 统一响应体（data 为删除前的方案快照）
     */
    @Operation(summary = "删除选址方案",
            description = "逻辑删除（is_deleted=true）；仅 ADMIN 可访问，USER 调用返回 403 / 3002")
    @DeleteMapping("/{id}")
    @Audited("LOCATION_DELETE")
    public ApiResponse<LocationDetailResponse> delete(@PathVariable("id") Long id) {
        return ApiResponse.ok(locationService.delete(id));
    }
}
