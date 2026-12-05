"""
AI 评分服务接口测试（需要先执行 `python models/train.py` 生成模型产物）。

若模型产物不存在，本文件全部用例自动跳过（``pytest.skip``）。

运行::

    cd 05_AI模型项目
    .venv/bin/python models/train.py
    .venv/bin/python -m pytest tests/ -v
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aisspro_ai.app import app  # noqa: E402
from aisspro_ai.artifacts import bundle_exists  # noqa: E402
from aisspro_ai.features import DIMENSION_CODES  # noqa: E402

CANDIDATE = {
    "location_id": 1,
    "longitude": 121.4737,
    "latitude": 31.2304,
    "poi_count": 42,
    "rent_per_sqm": 760,
    "population_density": 18300,
}

pytestmark = pytest.mark.skipif(
    not bundle_exists(), reason="模型产物不存在，请先运行 python models/train.py"
)


@pytest.fixture(name="client")
def _client():
    """构造带生命周期的 TestClient。"""
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


def test_health_ok(client):
    """健康检查应返回 healthy 且标明训练数据为合成数据。"""
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["model_loaded"] is True
    assert body["training_data_source"] == "SYNTHETIC"
    assert body["model_version"]


# ---------------------------------------------------------------------------
# 模型版本一致性（缺陷 D-001 回归）
# ---------------------------------------------------------------------------


def test_model_version_matches_frozen_contract():
    """版本号必须等于看板冻结契约钉死的 xgb-loc-v1。"""
    from aisspro_ai.config import MODEL_VERSION

    assert MODEL_VERSION == "xgb-loc-v1", (
        f"版本号偏离冻结契约：{MODEL_VERSION}，看板接口 2 与 A2 的 "
        "expected-model-version 均为 xgb-loc-v1"
    )


def test_artifact_version_matches_config():
    """模型产物中的版本号必须与 config.MODEL_VERSION 一致（单一来源）。"""
    from aisspro_ai.artifacts import load_bundle
    from aisspro_ai.config import MODEL_VERSION

    bundle = load_bundle()
    assert bundle.model_version == MODEL_VERSION
    assert bundle.metadata["model_version"] == MODEL_VERSION


def test_artifact_version_algorithm_consistent():
    """版本号登记的算法必须与产物中的算法标识一致。"""
    from aisspro_ai.artifacts import load_bundle
    from aisspro_ai.config import MODEL_VERSION, MODEL_VERSION_ALGORITHM

    bundle = load_bundle()
    assert MODEL_VERSION_ALGORITHM[MODEL_VERSION] == bundle.algorithm


def test_health_and_score_return_same_model_version(client):
    """/health 与 /api/v1/ai/score 必须返回同一个模型版本号。"""
    health_version = client.get("/health").json()["model_version"]
    score_version = client.post("/api/v1/ai/score", json={"candidates": [CANDIDATE]}).json()[
        "model_version"
    ]
    assert health_version == score_version
    assert health_version == "xgb-loc-v1"


def test_dimension_models_are_distinct_objects():
    """各维度回归器必须是不同对象（防止 5 个维度共用一个模型的缺陷）。"""
    from aisspro_ai.artifacts import load_bundle
    from aisspro_ai.features import DIMENSION_CODES

    bundle = load_bundle()
    ids = {id(bundle.regressors[code]) for code in DIMENSION_CODES}
    assert len(ids) == len(DIMENSION_CODES), "各维度回归器为同一对象，训练产物异常"


def test_dimension_scores_are_not_identical(client):
    """5 个维度不应给出完全相同的分数（退化模型守卫）。"""
    resp = client.post("/api/v1/ai/score", json={"candidates": [CANDIDATE]})
    scores = [d["score"] for d in resp.json()["results"][0]["dimensions"]]
    assert len(set(scores)) > 1, f"各维度分数完全相同，疑似退化模型: {scores}"


def test_score_response_shape(client):
    """评分响应应符合冻结契约的字段结构。"""
    resp = client.post("/api/v1/ai/score", json={"candidates": [CANDIDATE], "brand_type": "餐饮"})
    assert resp.status_code == 200
    body = resp.json()

    assert set(body.keys()) == {"model_version", "scored_at", "results"}
    assert body["model_version"]
    assert body["scored_at"].endswith("Z")

    result = body["results"][0]
    assert set(result.keys()) == {"location_id", "total_score", "dimensions", "risk_level"}
    assert result["location_id"] == 1
    assert 0 <= result["total_score"] <= 100
    assert result["risk_level"] in {"LOW", "MEDIUM", "HIGH"}

    dims = result["dimensions"]
    assert len(dims) == len(DIMENSION_CODES)
    assert {d["code"] for d in dims} == set(DIMENSION_CODES)
    for dim in dims:
        assert set(dim.keys()) == {"code", "label", "score", "weight", "contribution"}
        assert 0 <= dim["score"] <= 100


def test_weights_sum_to_one(client):
    """响应中各维度权重之和应为 1.0。"""
    resp = client.post("/api/v1/ai/score", json={"candidates": [CANDIDATE]})
    dims = resp.json()["results"][0]["dimensions"]
    assert abs(sum(d["weight"] for d in dims) - 1.0) < 1e-9


def test_contribution_sum_equals_total_score(client):
    """各维度 contribution 之和应约等于 total_score。"""
    resp = client.post("/api/v1/ai/score", json={"candidates": [CANDIDATE]})
    result = resp.json()["results"][0]
    summed = round(sum(d["contribution"] for d in result["dimensions"]), 2)
    assert abs(summed - result["total_score"]) < 0.01


def test_different_weights_change_total_score(client):
    """传入不同权重时 total_score 应随之变化。"""
    base = client.post("/api/v1/ai/score", json={"candidates": [CANDIDATE]}).json()
    traffic_heavy = client.post(
        "/api/v1/ai/score", json={"candidates": [CANDIDATE], "weights": {"traffic": 0.8}}
    ).json()

    base_score = base["results"][0]["total_score"]
    traffic_score = traffic_heavy["results"][0]["total_score"]
    assert base_score != traffic_score

    base_traffic_weight = next(
        d["weight"] for d in base["results"][0]["dimensions"] if d["code"] == "traffic"
    )
    traffic_weight = next(
        d["weight"] for d in traffic_heavy["results"][0]["dimensions"] if d["code"] == "traffic"
    )
    assert traffic_weight > base_traffic_weight


def test_partial_weights_merge_with_defaults(client):
    """只传部分维度时，其余维度应使用默认权重且总和仍为 1.0。"""
    resp = client.post(
        "/api/v1/ai/score", json={"candidates": [CANDIDATE], "weights": {"rent": 0.5}}
    )
    dims = resp.json()["results"][0]["dimensions"]
    assert abs(sum(d["weight"] for d in dims) - 1.0) < 1e-9
    weights = {d["code"]: d["weight"] for d in dims}
    # 合并后总和 1.3，rent 归一化后应为 0.5/1.3
    assert abs(weights["rent"] - 0.5 / 1.3) < 1e-3
    assert weights["rent"] > 0.2


def test_contract_example_weights_equal_defaults(client):
    """契约示例 {"traffic": 0.3}（等于默认值）应与不传 weights 结果一致。"""
    with_weights = client.post(
        "/api/v1/ai/score", json={"candidates": [CANDIDATE], "weights": {"traffic": 0.3}}
    ).json()
    without = client.post("/api/v1/ai/score", json={"candidates": [CANDIDATE]}).json()
    assert with_weights["results"][0]["dimensions"] == without["results"][0]["dimensions"]
    assert with_weights["results"][0]["total_score"] == without["results"][0]["total_score"]


def test_batch_scoring_preserves_order(client):
    """批量评分应保持请求顺序。"""
    candidates = [
        dict(CANDIDATE, location_id=1),
        dict(CANDIDATE, location_id=2, longitude=121.50, latitude=31.24),
        dict(CANDIDATE, location_id=3, longitude=121.30, latitude=31.15),
    ]
    resp = client.post("/api/v1/ai/score", json={"candidates": candidates})
    assert resp.status_code == 200
    ids = [r["location_id"] for r in resp.json()["results"]]
    assert ids == [1, 2, 3]


def test_negative_weight_returns_400(client):
    """非法权重应返回 400 + 统一错误体。"""
    resp = client.post(
        "/api/v1/ai/score", json={"candidates": [CANDIDATE], "weights": {"traffic": -1}}
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == 4001
    assert "message" in body


def test_unknown_weight_code_returns_400(client):
    """未知维度权重应返回 400。"""
    resp = client.post(
        "/api/v1/ai/score", json={"candidates": [CANDIDATE], "weights": {"foo": 0.5}}
    )
    assert resp.status_code == 400


def test_empty_candidates_returns_400(client):
    """空候选列表应返回 400。"""
    resp = client.post("/api/v1/ai/score", json={"candidates": []})
    assert resp.status_code == 400


def test_dimensions_endpoint_exposes_registry(client):
    """维度说明接口应返回 5 个维度与默认权重。"""
    resp = client.get("/api/v1/ai/dimensions")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["dimensions"]) == len(DIMENSION_CODES)
    assert abs(sum(body["default_weights"].values()) - 1.0) < 1e-9
