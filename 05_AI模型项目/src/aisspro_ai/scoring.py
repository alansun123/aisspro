"""
评分服务核心：权重归一化、维度分解、综合分与风险等级。

权重语义（与协同看板「评分维度」章节一致）
------------------------------------------
* 请求**未传** ``weights`` → 使用默认权重（traffic 0.30 / population 0.20 /
  rent 0.20 / competition 0.20 / visibility 0.10），总和已为 1.0。
* 请求**传了部分**权重（契约示例 ``{"traffic": 0.3}``）→ 与默认权重合并
  （未指定的维度保留默认值），再整体归一化到 1.0。
* 归一化后按 4 位小数做**最大余数法**修正，保证响应中各维度 ``weight``
  之和**严格等于 1.0**（浮点误差 < 1e-9）。
* ``contribution = score × weight``，``total_score = Σ contribution``，
  且 ``total_score`` 由**已四舍五入的 contribution 求和**得到，
  保证「各维度 contribution 之和 ≈ total_score」在数值上自洽。

**数据真实性声明**：训练数据为 SYNTHETIC DATA，指标不可对标真实业务准确率。
"""

from typing import Dict, List, Optional, Sequence

import numpy as np

from .artifacts import ModelBundle, utc_now_iso
from .features import (
    DEFAULT_WEIGHTS,
    DIMENSION_CODES,
    DIMENSION_LABELS,
    DIMENSIONS,
    build_feature_frame,
)
from .schemas import Dimension, ScoreRequest, ScoreResponse, ScoreResult

#: 权重保留的小数位（响应中 weight 字段的精度）
WEIGHT_DECIMALS = 4

#: 得分与贡献值保留的小数位
SCORE_DECIMALS = 2

#: 风险等级阈值（可由模型元信息覆盖）
DEFAULT_RISK_THRESHOLDS: Dict[str, float] = {
    "low_score": 70.0,
    "high_score": 50.0,
    "low_prob": 0.65,
    "high_prob": 0.35,
}


class ScoringError(Exception):
    """评分计算失败（业务异常，映射为 HTTP 400 / 错误码 4xxx）。"""

    def __init__(self, message: str, code: int = 4001, details: Optional[str] = None):
        """初始化评分异常。

        Args:
            message: 错误描述。
            code: 业务错误码，4xxx 为参数错误。
            details: 错误明细。
        """
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details


def normalize_weights(weights: Optional[Dict[str, float]]) -> Dict[str, float]:
    """把请求权重合并默认值并归一化到 1.0。

    Args:
        weights: 请求传入的权重字典，可为 None 或只包含部分维度。

    Returns:
        归一化后的权重字典，键为全部维度 code，各值之和为 1.0。

    Raises:
        ScoringError: 权重全为 0（无法归一化）时抛出。
    """
    merged: Dict[str, float] = dict(DEFAULT_WEIGHTS)
    if weights:
        for code, value in weights.items():
            if code not in merged:
                raise ScoringError(
                    f"未知维度权重: {code}", details=f"可用维度: {list(DIMENSION_CODES)}"
                )
            if not np.isfinite(value) or value < 0:
                raise ScoringError(f"权重 {code} 非法", details="权重必须为有限非负数")
            merged[code] = float(value)

    total = sum(merged.values())
    if total <= 0:
        raise ScoringError(
            "权重总和为 0，无法归一化",
            details="请至少为一个维度传入大于 0 的权重，或省略 weights 使用默认权重",
        )

    normalized = {code: value / total for code, value in merged.items()}

    # 最大余数法：先四舍五入到 4 位小数，再把舍入误差补到权重最大的维度上，
    # 保证对外暴露的 weight 之和严格等于 1.0。
    rounded = {code: round(value, WEIGHT_DECIMALS) for code, value in normalized.items()}
    drift = round(1.0 - sum(rounded.values()), WEIGHT_DECIMALS)
    if abs(drift) > 0:
        pivot = max(rounded, key=lambda code: (rounded[code], code))
        rounded[pivot] = round(rounded[pivot] + drift, WEIGHT_DECIMALS)
    return rounded


def compute_risk_level(
    total_score: float,
    suitable_prob: float,
    thresholds: Optional[Dict[str, float]] = None,
) -> str:
    """依据综合分与适配概率判定风险等级。

    规则（阈值可由模型元信息覆盖）：
        * HIGH   : total_score < high_score 或 P(建议进入) < high_prob
        * MEDIUM : total_score < low_score 或 P(建议进入) < low_prob
        * LOW    : 其余情况

    Args:
        total_score: 综合得分（0–100）。
        suitable_prob: 分类器给出的 P(建议进入该点位)。
        thresholds: 阈值字典，None 时使用默认阈值。

    Returns:
        ``LOW`` / ``MEDIUM`` / ``HIGH`` 之一。
    """
    cfg = dict(DEFAULT_RISK_THRESHOLDS)
    if thresholds:
        cfg.update({k: float(v) for k, v in thresholds.items() if k in cfg})

    if total_score < cfg["high_score"] or suitable_prob < cfg["high_prob"]:
        return "HIGH"
    if total_score < cfg["low_score"] or suitable_prob < cfg["low_prob"]:
        return "MEDIUM"
    return "LOW"


class ScoringService:
    """选址评分服务。

    线程安全：模型对象在初始化后只读推理，FastAPI 多线程 worker 下可安全共享。
    """

    def __init__(self, bundle: ModelBundle):
        """初始化评分服务。

        Args:
            bundle: 已加载的模型包。

        Raises:
            ScoringError: 模型包缺少维度模型或特征列与当前代码不一致时抛出。
        """
        self._bundle = bundle
        missing = [code for code in DIMENSION_CODES if code not in bundle.regressors]
        if missing:
            raise ScoringError(
                f"模型包缺少维度模型: {missing}",
                code=5001,
                details="请重新执行 `python models/train.py` 生成模型产物",
            )

        # 守卫：各维度的回归器必须是不同对象。
        # 若训练脚本为每个维度返回了同一个估计器实例，5 个维度会共用一个模型，
        # 导致所有维度给出完全相同的分数（曾发生过的真实缺陷）。
        distinct = {id(model) for model in bundle.regressors.values()}
        if len(distinct) != len(bundle.regressors):
            raise ScoringError(
                "模型包中各维度回归器为同一对象",
                code=5001,
                details="训练产物异常，请重新执行 `python models/train.py` 生成模型产物",
            )

        expected = tuple(bundle.feature_columns)
        from .features import FEATURE_COLUMNS

        if expected and expected != tuple(FEATURE_COLUMNS):
            raise ScoringError(
                "模型特征列与当前代码不一致",
                code=5001,
                details="模型由其他版本代码训练，请重新执行 `python models/train.py`",
            )

    # —— 只读属性 ——

    @property
    def model_version(self) -> str:
        """返回模型版本号。

        Returns:
            模型版本字符串。
        """
        return self._bundle.model_version

    @property
    def metadata(self) -> Dict:
        """返回模型元信息。

        Returns:
            模型元信息字典。
        """
        return dict(self._bundle.metadata)

    # —— 评分主流程 ——

    def score(self, request: ScoreRequest) -> ScoreResponse:
        """对一批候选点位评分。

        Args:
            request: 评分请求。

        Returns:
            评分响应，包含 model_version / scored_at / results。

        Raises:
            ScoringError: 权重非法或推理失败时抛出。
        """
        weights = normalize_weights(request.weights)
        candidates = [c.model_dump() for c in request.candidates]

        try:
            frame = build_feature_frame(candidates, request.brand_type)
        except ValueError as exc:
            raise ScoringError("候选点位特征构建失败", details=str(exc)) from exc

        matrix = frame[list(self._bundle.feature_columns)].to_numpy(dtype=float)

        dim_scores: Dict[str, np.ndarray] = {}
        for spec in DIMENSIONS:
            model = self._bundle.regressors[spec.code]
            raw = np.asarray(model.predict(matrix), dtype=float).reshape(-1)
            dim_scores[spec.code] = np.clip(raw, 0.0, 100.0)

        proba = self._bundle.classifier.predict_proba(matrix)
        suitable_prob = np.asarray(proba[:, 1], dtype=float).reshape(-1)

        results: List[ScoreResult] = []
        for index, candidate in enumerate(request.candidates):
            dimensions: List[Dimension] = []
            contributions: List[float] = []
            for spec in DIMENSIONS:
                score = round(float(dim_scores[spec.code][index]), SCORE_DECIMALS)
                weight = weights[spec.code]
                contribution = round(score * weight, SCORE_DECIMALS)
                contributions.append(contribution)
                dimensions.append(
                    Dimension(
                        code=spec.code,
                        label=DIMENSION_LABELS[spec.code],
                        score=score,
                        weight=weight,
                        contribution=contribution,
                    )
                )

            total_score = round(sum(contributions), SCORE_DECIMALS)
            risk_level = compute_risk_level(
                total_score,
                float(suitable_prob[index]),
                self._bundle.metadata.get("risk_thresholds"),
            )
            results.append(
                ScoreResult(
                    location_id=candidate.location_id,
                    total_score=total_score,
                    dimensions=dimensions,
                    risk_level=risk_level,
                )
            )

        return ScoreResponse(
            model_version=self._bundle.model_version,
            scored_at=utc_now_iso(),
            results=results,
        )


def contribution_consistency(
    dimensions: Sequence[Dimension], total_score: float, tolerance: float = 0.01
) -> bool:
    """校验维度贡献值之和与综合分是否自洽。

    Args:
        dimensions: 维度分解列表。
        total_score: 综合得分。
        tolerance: 允许的绝对误差。

    Returns:
        自洽返回 True，否则返回 False。
    """
    summed = round(sum(d.contribution for d in dimensions), SCORE_DECIMALS)
    return abs(summed - total_score) <= tolerance
