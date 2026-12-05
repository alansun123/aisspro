"""
AI 评分服务单元测试（纯逻辑，不依赖模型产物）。

运行::

    cd 05_AI模型项目 && .venv/bin/python -m pytest tests/test_scoring.py -v
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aisspro_ai.features import (  # noqa: E402
    DEFAULT_WEIGHTS,
    DIMENSION_CODES,
    FEATURE_COLUMNS,
    build_feature_frame,
)
from aisspro_ai.scoring import ScoringError, compute_risk_level, normalize_weights  # noqa: E402

SAMPLE = {
    "location_id": 1,
    "longitude": 121.4737,
    "latitude": 31.2304,
    "poi_count": 42,
    "rent_per_sqm": 760,
    "population_density": 18300,
}


def test_default_weights_sum_to_one():
    """默认权重之和应为 1.0。"""
    assert abs(sum(DEFAULT_WEIGHTS.values()) - 1.0) < 1e-9


def test_normalize_weights_without_input_returns_defaults():
    """未传权重时返回默认权重。"""
    weights = normalize_weights(None)
    assert set(weights) == set(DIMENSION_CODES)
    assert abs(sum(weights.values()) - 1.0) < 1e-9


def test_normalize_weights_partial_merges_defaults():
    """只传部分维度时，未指定的维度保留默认值并整体归一化。"""
    weights = normalize_weights({"traffic": 0.6})
    assert set(weights) == set(DIMENSION_CODES)
    assert abs(sum(weights.values()) - 1.0) < 1e-9
    # 合并后总和为 0.6+0.2+0.2+0.2+0.1=1.3，traffic 归一化后应为 0.6/1.3
    # （权重对外保留 4 位小数，且最大余数法会把舍入误差补到最大权重上，故留 1e-3 容差）
    assert abs(weights["traffic"] - 0.6 / 1.3) < 1e-3
    assert weights["traffic"] > DEFAULT_WEIGHTS["traffic"]
    # 未指定的维度按默认权重等比缩放
    assert abs(weights["population"] - 0.2 / 1.3) < 1e-3


def test_normalize_weights_contract_example_matches_defaults():
    """契约示例 {"traffic": 0.3} 等于默认值，结果应与不传 weights 完全一致。"""
    example = normalize_weights({"traffic": 0.3})
    default = normalize_weights(None)
    assert example == default


def test_normalize_weights_zero_sum_raises():
    """权重全为 0 时应抛错。"""
    with pytest.raises(ScoringError):
        normalize_weights({code: 0.0 for code in DIMENSION_CODES})


def test_normalize_weights_negative_raises():
    """负权重应抛错。"""
    with pytest.raises(ScoringError):
        normalize_weights({"traffic": -0.1})


def test_normalize_weights_unknown_code_raises():
    """未知维度应抛错。"""
    with pytest.raises(ScoringError):
        normalize_weights({"not_a_dimension": 0.5})


def test_build_feature_frame_columns_and_order():
    """特征矩阵的列必须与 FEATURE_COLUMNS 严格一致。"""
    frame = build_feature_frame([SAMPLE], "餐饮")
    assert list(frame.columns) == list(FEATURE_COLUMNS)
    assert len(frame) == 1


def test_build_feature_frame_known_brand_sets_onehot():
    """已知业态应命中对应的 one-hot 列。"""
    frame = build_feature_frame([SAMPLE], "咖啡")
    assert frame["brand_is_咖啡"].iloc[0] == 1.0
    assert frame["brand_is_餐饮"].iloc[0] == 0.0


def test_build_feature_frame_unknown_brand_falls_back():
    """未知业态应落到兜底系数且无 one-hot 命中。"""
    frame = build_feature_frame([SAMPLE], "不存在的业态")
    assert frame["brand_is_餐饮"].iloc[0] == 0.0
    assert frame["brand_population_affinity"].iloc[0] > 0


def test_build_feature_frame_rejects_missing_field():
    """缺少必要字段时应抛错。"""
    bad = dict(SAMPLE)
    bad.pop("poi_count")
    with pytest.raises(ValueError):
        build_feature_frame([bad], "餐饮")


def test_build_feature_frame_empty_raises():
    """空候选列表应抛错。"""
    with pytest.raises(ValueError):
        build_feature_frame([], "餐饮")


def test_compute_risk_level_thresholds():
    """风险等级应随综合分与适配概率变化。"""
    assert compute_risk_level(85.0, 0.9) == "LOW"
    assert compute_risk_level(60.0, 0.5) == "MEDIUM"
    assert compute_risk_level(30.0, 0.2) == "HIGH"
    # 综合分高但适配概率低 → 仍判为高风险
    assert compute_risk_level(90.0, 0.1) == "HIGH"
