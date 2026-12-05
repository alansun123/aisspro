package com.xiangmeng.locationsystem.location.service;

import com.xiangmeng.locationsystem.common.api.PageResult;
import com.xiangmeng.locationsystem.common.util.GeoUtils;
import com.xiangmeng.locationsystem.common.util.MaskingUtils;
import com.xiangmeng.locationsystem.config.DataProperties;
import com.xiangmeng.locationsystem.location.dto.PoiQueryRequest;
import com.xiangmeng.locationsystem.location.dto.PoiQueryResult;
import com.xiangmeng.locationsystem.location.dto.PoiView;
import com.xiangmeng.locationsystem.location.mapper.CandidateQueryMapper;
import com.xiangmeng.locationsystem.location.mapper.PoiCandidateRow;
import java.util.ArrayList;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

/**
 * POI 半径查询服务（协同看板「接口 3」）。
 *
 * <p>半径查询复用 A4 的 {@code pois_within_radius(...)} 函数；返回结果中的地址做脱敏处理
 * （评审问题 13）。分页在内存中完成，单次最多拉取 {@code aisspro.data.poi-max-fetch} 条。
 *
 * @author A2 Backend
 */
@Service
public class PoiService {

    private static final Logger log = LoggerFactory.getLogger(PoiService.class);

    /** 候选点位查询 Mapper。 */
    private final CandidateQueryMapper candidateQueryMapper;

    /** 数据查询配置。 */
    private final DataProperties dataProperties;

    /**
     * 构造 POI 服务。
     *
     * @param candidateQueryMapper 候选点位查询 Mapper
     * @param dataProperties       数据查询配置
     */
    public PoiService(CandidateQueryMapper candidateQueryMapper, DataProperties dataProperties) {
        this.candidateQueryMapper = candidateQueryMapper;
        this.dataProperties = dataProperties;
    }

    /**
     * 按中心点与半径查询 POI。
     *
     * @param request 查询请求
     * @return 分页结果
     */
    @PreAuthorize("hasAnyRole('ADMIN', 'USER')")
    public PoiQueryResult queryPoi(PoiQueryRequest request) {
        int size = request.getSize() == null ? dataProperties.getDefaultPageSize() : request.getSize();
        size = Math.max(1, Math.min(size, dataProperties.getMaxPageSize()));
        int page = request.getPage() == null ? 1 : Math.max(1, request.getPage());

        double longitude = GeoUtils.normalizeLongitude(request.getLongitude());
        double latitude = GeoUtils.normalizeLatitude(request.getLatitude());

        List<PoiCandidateRow> rows = candidateQueryMapper.selectPoiCandidates(
                longitude, latitude, request.getRadiusM(), request.getCategory(),
                Math.max(1, dataProperties.getPoiMaxFetch()));
        if (rows == null) {
            rows = List.of();
        }

        int from = (page - 1) * size;
        int to = Math.min(from + size, rows.size());
        List<PoiView> records = new ArrayList<>();
        if (from < rows.size()) {
            for (PoiCandidateRow row : rows.subList(from, to)) {
                records.add(toView(row));
            }
        }

        PageResult pagination = new PageResult(page, size, rows.size());
        log.debug("POI 查询: lon={} lat={} radius={}m category={} total={}",
                longitude, latitude, request.getRadiusM(), request.getCategory(), rows.size());
        return new PoiQueryResult(records, pagination);
    }

    /**
     * 把 POI 行转换为视图（地址脱敏）。
     *
     * @param row POI 行
     * @return POI 视图
     */
    private PoiView toView(PoiCandidateRow row) {
        PoiView view = new PoiView();
        view.setId(row.getId());
        view.setName(row.getName());
        view.setCategory(row.getCategory());
        view.setLongitude(row.getLongitude());
        view.setLatitude(row.getLatitude());
        view.setAddress(MaskingUtils.maskAddress(row.getAddress()));
        view.setSource(row.getSource());
        view.setDataSource(row.getDataSource());
        view.setDistanceM(row.getDistanceM());
        return view;
    }
}
