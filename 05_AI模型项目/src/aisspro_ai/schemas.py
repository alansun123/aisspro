"""
请求 / 响应数据模型（Pydantic v2）。

**契约来源**：`00_项目管理/03_协同看板.md` → 「接口 2｜AI 评分服务」（已冻结）。
字段名与字段层级**逐字段对齐**，不得单方面变更。

请求示例::

    {
      "candidates": [
        {"location_id": 1, "longitude": 121.4737, "latitude": 31.2304,
         "poi_count": 42, "rent_per_sqm": 760, "population_density": 18300}
      ],
      "weights": {"traffic": 0.3},
      "brand_type": "餐饮"
    }

响应示例::

    {
      "model_version": "xgb-loc-v1",
      "scored_at": "2026-12-05T10:00:00Z",
      "results": [
        {"location_id": 1, "total_score": 82.5,
         "dimensions": [{"code": "traffic", "label": "人流量", "score": 88.0,
                         "weight": 0.3, "contribution": 26.4}],
         "risk_level": "LOW"}
      ]
    }
"""

import math
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .features import DIMENSION_CODES

# --------------------------------------------------------------------------------------
# 请求
# --------------------------------------------------------------------------------------


class Candidate(BaseModel):
    """单个候选点位。

    Attributes:
        location_id: 候选点位业务主键，由调用方（Backend）给定。
        longitude: 经度（度）。
        latitude: 纬度（度）。
        poi_count: 半径内 POI 数量。
        rent_per_sqm: 每平米租金（元/㎡/月）。
        population_density: 周边人口密度（人/km²）。
    """

    model_config = ConfigDict(extra="forbid")

    location_id: int = Field(..., ge=1, description="候选点位业务主键")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="经度（度）")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="纬度（度）")
    poi_count: int = Field(..., ge=0, le=100000, description="半径内 POI 数量")
    rent_per_sqm: float = Field(..., gt=0.0, le=100000.0, description="每平米租金（元/㎡/月）")
    population_density: float = Field(
        ..., ge=0.0, le=1000000.0, description="周边人口密度（人/km²）"
    )


class ScoreRequest(BaseModel):
    """AI 评分服务请求体。

    Attributes:
        candidates: 候选点位列表，至少 1 条。
        weights: 各维度权重；**允许只传部分维度**（未传的维度取默认值），
            服务端会将合并后的权重总和归一化到 1.0。为空则全部取默认权重。
        brand_type: 业态名称（餐饮 / 零售 / 咖啡 / 便利店 / 服饰 / 健身），
            未传或未知时使用中性系数。
    """

    model_config = ConfigDict(extra="forbid")

    candidates: List[Candidate] = Field(..., min_length=1, description="候选点位列表")
    weights: Optional[Dict[str, float]] = Field(
        default=None, description="维度权重（可部分指定，服务端归一化到 1.0）"
    )
    brand_type: Optional[str] = Field(default=None, max_length=32, description="业态名称")

    @field_validator("weights")
    @classmethod
    def _validate_weights(cls, value: Optional[Dict[str, float]]) -> Optional[Dict[str, float]]:
        """校验权重字典：维度名合法、数值有限且非负。

        Args:
            value: 待校验的权重字典。

        Returns:
            校验通过的权重字典；输入为 None 时原样返回。

        Raises:
            ValueError: 存在未知维度名、负权重或非法数值时抛出。
        """
        if value is None:
            return None
        if not value:
            raise ValueError("weights 不能为空字典，请省略该字段以使用默认权重")

        unknown = sorted(set(value.keys()) - set(DIMENSION_CODES))
        if unknown:
            raise ValueError(f"未知维度权重: {unknown}，可用维度: {list(DIMENSION_CODES)}")

        for code, weight in value.items():
            if not math.isfinite(weight):
                raise ValueError(f"权重 {code} 不是有限数值")
            if weight < 0:
                raise ValueError(f"权重 {code} 不能为负数")
        return value


# --------------------------------------------------------------------------------------
# 响应
# --------------------------------------------------------------------------------------


class Dimension(BaseModel):
    """单个评分维度的分解结果。

    Attributes:
        code: 维度编码（traffic / population / rent / competition / visibility）。
        label: 维度中文标签。
        score: 该维度得分（0–100）。
        weight: 归一化后的权重（所有维度之和为 1.0）。
        contribution: 该维度对综合分的贡献值 = score × weight。
    """

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., description="维度编码")
    label: str = Field(..., description="维度中文标签")
    score: float = Field(..., ge=0.0, le=100.0, description="维度得分（0–100）")
    weight: float = Field(..., ge=0.0, le=1.0, description="归一化权重")
    contribution: float = Field(..., description="对综合分的贡献值（score × weight）")


class ScoreResult(BaseModel):
    """单个候选点位的评分结果。

    Attributes:
        location_id: 候选点位业务主键，与请求一致。
        total_score: 综合得分（0–100），等于各维度 contribution 之和。
        dimensions: 5 个维度的分解明细。
        risk_level: 风险等级 LOW / MEDIUM / HIGH。
    """

    model_config = ConfigDict(extra="forbid")

    location_id: int = Field(..., description="候选点位业务主键")
    total_score: float = Field(..., ge=0.0, le=100.0, description="综合得分（0–100）")
    dimensions: List[Dimension] = Field(..., description="维度分解明细")
    risk_level: str = Field(..., description="风险等级 LOW / MEDIUM / HIGH")


class ScoreResponse(BaseModel):
    """AI 评分服务响应体。

    Attributes:
        model_version: 模型版本号，便于回溯与灰度。
        scored_at: 评分时间（ISO8601，UTC）。
        results: 各候选点位的评分结果，顺序与请求一致。
    """

    model_config = ConfigDict(extra="forbid")

    model_version: str = Field(..., description="模型版本号")
    scored_at: str = Field(..., description="评分时间（ISO8601，UTC）")
    results: List[ScoreResult] = Field(..., description="各候选点位的评分结果")


# --------------------------------------------------------------------------------------
# 辅助 / 通用响应
# --------------------------------------------------------------------------------------


class ErrorResponse(BaseModel):
    """统一错误响应体（对齐开发规范 4.3 错误码规范）。"""

    model_config = ConfigDict(extra="forbid")

    code: int = Field(..., description="错误码，4xxx 为参数错误，5xxx 为服务内部错误")
    message: str = Field(..., description="错误描述")
    details: Optional[str] = Field(default=None, description="错误明细")


class HealthResponse(BaseModel):
    """健康检查响应（供 @DevOps 探活）。

    Attributes:
        status: 服务状态 healthy / degraded / unhealthy。
        service: 服务名。
        model_version: 当前加载的模型版本；未加载模型时为 None。
        model_loaded: 模型是否已成功加载。
        training_data_source: 训练数据来源标记，本迭代恒为 SYNTHETIC（合成数据）。
        time: 服务当前时间（ISO8601，UTC）。
    """

    model_config = ConfigDict(extra="forbid")

    status: str = Field(..., description="服务状态")
    service: str = Field(..., description="服务名")
    model_version: Optional[str] = Field(default=None, description="模型版本")
    model_loaded: bool = Field(default=False, description="模型是否已加载")
    training_data_source: str = Field(..., description="训练数据来源标记（SYNTHETIC / LIVE）")
    time: str = Field(..., description="服务当前时间（ISO8601，UTC）")
