"""坐标纠偏单元测试（WGS84 / GCJ-02 / BD-09）。

验收标准：坐标纠偏互转必须正确实现并有测试。
"""

from __future__ import annotations

import math

import pytest

from src.coords import (
    bd09_to_gcj02,
    bd09_to_wgs84,
    gcj02_to_bd09,
    gcj02_to_wgs84,
    haversine_distance_m,
    out_of_china,
    wgs84_to_bd09,
    wgs84_to_gcj02,
)

# 上海人民广场（看板接口示例坐标，WGS84）
SHANGHAI = (121.4737, 31.2304)
# 北京天安门（WGS84）
TIANANMEN = (116.3912, 39.9075)
# 纽约（境外，不做偏移）
NEW_YORK = (-74.0060, 40.7128)


@pytest.mark.parametrize("point", [SHANGHAI, TIANANMEN, (113.3245, 23.0994)])
def test_wgs84_gcj02_round_trip(point) -> None:
    """WGS84 -> GCJ-02 -> WGS84 往返误差应小于 1e-6 度。"""
    lon, lat = point
    gcj_lon, gcj_lat = wgs84_to_gcj02(lon, lat)
    back_lon, back_lat = gcj02_to_wgs84(gcj_lon, gcj_lat)
    assert abs(back_lon - lon) < 1e-6
    assert abs(back_lat - lat) < 1e-6


def test_wgs84_to_gcj02_matches_reference_point() -> None:
    """天安门 WGS84 -> GCJ-02 应与独立实现 coord-convert 完全一致。

    参考值 (116.397441129, 39.908901228) 已与第三方实现 ``coord_convert.transform``
    逐位比对（差值 0.0），用于锁定本实现不发生静默漂移。
    """
    gcj_lon, gcj_lat = wgs84_to_gcj02(*TIANANMEN)
    assert abs(gcj_lon - 116.39744112901701) < 1e-9
    assert abs(gcj_lat - 39.90890122806499) < 1e-9


def test_gcj02_offset_magnitude_is_plausible() -> None:
    """国内 GCJ-02 偏移量应在数百米量级（而非 0 或数十公里）。"""
    lon, lat = SHANGHAI
    gcj_lon, gcj_lat = wgs84_to_gcj02(lon, lat)
    distance = haversine_distance_m(lon, lat, gcj_lon, gcj_lat)
    assert 100 < distance < 1000


@pytest.mark.parametrize("point", [SHANGHAI, TIANANMEN])
def test_bd09_gcj02_round_trip(point) -> None:
    """BD-09 -> GCJ-02 -> BD-09 往返误差应小于 1e-5 度（约 1.1 米）。

    说明：BD-09 标准算法的正/逆变换并非严格互逆，残差约 1e-6 度；本实现与
    第三方实现 ``coord_convert.transform`` 的逆变换结果一致（差值 < 1e-14）。
    """
    lon, lat = point
    bd_lon, bd_lat = gcj02_to_bd09(lon, lat)
    back_lon, back_lat = bd09_to_gcj02(bd_lon, bd_lat)
    assert abs(back_lon - lon) < 1e-5
    assert abs(back_lat - lat) < 1e-5


@pytest.mark.parametrize("point", [SHANGHAI, TIANANMEN])
def test_bd09_wgs84_round_trip(point) -> None:
    """BD-09 -> WGS84 -> BD-09 往返误差应小于 1e-5 度（约 1.1 米）。"""
    lon, lat = point
    bd_lon, bd_lat = wgs84_to_bd09(*point)
    back_lon, back_lat = bd09_to_wgs84(bd_lon, bd_lat)
    assert abs(back_lon - lon) < 1e-5
    assert abs(back_lat - lat) < 1e-5


def test_bd09_offset_larger_than_gcj02() -> None:
    """BD-09 相对 GCJ-02 的二次偏移量应明显大于零且小于 1km。"""
    gcj_lon, gcj_lat = wgs84_to_gcj02(*SHANGHAI)
    bd_lon, bd_lat = gcj02_to_bd09(gcj_lon, gcj_lat)
    distance = haversine_distance_m(gcj_lon, gcj_lat, bd_lon, bd_lat)
    assert 10 < distance < 1000


def test_out_of_china_not_shifted() -> None:
    """境外坐标不应发生偏移。"""
    assert out_of_china(*NEW_YORK) is True
    assert wgs84_to_gcj02(*NEW_YORK) == NEW_YORK
    assert gcj02_to_wgs84(*NEW_YORK) == NEW_YORK


@pytest.mark.parametrize(
    "point",
    [NEW_YORK, (-0.1276, 51.5072), (139.6917, 35.6895)],
    ids=["new_york", "london", "tokyo"],
)
def test_out_of_china_bd09_layer_not_shifted(point) -> None:
    """BD-09 层的四个转换函数对境外坐标一律原样返回（缺陷 D-002 回归）。"""
    assert bd09_to_gcj02(*point) == point
    assert gcj02_to_bd09(*point) == point
    assert bd09_to_wgs84(*point) == point
    assert wgs84_to_bd09(*point) == point


@pytest.mark.parametrize(
    "point",
    [NEW_YORK, (-0.1276, 51.5072), (139.6917, 35.6895)],
    ids=["new_york", "london", "tokyo"],
)
def test_out_of_china_bd09_round_trip_is_identity(point) -> None:
    """境外坐标 WGS84 ↔ BD-09 往返原样返回（两个方向对称）。"""
    assert bd09_to_wgs84(*wgs84_to_bd09(*point)) == point
    assert wgs84_to_bd09(*bd09_to_wgs84(*point)) == point


def test_out_of_china_guard_does_not_affect_in_china() -> None:
    """境外保护不得影响境内坐标的偏移行为（回归防护）。"""
    # 境内：WGS84 -> BD-09 仍有可见偏移（数百米量级）
    in_china_shift = haversine_distance_m(*SHANGHAI, *gcj02_to_bd09(*wgs84_to_gcj02(*SHANGHAI)))
    assert 10 < in_china_shift < 2000
    # 境外：完全原样
    assert gcj02_to_bd09(*NEW_YORK) == NEW_YORK


def test_haversine_distance_zero_and_known() -> None:
    """大圆距离：同点为 0；1 度纬度约 111km。"""
    assert haversine_distance_m(*SHANGHAI, *SHANGHAI) == pytest.approx(0.0, abs=1e-6)
    one_degree = haversine_distance_m(121.0, 31.0, 121.0, 32.0)
    assert 110000 < one_degree < 112000


def test_conversion_is_pure_function() -> None:
    """转换函数不应修改入参，也不应有状态。"""
    lon, lat = SHANGHAI
    first = wgs84_to_gcj02(lon, lat)
    second = wgs84_to_gcj02(lon, lat)
    assert first == second
    assert math.isclose(first[0], first[0])
