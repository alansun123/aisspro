"""AISSPRO A5 · 测试数据工厂。

契约来源：``00_项目管理/03_协同看板.md``「契约冻结」「枚举取值域冻结」。

开发规范 6.3 要求「使用工厂方法生成测试数据、禁止硬编码测试数据」——
本包集中产出请求体、响应体、枚举与坐标，所有用例通过工厂取数，
保证一处改动全局同步，也让契约字段的增删在编译期即暴露。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# 冻结契约常量
# ---------------------------------------------------------------------------

#: 评分维度（5 项，顺序即看板标准顺序）
DIMENSION_CODES: tuple = ("traffic", "population", "rent", "competition", "visibility")

#: 维度编码 → 中文标签（与 A3 /api/v1/ai/dimensions 一致）
DIMENSION_LABELS: Dict[str, str] = {
    "traffic": "人流量",
    "population": "客群匹配度",
    "rent": "租金性价比",
    "competition": "竞争环境",
    "visibility": "可视性与可达性",
}

#: 默认权重（与 A3 DEFAULT_WEIGHTS、A2 WeightNormalizer.DEFAULT_WEIGHTS 一致）
DEFAULT_WEIGHTS: Dict[str, float] = {
    "traffic": 0.3,
    "population": 0.2,
    "rent": 0.2,
    "competition": 0.2,
    "visibility": 0.1,
}

#: locations.brand_type 取值域（6 值，与 pois.category 的 8 值相互独立）
BRAND_TYPES: tuple = ("餐饮", "零售", "咖啡", "便利店", "服饰", "健身")

#: pois.category 取值域（8 值）
POI_CATEGORIES: tuple = ("餐饮", "零售", "医疗", "教育", "交通", "办公", "休闲娱乐", "居住")

#: location_scores.risk_level 取值域
RISK_LEVELS: tuple = ("LOW", "MEDIUM", "HIGH")

#: pois.source 取值域
DATA_SOURCES: tuple = ("AMAP", "BAIDU", "NBS", "FIXTURE")

#: 数据真实性标记（响应 data_source 取值）
DATA_SOURCE_MARKERS: tuple = ("FIXTURE", "LIVE")

#: 基准坐标（上海人民广场，WGS84）
BASE_LONGITUDE = 121.4737
BASE_LATITUDE = 31.2304


# ---------------------------------------------------------------------------
# 选址评估请求（接口 1）
# ---------------------------------------------------------------------------
def evaluate_request(
    brand_type: str = "餐饮",
    longitude: float = BASE_LONGITUDE,
    latitude: float = BASE_LATITUDE,
    radius_m: int = 500,
    budget_per_sqm: int = 800,
    weights: Optional[Dict[str, float]] = None,
    **overrides: Any,
) -> Dict[str, Any]:
    """生成 ``POST /api/v1/locations/evaluate`` 请求体。

    Args:
        brand_type: 品牌业态，须落在 ``BRAND_TYPES`` 内。
        longitude: 经度（WGS84）。
        latitude: 纬度（WGS84）。
        radius_m: 搜索半径（米）。
        budget_per_sqm: 预算租金（元/㎡/月）。
        weights: 权重字典；``None`` 表示不下发该字段（由服务端取默认权重）。
        **overrides: 追加或覆盖字段，用于构造非法场景。

    Returns:
        请求体字典。
    """
    payload: Dict[str, Any] = {
        "brand_type": brand_type,
        "longitude": longitude,
        "latitude": latitude,
        "radius_m": radius_m,
        "budget_per_sqm": budget_per_sqm,
    }
    if weights is not None:
        payload["weights"] = dict(weights)
    payload.update(overrides)
    return payload


def default_weights() -> Dict[str, float]:
    """默认权重副本。"""
    return dict(DEFAULT_WEIGHTS)


def custom_weights(overrides: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    """自定义权重：以默认权重为底，按 ``overrides`` 覆盖。

    Args:
        overrides: 覆盖项。

    Returns:
        权重字典。
    """
    weights = default_weights()
    weights.update(overrides or {})
    return weights


def partial_weights() -> Dict[str, float]:
    """部分维度权重（契约允许只传部分维度，服务端归一化）。"""
    return {"traffic": 0.6, "rent": 0.4}


def zero_sum_weights() -> Dict[str, float]:
    """总权重为 0 的非法权重。"""
    return {code: 0.0 for code in DIMENSION_CODES}


def negative_weights() -> Dict[str, float]:
    """含负权重的非法权重。"""
    return custom_weights({"traffic": -0.5, "population": 1.0})


def unknown_dimension_weights() -> Dict[str, float]:
    """含未知维度编码的非法权重。"""
    return {"traffic": 0.5, "not_a_dimension": 0.5}


def non_finite_weights() -> Dict[str, float]:
    """含非有限数值的非法权重。"""
    return {"traffic": float("inf")}


def invalid_evaluate_requests() -> List[Any]:
    """参数非法（4xxx）场景矩阵。

    覆盖：缺必填字段、类型错误、越界值、枚举非法、JSON 不可解析。

    **注意（2026-12-05）**：``radius_m="500"``（数字字段传数字字符串）**不在**本矩阵内。
    实测后端按 Jackson 默认的宽松强制把它解析为 500 并返回 200 ——
    属**契约严格性待澄清项**（缺陷 D-008，已上报 Chief 裁决），
    而非「参数非法」，故单列用例描述，不混入 4xxx 矩阵。

    Returns:
        ``pytest.param`` 列表，可直接用于 ``@pytest.mark.parametrize``。
    """
    import pytest

    return [
        pytest.param(
            {"longitude": BASE_LONGITUDE, "latitude": BASE_LATITUDE, "radius_m": 500,
             "budget_per_sqm": 800},
            id="missing_brand_type",
        ),
        pytest.param(
            {"brand_type": "餐饮", "latitude": BASE_LATITUDE, "radius_m": 500,
             "budget_per_sqm": 800},
            id="missing_longitude",
        ),
        pytest.param(
            {"brand_type": "餐饮", "longitude": BASE_LONGITUDE, "radius_m": 500,
             "budget_per_sqm": 800},
            id="missing_latitude",
        ),
        pytest.param(
            {"brand_type": "餐饮", "longitude": BASE_LONGITUDE, "latitude": BASE_LATITUDE,
             "budget_per_sqm": 800},
            id="missing_radius",
        ),
        pytest.param(
            {"brand_type": "餐饮", "longitude": BASE_LONGITUDE, "latitude": BASE_LATITUDE,
             "radius_m": 500},
            id="missing_budget",
        ),
        pytest.param(
            evaluate_request(longitude=181.0),
            id="longitude_out_of_range",
        ),
        pytest.param(
            evaluate_request(latitude=-91.0),
            id="latitude_out_of_range",
        ),
        pytest.param(
            evaluate_request(radius_m=0),
            id="radius_not_positive",
        ),
        pytest.param(
            evaluate_request(radius_m=-500),
            id="radius_negative",
        ),
        pytest.param(
            evaluate_request(budget_per_sqm=0),
            id="budget_not_positive",
        ),
        pytest.param(
            evaluate_request(brand_type="餐饮 "),
            id="brand_type_not_in_enum",
        ),
        pytest.param(
            evaluate_request(brand_type="UNKNOWN"),
            id="brand_type_unknown",
        ),
        pytest.param(
            evaluate_request(longitude="abc"),
            id="longitude_type_mismatch",
        ),
        pytest.param(
            evaluate_request(weights=zero_sum_weights()),
            id="weights_sum_zero",
        ),
        pytest.param(
            evaluate_request(weights=negative_weights()),
            id="weights_negative",
        ),
        pytest.param(
            evaluate_request(weights=unknown_dimension_weights()),
            id="weights_unknown_dimension",
        ),
    ]


# ---------------------------------------------------------------------------
# 选址评估响应（接口 1）
# ---------------------------------------------------------------------------
def dimension(
    code: str = "traffic",
    score: float = 88.0,
    weight: float = 0.3,
) -> Dict[str, Any]:
    """单个评分维度分解。

    Args:
        code: 维度编码。
        score: 维度得分（0–100）。
        weight: 归一化权重。

    Returns:
        维度字典。
    """
    return {
        "code": code,
        "label": DIMENSION_LABELS.get(code, code),
        "score": score,
        "weight": weight,
        "contribution": round(score * weight, 2),
    }


def candidate(
    location_id: int = 1,
    name: str = "候选点位A",
    longitude: float = BASE_LONGITUDE,
    latitude: float = BASE_LATITUDE,
    total_score: float = 82.5,
    risk_level: str = "LOW",
    data_source: str = "FIXTURE",
    dimensions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """单个候选点位。

    Args:
        location_id: 点位主键。
        name: 点位名称。
        longitude: 经度。
        latitude: 纬度。
        total_score: 综合得分。
        risk_level: 风险等级。
        data_source: 数据真实性标记。
        dimensions: 维度分解；``None`` 时按默认权重生成 5 个维度。

    Returns:
        候选点位字典。
    """
    if dimensions is None:
        dimensions = [
            dimension(code, score=90.0 - index * 2.0, weight=DEFAULT_WEIGHTS[code])
            for index, code in enumerate(DIMENSION_CODES)
        ]
    return {
        "location_id": location_id,
        "name": name,
        "longitude": longitude,
        "latitude": latitude,
        "total_score": total_score,
        "dimensions": dimensions,
        "risk_level": risk_level,
        "data_source": data_source,
    }


def evaluate_response(
    candidates: Optional[List[Dict[str, Any]]] = None,
    model_version: str = "xgb-loc-v1",
    data_freshness: str = "2026-12-05",
    evaluation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """生成 ``Response.data`` 结构（接口 1）。

    Args:
        candidates: 候选点位列表。
        model_version: 模型版本号。
        data_freshness: 数据新鲜度日期。
        evaluation_id: 评估 ID；``None`` 时随机生成。

    Returns:
        业务数据字典。
    """
    return {
        "evaluation_id": evaluation_id or str(uuid.uuid4()),
        "candidates": candidates if candidates is not None else [candidate()],
        "model_version": model_version,
        "data_freshness": data_freshness,
    }


def api_envelope(
    data: Any = None,
    code: int = 200,
    message: str = "操作成功",
    pagination: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """统一响应体（开发规范 4.2）。

    Args:
        data: 业务数据。
        code: 业务状态码。
        message: 提示信息。
        pagination: 分页信息。

    Returns:
        统一响应体字典。
    """
    return {
        "code": code,
        "message": message,
        "data": data,
        "pagination": pagination,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def error_envelope(code: int, message: str, details: Optional[str] = None) -> Dict[str, Any]:
    """错误响应体（开发规范 4.3）。"""
    return api_envelope(data=None, code=code, message=message) | {"details": details}


# ---------------------------------------------------------------------------
# AI 评分请求（接口 2）
# ---------------------------------------------------------------------------
def ai_candidate(
    location_id: int = 1,
    longitude: float = BASE_LONGITUDE,
    latitude: float = BASE_LATITUDE,
    poi_count: int = 42,
    rent_per_sqm: float = 760.0,
    population_density: float = 18300.0,
) -> Dict[str, Any]:
    """AI 评分服务的候选点位特征。"""
    return {
        "location_id": location_id,
        "longitude": longitude,
        "latitude": latitude,
        "poi_count": poi_count,
        "rent_per_sqm": rent_per_sqm,
        "population_density": population_density,
    }


def ai_score_request(
    candidates: Optional[List[Dict[str, Any]]] = None,
    weights: Optional[Dict[str, float]] = None,
    brand_type: str = "餐饮",
) -> Dict[str, Any]:
    """``POST /api/v1/ai/score`` 请求体。"""
    return {
        "candidates": candidates if candidates is not None else [ai_candidate()],
        "weights": weights,
        "brand_type": brand_type,
    }
