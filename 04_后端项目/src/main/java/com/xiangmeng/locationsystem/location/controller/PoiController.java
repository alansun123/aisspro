package com.xiangmeng.locationsystem.location.controller;

import com.xiangmeng.locationsystem.audit.Audited;
import com.xiangmeng.locationsystem.common.api.ApiResponse;
import com.xiangmeng.locationsystem.location.dto.PoiQueryRequest;
import com.xiangmeng.locationsystem.location.dto.PoiQueryResult;
import com.xiangmeng.locationsystem.location.dto.PoiView;
import com.xiangmeng.locationsystem.location.service.PoiService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;
import java.util.List;
import java.util.Set;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 数据查询接口（协同看板「接口 3」）。
 *
 * <p>查询参数按冻结契约使用 snake_case（{@code radius_m}），
 * 因此这里显式声明 {@link RequestParam} 名称，而不是依赖 Java 属性名的自动绑定
 * （Spring 的查询串绑定使用 JavaBean 属性名，与契约字段名不一致）。
 * 参数校验复用 {@link PoiQueryRequest} 上的 Bean Validation 约束。
 *
 * @author A2 Backend
 */
@RestController
@RequestMapping("/api/v1/data")
@Tag(name = "数据查询", description = "POI 半径查询等数据层封装")
public class PoiController {

    /** POI 服务。 */
    private final PoiService poiService;

    /** 参数校验器。 */
    private final Validator validator;

    /**
     * 构造 POI 控制器。
     *
     * @param poiService POI 服务
     * @param validator  参数校验器
     */
    public PoiController(PoiService poiService, Validator validator) {
        this.poiService = poiService;
        this.validator = validator;
    }

    /**
     * POI 半径查询。
     *
     * @param longitude 中心点经度
     * @param latitude  中心点纬度
     * @param radiusM   查询半径（米）
     * @param category  业态过滤，可为空
     * @param page      页码，从 1 开始
     * @param size      每页条数
     * @return 统一响应体（含分页信息）
     */
    @Operation(summary = "POI 半径查询", description = "按中心点与半径查询周边 POI，地址已脱敏")
    @GetMapping("/poi")
    @Audited("POI_QUERY")
    public ApiResponse<List<PoiView>> queryPoi(
            @RequestParam(name = "longitude", required = false) Double longitude,
            @RequestParam(name = "latitude", required = false) Double latitude,
            @RequestParam(name = "radius_m", required = false) Integer radiusM,
            @RequestParam(name = "category", required = false) String category,
            @RequestParam(name = "page", required = false) Integer page,
            @RequestParam(name = "size", required = false) Integer size) {

        PoiQueryRequest request = new PoiQueryRequest();
        request.setLongitude(longitude);
        request.setLatitude(latitude);
        request.setRadiusM(radiusM);
        request.setCategory(category);
        request.setPage(page);
        request.setSize(size);

        Set<ConstraintViolation<PoiQueryRequest>> violations = validator.validate(request);
        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        PoiQueryResult result = poiService.queryPoi(request);
        return ApiResponse.ok(result.records(), result.pagination());
    }
}
