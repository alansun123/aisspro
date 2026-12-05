package com.xiangmeng.locationsystem.location.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyDouble;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.xiangmeng.locationsystem.config.DataProperties;
import com.xiangmeng.locationsystem.location.dto.PoiQueryRequest;
import com.xiangmeng.locationsystem.location.dto.PoiQueryResult;
import com.xiangmeng.locationsystem.location.mapper.CandidateQueryMapper;
import com.xiangmeng.locationsystem.location.mapper.PoiCandidateRow;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

/**
 * {@link PoiService} 单元测试（协同看板「接口 3」+ 数据脱敏）。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class PoiServiceTest {

    @Mock
    private CandidateQueryMapper candidateQueryMapper;

    /** 被测服务。 */
    private PoiService service;

    @BeforeEach
    void setUp() {
        DataProperties dataProperties = new DataProperties();
        dataProperties.setPoiMaxFetch(2000);
        dataProperties.setDefaultPageSize(20);
        dataProperties.setMaxPageSize(100);
        service = new PoiService(candidateQueryMapper, dataProperties);
    }

    @Test
    @DisplayName("查询 POI：返回记录与分页信息，地址被脱敏")
    void queryPoi_returnsRecordsAndPagination() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "星巴克"), poiRow(2L, "肯德基")));

        PoiQueryResult result = service.queryPoi(request(1, 20));

        assertThat(result.records()).hasSize(2);
        assertThat(result.pagination().getTotal()).isEqualTo(2);
        assertThat(result.pagination().getTotalPages()).isEqualTo(1);
        assertThat(result.records().get(0).getAddress()).doesNotContain("13812345678");
        assertThat(result.records().get(0).getDataSource()).isEqualTo("FIXTURE");
        assertThat(result.records().get(0).getDistanceM()).isEqualTo(88.5D);
    }

    @Test
    @DisplayName("分页：按页码与每页条数切片")
    void queryPoi_paginatesResults() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "A"), poiRow(2L, "B"), poiRow(3L, "C")));

        PoiQueryResult result = service.queryPoi(request(2, 2));

        assertThat(result.records()).hasSize(1);
        assertThat(result.records().get(0).getName()).isEqualTo("C");
        assertThat(result.pagination().getPage()).isEqualTo(2);
        assertThat(result.pagination().getSize()).isEqualTo(2);
        assertThat(result.pagination().getTotal()).isEqualTo(3);
    }

    @Test
    @DisplayName("页码超出范围：返回空记录，不抛异常")
    void queryPoi_pageOutOfRange_returnsEmptyRecords() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "A")));

        PoiQueryResult result = service.queryPoi(request(9, 20));

        assertThat(result.records()).isEmpty();
        assertThat(result.pagination().getTotal()).isEqualTo(1);
    }

    @Test
    @DisplayName("无数据：返回空记录")
    void queryPoi_noRows_returnsEmptyRecords() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(null);

        PoiQueryResult result = service.queryPoi(request(1, 20));

        assertThat(result.records()).isEmpty();
        assertThat(result.pagination().getTotal()).isZero();
    }

    @Test
    @DisplayName("业态过滤条件透传给数据层")
    void queryPoi_passesCategoryFilter() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), eq("餐饮"), anyInt()))
                .thenReturn(List.of(poiRow(1L, "A")));

        PoiQueryRequest request = request(1, 20);
        request.setCategory("餐饮");

        PoiQueryResult result = service.queryPoi(request);

        assertThat(result.records()).hasSize(1);
        verify(candidateQueryMapper).selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), eq("餐饮"), anyInt());
    }

    @Test
    @DisplayName("每页条数超过上限时被收敛")
    void queryPoi_oversizedPageSize_isClamped() {
        when(candidateQueryMapper.selectPoiCandidates(anyDouble(), anyDouble(), anyInt(), any(), anyInt()))
                .thenReturn(List.of(poiRow(1L, "A")));

        PoiQueryResult result = service.queryPoi(request(1, 5000));

        assertThat(result.pagination().getSize()).isEqualTo(100);
    }

    /**
     * 构造查询请求。
     *
     * @param page 页码
     * @param size 每页条数
     * @return 查询请求
     */
    private PoiQueryRequest request(int page, int size) {
        PoiQueryRequest request = new PoiQueryRequest();
        request.setLongitude(121.4737D);
        request.setLatitude(31.2304D);
        request.setRadiusM(500);
        request.setPage(page);
        request.setSize(size);
        return request;
    }

    /**
     * 构造 POI 行。
     *
     * @param id   主键
     * @param name 名称
     * @return POI 行
     */
    private PoiCandidateRow poiRow(Long id, String name) {
        PoiCandidateRow row = new PoiCandidateRow();
        row.setId(id);
        row.setName(name);
        row.setCategory("餐饮");
        row.setLongitude(121.4737D);
        row.setLatitude(31.2304D);
        row.setAddress("上海市浦东新区世纪大道 13812345678 号");
        row.setSource("FIXTURE");
        row.setDataSource("FIXTURE");
        row.setDistanceM(88.5D);
        return row;
    }
}
