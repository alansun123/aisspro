package com.xiangmeng.locationsystem.location.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.common.exception.ErrorCode;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import com.xiangmeng.locationsystem.location.dto.LocationDetailResponse;
import com.xiangmeng.locationsystem.location.dto.LocationQueryResult;
import com.xiangmeng.locationsystem.location.dto.SaveLocationRequest;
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
import org.springframework.dao.DuplicateKeyException;

/**
 * {@link LocationService} 单元测试：保存、详情、分页列表与软删除。
 *
 * @author A2 Backend
 */
@ExtendWith(MockitoExtension.class)
class LocationServiceTest {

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
    @DisplayName("保存新方案：插入记录并返回详情（含数据库生成的时间戳）")
    void save_newPlan_insertsAndReturnsDetail() {
        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(null);
        doAnswer(invocation -> {
            Location location = invocation.getArgument(0);
            location.setId(21L);
            return 1;
        }).when(locationMapper).insert(any(Location.class));
        when(locationMapper.selectById(21L)).thenReturn(persistedLocation(21L));

        LocationDetailResponse detail = service.save(request());

        verify(locationMapper).insert(any(Location.class));
        assertThat(detail.getId()).isEqualTo(21L);
        assertThat(detail.getName()).isEqualTo("候选点位A");
        assertThat(detail.getBrandType()).isEqualTo("餐饮");
        assertThat(detail.getBudgetPerSqm()).isEqualTo(800);
        assertThat(detail.getLongitude()).isEqualTo(121.4737D);
        assertThat(detail.getLatitude()).isEqualTo(31.2304D);
        assertThat(detail.getLatestScore()).isNull();
        assertThat(detail.getCreatedAt()).isNotNull();
        assertThat(detail.getUpdatedAt()).isNotNull();
    }

    @Test
    @DisplayName("保存同名同坐标方案：幂等更新，不重复插入")
    void save_existingPlan_updatesInsteadOfInserting() {
        Location existing = new Location();
        existing.setId(5L);
        existing.setName("候选点位A");
        existing.setLongitude(121.4737D);
        existing.setLatitude(31.2304D);
        existing.setBrandType("餐饮");
        existing.setBudgetPerSqm(500);

        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString())).thenReturn(existing);

        LocationDetailResponse detail = service.save(request());

        verify(locationMapper, never()).insert(any(Location.class));
        verify(locationMapper).updateById(existing);
        assertThat(detail.getId()).isEqualTo(5L);
        assertThat(detail.getBudgetPerSqm()).isEqualTo(800);
    }

    @Test
    @DisplayName("并发写入同一自然键：捕获唯一键冲突后回查既有记录")
    void save_concurrentInsert_throwsDuplicateKey_reusesExistingPlan() {
        Location concurrent = new Location();
        concurrent.setId(33L);
        concurrent.setName("候选点位A");
        concurrent.setBrandType("餐饮");
        concurrent.setBudgetPerSqm(800);

        when(locationMapper.selectByNaturalKey(anyString(), any(), any(), anyString()))
                .thenReturn(null, concurrent);
        doAnswer(invocation -> {
            throw new DuplicateKeyException("uk_locations_natural violation");
        }).when(locationMapper).insert(any(Location.class));

        LocationDetailResponse detail = service.save(request());

        assertThat(detail.getId()).isEqualTo(33L);
        verify(locationMapper).insert(any(Location.class));
    }

    @Test
    @DisplayName("查询方案详情：返回方案与最近一次评分")
    void getById_existingPlan_returnsDetailWithLatestScore() {
        when(locationMapper.selectById(9L)).thenReturn(persistedLocation(9L));
        when(locationScoreMapper.selectLatestByLocationId(9L)).thenReturn(score(9L));

        LocationDetailResponse detail = service.getById(9L);

        assertThat(detail.getId()).isEqualTo(9L);
        assertThat(detail.getLatestScore()).isNotNull();
        assertThat(detail.getLatestScore().getTotalScore()).isEqualByComparingTo("82.50");
        assertThat(detail.getLatestScore().getRiskLevel()).isEqualTo("LOW");
        assertThat(detail.getLatestScore().getModelVersion()).isEqualTo("xgb-loc-v1");
        assertThat(detail.getLatestScore().getDimensions()).hasSize(1);
    }

    @Test
    @DisplayName("方案不存在：返回 2001 业务错误")
    void getById_missingPlan_throwsBusinessException() {
        when(locationMapper.selectById(404L)).thenReturn(null);

        assertThatThrownBy(() -> service.getById(404L))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.LOCATION_NOT_FOUND));
    }

    @Test
    @DisplayName("分页列表：返回方案、内嵌最近评分与分页信息")
    void listLocations_returnsRecordsWithLatestScore() {
        when(locationMapper.countActive("")).thenReturn(2L);
        when(locationMapper.selectActivePage(eq(""), anyInt(), anyInt()))
                .thenReturn(List.of(persistedLocation(1L), persistedLocation(2L)));
        when(locationScoreMapper.selectLatestByLocationIds(anyList()))
                .thenReturn(List.of(score(1L)));

        LocationQueryResult result = service.listLocations(1, 20, null);

        assertThat(result.records()).hasSize(2);
        assertThat(result.pagination().getTotal()).isEqualTo(2);
        assertThat(result.pagination().getPage()).isEqualTo(1);
        assertThat(result.records().get(0).getLatestScore()).isNotNull();
        assertThat(result.records().get(1).getLatestScore()).isNull();
        verify(locationMapper).selectActivePage("", 20, 0);
    }

    @Test
    @DisplayName("分页列表：页码与每页条数越界时归一化")
    void listLocations_clampsPaginationParameters() {
        when(locationMapper.countActive("")).thenReturn(0L);
        when(locationMapper.selectActivePage(eq(""), anyInt(), anyInt())).thenReturn(List.of());

        LocationQueryResult result = service.listLocations(0, 5000, null);

        assertThat(result.pagination().getPage()).isEqualTo(1);
        assertThat(result.pagination().getSize()).isEqualTo(100);
        assertThat(result.records()).isEmpty();
    }

    @Test
    @DisplayName("删除方案：逻辑删除并返回删除前快照")
    void delete_existingPlan_softDeletesAndReturnsSnapshot() {
        when(locationMapper.selectById(9L)).thenReturn(persistedLocation(9L));
        when(locationScoreMapper.selectLatestByLocationId(9L)).thenReturn(score(9L));

        LocationDetailResponse snapshot = service.delete(9L);

        verify(locationMapper).deleteById(9L);
        assertThat(snapshot.getId()).isEqualTo(9L);
        assertThat(snapshot.getLatestScore()).isNotNull();
    }

    @Test
    @DisplayName("删除不存在的方案：返回 2001 业务错误")
    void delete_missingPlan_throwsBusinessException() {
        when(locationMapper.selectById(404L)).thenReturn(null);

        assertThatThrownBy(() -> service.delete(404L))
                .isInstanceOf(BusinessException.class)
                .satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
                        .isEqualTo(ErrorCode.LOCATION_NOT_FOUND));
    }

    /**
     * 构造已持久化的方案。
     *
     * @param id 主键
     * @return 方案实体
     */
    private Location persistedLocation(Long id) {
        Location location = new Location();
        location.setId(id);
        location.setName("候选点位A");
        location.setLongitude(121.4737D);
        location.setLatitude(31.2304D);
        location.setBrandType("餐饮");
        location.setBudgetPerSqm(800);
        location.setCreatedAt(OffsetDateTime.parse("2026-12-05T10:00:00Z"));
        location.setUpdatedAt(OffsetDateTime.parse("2026-12-05T10:00:00Z"));
        return location;
    }

    /**
     * 构造评分记录。
     *
     * @param locationId 候选点位主键
     * @return 评分实体
     */
    private LocationScore score(Long locationId) {
        LocationScore score = new LocationScore();
        score.setId(3L);
        score.setLocationId(locationId);
        score.setTotalScore(new BigDecimal("82.50"));
        score.setModelVersion("xgb-loc-v1");
        score.setRiskLevel("LOW");
        score.setEvaluatedAt(OffsetDateTime.parse("2026-12-05T10:30:00Z"));
        score.setDimensions(List.of(new DimensionScore("traffic", "人流量", 88.0D, 0.3D, 26.4D)));
        return score;
    }

    /**
     * 构造保存请求。
     *
     * @return 保存请求
     */
    private SaveLocationRequest request() {
        SaveLocationRequest request = new SaveLocationRequest();
        request.setName("候选点位A");
        request.setLongitude(121.4737D);
        request.setLatitude(31.2304D);
        request.setBrandType("餐饮");
        request.setBudgetPerSqm(800);
        return request;
    }
}
