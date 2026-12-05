"""坐标纠偏：WGS84 / GCJ-02 / BD-09 互转。

坐标系说明
----------
* **WGS84** —— GPS 原始坐标、国际通用。本系统 **统一以 WGS84 落库**。
* **GCJ-02** —— 国测局加密坐标（火星坐标），高德 / 腾讯 / 谷歌中国使用。
* **BD-09** —— 百度坐标，在 GCJ-02 基础上再次偏移，百度地图使用。

实现要点
--------
* GCJ-02 -> WGS84 采用 **迭代反解**，收敛精度优于 1e-9 度（约 0.1 毫米），
  避免常见「一次差值反解」在长距离下产生百米级误差。
* **中国境外坐标不做偏移，直接原样返回**：该保护覆盖全部四个方向的转换函数
  （``wgs84_to_gcj02`` / ``gcj02_to_wgs84`` / ``gcj02_to_bd09`` / ``bd09_to_gcj02``），
  因此 ``wgs84_to_bd09`` 与 ``bd09_to_wgs84`` 在境内外行为一致且互为镜像。
* 所有函数均为纯函数，不依赖网络与第三方库，便于单元测试。

参考：GB/T 35634-2017《基于地理信息服务的智能导航地理编码规范》及公开的
加密算法实现（Krasovsky-1940 椭球参数）。
"""

from __future__ import annotations

import math
from typing import Tuple

__all__ = [
    "Coordinate",
    "out_of_china",
    "wgs84_to_gcj02",
    "gcj02_to_wgs84",
    "gcj02_to_bd09",
    "bd09_to_gcj02",
    "wgs84_to_bd09",
    "bd09_to_wgs84",
    "haversine_distance_m",
]

#: 经纬度二元组（经度, 纬度）
Coordinate = Tuple[float, float]

#: Krasovsky-1940 椭球长半轴（米）
_A = 6378245.0
#: Krasovsky-1940 椭球第一偏心率平方
_EE = 0.00669342162296594323
#: 百度坐标偏移常量
_X_PI = math.pi * 3000.0 / 180.0

#: 中国境外判定边界（经度、纬度）
_CHINA_BOUNDS = (73.66, 135.05, 3.86, 53.55)

#: 迭代反解最大次数与收敛阈值（度）
_MAX_ITERATIONS = 30
_CONVERGENCE_EPS = 1e-9


def out_of_china(lon: float, lat: float) -> bool:
    """判断坐标是否位于中国境外（境外不做坐标偏移）。

    Args:
        lon: 经度。
        lat: 纬度。

    Returns:
        ``True`` 表示境外。
    """
    min_lon, max_lon, min_lat, max_lat = _CHINA_BOUNDS
    return not (min_lon < lon < max_lon and min_lat < lat < max_lat)


def _transform_lat(x: float, y: float) -> float:
    """GCJ-02 纬度偏移函数（内部使用）。"""
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320.0 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def _transform_lon(x: float, y: float) -> float:
    """GCJ-02 经度偏移函数（内部使用）。"""
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def _gcj_delta(lon: float, lat: float) -> Coordinate:
    """计算 WGS84 -> GCJ-02 的偏移量（内部使用）。"""
    d_lat = _transform_lat(lon - 105.0, lat - 35.0)
    d_lon = _transform_lon(lon - 105.0, lat - 35.0)
    rad_lat = lat / 180.0 * math.pi
    magic = math.sin(rad_lat)
    magic = 1 - _EE * magic * magic
    sqrt_magic = math.sqrt(magic)
    d_lat = d_lat * 180.0 / ((_A * (1 - _EE)) / (magic * sqrt_magic) * math.pi)
    d_lon = d_lon * 180.0 / (_A / sqrt_magic * math.cos(rad_lat) * math.pi)
    return d_lon, d_lat


def wgs84_to_gcj02(lon: float, lat: float) -> Coordinate:
    """WGS84 坐标转 GCJ-02 坐标。

    Args:
        lon: WGS84 经度。
        lat: WGS84 纬度。

    Returns:
        GCJ-02 坐标 ``(lon, lat)``；境外坐标原样返回。
    """
    if out_of_china(lon, lat):
        return lon, lat
    d_lon, d_lat = _gcj_delta(lon, lat)
    return lon + d_lon, lat + d_lat


def gcj02_to_wgs84(lon: float, lat: float) -> Coordinate:
    """GCJ-02 坐标转 WGS84 坐标（迭代反解）。

    Args:
        lon: GCJ-02 经度。
        lat: GCJ-02 纬度。

    Returns:
        WGS84 坐标 ``(lon, lat)``；境外坐标原样返回。
    """
    if out_of_china(lon, lat):
        return lon, lat
    wgs_lon, wgs_lat = lon, lat
    for _ in range(_MAX_ITERATIONS):
        gcj_lon, gcj_lat = wgs84_to_gcj02(wgs_lon, wgs_lat)
        d_lon = gcj_lon - lon
        d_lat = gcj_lat - lat
        if abs(d_lon) < _CONVERGENCE_EPS and abs(d_lat) < _CONVERGENCE_EPS:
            break
        wgs_lon -= d_lon
        wgs_lat -= d_lat
    return wgs_lon, wgs_lat


def gcj02_to_bd09(lon: float, lat: float) -> Coordinate:
    """GCJ-02 坐标转 BD-09 坐标。

    中国境外坐标不做偏移，直接原样返回（与 :func:`wgs84_to_gcj02` 保持一致）。

    Args:
        lon: GCJ-02 经度。
        lat: GCJ-02 纬度。

    Returns:
        BD-09 坐标 ``(lon, lat)``。
    """
    if out_of_china(lon, lat):
        return lon, lat
    z = math.hypot(lon, lat) + 0.00002 * math.sin(lat * _X_PI)
    theta = math.atan2(lat, lon) + 0.000003 * math.cos(lon * _X_PI)
    return z * math.cos(theta) + 0.0065, z * math.sin(theta) + 0.006


def bd09_to_gcj02(lon: float, lat: float) -> Coordinate:
    """BD-09 坐标转 GCJ-02 坐标。

    中国境外坐标不做偏移，直接原样返回（与 :func:`gcj02_to_wgs84` 保持一致），
    避免对境外坐标施加约 1 公里的无效 BD-09 偏移。

    Args:
        lon: BD-09 经度。
        lat: BD-09 纬度。

    Returns:
        GCJ-02 坐标 ``(lon, lat)``。
    """
    if out_of_china(lon, lat):
        return lon, lat
    x = lon - 0.0065
    y = lat - 0.006
    z = math.hypot(x, y) - 0.00002 * math.sin(y * _X_PI)
    theta = math.atan2(y, x) - 0.000003 * math.cos(x * _X_PI)
    return z * math.cos(theta), z * math.sin(theta)


def wgs84_to_bd09(lon: float, lat: float) -> Coordinate:
    """WGS84 坐标转 BD-09 坐标（经 GCJ-02 中转）。

    中国境外坐标不做偏移，直接原样返回（与 :func:`bd09_to_wgs84` 互为镜像）。

    Args:
        lon: WGS84 经度。
        lat: WGS84 纬度。

    Returns:
        BD-09 坐标 ``(lon, lat)``。
    """
    gcj_lon, gcj_lat = wgs84_to_gcj02(lon, lat)
    return gcj02_to_bd09(gcj_lon, gcj_lat)


def bd09_to_wgs84(lon: float, lat: float) -> Coordinate:
    """BD-09 坐标转 WGS84 坐标（经 GCJ-02 中转）。

    中国境外坐标不做偏移，直接原样返回（与 :func:`wgs84_to_bd09` 互为镜像）。

    Args:
        lon: BD-09 经度。
        lat: BD-09 纬度。

    Returns:
        WGS84 坐标 ``(lon, lat)``。
    """
    gcj_lon, gcj_lat = bd09_to_gcj02(lon, lat)
    return gcj02_to_wgs84(gcj_lon, gcj_lat)


def haversine_distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """计算两点间大圆距离（米）。

    用于 Python 侧的空间半径校验，与 PostGIS ``ST_DWithin`` 结果互相印证。

    Args:
        lon1: 起点经度。
        lat1: 起点纬度。
        lon2: 终点经度。
        lat2: 终点纬度。

    Returns:
        两点间距离，单位米。
    """
    radius = 6371008.8  # IUGG 平均地球半径（米）
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(min(1.0, math.sqrt(a)))
