package com.xiangmeng.locationsystem.common.util;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/**
 * {@link GeoUtils} 单元测试。
 *
 * @author A2 Backend
 */
class GeoUtilsTest {

    @Test
    @DisplayName("经度保留 6 位小数")
    void normalizeLongitude_keepsSixDecimals() {
        assertThat(GeoUtils.normalizeLongitude(121.4737123456)).isEqualTo(121.473712D);
    }

    @Test
    @DisplayName("纬度保留 6 位小数")
    void normalizeLatitude_keepsSixDecimals() {
        assertThat(GeoUtils.normalizeLatitude(31.2304123456)).isEqualTo(31.230412D);
    }

    @Test
    @DisplayName("经纬度合法区间校验")
    void validatesCoordinateRanges() {
        assertThat(GeoUtils.isValidLongitude(121.4737D)).isTrue();
        assertThat(GeoUtils.isValidLongitude(-180.0D)).isTrue();
        assertThat(GeoUtils.isValidLongitude(180.1D)).isFalse();
        assertThat(GeoUtils.isValidLongitude(null)).isFalse();
        assertThat(GeoUtils.isValidLatitude(31.2304D)).isTrue();
        assertThat(GeoUtils.isValidLatitude(-90.1D)).isFalse();
        assertThat(GeoUtils.isValidLatitude(null)).isFalse();
    }

    @Test
    @DisplayName("球面距离计算：同一坐标为 0，1 度纬度约 111 公里")
    void haversineMeters_computesGreatCircleDistance() {
        assertThat(GeoUtils.haversineMeters(121.4737D, 31.2304D, 121.4737D, 31.2304D))
                .isCloseTo(0.0D, org.assertj.core.data.Offset.offset(0.001D));
        assertThat(GeoUtils.haversineMeters(121.0D, 31.0D, 121.0D, 32.0D))
                .isCloseTo(111195.0D, org.assertj.core.data.Offset.offset(500.0D));
    }
}
