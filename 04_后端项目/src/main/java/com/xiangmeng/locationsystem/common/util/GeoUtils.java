package com.xiangmeng.locationsystem.common.util;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * 地理坐标工具。
 *
 * <p>全库坐标系统一 WGS84（与 A4 数据层一致）；坐标统一保留 6 位小数，
 * 保证「候选点位自然键」（名称 + 坐标 + 业态）的精确匹配。
 *
 * @author A2 Backend
 */
public final class GeoUtils {

    /** 坐标保留小数位。 */
    public static final int COORDINATE_SCALE = 6;

    /** 工具类禁止实例化。 */
    private GeoUtils() {
    }

    /**
     * 保留 6 位小数的经度。
     *
     * @param longitude 原始经度
     * @return 规整后的经度
     */
    public static double normalizeLongitude(double longitude) {
        return BigDecimal.valueOf(longitude)
                .setScale(COORDINATE_SCALE, RoundingMode.HALF_UP)
                .doubleValue();
    }

    /**
     * 保留 6 位小数的纬度。
     *
     * @param latitude 原始纬度
     * @return 规整后的纬度
     */
    public static double normalizeLatitude(double latitude) {
        return BigDecimal.valueOf(latitude)
                .setScale(COORDINATE_SCALE, RoundingMode.HALF_UP)
                .doubleValue();
    }

    /**
     * 经度是否在合法区间内。
     *
     * @param longitude 经度
     * @return 是否合法
     */
    public static boolean isValidLongitude(Double longitude) {
        return longitude != null && longitude >= -180.0D && longitude <= 180.0D;
    }

    /**
     * 纬度是否在合法区间内。
     *
     * @param latitude 纬度
     * @return 是否合法
     */
    public static boolean isValidLatitude(Double latitude) {
        return latitude != null && latitude >= -90.0D && latitude <= 90.0D;
    }

    /**
     * 两点间大圆距离（米），用于不依赖 PostGIS 的粗略距离计算。
     *
     * @param lon1 点 1 经度
     * @param lat1 点 1 纬度
     * @param lon2 点 2 经度
     * @param lat2 点 2 纬度
     * @return 距离（米）
     */
    public static double haversineMeters(double lon1, double lat1, double lon2, double lat2) {
        final double earthRadius = 6371008.8D;
        double dLat = Math.toRadians(lat2 - lat1);
        double dLon = Math.toRadians(lon2 - lon1);
        double a = Math.sin(dLat / 2) * Math.sin(dLat / 2)
                + Math.cos(Math.toRadians(lat1)) * Math.cos(Math.toRadians(lat2))
                * Math.sin(dLon / 2) * Math.sin(dLon / 2);
        double c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
        return earthRadius * c;
    }
}
