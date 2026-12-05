"""AISSPRO A5 · 集成测试 —— 接口 1 权重自定义。

契约来源：看板「评分维度（5 项，权重可自定义，总和归一化到 1.0）」。
"""

from __future__ import annotations

import pytest

from factories.evaluate_factory import (
    DIMENSION_CODES,
    custom_weights,
    default_weights,
    evaluate_request,
    partial_weights,
)

pytestmark = [pytest.mark.integration, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"


def _evaluate(backend_client, auth_headers, payload):
    """发起一次选址评估请求。"""
    return backend_client.post(EVALUATE_PATH, json=payload, headers=auth_headers)


def _dimensions_of(body):
    """取首个候选点位的维度字典。"""
    return {item["code"]: item for item in body["data"]["candidates"][0]["dimensions"]}


def test_evaluate_without_weights_uses_default_weights(backend_client, auth_headers) -> None:
    """断言：不下发 weights 时使用默认权重（traffic 0.3 / population 0.2 …）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    dimensions = _dimensions_of(response.json())
    for code, expected in default_weights().items():
        assert dimensions[code]["weight"] == pytest.approx(expected, abs=1e-4), (
            f"{code} 权重未使用默认值：{dimensions[code]['weight']} != {expected}"
        )


def test_evaluate_custom_weights_are_applied(backend_client, auth_headers) -> None:
    """断言：自定义权重被采纳 —— traffic 权重显著高于默认值。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    weights = custom_weights({"traffic": 0.6, "visibility": 0.0})
    response = _evaluate(backend_client, auth_headers, evaluate_request(weights=weights))
    assert response.status_code == 200, response.text
    dimensions = _dimensions_of(response.json())
    assert dimensions["traffic"]["weight"] > default_weights()["traffic"], dimensions["traffic"]
    assert dimensions["visibility"]["weight"] == pytest.approx(0.0, abs=1e-6), dimensions["visibility"]


def test_evaluate_partial_weights_are_accepted(backend_client, auth_headers) -> None:
    """断言：只传部分维度时接口仍返回 200（契约允许部分维度权重）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(
        backend_client, auth_headers, evaluate_request(weights=partial_weights())
    )
    assert response.status_code == 200, response.text
    dimensions = _dimensions_of(response.json())
    assert set(dimensions.keys()) == set(DIMENSION_CODES), dimensions


def test_evaluate_weights_are_normalized_to_one(backend_client, auth_headers) -> None:
    """断言：返回的维度权重之和为 1.0（看板：总和归一化到 1.0）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    weights = custom_weights({"traffic": 0.5, "rent": 0.3})
    response = _evaluate(backend_client, auth_headers, evaluate_request(weights=weights))
    assert response.status_code == 200, response.text
    total = sum(item["weight"] for item in response.json()["data"]["candidates"][0]["dimensions"])
    assert total == pytest.approx(1.0, abs=1e-6), f"权重和未归一化：{total}"


def test_evaluate_weights_affect_total_score(backend_client, auth_headers) -> None:
    """断言：不同权重组合产生不同的综合分（权重确实参与评分计算）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    traffic_heavy = _evaluate(
        backend_client, auth_headers,
        evaluate_request(weights=custom_weights({"traffic": 0.8, "visibility": 0.0})),
    )
    rent_heavy = _evaluate(
        backend_client, auth_headers,
        evaluate_request(weights=custom_weights({"rent": 0.8, "visibility": 0.0})),
    )
    assert traffic_heavy.status_code == rent_heavy.status_code == 200

    traffic_score = traffic_heavy.json()["data"]["candidates"][0]["total_score"]
    rent_score = rent_heavy.json()["data"]["candidates"][0]["total_score"]
    assert traffic_score != rent_score, "权重变更未影响综合分，权重链路可能未生效"


def test_evaluate_contribution_equals_score_times_weight(backend_client, auth_headers) -> None:
    """断言：contribution = score × weight（与 AI 侧契约一致）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        for dimension in candidate["dimensions"]:
            expected = dimension["score"] * dimension["weight"]
            assert dimension["contribution"] == pytest.approx(expected, abs=0.05), dimension
