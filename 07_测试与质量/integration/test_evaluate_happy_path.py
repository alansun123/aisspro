"""AISSPRO A5 · 集成测试 —— 接口 1「选址评估」正常路径。

契约来源：``00_项目管理/03_协同看板.md``「接口 1｜选址评估」。

断言要点：统一响应体结构、候选点位字段、五维分解、评分区间、模型版本与数据新鲜度。
后端未启动时用例跳过并标注「待环境就绪后执行」，**不伪造通过**。
"""

from __future__ import annotations

import pytest

from factories.evaluate_factory import (
    DIMENSION_CODES,
    DIMENSION_LABELS,
    DATA_SOURCE_MARKERS,
    RISK_LEVELS,
    evaluate_request,
)

pytestmark = [pytest.mark.integration, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"


def _evaluate(backend_client, auth_headers, payload):
    """发起一次选址评估请求。"""
    return backend_client.post(EVALUATE_PATH, json=payload, headers=auth_headers)


def test_evaluate_valid_request_returns_200_envelope(backend_client, auth_headers) -> None:
    """断言：合法请求返回 HTTP 200 且业务码为 200。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, f"HTTP {response.status_code}: {response.text}"
    body = response.json()
    assert body["code"] == 200, body
    assert body["message"] == "操作成功", body


def test_evaluate_response_contains_all_envelope_fields(backend_client, auth_headers) -> None:
    """断言：统一响应体包含 code / message / data / pagination / timestamp 五个字段。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    body = response.json()
    for field in ("code", "message", "data", "pagination", "timestamp"):
        assert field in body, f"统一响应体缺少字段 {field}：{body}"
    assert body["pagination"] is None, "非分页接口的 pagination 应为 null"


def test_evaluate_response_contains_evaluation_id_and_candidates(backend_client, auth_headers) -> None:
    """断言：data 内含 evaluation_id / candidates / model_version / data_freshness。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    for field in ("evaluation_id", "candidates", "model_version", "data_freshness"):
        assert field in data, f"data 缺少字段 {field}：{data}"
    assert data["evaluation_id"], "evaluation_id 不得为空"
    assert isinstance(data["candidates"], list), "candidates 必须为数组"
    assert data["candidates"], "候选点位列表不应为空"
    assert data["model_version"], "model_version 不得为空"
    assert data["data_freshness"], "data_freshness 不得为空"


def test_evaluate_candidate_contains_all_contract_fields(backend_client, auth_headers) -> None:
    """断言：候选点位含 location_id / name / 经纬度 / total_score / dimensions /
    risk_level / data_source 七个契约字段。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        for field in (
            "location_id",
            "name",
            "longitude",
            "latitude",
            "total_score",
            "dimensions",
            "risk_level",
            "data_source",
        ):
            assert field in candidate, f"候选点位缺少字段 {field}：{candidate}"


def test_evaluate_candidate_dimensions_match_five_dimensions(backend_client, auth_headers) -> None:
    """断言：每个候选点位的维度分解为 5 项，编码与标签符合冻结契约。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        codes = [dimension["code"] for dimension in candidate["dimensions"]]
        assert codes == list(DIMENSION_CODES), f"维度编码或顺序不符：{codes}"
        for dimension in candidate["dimensions"]:
            assert dimension["label"] == DIMENSION_LABELS[dimension["code"]], dimension


def test_evaluate_total_score_within_zero_to_hundred(backend_client, auth_headers) -> None:
    """断言：综合得分落在 0–100 区间（契约：0–100 分）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        assert 0.0 <= candidate["total_score"] <= 100.0, candidate
        for dimension in candidate["dimensions"]:
            assert 0.0 <= dimension["score"] <= 100.0, dimension


def test_evaluate_risk_level_in_frozen_domain(backend_client, auth_headers) -> None:
    """断言：风险等级落在 LOW / MEDIUM / HIGH 取值域内。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        assert candidate["risk_level"] in RISK_LEVELS, candidate


def test_evaluate_data_source_is_marked(backend_client, auth_headers) -> None:
    """断言：每个候选点位标注 data_source，取值为 FIXTURE 或 LIVE。

    看板「数据真实性标记」：合成数据一律标注 FIXTURE，二者不可混淆。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        assert candidate["data_source"] in DATA_SOURCE_MARKERS, (
            f"data_source 取值非法：{candidate['data_source']}"
        )


def test_evaluate_returns_candidate_coordinates_in_request_range(backend_client, auth_headers) -> None:
    """断言：候选点位坐标落在请求中心点的合理邻域内（半径上限 3km）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    from factories.evaluate_factory import BASE_LATITUDE, BASE_LONGITUDE

    response = _evaluate(backend_client, auth_headers, evaluate_request())
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        assert abs(candidate["longitude"] - BASE_LONGITUDE) < 0.05, candidate
        assert abs(candidate["latitude"] - BASE_LATITUDE) < 0.05, candidate
