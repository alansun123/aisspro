"""AISSPRO A5 · 选址方案（接口 2 / 3）测试数据工厂。

契约来源：``00_项目管理/03_协同看板.md``「契约冻结」接口 2（保存方案）、接口 3（查询方案）
与「表结构归属」中冻结的 ``locations`` 表 9 字段。

开发规范 6.3：测试数据一律由工厂方法生成，用例内禁止硬编码请求体。
本模块只产出**请求体**与**期望响应结构**，不直接调用后端。

冻结要点（与 A2 ``SaveLocationRequest`` / ``LocationDetailResponse`` 逐字段对齐）：

* ``POST /api/v1/locations`` 只接收 ``locations`` 9 字段中的**用户可填属性**：
  ``name / longitude / latitude / brand_type / budget_per_sqm``；
  评估上下文（``radius_m`` / ``weights`` / ``evaluation_id``）**不由此接口接收**，
  只能从 ``location_scores`` 读取；
* ``GET /api/v1/locations`` 分页返回，元素结构与详情接口一致，内嵌最近一次评分 ``latest_score``；
* ``DELETE /api/v1/locations/{id}`` 仅 ``ADMIN`` 可用，逻辑删除（``is_deleted=true``），
  返回删除前的方案快照。
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from factories.evaluate_factory import BASE_LATITUDE, BASE_LONGITUDE, BRAND_TYPES

#: ``POST /api/v1/locations`` 允许的用户可填属性（冻结表 9 字段的子集）
SAVE_LOCATION_FIELDS: tuple = (
    "name",
    "longitude",
    "latitude",
    "brand_type",
    "budget_per_sqm",
)

#: ``LocationDetailResponse`` 响应字段（snake_case，与后端 SNAKE_CASE 策略一致）
LOCATION_DETAIL_FIELDS: tuple = (
    "id",
    "name",
    "longitude",
    "latitude",
    "brand_type",
    "budget_per_sqm",
    "created_at",
    "updated_at",
    "latest_score",
)


def save_location_payload(
    name: Optional[str] = None,
    longitude: float = BASE_LONGITUDE,
    latitude: float = BASE_LATITUDE,
    brand_type: str = "餐饮",
    budget_per_sqm: int = 800,
    **overrides: Any,
) -> Dict[str, Any]:
    """生成 ``POST /api/v1/locations`` 保存方案请求体。

    Args:
        name: 方案名称；``None`` 时生成带随机后缀的唯一名称（便于列表检索）。
        longitude: 经度（WGS84）。
        latitude: 纬度（WGS84）。
        brand_type: 品牌业态，须落在 ``BRAND_TYPES`` 内。
        budget_per_sqm: 预算租金（元/㎡/月）。
        **overrides: 追加或覆盖字段，用于构造非法场景（如传入评估上下文字段）。

    Returns:
        请求体字典。
    """
    payload: Dict[str, Any] = {
        "name": name or f"QA-方案-{uuid.uuid4().hex[:8]}",
        "longitude": longitude,
        "latitude": latitude,
        "brand_type": brand_type,
        "budget_per_sqm": budget_per_sqm,
    }
    payload.update(overrides)
    return payload


def location_detail(
    location_id: int = 1,
    name: str = "QA-方案",
    longitude: float = BASE_LONGITUDE,
    latitude: float = BASE_LATITUDE,
    brand_type: str = "餐饮",
    budget_per_sqm: int = 800,
    latest_score: Optional[Dict[str, Any]] = None,
    **overrides: Any,
) -> Dict[str, Any]:
    """生成方案详情结构（``GET /api/v1/locations/{id}`` 与列表元素共用）。

    Args:
        location_id: 方案主键。
        name: 方案名称。
        longitude: 经度。
        latitude: 纬度。
        brand_type: 品牌业态。
        budget_per_sqm: 预算租金。
        latest_score: 最近一次评分；``None`` 时表示尚无评分记录。
        **overrides: 追加或覆盖字段。

    Returns:
        详情字典。
    """
    detail: Dict[str, Any] = {
        "id": location_id,
        "name": name,
        "longitude": longitude,
        "latitude": latitude,
        "brand_type": brand_type,
        "budget_per_sqm": budget_per_sqm,
        "created_at": "2026-12-05T06:00:00Z",
        "updated_at": "2026-12-05T06:00:00Z",
        "latest_score": latest_score,
    }
    detail.update(overrides)
    return detail


def pagination(page: int = 1, size: int = 10, total: int = 0) -> Dict[str, int]:
    """生成分页信息结构（``PageResult``，页码从 1 开始）。

    Args:
        page: 当前页码。
        size: 每页条数。
        total: 总记录数。

    Returns:
        分页字典。
    """
    total_pages = (total + size - 1) // size if size else 0
    return {
        "page": page,
        "size": size,
        "total": total,
        "total_pages": total_pages,
    }
