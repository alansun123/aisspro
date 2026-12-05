package com.xiangmeng.locationsystem.location.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.xiangmeng.locationsystem.location.dto.LocationQueryResult;
import com.xiangmeng.locationsystem.location.entity.Location;
import com.xiangmeng.locationsystem.location.mapper.LocationMapper;
import com.xiangmeng.locationsystem.location.mapper.LocationScoreMapper;
import java.time.OffsetDateTime;
import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

/**
 * {@link LocationService} 的**方法级角色鉴权**测试（D-003）。
 *
 * <p>用最小 Spring 上下文（{@code @EnableMethodSecurity} + Mockito Mapper）验证
 * {@code @PreAuthorize} 真的生效：
 * <ul>
 *   <li>USER 调删除 → 放行（本期不交付资源级归属，删除与列表同属方案管理视图）；</li>
 *   <li>无角色声明的令牌 → 抛 {@link AccessDeniedException}
 *       （由已测的全局异常处理器转成错误码 3002 / HTTP 403）；</li>
 *   <li>ADMIN 调删除 → 放行并执行逻辑删除；</li>
 *   <li>USER 调列表 / 详情 → 放行（本期不交付资源级归属，列表为全量视图）；</li>
 *   <li>无认证上下文 → 抛 {@link AuthenticationCredentialsNotFoundException}（转 3001）。</li>
 * </ul>
 *
 * @author A2 Backend
 */
@SpringJUnitConfig(LocationAuthorizationTest.TestConfig.class)
class LocationAuthorizationTest {

    @Autowired
    private LocationService locationService;

    @Autowired
    private LocationMapper locationMapper;

    @Autowired
    private LocationScoreMapper locationScoreMapper;

    @BeforeEach
    void resetMockInvocations() {
        // Mapper 桩是测试上下文中的单例 bean，调用记录会跨用例累计，用例前必须清空
        clearInvocations(locationMapper, locationScoreMapper);
    }

    @AfterEach
    void tearDown() {
        SecurityContextHolder.clearContext();
    }

    @Test
    @DisplayName("越权：USER 调用 ADMIN-only 的删除被拒（AccessDenied → 3002）")
    void delete_asUser_isDenied() {
        authenticate("viewer", "USER");

        assertThatThrownBy(() -> locationService.delete(11L))
                .isInstanceOf(AccessDeniedException.class);
        verify(locationMapper, never()).deleteById(anyLong());
    }

    @Test
    @DisplayName("越权：无角色声明的令牌调用受保护方法被拒（按越权处理，不放行）")
    void delete_withoutRoleClaim_isDenied() {
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken("legacy", null, List.of()));

        assertThatThrownBy(() -> locationService.delete(11L))
                .isInstanceOf(AccessDeniedException.class);
        verify(locationMapper, never()).deleteById(anyLong());
    }

    @Test
    @DisplayName("越权：未认证时抛出凭据缺失异常（转 3001）")
    void delete_withoutAuthentication_throwsCredentialsNotFound() {
        assertThatThrownBy(() -> locationService.delete(11L))
                .isInstanceOf(AuthenticationCredentialsNotFoundException.class);
    }

    @Test
    @DisplayName("ADMIN 调用删除放行，并执行逻辑删除")
    void delete_asAdmin_isAllowed() {
        authenticate("root", "ADMIN");
        when(locationMapper.selectById(11L)).thenReturn(location(11L, "候选点位A"));

        locationService.delete(11L);

        verify(locationMapper).deleteById(11L);
    }

    @Test
    @DisplayName("USER 调用列表放行（列表为全量视图，本期不交付资源级归属）")
    void list_asUser_isAllowed() {
        authenticate("viewer", "USER");
        when(locationMapper.countActive("")).thenReturn(1L);
        when(locationMapper.selectActivePage("", 20, 0)).thenReturn(List.of(location(11L, "候选点位A")));

        LocationQueryResult result = locationService.listLocations(null, null, null);

        assertThat(result.records()).hasSize(1);
        assertThat(result.records().get(0).getName()).isEqualTo("候选点位A");
    }

    @Test
    @DisplayName("USER 调用详情放行")
    void getById_asUser_isAllowed() {
        authenticate("viewer", "USER");
        when(locationMapper.selectById(11L)).thenReturn(location(11L, "候选点位A"));

        assertThat(locationService.getById(11L).getName()).isEqualTo("候选点位A");
    }

    /**
     * 写入认证上下文。
     *
     * @param username 用户名
     * @param role     角色（ADMIN / USER）
     */
    private void authenticate(String username, String role) {
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(username, null,
                        List.of(new SimpleGrantedAuthority("ROLE_" + role))));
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
     * 最小化测试上下文：只装配方法级鉴权与被测服务，数据层用 Mockito。
     */
    @Configuration
    @EnableMethodSecurity
    static class TestConfig {

        /**
         * 方案 Mapper 桩。
         *
         * @return 方案 Mapper 桩
         */
        @Bean
        LocationMapper locationMapper() {
            return mock(LocationMapper.class);
        }

        /**
         * 评分结果 Mapper 桩。
         *
         * @return 评分结果 Mapper 桩
         */
        @Bean
        LocationScoreMapper locationScoreMapper() {
            return mock(LocationScoreMapper.class);
        }

        /**
         * 被测服务。
         *
         * @param locationMapper      方案 Mapper
         * @param locationScoreMapper 评分结果 Mapper
         * @return 方案服务
         */
        @Bean
        LocationService locationService(LocationMapper locationMapper, LocationScoreMapper locationScoreMapper) {
            return new LocationService(locationMapper, locationScoreMapper);
        }
    }
}
