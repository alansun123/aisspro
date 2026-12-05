"""AISSPRO A5 · 核心回归用例集（评审问题 12）。

看板：「回归测试策略」等级 低，责任人 @QA，切片 V5。

本文件是**每次提交都应执行**的回归集，覆盖切片 V5 的主干链路与契约形状：
登录 → 选址评估 → 保存方案 → 查询详情 → 列表查询。

与集成测试的分工：集成测试针对单接口的分支与边界；
回归用例针对**链路连通性与契约形状是否漂移**，更少、更稳、更快。
"""

from __future__ import annotations

import pytest

from factories.evaluate_factory import (
    DIMENSION_CODES,
    evaluate_request,
)

pytestmark = [pytest.mark.regression, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"
PLANS_PATH = "/api/v1/locations"


def _save_payload(name: str, longitude: float = 121.4737, latitude: float = 31.2304) -> dict:
    """构造方案保存请求体。

    Args:
        name: 方案名称。
        longitude: 经度。
        latitude: 纬度。

    Returns:
        请求体字典。
    """
    return {
        "name": name,
        "longitude": longitude,
        "latitude": latitude,
        "brand_type": "餐饮",
        "budget_per_sqm": 800,
    }


def test_regression_login_evaluate_save_query_flow(backend_client, auth_headers) -> None:
    """断言：切片主干链路连通 —— 评估 → 保存 → 按 id 查询。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    import uuid

    evaluate = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers=auth_headers
    )
    assert evaluate.status_code == 200, evaluate.text
    assert evaluate.json()["data"]["candidates"], "评估未返回候选点位"

    name = f"QA-回归-{uuid.uuid4().hex[:8]}"
    saved = backend_client.post(
        PLANS_PATH, json=_save_payload(name), headers=auth_headers
    )
    assert saved.status_code == 200, saved.text
    plan = saved.json()["data"]
    assert plan["name"] == name, plan
    assert plan["brand_type"] == "餐饮", plan

    detail = backend_client.get(f"{PLANS_PATH}/{plan['id']}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["id"] == plan["id"], detail.text


def test_regression_save_is_idempotent_by_natural_key(backend_client, auth_headers) -> None:
    """断言：相同「名称 + 坐标 + 业态」重复保存为幂等 upsert，不产生重复行。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    import uuid

    name = f"QA-回归-幂等-{uuid.uuid4().hex[:8]}"
    first = backend_client.post(PLANS_PATH, json=_save_payload(name), headers=auth_headers)
    second = backend_client.post(PLANS_PATH, json=_save_payload(name), headers=auth_headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["data"]["id"] == second.json()["data"]["id"], (
        f"重复保存产生了新行：{first.json()['data']['id']} vs {second.json()['data']['id']}"
    )


def test_regression_unknown_plan_returns_2002_or_2001_business_code(backend_client, auth_headers) -> None:
    """断言：查询不存在的方案返回业务错误（2xxx 段），不返回 5xx。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.get(f"{PLANS_PATH}/999999999", headers=auth_headers)
    assert response.status_code < 500, response.text
    assert response.status_code != 200, "查询不存在的方案不应返回 200"
    code = response.json()["code"]
    assert 2000 <= code < 3000, f"错误码应在 2xxx 业务段：{response.json()}"


def test_regression_envelope_shape_is_stable(backend_client, auth_headers) -> None:
    """断言：统一响应体的字段集合不随实现变动而漂移（契约守护）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers=auth_headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body.keys()) >= {"code", "message", "data", "timestamp"}, body.keys()

    data = body["data"]
    assert set(data.keys()) == {
        "evaluation_id",
        "candidates",
        "model_version",
        "data_freshness",
    }, f"评估响应字段集合漂移：{sorted(data.keys())}"

    candidate = data["candidates"][0]
    assert set(candidate.keys()) == {
        "location_id",
        "name",
        "longitude",
        "latitude",
        "total_score",
        "dimensions",
        "risk_level",
        "data_source",
    }, f"候选点位字段集合漂移：{sorted(candidate.keys())}"

    dimension = candidate["dimensions"][0]
    assert set(dimension.keys()) == {
        "code",
        "label",
        "score",
        "weight",
        "contribution",
    }, f"维度字段集合漂移：{sorted(dimension.keys())}"


def test_regression_dimension_set_is_stable(backend_client, auth_headers) -> None:
    """断言：评分维度恒为冻结的 5 项。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers=auth_headers
    )
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        codes = {dimension["code"] for dimension in candidate["dimensions"]}
        assert codes == set(DIMENSION_CODES), f"维度集合漂移：{sorted(codes)}"


def test_regression_all_brand_types_are_accepted(backend_client, auth_headers) -> None:
    """断言：6 个品牌业态均可正常发起评估（枚举冻结回归）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    from factories.evaluate_factory import BRAND_TYPES

    for brand_type in BRAND_TYPES:
        response = backend_client.post(
            EVALUATE_PATH, json=evaluate_request(brand_type=brand_type), headers=auth_headers
        )
        assert response.status_code == 200, (
            f"业态 {brand_type} 评估失败（HTTP {response.status_code}）：{response.text}"
        )


def test_regression_evaluation_is_stable_across_repeats(backend_client, auth_headers) -> None:
    """断言：相同输入重复评估结果稳定（无随机漂移，便于回归比对）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    first = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers=auth_headers
    )
    second = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers=auth_headers
    )
    assert first.status_code == second.status_code == 200, first.text

    first_candidates = first.json()["data"]["candidates"]
    second_candidates = second.json()["data"]["candidates"]
    assert len(first_candidates) == len(second_candidates), "相同输入返回的候选数量不一致"
    for left, right in zip(first_candidates, second_candidates):
        assert left["total_score"] == right["total_score"], (
            f"相同输入的综合分不稳定：{left['total_score']} vs {right['total_score']}"
        )
