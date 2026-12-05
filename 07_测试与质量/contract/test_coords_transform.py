"""AISSPRO A5 · 坐标纠偏一致性断言。

契约来源：看板「数据一致性断言要点」第 6 条 —— WGS84 / GCJ-02 / BD-09 互转正确
（对照 A4 的 ``06_数据工程/src/coords.py``）。

参考值取自 A4 与第三方实现 ``coord_convert.transform`` 交叉验证过的基准点，
因此本断言是**独立交叉校验**，而非对实现的自我复述。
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

pytestmark = [pytest.mark.contract]

#: 基准点（上海人民广场）
SHANGHAI = (121.4737, 31.2304)
#: 基准点（天安门），GCJ-02 参考值经第三方实现交叉验证
TIANANMEN = (116.3912, 39.9075)
TIANANMEN_GCJ02 = (116.39744112901701, 39.90890122806499)
#: 境外坐标（纽约）
NEW_YORK = (-74.0060, 40.7128)


def test_wgs84_to_gcj02_matches_third_party_reference() -> None:
    """断言：天安门 WGS84 → GCJ-02 与第三方实现参考值一致（误差 < 1e-9 度）。

    误差 1e-9 度约合 0.1 毫米，超过该量级即判定纠偏实现漂移。
    """
    gcj_lon, gcj_lat = wgs84_to_gcj02(*TIANANMEN)
    assert abs(gcj_lon - TIANANMEN_GCJ02[0]) < 1e-9, f"经度偏差过大：{gcj_lon}"
    assert abs(gcj_lat - TIANANMEN_GCJ02[1]) < 1e-9, f"纬度偏差过大：{gcj_lat}"


@pytest.mark.parametrize(
    "point",
    [SHANGHAI, TIANANMEN, (113.2644, 23.1291), (121.5067, 31.2465)],
    ids=["shanghai", "beijing", "guangzhou", "shenzhen"],
)
def test_wgs84_gcj02_round_trip_returns_original(point) -> None:
    """断言：WGS84 → GCJ-02 → WGS84 往返还原（误差 < 1e-6 度）。

    Args:
        point: 原始 WGS84 坐标。
    """
    lon, lat = point
    back_lon, back_lat = gcj02_to_wgs84(*wgs84_to_gcj02(lon, lat))
    assert abs(back_lon - lon) < 1e-6, f"经度往返误差过大：{back_lon} vs {lon}"
    assert abs(back_lat - lat) < 1e-6, f"纬度往返误差过大：{back_lat} vs {lat}"


@pytest.mark.parametrize(
    "point",
    [SHANGHAI, TIANANMEN, (113.2644, 23.1291)],
    ids=["shanghai", "beijing", "guangzhou"],
)
def test_wgs84_bd09_round_trip_returns_original(point) -> None:
    """断言：WGS84 → BD-09 → WGS84 往返还原（误差 < 1e-5 度）。

    Args:
        point: 原始 WGS84 坐标。
    """
    lon, lat = point
    back_lon, back_lat = bd09_to_wgs84(*wgs84_to_bd09(lon, lat))
    assert abs(back_lon - lon) < 1e-5, f"经度往返误差过大：{back_lon} vs {lon}"
    assert abs(back_lat - lat) < 1e-5, f"纬度往返误差过大：{back_lat} vs {lat}"


def test_bd09_is_further_offset_than_gcj02() -> None:
    """断言：BD-09 相对 GCJ-02 存在额外偏移，二者不可混用。"""
    gcj_lon, gcj_lat = wgs84_to_gcj02(*SHANGHAI)
    bd_lon, bd_lat = wgs84_to_bd09(*SHANGHAI)
    assert math.hypot(bd_lon - gcj_lon, bd_lat - gcj_lat) > 1e-4, "BD-09 与 GCJ-02 偏移量异常接近"


def test_gcj02_to_bd09_then_back_is_stable() -> None:
    """断言：GCJ-02 → BD-09 → GCJ-02 往返还原。

    容差 2e-6 度（约 0.2 米）：BD-09 正逆算法在正弦/余弦项上使用了平移前后的
    坐标，公开实现的标准往返误差即在 1e-6 度量级，阈值据此设定。
    """
    gcj_lon, gcj_lat = wgs84_to_gcj02(*SHANGHAI)
    back_lon, back_lat = bd09_to_gcj02(*gcj02_to_bd09(gcj_lon, gcj_lat))
    assert abs(back_lon - gcj_lon) < 2e-6, f"经度往返误差过大：{abs(back_lon - gcj_lon)}"
    assert abs(back_lat - gcj_lat) < 2e-6, f"纬度往返误差过大：{abs(back_lat - gcj_lat)}"


@pytest.mark.parametrize(
    "point",
    [NEW_YORK, (-0.1276, 51.5072), (139.6917, 35.6895)],
    ids=["new_york", "london", "tokyo"],
)
def test_out_of_china_coordinates_are_not_offset(point) -> None:
    """断言：境外坐标在 WGS84 ↔ GCJ-02 转换中不做偏移，原样返回。

    该保护由 ``wgs84_to_gcj02`` / ``gcj02_to_wgs84`` 实现，是模块文档
    「中国境外坐标不做偏移，直接原样返回」的适用范围。

    Args:
        point: 境外 WGS84 坐标。
    """
    assert out_of_china(*point) is True
    assert wgs84_to_gcj02(*point) == point
    assert gcj02_to_wgs84(*point) == point


@pytest.mark.xfail(
    strict=True,
    reason=(
        "缺陷 D-002：A4 coords.py 的 bd09_to_wgs84 未复用境外保护，"
        "对境外坐标仍施加 BD-09 偏移（实测约 0.0088 度 ≈ 980 米），"
        "与模块文档「境外坐标不偏移、原样返回」及 wgs84_to_bd09 的行为不对称。"
        "修复方：@DataEngineer；修复后本用例转为 XPASS 并需移除标记。"
    ),
)
def test_out_of_china_bd09_to_wgs84_is_not_offset() -> None:
    """断言：境外坐标经 BD-09 → WGS84 转换后同样原样返回。

    当前 A4 实现未对 ``bd09_to_gcj02`` 施加境外保护，本用例记录该偏差。
    """
    assert bd09_to_wgs84(*NEW_YORK) == NEW_YORK


def test_haversine_distance_matches_known_separation() -> None:
    """断言：大圆距离与已知间距一致（天安门—上海人民广场约 1067 公里）。"""
    distance = haversine_distance_m(*TIANANMEN, *SHANGHAI)
    assert 1_000_000 < distance < 1_120_000, f"距离异常：{distance}"


def test_haversine_distance_is_zero_for_same_point() -> None:
    """断言：同点距离为 0。"""
    assert haversine_distance_m(*SHANGHAI, *SHANGHAI) == pytest.approx(0.0, abs=1e-6)


def test_database_stores_wgs84_consistently(db_conn) -> None:
    """断言：库中 ``pois`` 坐标与 WGS84 语义一致（geom 生成列与经纬度派生值一致）。

    Args:
        db_conn: 隔离测试库连接。
    """
    from factories.db_factory import insert_pois, poi_row

    row = poi_row(longitude=SHANGHAI[0], latitude=SHANGHAI[1])
    poi_id = insert_pois(db_conn, [row])[0]
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT ST_X(geom::geometry), ST_Y(geom::geometry) FROM pois WHERE id = %s",
            (poi_id,),
        )
        geom_x, geom_y = cur.fetchone()
    assert geom_x == pytest.approx(SHANGHAI[0], abs=1e-6)
    assert geom_y == pytest.approx(SHANGHAI[1], abs=1e-6)
