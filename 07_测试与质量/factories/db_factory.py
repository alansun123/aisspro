"""AISSPRO A5 · 数据库夹具工厂。

为隔离测试库生成行级测试数据（pois / locations / location_scores），
遵守开发规范 6.3：工厂方法生成数据、禁止硬编码、使用隔离测试库。
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence

from factories.evaluate_factory import (
    BRAND_TYPES,
    DATA_SOURCES,
    DIMENSION_CODES,
    DIMENSION_LABELS,
    POI_CATEGORIES,
    RISK_LEVELS,
)


def utc_now() -> datetime:
    """当前 UTC 时间（带时区）。"""
    return datetime.now(timezone.utc)


def iso_now() -> str:
    """当前时间的 ISO8601 字符串。"""
    return utc_now().isoformat().replace("+00:00", "Z")


def poi_row(
    name: Optional[str] = None,
    category: str = "餐饮",
    longitude: float = 121.4737,
    latitude: float = 31.2304,
    address: Optional[str] = None,
    source: str = "FIXTURE",
    is_deleted: bool = False,
) -> Dict[str, Any]:
    """生成一条 ``pois`` 行。

    Args:
        name: POI 名称；``None`` 时生成唯一名称。
        category: 一级业态（8 值枚举之一）。
        longitude: 经度（WGS84）。
        latitude: 纬度（WGS84）。
        address: 地址。
        source: 来源系统（4 值枚举之一）。
        is_deleted: 逻辑删除标记。

    Returns:
        行字典，键为列名。
    """
    return {
        "name": name or f"QA-POI-{uuid.uuid4().hex[:12]}",
        "category": category,
        "longitude": longitude,
        "latitude": latitude,
        "address": address if address is not None else f"上海市测试路{uuid.uuid4().hex[:4]}号",
        "source": source,
        "is_deleted": is_deleted,
    }


def location_row(
    name: Optional[str] = None,
    longitude: float = 121.4737,
    latitude: float = 31.2304,
    brand_type: str = "餐饮",
    budget_per_sqm: int = 800,
    is_deleted: bool = False,
) -> Dict[str, Any]:
    """生成一条 ``locations`` 行。"""
    return {
        "name": name or f"QA-方案-{uuid.uuid4().hex[:10]}",
        "longitude": longitude,
        "latitude": latitude,
        "brand_type": brand_type,
        "budget_per_sqm": budget_per_sqm,
        "is_deleted": is_deleted,
    }


def location_score_row(
    location_id: int = 1,
    total_score: float = 82.5,
    dimensions: Optional[List[Dict[str, Any]]] = None,
    model_version: str = "xgb-loc-v1",
    risk_level: str = "LOW",
    evaluated_at: Optional[datetime] = None,
    is_deleted: bool = False,
) -> Dict[str, Any]:
    """生成一条 ``location_scores`` 行。

    Args:
        location_id: 关联的 locations 主键。
        total_score: 综合得分。
        dimensions: 五维分解；``None`` 时按等权生成。
        model_version: 模型版本。
        risk_level: 风险等级。
        evaluated_at: 评分时间。
        is_deleted: 逻辑删除标记。

    Returns:
        行字典，键为列名（``dimensions`` 为 JSON 字符串）。
    """
    if dimensions is None:
        weight = round(1.0 / len(DIMENSION_CODES), 4)
        dimensions = [
            {
                "code": code,
                "label": DIMENSION_LABELS[code],
                "score": 80.0,
                "weight": weight,
                "contribution": round(80.0 * weight, 2),
            }
            for code in DIMENSION_CODES
        ]
    return {
        "location_id": location_id,
        "total_score": total_score,
        "dimensions": json.dumps(dimensions, ensure_ascii=False),
        "model_version": model_version,
        "risk_level": risk_level,
        "evaluated_at": evaluated_at or utc_now(),
        "is_deleted": is_deleted,
    }


def insert_pois(
    conn: Any,
    rows: Sequence[Dict[str, Any]],
) -> List[int]:
    """批量写入 pois 并返回主键列表。

    Args:
        conn: 数据库连接。
        rows: 由 :func:`poi_row` 生成的行。

    Returns:
        插入后的 id 列表。
    """
    ids: List[int] = []
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(
                """
                INSERT INTO pois (name, category, longitude, latitude, address, source, is_deleted)
                VALUES (%(name)s, %(category)s, %(longitude)s, %(latitude)s, %(address)s,
                        %(source)s, %(is_deleted)s)
                RETURNING id
                """,
                row,
            )
            ids.append(cur.fetchone()[0])
    conn.commit()
    return ids


def insert_locations(conn: Any, rows: Sequence[Dict[str, Any]]) -> List[int]:
    """批量写入 locations 并返回主键列表。"""
    ids: List[int] = []
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(
                """
                INSERT INTO locations (name, longitude, latitude, brand_type, budget_per_sqm, is_deleted)
                VALUES (%(name)s, %(longitude)s, %(latitude)s, %(brand_type)s,
                        %(budget_per_sqm)s, %(is_deleted)s)
                RETURNING id
                """,
                row,
            )
            ids.append(cur.fetchone()[0])
    conn.commit()
    return ids


def insert_location_scores(conn: Any, rows: Sequence[Dict[str, Any]]) -> List[int]:
    """批量写入 location_scores 并返回主键列表。"""
    ids: List[int] = []
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(
                """
                INSERT INTO location_scores (location_id, total_score, dimensions, model_version,
                                            risk_level, evaluated_at, is_deleted)
                VALUES (%(location_id)s, %(total_score)s, %(dimensions)s, %(model_version)s,
                        %(risk_level)s, %(evaluated_at)s, %(is_deleted)s)
                RETURNING id
                """,
                row,
            )
            ids.append(cur.fetchone()[0])
    conn.commit()
    return ids


def seed_pois_around(
    conn: Any,
    center_longitude: float = 121.4737,
    center_latitude: float = 31.2304,
    count: int = 50,
    category: str = "餐饮",
    source: str = "FIXTURE",
    radius_m: float = 500.0,
) -> List[int]:
    """在给定中心点周围环形散布 POI，用于半径查询断言。

    Args:
        conn: 数据库连接。
        center_longitude: 中心经度。
        center_latitude: 中心纬度。
        count: 生成条数。
        category: 一级业态。
        source: 来源系统。
        radius_m: 散布半径（米）。

    Returns:
        插入后的 id 列表。
    """
    import math

    rows: List[Dict[str, Any]] = []
    for index in range(count):
        angle = (2 * math.pi * index) / max(count, 1)
        # 每米约等于 1/111320 度（纬度），经度按纬度余弦修正
        lat_offset = (radius_m / 111320.0) * math.sin(angle)
        lon_offset = (radius_m / 111320.0) * math.cos(angle) / max(
            math.cos(math.radians(center_latitude)), 1e-6
        )
        rows.append(
            poi_row(
                category=category,
                longitude=round(center_longitude + lon_offset, 6),
                latitude=round(center_latitude + lat_offset, 6),
                source=source,
            )
        )
    return insert_pois(conn, rows)


def truncate_all(conn: Any) -> None:
    """清空隔离测试库的业务表（保留 flyway_schema_history）。"""
    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE TABLE location_scores, locations, pois, poi_attributes, "
            "population_density, rent_samples, transport_stations, competitors RESTART IDENTITY CASCADE"
        )
    conn.commit()


#: 枚举取值域，供数据一致性断言复用（与 A4 contracts.py 保持同源）
ENUMS = {
    "brand_type": BRAND_TYPES,
    "poi_category": POI_CATEGORIES,
    "risk_level": RISK_LEVELS,
    "source": DATA_SOURCES,
}


def relative_timestamp(minutes: int) -> datetime:
    """相对当前时间的偏移时间戳。"""
    return utc_now() + timedelta(minutes=minutes)
