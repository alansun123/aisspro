"""AISSPRO A5 · AI 评分服务契约断言（看板「接口 2」）。

覆盖：5 维评分契约、权重归一化、错误码分段（4xxx 参数错误 / 5xxx 服务错误）、
数据真实性标记，以及模型版本号与冻结契约的一致性。

AI 评分服务在线即可执行；未启动时用例跳过并标注「待环境就绪后执行」。
"""

from __future__ import annotations

import math

import pytest

from factories.evaluate_factory import (
    DIMENSION_CODES,
    DIMENSION_LABELS,
    ai_candidate,
    ai_score_request,
    default_weights,
    partial_weights,
)

pytestmark = [pytest.mark.contract, pytest.mark.requires_ai]

#: 看板冻结契约中的模型版本号
FROZEN_MODEL_VERSION = "xgb-loc-v1"


# ---------------------------------------------------------------------------
# 正常路径
# ---------------------------------------------------------------------------
def test_score_valid_request_returns_frozen_response_shape(ai_client) -> None:
    """断言：合法请求返回冻结契约的响应结构（model_version / scored_at / results）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.post("/api/v1/ai/score", json=ai_score_request())
    assert response.status_code == 200, f"HTTP {response.status_code}: {response.text}"
    body = response.json()
    assert set(body.keys()) == {"model_version", "scored_at", "results"}, body.keys()
    assert body["model_version"], "model_version 不得为空"
    assert body["scored_at"], "scored_at 不得为空"
    assert isinstance(body["results"], list) and body["results"], "results 不得为空"


def test_score_result_carries_five_dimensions(ai_client) -> None:
    """断言：每个候选点位返回 5 个维度分解，编码与标签符合冻结契约。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.post("/api/v1/ai/score", json=ai_score_request())
    assert response.status_code == 200, response.text
    result = response.json()["results"][0]

    codes = [dimension["code"] for dimension in result["dimensions"]]
    assert codes == list(DIMENSION_CODES), f"维度编码或顺序不符：{codes}"
    for dimension in result["dimensions"]:
        assert dimension["label"] == DIMENSION_LABELS[dimension["code"]], dimension
        assert 0.0 <= dimension["score"] <= 100.0, dimension


def test_score_total_score_equals_sum_of_contributions(ai_client) -> None:
    """断言：综合分等于各维度贡献值之和（契约：contribution = score × weight）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.post("/api/v1/ai/score", json=ai_score_request())
    assert response.status_code == 200, response.text
    result = response.json()["results"][0]
    contribution_sum = sum(dimension["contribution"] for dimension in result["dimensions"])
    assert result["total_score"] == pytest.approx(contribution_sum, abs=0.05), (
        f"综合分 {result['total_score']} 与贡献值之和 {contribution_sum} 不一致"
    )


def test_score_contribution_equals_score_times_weight(ai_client) -> None:
    """断言：每个维度的 contribution = score × weight。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.post("/api/v1/ai/score", json=ai_score_request())
    assert response.status_code == 200, response.text
    for dimension in response.json()["results"][0]["dimensions"]:
        expected = dimension["score"] * dimension["weight"]
        assert dimension["contribution"] == pytest.approx(expected, abs=0.01), dimension


def test_score_weights_are_normalized_to_one(ai_client) -> None:
    """断言：下发权重被归一化到 1.0（看板：权重总和归一化到 1.0）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.post(
        "/api/v1/ai/score", json=ai_score_request(weights=partial_weights())
    )
    assert response.status_code == 200, response.text
    weights = [dimension["weight"] for dimension in response.json()["results"][0]["dimensions"]]
    assert math.isclose(sum(weights), 1.0, abs_tol=1e-6), f"权重和未归一化：{sum(weights)}"


def test_score_response_preserves_candidate_order(ai_client) -> None:
    """断言：响应顺序与请求顺序一致（契约：顺序与请求一致）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    candidates = [ai_candidate(location_id=index) for index in range(1, 4)]
    response = ai_client.post("/api/v1/ai/score", json=ai_score_request(candidates=candidates))
    assert response.status_code == 200, response.text
    ids = [result["location_id"] for result in response.json()["results"]]
    assert ids == [1, 2, 3], f"候选顺序未保持：{ids}"


def test_score_risk_level_in_frozen_domain(ai_client) -> None:
    """断言：风险等级落在 LOW / MEDIUM / HIGH 取值域内。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.post("/api/v1/ai/score", json=ai_score_request())
    assert response.status_code == 200, response.text
    for result in response.json()["results"]:
        assert result["risk_level"] in {"LOW", "MEDIUM", "HIGH"}, result


# ---------------------------------------------------------------------------
# 权重自定义
# ---------------------------------------------------------------------------
def test_score_custom_weights_change_dimension_weights(ai_client) -> None:
    """断言：自定义权重被采纳，并按「最大余数法」规则落地。

    A3 的权重语义为「以默认权重为底合并用户权重，再整体归一化到 1.0」；
    归一化后四舍五入到 4 位小数，舍入误差由**权重最大的维度**吸收，
    保证对外暴露的 weight 之和严格等于 1.0。

    Args:
        ai_client: AI 评分服务客户端。
    """
    weights = default_weights()
    weights["traffic"] = 0.6
    response = ai_client.post(
        "/api/v1/ai/score", json=ai_score_request(weights=weights)
    )
    assert response.status_code == 200, response.text
    dimensions = {
        dimension["code"]: dimension for dimension in response.json()["results"][0]["dimensions"]
    }

    # 按 A3 规则推导期望值：合并 → 归一化 → 4 位小数舍入 → 误差补给最大权重维度
    merged = dict(default_weights())
    merged.update(weights)
    total = sum(merged.values())
    rounded = {code: round(value / total, 4) for code, value in merged.items()}
    drift = round(1.0 - sum(rounded.values()), 4)
    pivot = max(rounded, key=lambda code: (rounded[code], code))
    expected = round(rounded[pivot] + drift, 4)

    assert dimensions[pivot]["weight"] == pytest.approx(expected, abs=1e-9), (
        f"权重未按最大余数法落地：{dimensions[pivot]['weight']} != {expected}"
    )
    assert sum(dimension["weight"] for dimension in dimensions.values()) == pytest.approx(1.0, abs=1e-9)


def test_score_partial_weights_merge_with_defaults(ai_client) -> None:
    """断言：只传部分维度时，未传维度沿用默认权重（而非被丢弃）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.post(
        "/api/v1/ai/score", json=ai_score_request(weights={"traffic": 0.5})
    )
    assert response.status_code == 200, response.text
    dimensions = {
        dimension["code"]: dimension for dimension in response.json()["results"][0]["dimensions"]
    }
    # 合并后 traffic=0.5、其余默认，总计 0.5+0.2+0.2+0.2+0.1 = 1.2
    assert dimensions["traffic"]["weight"] == pytest.approx(0.5 / 1.2, abs=1e-4), dimensions["traffic"]
    assert dimensions["population"]["weight"] == pytest.approx(0.2 / 1.2, abs=1e-4), (
        dimensions["population"]
    )


def test_score_missing_weights_uses_default_weights(ai_client) -> None:
    """断言：不下发权重时使用默认权重（traffic 0.3）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    payload = ai_score_request()
    payload.pop("weights")
    response = ai_client.post("/api/v1/ai/score", json=payload)
    assert response.status_code == 200, response.text
    dimensions = {
        dimension["code"]: dimension for dimension in response.json()["results"][0]["dimensions"]
    }
    assert dimensions["traffic"]["weight"] == pytest.approx(0.3, abs=1e-6)


def test_score_candidate_feature_contract_is_enforced(ai_client) -> None:
    """断言：接口 2 的候选点位特征字段齐全且被真正校验。

    契约字段：``location_id`` / ``longitude`` / ``latitude`` /
    ``poi_count`` / ``rent_per_sqm`` / ``population_density``。
    缺字段或类型不符必须被拒（``extra=forbid`` + Pydantic 校验），
    否则上游传错字段会被静默忽略，评分结果失真而无人察觉。

    Args:
        ai_client: AI 评分服务客户端。
    """
    required = (
        "location_id",
        "longitude",
        "latitude",
        "poi_count",
        "rent_per_sqm",
        "population_density",
    )
    candidate = ai_candidate()
    for field in required:
        assert field in candidate, f"候选点位特征缺少契约字段 {field}"

    # 缺少必填特征 → 400
    for field in required:
        incomplete = dict(candidate)
        incomplete.pop(field)
        response = ai_client.post(
            "/api/v1/ai/score", json=ai_score_request(candidates=[incomplete])
        )
        assert response.status_code == 400, (
            f"缺少 {field} 时应返回 400，实为 HTTP {response.status_code}"
        )


def test_score_poi_count_and_rent_affect_dimension_scores(ai_client) -> None:
    """断言：``poi_count`` 与 ``rent_per_sqm`` 确实参与评分（不是摆设字段）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    baseline = ai_client.post("/api/v1/ai/score", json=ai_score_request())
    assert baseline.status_code == 200, baseline.text
    baseline_result = baseline.json()["results"][0]

    richer = ai_client.post(
        "/api/v1/ai/score",
        json=ai_score_request(candidates=[ai_candidate(poi_count=300, rent_per_sqm=300.0)]),
    )
    assert richer.status_code == 200, richer.text
    richer_result = richer.json()["results"][0]

    baseline_dims = {d["code"]: d["score"] for d in baseline_result["dimensions"]}
    richer_dims = {d["code"]: d["score"] for d in richer_result["dimensions"]}
    assert baseline_dims != richer_dims, (
        "poi_count / rent_per_sqm 变化未影响维度得分，特征未真正参与评分"
    )


# ---------------------------------------------------------------------------
# 参数非法（4xxx）
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "payload, case",
    [
        (ai_score_request(candidates=[]), "empty_candidates"),
        (ai_score_request(candidates=[ai_candidate(poi_count=-1)]), "negative_poi_count"),
        (ai_score_request(candidates=[ai_candidate(rent_per_sqm=0.0)]), "zero_rent"),
        (ai_score_request(candidates=[ai_candidate(longitude=200.0)]), "longitude_out_of_range"),
        (ai_score_request(candidates=[ai_candidate(latitude=95.0)]), "latitude_out_of_range"),
        (ai_score_request(weights={"unknown_dimension": 1.0}), "unknown_dimension"),
        (ai_score_request(weights={"traffic": -1.0}), "negative_weight"),
        (ai_score_request(weights={}), "empty_weights"),
    ],
)
def test_score_invalid_request_returns_4xxx(ai_client, payload, case) -> None:
    """断言：参数非法返回 HTTP 400 且业务码为 4xxx（参数错误段）。

    Args:
        ai_client: AI 评分服务客户端。
        payload: 请求体。
        case: 场景标识。
    """
    response = ai_client.post("/api/v1/ai/score", json=payload)
    assert response.status_code == 400, f"[{case}] HTTP {response.status_code}: {response.text}"
    body = response.json()
    assert 4000 <= body["code"] < 5000, f"[{case}] 错误码应在 4xxx 段：{body}"
    assert body.get("message"), f"[{case}] 缺少错误描述"


def test_score_unknown_field_returns_400(ai_client) -> None:
    """断言：请求体出现契约外字段被拒绝（extra=forbid）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    payload = ai_score_request()
    payload["unexpected_field"] = "x"
    response = ai_client.post("/api/v1/ai/score", json=payload)
    assert response.status_code == 400, response.text


# ---------------------------------------------------------------------------
# 维度注册表与健康检查
# ---------------------------------------------------------------------------
def test_dimensions_endpoint_exposes_five_dimensions(ai_client) -> None:
    """断言：维度注册表暴露 5 个维度与默认权重（前端据此渲染维度图）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.get("/api/v1/ai/dimensions")
    assert response.status_code == 200, response.text
    body = response.json()
    codes = [dimension["code"] for dimension in body["dimensions"]]
    assert codes == list(DIMENSION_CODES), f"维度注册表不符：{codes}"
    assert body["default_weights"] == default_weights(), body["default_weights"]


def test_health_endpoint_reports_training_data_source(ai_client) -> None:
    """断言：健康检查如实标注训练数据来源（合成数据须为 SYNTHETIC）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    response = ai_client.get("/health")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model_loaded"] is True, f"模型未加载：{body}"
    assert body["training_data_source"] == "SYNTHETIC", (
        f"当前模型以合成数据训练，训练来源标记须为 SYNTHETIC：{body}"
    )


# ---------------------------------------------------------------------------
# 模型版本一致性（缺陷 D-001）
# ---------------------------------------------------------------------------
def test_score_model_version_is_stable_across_calls(ai_client) -> None:
    """断言：模型版本号在多次调用间稳定（可回溯、可灰度）。

    Args:
        ai_client: AI 评分服务客户端。
    """
    versions = set()
    for _ in range(3):
        response = ai_client.post("/api/v1/ai/score", json=ai_score_request())
        assert response.status_code == 200, response.text
        versions.add(response.json()["model_version"])
    assert len(versions) == 1, f"模型版本不稳定：{versions}"


def test_score_model_version_matches_frozen_contract(ai_client) -> None:
    """断言：模型版本号等于冻结契约值 xgb-loc-v1。

    回归 D-001：A3 ``train.py`` 曾以算法名拼装版本（``xgboost-loc-v1``），
    与看板冻结契约及 A2 的 ``aisspro.ai.expected-model-version``（``xgb-loc-v1``）不一致。

    状态：**已于 2026-12-05 修复**（A3 提交 ``d4ddb05``，版本号统一取自
    ``config.MODEL_VERSION`` 唯一来源），原 ``xfail(strict=True)`` 标记随之移除 ——
    严格 xfail 在缺陷修复后会以 XPASS(strict) 报失败，移除标记是该用例
    重新计入 passed 的必要动作。
    """
    response = ai_client.post("/api/v1/ai/score", json=ai_score_request())
    assert response.status_code == 200, response.text
    assert response.json()["model_version"] == FROZEN_MODEL_VERSION, (
        f"模型版本号与冻结契约不符：期望 {FROZEN_MODEL_VERSION}，"
        f"实为 {response.json()['model_version']}"
    )
