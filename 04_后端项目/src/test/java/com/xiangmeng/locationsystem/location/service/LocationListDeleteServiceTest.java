package com.xiangmeng.locationsystem.location.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.dto.LocationQueryResult;
import com.xiangmeng.locationsystem.location.entity.Location;
import com.xiangmeng.locationsystem.location.entity.LocationScore;
import com.xiangmeng.locationsystem.location.mapper.LocationMapper;
import com.xiangmeng.locationsystem.location.mapper.LocationScoreMapper;
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

/**
 * {@link LocationService} 的**方案列表与软删除**单元测试。
 *
 * <p>覆盖切片末环「保存方案 → 方案对比」（US-025 / US-024）所依赖的两个后端能力：
 * 分页列表（元素内嵌最近一次评分）与逻辑删除。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class LocationListDeleteServiceTest {

    @Mock
    private LocationMapper locationMapper;

    @Mock
    private LocationScoreMapper locationScoreMapper;

    /** 被测服务。 */
    private LocationService service;

    @BeforeEach
    void setUp() {
        service = new LocationService(locationMapper, locationScoreMapper);
    }

    @Test
    @DisplayName("列表：返回分页信息，元素内嵌最近一次评分")
    void listLocations_returnsRecordsWithLatestScoreAndPagination() {
        when(locationMapper.countActive("")).thenReturn(2L);
        when(locationMapper.selectActivePage("", 20, 0))
                .thenReturn(List.of(location(11L, "候选点位A"), location(12L, "候选点位B")));
        when(locationScoreMapper.selectLatestByLocationIds(List.of(11L, 12L)))
                .thenReturn(List.of(score(3L, 11L)));

        LocationQueryResult result = service.listLocations(null, null, null);

        assertThat(result.pagination().getPage()).isEqualTo(1);
        assertThat(result.pagination().getSize()).isEqualTo(20);
        assertThat(result.pagination().getTotal()).isEqualTo(2L);
        assertThat(result.records()).hasSize(2);
        assertThat(result.records().get(0).getLatestScore()).isNotNull();
        assertThat(result.records().get(0).getLatestScore().getTotalScore()).isEqualByComparingTo("82.50");
        assertThat(result.records().get(0).getLatestScore().getRiskLevel()).isEqualTo("LOW");
        assertThat(result.records().get(1).getLatestScore()).isNull();
    }

    @Test
    @DisplayName("列表：名称关键字过滤透传到 Mapper（去空格）")
    void listLocations_withKeyword_passesKeywordToMapper() {
        when(locationMapper.countActive("人民广场")).thenReturn(1L);
        when(locationMapper.selectActivePage("人民广场", 10, 10))
                .thenReturn(List.of(location(21L, "人民广场店")));

        LocationQueryResult result = service.listLocations(2, 10, "  人民广场  ");

        verify(locationMapper).countActive("人民广场");
        verify(locationMapper).selectActivePage("人民广场", 10, 10);
        assertThat(result.records()).hasSize(1);
        assertThat(result.pagination().getPage()).isEqualTo(2);
    }

    @Test
    @DisplayName("列表：每页条数超过上限时按 100 截断")
    void listLocations_oversizeSize_capsAt100() {
        when(locationMapper.countActive("")).thenReturn(0L);
        when(locationMapper.selectActivePage("", 100, 0)).thenReturn(List.of());

        LocationQueryResult result = service.listLocations(1, 5000, null);

        assertThat(result.pagination().getSize()).isEqualTo(100);
        verify(locationMapper).selectActivePage("", 100, 0);
    }

    @Test
    @DisplayName("删除：逻辑删除并返回删除前的方案快照")
    void delete_existingPlan_softDeletesAndReturnsSnapshot() {
        when(locationMapper.selectById(11L)).thenReturn(location(11L, "候选点位A"));
        when(locationScoreMapper.selectLatestByLocationId(11L)).thenReturn(score(3L, 11L));

        LocationDetailResponse snapshot = service.delete(11L);

        verify(locationMapper).deleteById(11L);
        assertThat(snapshot.getId()).isEqualTo(11L);
        assertThat(snapshot.getName()).isEqualTo("候选点位A");
        assertThat(snapshot.getLatestScore()).isNotNull();
    }

    @Test
    @DisplayName("删除：方案不存在返回 2001 业务错误且不执行删除")
    void delete_missingPlan_throwsBusinessException() {
        when(locationMapper.selectById(404L)).thenReturn(null);

        assertThatThrownBy(() -> service.delete(404L))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.LOCATION_NOT_FOUND));
        verify(locationMapper, never()).deleteById(anyLong());
    }

    /**
     * 构造方案实体。
     *
     * @param id   主键
     * @param name 名称
     * @return 方案实体
     */
    private Location location(Long id, String name) {
        Location location = new Location();
        location.setId(id);
        location.setName(name);
        location.setLongitude(121.4737D);
        location.setLatitude(31.2304D);
        location.setBrandType("餐饮");
        location.setBudgetPerSqm(800);
        location.setIsDeleted(Boolean.FALSE);
        location.setCreatedAt(OffsetDateTime.parse("2026-12-05T10:00:00Z"));
        location.setUpdatedAt(OffsetDateTime.parse("2026-12-05T11:00:00Z"));
        return location;
    }

    /**
     * 构造评分记录。
     *
     * @param id         评分主键
     * @param locationId 关联点位
     * @return 评分记录
     */
    private LocationScore score(Long id, Long locationId) {
        LocationScore score = new LocationScore();
        score.setId(id);
        score.setLocationId(locationId);
        score.setTotalScore(new BigDecimal("82.50"));
        score.setModelVersion("xgb-loc-v1");
        score.setRiskLevel("LOW");
        score.setEvaluatedAt(OffsetDateTime.parse("2026-12-05T10:30:00Z"));
        score.setDimensions(List.of(new DimensionScore("traffic", "人流量", 88.0D, 0.3D, 26.4D)));
        return score;
    }
}
