"""A/B 测试执行器 —— 规则基线 vs 模型基线（评审问题 10）。

联合责任：**A5 QA（协议与执行）× A3 AIEngineer（模型与产物）**

实验设计
--------
* **同一测试集**：复用 A3 训练时的固定种子（42）与同一 60/20/20 分层划分，
  测试集 600 条**只用于本次最终对比**，不做任何调参；
* **A 臂（规则基线）**：纯业务规则打分 —— 各维度用固定的参照常数做饱和归一化，
  再按默认权重加权。参照常数是**事先写死的业务假设**，不来自测试集统计量，
  因此不存在用测试集拟合的问题；
* **B 臂（模型基线）**：A3 训练产物中的 5 个回归器 + 适配性分类器。

指标（全部在测试集上实测）
--------------------------
1. 逐维度 MAE / RMSE / R²（对合成真值 y_*）；
2. 综合分误差：综合分对「真值加权综合分」的 MAE / RMSE / Spearman ρ；
3. 决策一致性：LOW/MEDIUM/HIGH 三级风险等级的一致率与 Cohen's κ；
4. 排序一致性：Top-K（K=10 / 50）候选重合度 —— 这是业务最关心的问题
   「该优先去看哪几个点位」；
5. 稳健性：对权重做 ±20% 随机扰动 100 次，综合分的波动越小越稳。

统计判定
--------
配对 Bootstrap（2000 次重采样）给出 ΔMAE / ΔSpearman 的 95% 置信区间，
并用 Wilcoxon 符号秩检验给出 p 值。
**同时满足**「95% CI 不含 0」与「|ΔMAE| ≥ 5 分（实用显著性门槛）」才判定模型胜出。

> **数据声明**：本轮使用 **SYNTHETIC DATA**（固定种子 42），
> 结论只能验证**方法学**与**相对优劣**，**不可对标真实业务准确率**
> （甲方真实数据未提供，看板 D4）。真实数据到位后按本方案 Track 2 重跑。

用法::

    cd 05_AI模型项目 && ./.venv/bin/python ../../07_测试与质量/ab/run_ab_test.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import cohen_kappa_score
from sklearn.model_selection import train_test_split

# ---------------------------------------------------------------------------
# 路径与依赖（A3 的虚拟环境提供 numpy / pandas / sklearn / xgboost / scipy）
# ---------------------------------------------------------------------------
QA_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = QA_DIR.parent
AI_PROJECT_DIR = REPO_ROOT / "05_AI模型项目"
AI_SRC_DIR = AI_PROJECT_DIR / "src"
REPORT_DIR = QA_DIR / "reports" / "ab"

if str(AI_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SRC_DIR))

from aisspro_ai.artifacts import bundle_exists, load_bundle  # noqa: E402
from aisspro_ai.features import DIMENSION_CODES, FEATURE_COLUMNS  # noqa: E402
from aisspro_ai.synthetic_data import (  # noqa: E402
    build_training_frame,
    generate_synthetic_dataset,
)

# ---------------------------------------------------------------------------
# 实验参数（与 A3 训练脚本保持一致）
# ---------------------------------------------------------------------------
SEED = 42
N_SAMPLES = 3000
TEST_SIZE = 0.2
VALID_SIZE = 0.2
BOOTSTRAP_ROUNDS = 2000
WEIGHT_JITTER_ROUNDS = 100
WEIGHT_JITTER_RATIO = 0.2
PRACTICAL_MAE_THRESHOLD = 5.0  # 实用显著性门槛（0–100 分制下的 5 分）

#: A 臂规则基线的参照常数（**事先写死的业务假设**，非测试集统计量）
RULE_REFERENCE = {
    "traffic_poi_count": 300.0,      # 半径内 POI 数达到该量级即视为高人流
    "population_density": 30000.0,   # 人口密度饱和点（人/km²）
    "rent_per_sqm": 2000.0,          # 租金饱和点（元/㎡/月，越高越不划算）
    "competition_poi_count": 150.0,  # 同业态竞争密度饱和点
}

#: 默认权重（与看板「评分维度」一致）
DEFAULT_WEIGHTS = {
    "traffic": 0.30,
    "population": 0.20,
    "rent": 0.20,
    "competition": 0.20,
    "visibility": 0.10,
}

#: 风险等级阈值默认值（与 A3 ``scoring.DEFAULT_RISK_THRESHOLDS`` 一致）
RISK_THRESHOLDS = {"low_score": 70.0, "high_score": 50.0, "low_prob": 0.65, "high_prob": 0.35}


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def _saturate(value: np.ndarray, reference: float) -> np.ndarray:
    """把非负指标饱和归一化到 0–1。

    Args:
        value: 原始数值数组。
        reference: 饱和参照点。

    Returns:
        0–1 之间的数组。
    """
    clipped = np.clip(np.asarray(value, dtype=float), 0.0, None)
    return np.clip(clipped / reference, 0.0, 1.0)


def _regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """计算回归指标。

    Args:
        y_true: 真值。
        y_pred: 预测值。

    Returns:
        MAE / RMSE / R² 字典。
    """
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    correlation = stats.pearsonr(y_true, y_pred)[0] if np.std(y_pred) > 0 else 0.0
    variance = float(np.var(y_true))
    r2 = float(1.0 - np.mean((y_true - y_pred) ** 2) / variance) if variance > 0 else 0.0
    return {"mae": round(mae, 4), "rmse": round(rmse, 4), "r2": round(r2, 4),
            "pearson_r": round(float(correlation), 4)}


def _risk_level(total_score: np.ndarray, suitable_prob: np.ndarray, cfg: Dict[str, float]) -> np.ndarray:
    """按 A3 的规则判定风险等级（与 ``scoring.compute_risk_level`` 语义一致）。

    规则：
        * HIGH   : total_score < high_score 或 P(建议进入) < high_prob
        * MEDIUM : total_score < low_score  或 P(建议进入) < low_prob
        * LOW    : 其余

    Args:
        total_score: 综合分。
        suitable_prob: 适配概率。
        cfg: 阈值配置（low_score / high_score / low_prob / high_prob）。

    Returns:
        风险等级数组（LOW / MEDIUM / HIGH）。
    """
    score = np.asarray(total_score, dtype=float)
    prob = np.asarray(suitable_prob, dtype=float)
    level = np.full(len(score), "LOW", dtype=object)
    medium = (score < cfg["low_score"]) | (prob < cfg["low_prob"])
    high = (score < cfg["high_score"]) | (prob < cfg["high_prob"])
    level[medium] = "MEDIUM"
    level[high] = "HIGH"
    return level


def _weighted_total(dim_scores: Dict[str, np.ndarray], weights: Dict[str, float]) -> np.ndarray:
    """按权重加权求综合分。

    Args:
        dim_scores: 维度 code → 得分数组。
        weights: 权重字典。

    Returns:
        综合分数组。
    """
    total = np.zeros(len(next(iter(dim_scores.values()))), dtype=float)
    for code, weight in weights.items():
        if code in dim_scores:
            total += dim_scores[code] * weight
    return total


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    """把权重归一化到和为 1.0。"""
    total = sum(weights.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {code: value / total for code, value in weights.items()}


# ---------------------------------------------------------------------------
# A 臂：规则基线
# ---------------------------------------------------------------------------
def rule_baseline(frame: pd.DataFrame) -> Dict[str, np.ndarray]:
    """用纯业务规则给测试集打分（A 臂）。

    规则（参照常数事先固定，不依赖测试集统计量）：

    * traffic = 0.7 × 饱和(poi_count / 300) + 0.3 × centrality_index
    * population = 饱和(population_density / 30000)
    * rent = 1 − 饱和(rent_per_sqm / 2000)（越便宜得分越高）
    * competition = 1 − 饱和(poi_count / 150)（竞争越少得分越高）
    * visibility = centrality_index（可达性 / 曝光度）

    Args:
        frame: 含原始属性的测试集。

    Returns:
        维度 code → 得分数组。
    """
    poi_count = frame["poi_count"].to_numpy(dtype=float)
    rent = frame["rent_per_sqm"].to_numpy(dtype=float)
    population = frame["population_density"].to_numpy(dtype=float)
    centrality = frame["centrality_index"].to_numpy(dtype=float)

    traffic = (
        0.7 * _saturate(poi_count, RULE_REFERENCE["traffic_poi_count"])
        + 0.3 * np.clip(centrality, 0.0, 1.0)
    ) * 100.0
    population_score = _saturate(population, RULE_REFERENCE["population_density"]) * 100.0
    rent_score = (1.0 - _saturate(rent, RULE_REFERENCE["rent_per_sqm"])) * 100.0
    competition_score = (
        1.0 - _saturate(poi_count, RULE_REFERENCE["competition_poi_count"])
    ) * 100.0
    visibility_score = np.clip(centrality, 0.0, 1.0) * 100.0

    return {
        "traffic": np.clip(traffic, 0.0, 100.0),
        "population": np.clip(population_score, 0.0, 100.0),
        "rent": np.clip(rent_score, 0.0, 100.0),
        "competition": np.clip(competition_score, 0.0, 100.0),
        "visibility": np.clip(visibility_score, 0.0, 100.0),
    }


# ---------------------------------------------------------------------------
# B 臂：模型基线
# ---------------------------------------------------------------------------
def model_baseline(bundle, matrix: np.ndarray) -> Tuple[Dict[str, np.ndarray], np.ndarray]:
    """用 A3 的训练产物给测试集打分（B 臂）。

    Args:
        bundle: 模型包。
        matrix: 特征矩阵。

    Returns:
        (维度得分字典, 适配概率数组)。
    """
    dim_scores: Dict[str, np.ndarray] = {}
    for code in DIMENSION_CODES:
        raw = np.asarray(bundle.regressors[code].predict(matrix), dtype=float).reshape(-1)
        dim_scores[code] = np.clip(raw, 0.0, 100.0)
    proba = np.asarray(bundle.classifier.predict_proba(matrix), dtype=float)
    return dim_scores, proba[:, 1]


# ---------------------------------------------------------------------------
# 统计工具
# ---------------------------------------------------------------------------
def _paired_bootstrap(
    arm_a: np.ndarray, arm_b: np.ndarray, rounds: int = BOOTSTRAP_ROUNDS, seed: int = SEED
) -> Dict[str, float]:
    """配对 Bootstrap 置信区间（对 MAE 差值）。

    Args:
        arm_a: A 臂逐样本误差。
        arm_b: B 臂逐样本误差。
        rounds: 重采样轮数。
        seed: 随机种子。

    Returns:
        含均值差与 95% CI 的字典。
    """
    rng = np.random.default_rng(seed)
    n = len(arm_a)
    differences = np.empty(rounds, dtype=float)
    for index in range(rounds):
        picks = rng.integers(0, n, size=n)
        differences[index] = np.mean(arm_a[picks]) - np.mean(arm_b[picks])
    low, high = np.percentile(differences, [2.5, 97.5])
    return {
        "mean_difference": round(float(np.mean(differences)), 4),
        "ci_low": round(float(low), 4),
        "ci_high": round(float(high), 4),
        "excludes_zero": bool(low > 0 or high < 0),
    }


def _wilcoxon(arm_a: np.ndarray, arm_b: np.ndarray) -> Dict[str, float]:
    """Wilcoxon 符号秩检验。

    Args:
        arm_a: A 臂逐样本误差。
        arm_b: B 臂逐样本误差。

    Returns:
        统计量与 p 值。
    """
    try:
        result = stats.wilcoxon(arm_a, arm_b, zero_method="zsplit")
        return {"statistic": round(float(result.statistic), 4), "p_value": round(float(result.pvalue), 6)}
    except ValueError as exc:
        return {"statistic": None, "p_value": None, "note": str(exc)}


def _topk_overlap(scores_a: np.ndarray, scores_b: np.ndarray, k: int) -> float:
    """Top-K 候选重合度。

    Args:
        scores_a: A 臂综合分。
        scores_b: B 臂综合分。
        k: K 值。

    Returns:
        重合比例（0–1）。
    """
    top_a = set(np.argsort(-scores_a)[:k].tolist())
    top_b = set(np.argsort(-scores_b)[:k].tolist())
    return len(top_a & top_b) / max(k, 1)


def _weight_perturbation_stability(
    dim_scores: Dict[str, np.ndarray], rounds: int = WEIGHT_JITTER_ROUNDS, seed: int = SEED
) -> float:
    """权重扰动下的综合分波动（标准差，越小越稳）。

    Args:
        dim_scores: 维度得分。
        rounds: 扰动轮数。
        seed: 随机种子。

    Returns:
        逐样本综合分标准差的均值。
    """
    rng = np.random.default_rng(seed)
    n = len(next(iter(dim_scores.values())))
    totals = np.empty((rounds, n), dtype=float)
    for index in range(rounds):
        jittered = {
            code: max(0.0, weight * (1.0 + rng.uniform(-WEIGHT_JITTER_RATIO, WEIGHT_JITTER_RATIO)))
            for code, weight in DEFAULT_WEIGHTS.items()
        }
        totals[index] = _weighted_total(dim_scores, _normalize_weights(jittered))
    return float(np.mean(np.std(totals, axis=0)))


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main() -> int:
    """执行 A/B 测试并输出报告。

    Returns:
        进程退出码（0 表示执行成功）。
    """
    print("[A/B] 评审问题 10 · 规则基线 vs 模型基线")
    print(f"[A/B] 数据声明：SYNTHETIC DATA（seed={SEED}, n={N_SAMPLES}）—— 结论仅验证方法学")

    if not bundle_exists():
        print("[A/B] 失败：未找到模型产物，请先在 05_AI模型项目 执行 python models/train.py")
        return 2

    # —— 1. 复现训练时的数据与划分 ——
    dataset = generate_synthetic_dataset(n_samples=N_SAMPLES, seed=SEED)
    frame = build_training_frame(dataset)
    y_suitable = frame["y_suitable"].to_numpy(dtype=int)
    idx_all = np.arange(len(frame))
    idx_train, idx_temp = train_test_split(
        idx_all, test_size=TEST_SIZE + VALID_SIZE, random_state=SEED, stratify=y_suitable
    )
    valid_ratio = VALID_SIZE / (TEST_SIZE + VALID_SIZE)
    idx_valid, idx_test = train_test_split(
        idx_temp, test_size=1 - valid_ratio, random_state=SEED, stratify=y_suitable[idx_temp]
    )
    test_frame = frame.iloc[idx_test].reset_index(drop=True)
    matrix = test_frame[list(FEATURE_COLUMNS)].to_numpy(dtype=float)
    print(f"[A/B] 测试集 {len(test_frame)} 条（train={len(idx_train)}, valid={len(idx_valid)}）")

    # —— 2. 两臂打分 ——
    bundle = load_bundle()
    rule_scores = rule_baseline(test_frame)
    model_scores, model_prob = model_baseline(bundle, matrix)

    # 规则基线的适配概率：按规则综合分线性映射（无学习成分）
    rule_total_raw = _weighted_total(rule_scores, DEFAULT_WEIGHTS)
    rule_prob = np.clip(rule_total_raw / 100.0, 0.0, 1.0)

    rule_total = _weighted_total(rule_scores, DEFAULT_WEIGHTS)
    model_total = _weighted_total(model_scores, DEFAULT_WEIGHTS)

    # —— 3. 真值基准 ——
    truth_dims = {code: test_frame[f"y_{code}"].to_numpy(dtype=float) for code in DIMENSION_CODES}
    truth_total = _weighted_total(truth_dims, DEFAULT_WEIGHTS)
    risk_cfg = dict(RISK_THRESHOLDS)
    risk_cfg.update(bundle.metadata.get("risk_thresholds") or {})
    truth_risk = _risk_level(
        truth_total, (test_frame["y_suitable"].to_numpy(dtype=float) > 0).astype(float), risk_cfg
    )

    # —— 4. 逐维度指标 ——
    per_dimension: Dict[str, Dict[str, Dict[str, float]]] = {}
    for code in DIMENSION_CODES:
        per_dimension[code] = {
            "rule": _regression_metrics(truth_dims[code], rule_scores[code]),
            "model": _regression_metrics(truth_dims[code], model_scores[code]),
        }

    # —— 5. 综合分与决策指标 ——
    rule_error = np.abs(rule_total - truth_total)
    model_error = np.abs(model_total - truth_total)
    rule_risk = _risk_level(rule_total, rule_prob, risk_cfg)
    model_risk = _risk_level(model_total, model_prob, risk_cfg)

    agreement_labels = ["LOW", "MEDIUM", "HIGH"]
    rule_vs_truth = float(np.mean(rule_risk == truth_risk))
    model_vs_truth = float(np.mean(model_risk == truth_risk))
    rule_vs_model = float(np.mean(rule_risk == model_risk))
    kappa_rule = cohen_kappa_score(
        (truth_risk == "LOW").astype(int) * 2 + (truth_risk == "MEDIUM").astype(int),
        (rule_risk == "LOW").astype(int) * 2 + (rule_risk == "MEDIUM").astype(int),
        labels=[0, 1, 2],
    )
    kappa_model = cohen_kappa_score(
        (truth_risk == "LOW").astype(int) * 2 + (truth_risk == "MEDIUM").astype(int),
        (model_risk == "LOW").astype(int) * 2 + (model_risk == "MEDIUM").astype(int),
        labels=[0, 1, 2],
    )

    # 方向统一为「模型 − 规则」，与 delta_mean_mae 同向（负值表示模型更准）
    bootstrap = _paired_bootstrap(model_error, rule_error)
    wilcoxon = _wilcoxon(rule_error, model_error)

    delta_mae = float(np.mean(model_error) - np.mean(rule_error))
    statistically_significant = bootstrap["excludes_zero"]
    practically_significant = abs(delta_mae) >= PRACTICAL_MAE_THRESHOLD
    if statistically_significant and practically_significant and delta_mae < 0:
        winner = "model"
    elif statistically_significant and practically_significant and delta_mae > 0:
        winner = "rule"
    elif statistically_significant:
        winner = "statistically_significant_below_practical_threshold"
    else:
        winner = "inconclusive"
    model_wins = winner == "model"

    report = {
        "experiment": "A/B · 规则基线 vs 模型基线（评审问题 10）",
        "data_source": "SYNTHETIC",
        "data_disclaimer": (
            "结论仅验证方法学与相对优劣，不可对标真实业务准确率（甲方真实数据未提供，看板 D4）"
        ),
        "protocol": {
            "seed": SEED,
            "n_samples": N_SAMPLES,
            "test_size": len(test_frame),
            "bootstrap_rounds": BOOTSTRAP_ROUNDS,
            "weight_jitter_rounds": WEIGHT_JITTER_ROUNDS,
            "practical_mae_threshold": PRACTICAL_MAE_THRESHOLD,
            "weights": DEFAULT_WEIGHTS,
        },
        "model_version": bundle.model_version,
        "per_dimension": per_dimension,
        "overall": {
            "rule": {
                "mean_mae": round(float(np.mean(rule_error)), 4),
                "mean_rmse": round(
                    float(np.sqrt(np.mean((rule_total - truth_total) ** 2))), 4
                ),
                "spearman_vs_truth": round(
                    float(stats.spearmanr(rule_total, truth_total).statistic), 4
                ),
                "risk_agreement_vs_truth": round(rule_vs_truth, 4),
                "cohen_kappa_vs_truth": round(float(kappa_rule), 4),
                "weight_perturbation_std": round(
                    _weight_perturbation_stability(rule_scores), 4
                ),
            },
            "model": {
                "mean_mae": round(float(np.mean(model_error)), 4),
                "mean_rmse": round(
                    float(np.sqrt(np.mean((model_total - truth_total) ** 2))), 4
                ),
                "spearman_vs_truth": round(
                    float(stats.spearmanr(model_total, truth_total).statistic), 4
                ),
                "risk_agreement_vs_truth": round(model_vs_truth, 4),
                "cohen_kappa_vs_truth": round(float(kappa_model), 4),
                "weight_perturbation_std": round(
                    _weight_perturbation_stability(model_scores), 4
                ),
            },
        },
        "comparison": {
            "delta_mean_mae_model_minus_rule": round(delta_mae, 4),
            "bootstrap_95ci_delta_mae": bootstrap,
            "wilcoxon": wilcoxon,
            "topk_overlap": {
                "k10": round(_topk_overlap(rule_total, model_total, 10), 4),
                "k50": round(_topk_overlap(rule_total, model_total, 50), 4),
            },
            "risk_level_agreement_rule_vs_model": round(rule_vs_model, 4),
        },
        "decision": {
            "winner": winner,
            "statistically_significant": statistically_significant,
            "practically_significant": practically_significant,
            "note": (
                "统计显著但未达预注册实用门槛：模型在统计上更优，但优势幅度不足以单独支撑上线决策"
                if winner == "statistically_significant_below_practical_threshold" else ""
            ),
            "rule": "以固定参照常数做饱和归一化后按默认权重加权（无学习成分）",
            "model": f"A3 训练产物 {bundle.model_version}",
            "criteria": (
                "模型胜出需同时满足：95% CI 不含 0、|ΔMAE| ≥ "
                f"{PRACTICAL_MAE_THRESHOLD} 分、且 ΔMAE < 0"
            ),
        },
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "ab_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# A/B 测试实测结果（规则基线 vs 模型基线）",
        "",
        "> 数据来源：**SYNTHETIC DATA**（seed=42）—— 结论仅验证方法学，"
        "**不可对标真实业务准确率**（甲方真实数据未提供）。",
        f"> 模型版本：`{bundle.model_version}` ｜ 测试集：{len(test_frame)} 条",
        "",
        "## 综合分误差（对真值加权综合分）",
        "",
        "| 指标 | 规则基线 | 模型基线 |",
        "|---|---|---|",
        f"| MAE | {report['overall']['rule']['mean_mae']} | {report['overall']['model']['mean_mae']} |",
        f"| RMSE | {report['overall']['rule']['mean_rmse']} | {report['overall']['model']['mean_rmse']} |",
        f"| Spearman ρ | {report['overall']['rule']['spearman_vs_truth']} | {report['overall']['model']['spearman_vs_truth']} |",
        f"| 风险等级一致率 | {report['overall']['rule']['risk_agreement_vs_truth']} | {report['overall']['model']['risk_agreement_vs_truth']} |",
        f"| Cohen's κ | {report['overall']['rule']['cohen_kappa_vs_truth']} | {report['overall']['model']['cohen_kappa_vs_truth']} |",
        f"| 权重扰动波动（越小越稳） | {report['overall']['rule']['weight_perturbation_std']} | {report['overall']['model']['weight_perturbation_std']} |",
        "",
        "## 配对统计检验",
        "",
        f"* ΔMAE（模型 − 规则）：**{delta_mae}** 分",
        f"* Bootstrap 95% CI（ΔMAE，模型 − 规则）：[{bootstrap['ci_low']}, {bootstrap['ci_high']}]"
        f"（不含 0：{'是' if bootstrap['excludes_zero'] else '否'}）",
        f"* Wilcoxon 符号秩检验：p = {wilcoxon['p_value']}",
        f"* Top-10 重合度：{report['comparison']['topk_overlap']['k10']}"
        f" ｜ Top-50 重合度：{report['comparison']['topk_overlap']['k50']}",
        "",
        "## 判定",
        "",
        f"**结论：{report['decision']['winner']}**",
        "",
        f"判定口径：{report['decision']['criteria']}",
        "",
    ]
    (REPORT_DIR / "ab_report.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"[A/B] 规则基线 MAE={report['overall']['rule']['mean_mae']} ｜ "
          f"模型基线 MAE={report['overall']['model']['mean_mae']} ｜ "
          f"Δ={delta_mae} ｜ 判定={report['decision']['winner']}")
    print(f"[A/B] 报告已生成：{REPORT_DIR / 'ab_report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
