package com.xiangmeng.locationsystem.location.controller;

import com.xiangmeng.locationsystem.audit.Audited;
import com.xiangmeng.locationsystem.common.api.ApiResponse;
import com.xiangmeng.locationsystem.location.dto.EvaluateLocationRequest;
import com.xiangmeng.locationsystem.location.dto.EvaluationResponse;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.dto.SaveLocationRequest;
import com.xiangmeng.locationsystem.location.service.LocationEvaluationService;
import com.xiangmeng.locationsystem.location.service.LocationService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 选址接口。
 *
 * @author A2 Backend
 */
@RestController
@RequestMapping("/api/v1/locations")
@Tag(name = "选址", description = "选址评估、方案保存与查询")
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
}
